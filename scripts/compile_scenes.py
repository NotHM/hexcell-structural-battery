#!/usr/bin/env python3
"""Lossless Markdown <-> JSON Scene Compiler for HexCell Pitch Scripts.

Lets you edit every video scene's narration in plain English Markdown files
under `scenes/` at the repo root while keeping `config/story_script.json` and
`scenes/index.json` losslessly synchronized for the local Apple Silicon
Kokoro-82M voice pipeline and the interactive WebGL pitch app.

Commands:
  # Bootstrap scenes/**/*.md + scenes/index.json from config/story_script.json
  python scripts/compile_scenes.py --export-from-json

  # Compile scenes/**/*.md -> config/story_script.json + scenes/index.json
  python scripts/compile_scenes.py

  # Fail non-zero on stale word-trigger cues instead of warning & skipping
  python scripts/compile_scenes.py --strict

  # Check for drift between scenes/ and config/story_script.json (CI guard)
  python scripts/compile_scenes.py --check

  # Watch scenes/ every 0.5 s, recompile, and re-voice only changed beats
  python scripts/compile_scenes.py --watch
"""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCENES_DIR = REPO_ROOT / "scenes"
DEFAULT_JSON_PATH = REPO_ROOT / "config" / "story_script.json"
DEFAULT_VOICE_SCRIPT = REPO_ROOT / "pitch-studio" / "pipeline" / "generate_voices.py"

NUMBERED_MD_RE = re.compile(r"^(\d+)_.*\.md$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", re.DOTALL)
BEAT_HEADER_RE = re.compile(
    r"^##\s+Beat(?:\s+`([^`]+)`)?\s*(?:[—–-]{1,2})\s*@([A-Za-z0-9_]+)"
    r"(?:\s*\(\s*speed\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*\))?\s*$"
)
STAGE_COMMENT_RE = re.compile(r"^\s*<!--\s*stage:\s*(\{.*\})\s*-->\s*$")
CUE_COMMENT_RE = re.compile(r"^\s*<!--\s*cue:\s*(.+?)\s*-->\s*$")
CUES_COMMENT_RE = re.compile(r"^\s*<!--\s*cues:\s*(\[.*\])\s*-->\s*$")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

# Default fallback stage poses when a brand-new beat or scene omits <!-- stage: ... -->
DEFAULT_CAMERA_BY_MODE: dict[str, dict[str, Any]] = {
    "factory_line": {"pos": [4.6, 2.2, 5.2], "target": [0.0, 0.7, 0.0], "fov": 36},
    "single_tile": {"pos": [0.46, 0.34, 0.48], "target": [0.0, 0.05, 0.0], "fov": 34},
    "universal_logistics": {"pos": [7.5, 3.2, 8.8], "target": [0.0, 0.9, 0.0], "fov": 36},
    "block_catalog_plug": {"pos": [4.4, 2.1, 4.9], "target": [0.0, 0.75, 0.0], "fov": 35},
    "lego_home_3level": {"pos": [6.8, 3.6, 8.2], "target": [0.0, 1.8, 0.0], "fov": 36},
    "basement_thermal_hvac": {"pos": [4.2, 1.6, 4.8], "target": [0.0, -0.6, 0.0], "fov": 35},
    "mold_kit": {"pos": [0.65, 0.45, 0.7], "target": [0.0, 0.08, 0.0], "fov": 34},
}


class SceneCompileError(ValueError):
    """Raised when Markdown scene scripts are invalid or fail --strict checks."""


def _clean_alnum(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def _slug_from_act_id(act_id: str) -> str:
    return re.sub(r"^act\d+_", "", act_id)


def _slug_from_detour_id(detour_id: str) -> str:
    return re.sub(r"^detour_", "", detour_id)


def _slug_from_reaction_id(rx_id: str) -> str:
    return re.sub(r"^calc_", "", rx_id)


def _short_act_prefix(act_id: str, act_order: int) -> str:
    m = re.match(r"^(act\d+)_", act_id)
    return m.group(1) if m else f"act{act_order}"


def _escape_md_cell(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("|", "\\|")
    return f"`{escaped}`"


def _unescape_md_cell(raw: str) -> str:
    cell = raw.strip()
    if len(cell) >= 2 and cell.startswith("`") and cell.endswith("`"):
        cell = cell[1:-1]
    out: list[str] = []
    i = 0
    while i < len(cell):
        if cell[i] == "\\" and i + 1 < len(cell) and cell[i + 1] in ("|", "\\"):
            out.append(cell[i + 1])
            i += 2
        else:
            out.append(cell[i])
            i += 1
    return "".join(out)


def _split_md_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    cells: list[str] = []
    buf: list[str] = []
    escaped = False
    for ch in stripped:
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            buf.append(ch)
            escaped = True
        elif ch == "|":
            cells.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    cells.append("".join(buf))
    return cells


def _strip_inline_markdown(text: str) -> str:
    # Remove bold (**text**), italic (*text*), and inline code (`text`) without
    # disturbing underscores in engineering units like kWh_e or kWh_th.
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"(?<!\w)\*([^\s*](?:[^*]*[^\s*])?)\*(?!\w)", r"\1", text)
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def _split_frontmatter(raw_text: str, path: Path) -> tuple[dict[str, Any], str, int]:
    """Return (frontmatter_dict, body_text, body_start_line_1based)."""
    match = FRONTMATTER_RE.match(raw_text)
    if not match:
        raise SceneCompileError(f"{path}: missing YAML frontmatter delimited by '---'")
    fm_text, body = match.group(1), match.group(2)
    try:
        meta = yaml.safe_load(fm_text)
    except yaml.YAMLError as exc:
        raise SceneCompileError(f"{path}: invalid YAML frontmatter: {exc}") from exc
    if not isinstance(meta, dict):
        raise SceneCompileError(f"{path}: YAML frontmatter must be a mapping")
    prefix = raw_text[: match.start(2)]
    body_start_line = prefix.count("\n") + 1
    return meta, body, body_start_line


def _dump_frontmatter(meta: dict[str, Any]) -> str:
    dumped = yaml.safe_dump(
        meta,
        allow_unicode=True,
        sort_keys=False,
        width=100,
    ).strip()
    return f"---\n{dumped}\n---"


def _format_cue_comment(trigger: dict[str, Any]) -> str:
    word = str(trigger["word"])
    action = trigger.get("action", {})
    if isinstance(action, dict) and len(action) == 1:
        key, val = next(iter(action.items()))
        val_json = json.dumps(val, ensure_ascii=False)
        return f"<!-- cue: {word} -> {key}={val_json} -->"
    action_json = json.dumps(action, ensure_ascii=False)
    return f"<!-- cue: {word} -> {action_json} -->"


def _parse_scalar_or_json(raw: str) -> Any:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _parse_cue_expr(expr: str, rel_path: str, line_no: int) -> dict[str, Any]:
    if "->" not in expr:
        raise SceneCompileError(f"{rel_path}:{line_no}: invalid cue syntax (expected 'word -> action'): {expr}")
    word_part, rhs = expr.split("->", 1)
    word = word_part.strip()
    rhs = rhs.strip()
    if not word:
        raise SceneCompileError(f"{rel_path}:{line_no}: cue word cannot be empty")
    if rhs.startswith("{"):
        try:
            action = json.loads(rhs)
        except json.JSONDecodeError as exc:
            raise SceneCompileError(f"{rel_path}:{line_no}: invalid JSON cue action: {exc}") from exc
        if not isinstance(action, dict):
            raise SceneCompileError(f"{rel_path}:{line_no}: cue action JSON must be an object")
        return {"word": word, "action": action}
    if "=" not in rhs:
        raise SceneCompileError(f"{rel_path}:{line_no}: cue action must be 'key=value' or JSON object: {rhs}")
    key, val_raw = rhs.split("=", 1)
    key = key.strip()
    if not key:
        raise SceneCompileError(f"{rel_path}:{line_no}: cue action key cannot be empty")
    return {"word": word, "action": {key: _parse_scalar_or_json(val_raw)}}


def _parse_body_prose_and_directives(
    lines: list[tuple[int, str]],
    rel_path: str,
) -> tuple[dict[str, Any], str, list[tuple[int, dict[str, Any]]]]:
    """Parse stage JSON override, spoken prose, and cue directives from numbered lines."""
    stage_override: dict[str, Any] = {}
    cues: list[tuple[int, dict[str, Any]]] = []
    prose_lines: list[str] = []
    in_html_comment = False

    for line_no, raw_line in lines:
        if in_html_comment:
            if "-->" in raw_line:
                in_html_comment = False
            continue

        stage_m = STAGE_COMMENT_RE.match(raw_line)
        if stage_m:
            try:
                parsed = json.loads(stage_m.group(1))
            except json.JSONDecodeError as exc:
                raise SceneCompileError(f"{rel_path}:{line_no}: invalid stage JSON: {exc}") from exc
            if not isinstance(parsed, dict):
                raise SceneCompileError(f"{rel_path}:{line_no}: stage comment must be a JSON object")
            stage_override.update(parsed)
            continue

        cues_m = CUES_COMMENT_RE.match(raw_line)
        if cues_m:
            try:
                parsed_cues = json.loads(cues_m.group(1))
            except json.JSONDecodeError as exc:
                raise SceneCompileError(f"{rel_path}:{line_no}: invalid cues JSON: {exc}") from exc
            if not isinstance(parsed_cues, list):
                raise SceneCompileError(f"{rel_path}:{line_no}: cues comment must be a JSON array")
            for item in parsed_cues:
                if not isinstance(item, dict) or "word" not in item:
                    raise SceneCompileError(f"{rel_path}:{line_no}: each cue must be an object with 'word'")
                cues.append((line_no, item))
            continue

        cue_m = CUE_COMMENT_RE.match(raw_line)
        if cue_m:
            cues.append((line_no, _parse_cue_expr(cue_m.group(1), rel_path, line_no)))
            continue

        # Handle single-line and multi-line non-directive HTML comments
        stripped = raw_line.strip()
        if "<!--" in stripped:
            cleaned = HTML_COMMENT_RE.sub("", stripped)
            if "<!--" in cleaned:
                cleaned = cleaned.split("<!--", 1)[0]
                in_html_comment = True
            stripped = cleaned.strip()
            if not stripped:
                continue
        else:
            stripped = raw_line.strip()

        # Skip empty lines, headings, and director blockquote notes
        if not stripped or stripped.startswith(">") or stripped.startswith("#"):
            continue

        prose_lines.append(stripped)

    spoken_text = _strip_inline_markdown(" ".join(prose_lines))
    return stage_override, spoken_text, cues


def _validate_cues_against_text(
    text: str,
    cues: list[tuple[int, dict[str, Any]]],
    rel_path: str,
    item_id: str,
    warnings: list[str],
    strict: bool,
) -> list[dict[str, Any]]:
    cleaned_words = {_clean_alnum(w) for w in text.split() if _clean_alnum(w)}
    valid: list[dict[str, Any]] = []
    for line_no, trig in cues:
        word = str(trig.get("word", ""))
        tw = _clean_alnum(word)
        if tw and (tw in cleaned_words or any(tw in cw or cw in tw for cw in cleaned_words)):
            valid.append(trig)
        else:
            msg = (
                f"{rel_path}:{line_no}: stale cue '{word}' in '{item_id}' "
                f"not found in spoken text (skipping; pass --strict to fail)"
            )
            if strict:
                raise SceneCompileError(msg)
            warnings.append(msg)
    return valid


def _rel_display(path: Path, scenes_dir: Path) -> str:
    try:
        return f"scenes/{path.relative_to(scenes_dir).as_posix()}"
    except ValueError:
        return str(path)


def _list_numbered_md(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    items: list[tuple[int, str, Path]] = []
    for p in directory.iterdir():
        if not p.is_file():
            continue
        m = NUMBERED_MD_RE.match(p.name)
        if m:
            items.append((int(m.group(1)), p.name, p))
    items.sort(key=lambda t: (t[0], t[1]))
    return [t[2] for t in items]


def _parse_meta_md(meta_path: Path, scenes_dir: Path) -> tuple[dict[str, Any], dict[str, str]]:
    raw = meta_path.read_text(encoding="utf-8")
    meta, body, body_start_line = _split_frontmatter(raw, meta_path)
    rel = _rel_display(meta_path, scenes_dir)

    lexicon: dict[str, str] = {}
    for offset, line in enumerate(body.splitlines()):
        line_no = body_start_line + offset
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = _split_md_table_row(stripped)
        if len(cells) < 2:
            continue
        c0 = cells[0].strip()
        c1 = cells[1].strip()
        # Skip header & separator rows
        if re.fullmatch(r"[:\-\s]+", c0) and re.fullmatch(r"[:\-\s]+", c1):
            continue
        if c0.lower() in ("written in script", "written", "token", "term"):
            continue
        key = _unescape_md_cell(c0)
        val = _unescape_md_cell(c1)
        if not key:
            raise SceneCompileError(f"{rel}:{line_no}: empty lexicon key in table row")
        lexicon[key] = val

    return meta, lexicon


def _parse_scene_md(
    scene_path: Path,
    scenes_dir: Path,
    order: int,
    valid_voices: set[str],
    warnings: list[str],
    strict: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = scene_path.read_text(encoding="utf-8")
    meta, body, body_start_line = _split_frontmatter(raw, scene_path)
    rel = _rel_display(scene_path, scenes_dir)

    act_id = str(meta.get("id", "")).strip()
    if not act_id:
        raise SceneCompileError(f"{rel}: frontmatter missing required 'id'")

    default_mode = str(meta.get("default_mode", "factory_line")).strip() or "factory_line"
    act_prefix = _short_act_prefix(act_id, order)

    beat_sections: list[tuple[re.Match[str], list[tuple[int, str]]]] = []
    current_match: re.Match[str] | None = None
    current_lines: list[tuple[int, str]] = []

    for offset, line in enumerate(body.splitlines()):
        line_no = body_start_line + offset
        hdr = BEAT_HEADER_RE.match(line.strip())
        if hdr:
            if current_match is not None:
                beat_sections.append((current_match, current_lines))
            current_match = hdr
            current_lines = []
        elif current_match is not None:
            current_lines.append((line_no, line))
    if current_match is not None:
        beat_sections.append((current_match, current_lines))

    if not beat_sections:
        raise SceneCompileError(f"{rel}: no '## Beat ... — @speaker' sections found")

    prev_camera: dict[str, Any] = copy.deepcopy(
        DEFAULT_CAMERA_BY_MODE.get(default_mode, DEFAULT_CAMERA_BY_MODE["factory_line"])
    )
    prev_scene_state: dict[str, Any] = {
        "mode": default_mode,
        "explode": 0.0,
        "cutaway": 0.0,
        "print_progress": 1.0,
        "chemistry": "chalmers_nife",
        "highlight_nodes": [],
        "glow_seams": 0.5,
        "ion_flow": 0.5,
        "hotswap_lift": 0.0,
    }

    beats: list[dict[str, Any]] = []
    for idx, (hdr, lines) in enumerate(beat_sections, start=1):
        beat_id = (hdr.group(1) or f"{act_prefix}_b{idx}").strip()
        speaker = hdr.group(2).strip()
        speed_raw = hdr.group(3)
        if speaker not in valid_voices:
            raise SceneCompileError(
                f"{rel}: beat '{beat_id}' uses unknown speaker '@{speaker}' "
                f"(valid: {sorted(valid_voices)})"
            )

        stage_override, spoken_text, cues = _parse_body_prose_and_directives(lines, rel)
        if not spoken_text:
            raise SceneCompileError(f"{rel}: beat '{beat_id}' has empty narration text")

        if "camera" in stage_override:
            camera = copy.deepcopy(stage_override["camera"])
        else:
            camera = copy.deepcopy(prev_camera)

        if "scene_state" in stage_override:
            scene_state = copy.deepcopy(stage_override["scene_state"])
        else:
            scene_state = copy.deepcopy(prev_scene_state)

        prev_camera = copy.deepcopy(camera)
        prev_scene_state = copy.deepcopy(scene_state)

        valid_triggers = _validate_cues_against_text(
            text=spoken_text,
            cues=cues,
            rel_path=rel,
            item_id=beat_id,
            warnings=warnings,
            strict=strict,
        )

        beat_obj: dict[str, Any] = {
            "id": beat_id,
            "speaker": speaker,
        }
        if speed_raw is not None:
            beat_obj["speed"] = float(speed_raw)
        beat_obj["text"] = spoken_text
        beat_obj["camera"] = camera
        beat_obj["scene_state"] = scene_state
        beat_obj["word_triggers"] = valid_triggers
        beats.append(beat_obj)

    act_obj: dict[str, Any] = {
        "id": act_id,
        "title": meta.get("title", act_id),
        "subtitle": meta.get("subtitle", ""),
        "duration_hint_s": meta.get("duration_hint_s", 30),
        "beats": beats,
        "hotspots": meta.get("hotspots", []),
    }

    index_entry: dict[str, Any] = {
        "file": scene_path.relative_to(scenes_dir).as_posix(),
        "id": act_id,
        "title": str(act_obj["title"]),
        "order": order,
        "beat_ids": [b["id"] for b in beats],
    }
    return act_obj, index_entry


def _parse_single_clip_md(
    clip_path: Path,
    scenes_dir: Path,
    kind: str,
    valid_voices: set[str],
    warnings: list[str],
    strict: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    raw = clip_path.read_text(encoding="utf-8")
    meta, body, body_start_line = _split_frontmatter(raw, clip_path)
    rel = _rel_display(clip_path, scenes_dir)

    item_id = str(meta.get("id", "")).strip()
    if not item_id:
        raise SceneCompileError(f"{rel}: frontmatter missing required 'id'")

    speaker = str(meta.get("speaker", "")).strip()
    if speaker not in valid_voices:
        raise SceneCompileError(
            f"{rel}: '{item_id}' uses unknown speaker '@{speaker}' (valid: {sorted(valid_voices)})"
        )

    numbered_lines = [(body_start_line + off, line) for off, line in enumerate(body.splitlines())]
    stage_override, spoken_text, cues = _parse_body_prose_and_directives(numbered_lines, rel)
    if not spoken_text:
        raise SceneCompileError(f"{rel}: '{item_id}' has empty narration text")

    valid_triggers = _validate_cues_against_text(
        text=spoken_text,
        cues=cues,
        rel_path=rel,
        item_id=item_id,
        warnings=warnings,
        strict=strict,
    )

    if kind == "detour":
        obj: dict[str, Any] = {
            "id": item_id,
            "title": meta.get("title", item_id),
            "badge": meta.get("badge", "Deep Dive"),
            "speaker": speaker,
            "anchor_node": meta.get("anchor_node", ""),
            "text": spoken_text,
            "camera": copy.deepcopy(stage_override.get("camera", meta.get("camera", {}))),
            "scene_state": copy.deepcopy(stage_override.get("scene_state", meta.get("scene_state", {}))),
            "word_triggers": valid_triggers,
        }
        # Preserve any extra frontmatter keys
        for k, v in meta.items():
            if k not in obj:
                obj[k] = v
        index_entry = {
            "file": clip_path.relative_to(scenes_dir).as_posix(),
            "id": item_id,
            "title": str(obj["title"]),
            "badge": str(obj["badge"]),
        }
        return obj, index_entry

    # calculator_reaction
    obj = {
        "id": item_id,
        "title": meta.get("title", item_id),
        "threshold": copy.deepcopy(meta.get("threshold", {})),
        "speaker": speaker,
        "text": spoken_text,
        "scene_state": copy.deepcopy(stage_override.get("scene_state", meta.get("scene_state", {}))),
        "word_triggers": valid_triggers,
    }
    for k, v in meta.items():
        if k not in obj:
            obj[k] = v
    index_entry = {
        "file": clip_path.relative_to(scenes_dir).as_posix(),
        "id": item_id,
        "title": str(obj["title"]),
    }
    return obj, index_entry


def compile_scenes_to_dict(
    scenes_dir: Path,
    strict: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], list[str]]:
    """Compile all Markdown files under `scenes_dir` into (story_script, index_json, warnings)."""
    meta_path = scenes_dir / "_meta.md"
    if not meta_path.exists():
        raise SceneCompileError(f"Missing required metadata file: {meta_path}")

    meta, lexicon = _parse_meta_md(meta_path, scenes_dir)
    voices = meta.get("voices")
    if not isinstance(voices, dict) or not voices:
        raise SceneCompileError(f"{meta_path}: frontmatter must define non-empty 'voices' mapping")
    valid_voices = set(voices.keys())

    scene_files = _list_numbered_md(scenes_dir)
    if not scene_files:
        raise SceneCompileError(f"No numbered scene files (e.g. 01_*.md) found in {scenes_dir}")

    warnings: list[str] = []
    acts: list[dict[str, Any]] = []
    scenes_index: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for order, scene_path in enumerate(scene_files, start=1):
        act_obj, idx_entry = _parse_scene_md(
            scene_path=scene_path,
            scenes_dir=scenes_dir,
            order=order,
            valid_voices=valid_voices,
            warnings=warnings,
            strict=strict,
        )
        if act_obj["id"] in seen_ids:
            raise SceneCompileError(f"Duplicate act id '{act_obj['id']}' in {scene_path}")
        seen_ids.add(act_obj["id"])
        for b in act_obj["beats"]:
            if b["id"] in seen_ids:
                raise SceneCompileError(f"Duplicate beat id '{b['id']}' in {scene_path}")
            seen_ids.add(b["id"])
        acts.append(act_obj)
        scenes_index.append(idx_entry)

    detours: list[dict[str, Any]] = []
    detours_index: list[dict[str, Any]] = []
    for detour_path in _list_numbered_md(scenes_dir / "detours"):
        d_obj, d_idx = _parse_single_clip_md(
            clip_path=detour_path,
            scenes_dir=scenes_dir,
            kind="detour",
            valid_voices=valid_voices,
            warnings=warnings,
            strict=strict,
        )
        if d_obj["id"] in seen_ids:
            raise SceneCompileError(f"Duplicate detour id '{d_obj['id']}' in {detour_path}")
        seen_ids.add(d_obj["id"])
        detours.append(d_obj)
        detours_index.append(d_idx)

    reactions: list[dict[str, Any]] = []
    reactions_index: list[dict[str, Any]] = []
    for rx_path in _list_numbered_md(scenes_dir / "reactions"):
        r_obj, r_idx = _parse_single_clip_md(
            clip_path=rx_path,
            scenes_dir=scenes_dir,
            kind="calculator_reaction",
            valid_voices=valid_voices,
            warnings=warnings,
            strict=strict,
        )
        if r_obj["id"] in seen_ids:
            raise SceneCompileError(f"Duplicate reaction id '{r_obj['id']}' in {rx_path}")
        seen_ids.add(r_obj["id"])
        reactions.append(r_obj)
        reactions_index.append(r_idx)

    story: dict[str, Any] = {
        "project": meta.get("project", "HexCell Pitch"),
        "version": str(meta.get("version", "4.0.0")),
        "default_fps": meta.get("default_fps", 30),
        "inter_beat_pause_s": meta.get("inter_beat_pause_s", 0.28),
        "inter_act_pause_s": meta.get("inter_act_pause_s", 0.6),
        "voices": voices,
        "pronunciation_lexicon": lexicon,
        "acts": acts,
        "detours": detours,
        "calculator_reactions": reactions,
    }

    index_data: dict[str, Any] = {
        "version": story["version"],
        "project": story["project"],
        "meta": {"file": "_meta.md", "title": "Metadata & Pronunciation Lexicon"},
        "scenes": scenes_index,
        "detours": detours_index,
        "reactions": reactions_index,
    }
    return story, index_data, warnings


def export_json_to_scenes(json_path: Path, scenes_dir: Path) -> None:
    """Export `config/story_script.json` to editable Markdown files under `scenes/`."""
    story = json.loads(json_path.read_text(encoding="utf-8"))
    detours_dir = scenes_dir / "detours"
    reactions_dir = scenes_dir / "reactions"
    scenes_dir.mkdir(parents=True, exist_ok=True)
    detours_dir.mkdir(parents=True, exist_ok=True)
    reactions_dir.mkdir(parents=True, exist_ok=True)

    # 1. _meta.md
    meta_fm = {
        "project": story["project"],
        "version": story["version"],
        "default_fps": story["default_fps"],
        "inter_beat_pause_s": story["inter_beat_pause_s"],
        "inter_act_pause_s": story["inter_act_pause_s"],
        "voices": story["voices"],
    }
    meta_lines = [
        _dump_frontmatter(meta_fm),
        "",
        "# HexCell Pitch Metadata & Pronunciation Lexicon",
        "",
        "> Edit voice speeds, global pause timings, or how the local Kokoro-82M AI pronounces acronyms below.",
        "> After editing any `.md` file in `scenes/`, run `./sync_scenes.sh` from the repository root.",
        "",
        "## Pronunciation Lexicon",
        "",
        "| Written in Script | Spoken by Local AI |",
        "| :--- | :--- |",
    ]
    for key, val in story.get("pronunciation_lexicon", {}).items():
        meta_lines.append(f"| {_escape_md_cell(str(key))} | {_escape_md_cell(str(val))} |")
    meta_lines.append("")
    (scenes_dir / "_meta.md").write_text("\n".join(meta_lines), encoding="utf-8")

    # 2. Main numbered scenes (01_*.md .. NN_*.md)
    for idx, act in enumerate(story.get("acts", []), start=1):
        slug = _slug_from_act_id(act["id"])
        out_path = scenes_dir / f"{idx:02d}_{slug}.md"
        first_mode = ""
        if act.get("beats"):
            first_mode = str(act["beats"][0].get("scene_state", {}).get("mode", ""))

        fm: dict[str, Any] = {
            "id": act["id"],
            "title": act["title"],
            "subtitle": act.get("subtitle", ""),
            "duration_hint_s": act.get("duration_hint_s", 30),
        }
        if first_mode:
            fm["default_mode"] = first_mode
        fm["hotspots"] = act.get("hotspots", [])

        lines = [
            _dump_frontmatter(fm),
            "",
            f"# Scene {idx:02d}: {act['title']}",
            "",
            f"> {act.get('subtitle', '')}" if act.get("subtitle") else "> Edit each beat's narration below.",
            "> Blockquote lines (`>`) and HTML comments (`<!-- ... -->`) are never spoken aloud.",
            "",
        ]
        for beat in act.get("beats", []):
            speed_suffix = f" (speed: {beat['speed']})" if "speed" in beat else ""
            lines.append(f"## Beat `{beat['id']}` — @{beat['speaker']}{speed_suffix}")
            lines.append("")
            stage_obj = {
                "camera": beat.get("camera", {}),
                "scene_state": beat.get("scene_state", {}),
            }
            lines.append(f"<!-- stage: {json.dumps(stage_obj, ensure_ascii=False)} -->")
            lines.append("")
            lines.append(str(beat["text"]).strip())
            if beat.get("word_triggers"):
                lines.append("")
                for trig in beat["word_triggers"]:
                    lines.append(_format_cue_comment(trig))
            lines.append("")

        out_path.write_text("\n".join(lines), encoding="utf-8")

    # 3. Detours (detours/01_*.md ..)
    for idx, det in enumerate(story.get("detours", []), start=1):
        slug = _slug_from_detour_id(det["id"])
        out_path = detours_dir / f"{idx:02d}_{slug}.md"
        fm = {k: v for k, v in det.items() if k not in ("text", "word_triggers")}
        lines = [
            _dump_frontmatter(fm),
            "",
            f"# Detour: {det['title']}",
            "",
            "> Interactive Q&A detour triggered from the bottom pill bar or 3D hotspot.",
            "",
            str(det["text"]).strip(),
        ]
        if det.get("word_triggers"):
            lines.append("")
            for trig in det["word_triggers"]:
                lines.append(_format_cue_comment(trig))
        lines.append("")
        out_path.write_text("\n".join(lines), encoding="utf-8")

    # 4. Calculator reactions (reactions/01_*.md ..)
    for idx, rx in enumerate(story.get("calculator_reactions", []), start=1):
        slug = _slug_from_reaction_id(rx["id"])
        out_path = reactions_dir / f"{idx:02d}_{slug}.md"
        fm = {k: v for k, v in rx.items() if k not in ("text", "word_triggers")}
        lines = [
            _dump_frontmatter(fm),
            "",
            f"# Calculator Reaction: {rx['title']}",
            "",
            "> Spoken automatically when the viewer selects this scenario in the live Simulator.",
            "",
            str(rx["text"]).strip(),
        ]
        if rx.get("word_triggers"):
            lines.append("")
            for trig in rx["word_triggers"]:
                lines.append(_format_cue_comment(trig))
        lines.append("")
        out_path.write_text("\n".join(lines), encoding="utf-8")

    # Verify lossless round-trip immediately and emit scenes/index.json
    recompiled, index_data, warnings = compile_scenes_to_dict(scenes_dir, strict=True)
    if recompiled != story:
        orig_txt = json.dumps(story, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
        new_txt = json.dumps(recompiled, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
        diff = "\n".join(difflib.unified_diff(orig_txt, new_txt, fromfile="original", tofile="recompiled", lineterm=""))
        raise SceneCompileError(f"Round-trip export verification failed!\n{diff[:3000]}")

    (scenes_dir / "index.json").write_text(
        json.dumps(index_data, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"[compile_scenes] Exported & verified lossless round-trip into {scenes_dir}:\n"
        f"  _meta.md ({len(story.get('pronunciation_lexicon', {}))} lexicon entries)\n"
        f"  {len(story.get('acts', []))} scenes, {len(story.get('detours', []))} detours, "
        f"{len(story.get('calculator_reactions', []))} calculator reactions\n"
        f"  scenes/index.json written (warnings={len(warnings)})",
        flush=True,
    )


def _snapshot_mtimes(scenes_dir: Path) -> dict[Path, float]:
    out: dict[Path, float] = {}
    if not scenes_dir.exists():
        return out
    for p in sorted(scenes_dir.rglob("*.md")):
        if p.name.lower() == "readme.md":
            continue
        try:
            out[p] = p.stat().st_mtime
        except OSError:
            pass
    return out


def _run_watch(scenes_dir: Path, json_path: Path, strict: bool) -> int:
    print(
        f"[compile_scenes --watch] Watching {scenes_dir}/**/*.md (Ctrl-C to stop)...",
        flush=True,
    )
    last_state = _snapshot_mtimes(scenes_dir)
    try:
        while True:
            time.sleep(0.5)
            cur_state = _snapshot_mtimes(scenes_dir)
            if cur_state == last_state:
                continue
            changed = sorted(
                {p for p, m in cur_state.items() if last_state.get(p) != m}
                | (set(last_state.keys()) - set(cur_state.keys()))
            )
            last_state = cur_state
            names = ", ".join(_rel_display(p, scenes_dir) for p in changed)
            print(f"\n[compile_scenes --watch] Change detected: {names}", flush=True)
            try:
                story, index_data, warnings = compile_scenes_to_dict(scenes_dir, strict=strict)
                for w in warnings:
                    print(f"  [WARN] {w}", file=sys.stderr)
                json_path.write_text(json.dumps(story, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                (scenes_dir / "index.json").write_text(
                    json.dumps(index_data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                print("[compile_scenes --watch] Compiled story_script.json; running incremental voice sync...", flush=True)
                rc = subprocess.call(
                    [sys.executable, str(DEFAULT_VOICE_SCRIPT), "--no-compile-scenes", "--script", str(json_path)],
                    cwd=str(DEFAULT_VOICE_SCRIPT.parent),
                )
                if rc == 0:
                    print("[compile_scenes --watch] Audio updated! Reload the browser preview to hear edits.", flush=True)
                else:
                    print(f"[compile_scenes --watch] Voice sync exited with code {rc}.", file=sys.stderr)
            except SceneCompileError as exc:
                print(f"[compile_scenes --watch] Compile error: {exc}", file=sys.stderr)
    except KeyboardInterrupt:
        print("\n[compile_scenes --watch] Stopped.", flush=True)
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile HexCell Markdown scene scripts <-> story_script.json")
    parser.add_argument("--scenes-dir", type=Path, default=DEFAULT_SCENES_DIR)
    parser.add_argument("--json-path", type=Path, default=DEFAULT_JSON_PATH)
    parser.add_argument("--export-from-json", action="store_true", help="Export story_script.json -> scenes/**/*.md")
    parser.add_argument("--check", action="store_true", help="Verify scenes/ and story_script.json are in sync")
    parser.add_argument("--strict", action="store_true", help="Fail non-zero on stale word-trigger cues")
    parser.add_argument("--watch", action="store_true", help="Watch scenes/ and incrementally re-voice on edits")
    args = parser.parse_args(argv)

    scenes_dir = args.scenes_dir.resolve()
    json_path = args.json_path.resolve()

    try:
        if args.export_from_json:
            export_json_to_scenes(json_path, scenes_dir)
            return 0

        if args.watch:
            return _run_watch(scenes_dir, json_path, strict=args.strict)

        story, index_data, warnings = compile_scenes_to_dict(scenes_dir, strict=args.strict)
        for w in warnings:
            print(f"[WARN] {w}", file=sys.stderr)

        if args.check:
            if not json_path.exists():
                print(f"[CHECK FAIL] Missing {json_path}", file=sys.stderr)
                return 1
            existing = json.loads(json_path.read_text(encoding="utf-8"))
            if existing != story:
                orig_txt = json.dumps(existing, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
                new_txt = json.dumps(story, indent=2, ensure_ascii=False, sort_keys=True).splitlines()
                diff = "\n".join(
                    difflib.unified_diff(orig_txt, new_txt, fromfile=str(json_path), tofile="scenes/", lineterm="")
                )
                print(f"[CHECK FAIL] {json_path} drifted from {scenes_dir}:\n{diff[:3000]}", file=sys.stderr)
                return 1

            index_path = scenes_dir / "index.json"
            if not index_path.exists():
                print(f"[CHECK FAIL] Missing {index_path}", file=sys.stderr)
                return 1
            existing_index = json.loads(index_path.read_text(encoding="utf-8"))
            if existing_index != index_data:
                print(f"[CHECK FAIL] {index_path} drifted from {scenes_dir}. Run ./sync_scenes.sh.", file=sys.stderr)
                return 1

            print(
                f"[CHECK PASS] {scenes_dir} <-> {json_path.name} + scenes/index.json are in sync "
                f"({len(story['acts'])} scenes, {len(story['detours'])} detours, "
                f"{len(story['calculator_reactions'])} reactions, {len(warnings)} warning(s)).",
                flush=True,
            )
            return 0

        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(story, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (scenes_dir / "index.json").write_text(
            json.dumps(index_data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(
            f"[compile_scenes] Compiled {scenes_dir} -> {json_path.name} + scenes/index.json "
            f"({len(story['acts'])} scenes, {sum(len(a['beats']) for a in story['acts'])} beats, "
            f"{len(story['detours'])} detours, {len(story['calculator_reactions'])} reactions, "
            f"{len(warnings)} warning(s)).",
            flush=True,
        )
        return 0
    except SceneCompileError as exc:
        print(f"[compile_scenes ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
