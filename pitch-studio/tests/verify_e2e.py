#!/usr/bin/env python3
"""Independent V4 Neon End-to-End Verifier for HexCell Mass-Manufacturing, Intermodal & Modular Rooms Pitch.

Verifies all four V4 deliverables without mutating any pipeline, CAD, or app source:
  1. audio  - Reordered local AI voice clips (.m4a) across v4.0.0 story_script.json:
              exact 6-act order (act1_stop_printing_homes -> act2_factory_stack_charge ->
              act3_universal_logistics -> act4_four_types_plug -> act5_modular_rooms ->
              act6_hardened_pitch), exact 6 interactive Q&A detours (detour_factory_vs_3dcp,
              detour_universal_logistics, detour_four_block_types, detour_outlet_wiring,
              detour_thermal_room, detour_shark_phd_audit), >=3 calculator reactions,
              loudness (-16 +- 2.0 LUFS), duration (>0.8s), zero stale V3 clips,
              audio_manifest.json (monotonic Whisper word_timings, text-match, rms_envelope),
              v4 captions.vtt & video/captions.srt, and ZERO forbidden V3 claims
              (98 W standby, 8.4 kW rooftop PV, First Floor, Level -1/0/+1).
  2. glb    - All 10 Blender-baked PBR Draco .glb models (hex_tile_hero, hex_tile_interdigitated,
              printer_nozzle_head, formwork_mold_kit, curb_bms_tile, shipping_pallet,
              block_catalog_plug, lego_home_3level, factory_line, universal_logistics):
              glTF 2.0 validity, total size < 18 MB, all required canonical nodes (including
              factory_line, universal_logistics, 7+ cat_* nodes, and 17+ home_* nodes),
              mesh-geometry presence, meter-scale bounds, above-roof pellet flue height,
              basement thermal containment, and wind_hub_mm alignment.
  3. webapp - Root LICENSE check, config/tile_metrics.json V4 schema & zero duplicate keys,
              Bun typecheck, unit tests, production build (relative './' asset paths),
              preview HTTP 200 across all 10 GLBs, v4 JSONs, index assets, and all .m4a clips
              (0 broken links), plus 1280x720 Playwright captures of:
              (a) webapp_v4_factory.png        (Act 2 Factory Press, Stacking & Pre-Charge Rack),
              (b) webapp_v4_logistics.png      (Act 3 Universal Rail <-> Semi <-> Pickup Showcase),
              (c) webapp_v4_block_catalog.png  (Act 4 Four Standardized Block Types & Built-In Outlets),
              (d) webapp_v4_modular_rooms.png  (Act 5 Modular Room Builder: Basement / Ground Floor /
                  Second Floor + R-42 Thermal Room + Shark & PhD Audit button!).
              Verifies 0 console/page/HTTP errors, opaque dark-glass HUD (alpha >= 0.65),
              single-row header & 6-pill Q&A bar, zero overlap, exact Basement / Ground Floor /
              Second Floor labels, and zero forbidden V3 claims.
  4. mp4    - Reordered linear 1080p MP4 (1920x1080, 30 fps, yuv420p, H.264 + AAC synced <= 0.25s,
              -16 +- 2.0 LUFS, zero extended black runs, synced with v4 master narration and
              post-dating factory_line.glb, universal_logistics.glb, block_catalog_plug.glb &
              lego_home_3level.glb) and all 6 refreshed video/qa_frames/act1.png..act6.png
              (1920x1080 non-blank PNGs).

Usage:
  uv run --python 3.12 pitch-studio/tests/verify_e2e.py --stage all
  uv run --python 3.12 --with playwright pitch-studio/tests/verify_e2e.py --stage webapp --require-screenshots
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import os
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

# Default repo root: .../hexcell-structural-battery
DEFAULT_ROOT = Path(__file__).resolve().parents[2]
BUN_BIN = Path("/Users/h/.bun/bin/bun")

# Exact reordered V4 6-act contract (docs/V4_REMEDIATION_SPEC.md §10.2)
EXPECTED_ACT_IDS: list[str] = [
    "act1_stop_printing_homes",
    "act2_factory_stack_charge",
    "act3_universal_logistics",
    "act4_four_types_plug",
    "act5_modular_rooms",
    "act6_hardened_pitch",
]

# Exact 6 single-row V4 interactive Q&A detour IDs
REQUIRED_DETOUR_IDS: list[str] = [
    "detour_factory_vs_3dcp",
    "detour_universal_logistics",
    "detour_four_block_types",
    "detour_outlet_wiring",
    "detour_thermal_room",
    "detour_shark_phd_audit",
]

# Canonical GLB contract for V4 10-model HexCell Pitch
EXPECTED_GLB_NODES: dict[str, list[str]] = {
    "hex_tile_hero.glb": [
        "tile_base",
        "tile_walls",
        "tile_wear_cap",
        "tile_electrolyte",
        "tile_cf_anode",
        "tile_cf_cathode",
        "tile_epdm_gasket",
        "busbar_pos",
        "busbar_neg",
        "tile_airflow_diverter",
    ],
    "hex_tile_interdigitated.glb": [
        "tile_base",
        "tile_walls",
        "tile_wear_cap",
        "tile_electrolyte",
        "tile_cf_anode_interdig",
        "tile_cf_cathode_interdig",
        "tile_epdm_gasket",
        "busbar_pos",
        "busbar_neg",
    ],
    "printer_nozzle_head.glb": [
        "nozzle_head",
    ],
    "formwork_mold_kit.glb": [
        "mold_shell",
        "mold_jig",
    ],
    "curb_bms_tile.glb": [
        "curb_housing",
        "curb_electronics",
    ],
    "shipping_pallet.glb": [
        "shipping_pallet_stack",
    ],
    "block_catalog_plug.glb": [
        "cat_floor_block",
        "cat_type1b_cassette",
        "cat_wall_block",
        "cat_outlet_block",
        "cat_door_single",
        "cat_door_double",
        "cat_roof_block",
        "cat_plug_connectors",
    ],
    "lego_home_3level.glb": [
        "home_earth_cutaway",
        "home_level_underground",
        "home_level_ground",
        "home_level_upper",
        "home_swap_block",
        "home_carbon_vault",
        "home_carbon_blocks",
        "home_pellet_burner",
        "home_hvac_hot_air",
        "home_hvac_cooling",
        "home_solar_array",
        "home_wind_mast",
        "home_wind_rotor",
        "home_thermal_room_partition",
        "home_water_heater",
        "home_thermal_dampers",
        "home_outlet_blocks",
    ],
    "factory_line.glb": [
        "factory_press_station",
        "factory_charge_rack",
        "factory_pallet_unit",
    ],
    "universal_logistics.glb": [
        "logistics_rail_car",
        "logistics_semi_flatbed",
        "logistics_pickup_truck",
        "logistics_transfer_pallet",
    ],
}

REQUIRED_GLOBAL_GLB_NODES: list[str] = list(
    dict.fromkeys(node for nodes in EXPECTED_GLB_NODES.values() for node in nodes)
)

# Realistic per-asset glTF Y-up meter bounds (min_max_extent_m, max_max_extent_m)
GLB_SCALE_BOUNDS_M: dict[str, tuple[float, float]] = {
    "hex_tile_hero.glb": (0.05, 2.0),
    "hex_tile_interdigitated.glb": (0.05, 2.0),
    "printer_nozzle_head.glb": (0.05, 2.0),
    "formwork_mold_kit.glb": (0.05, 2.0),
    "curb_bms_tile.glb": (0.05, 2.0),
    "shipping_pallet.glb": (0.4, 3.5),
    "block_catalog_plug.glb": (0.8, 14.0),
    "lego_home_3level.glb": (3.0, 25.0),
    "factory_line.glb": (1.0, 35.0),
    "universal_logistics.glb": (3.0, 50.0),
}

# Exact V4 floor naming & forbidden V3 claims
REQUIRED_FLOOR_LABELS = ["Basement", "Ground Floor", "Second Floor"]
FORBIDDEN_LEVEL_LABEL_RE = re.compile(r"\blevel\s*(?:-1|0|\+1)\b", re.IGNORECASE)
FORBIDDEN_FIRST_FLOOR_RE = re.compile(r"\bfirst\s+floor\b", re.IGNORECASE)
FORBIDDEN_98W_RE = re.compile(r"\b98\s*(?:watts?|w)\b", re.IGNORECASE)
FORBIDDEN_84KW_ANY_RE = re.compile(r"\b8\.4\s*(?:kw|kilowatts?)\b", re.IGNORECASE)
FORBIDDEN_84KW_ROOF_RE = re.compile(
    r"(?:8\.4\s*(?:kw|kilowatts?)[^\n.]{0,36}(?:roof|rooftop)|(?:roof|rooftop)[^\n.]{0,36}8\.4\s*(?:kw|kilowatts?))",
    re.IGNORECASE,
)

MAX_TOTAL_GLB_BYTES = 18_000_000  # Strict < 18.0 MB web budget across all 10 GLBs
KEY_V4_GLBS = [
    "factory_line.glb",
    "universal_logistics.glb",
    "block_catalog_plug.glb",
    "lego_home_3level.glb",
]


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str
    warnings: list[str] = field(default_factory=list)


@dataclass
class StageReport:
    stage: str
    checks: list[CheckResult] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    def add(self, name: str, passed: bool, detail: str, warnings: list[str] | None = None) -> None:
        self.checks.append(CheckResult(name=name, passed=passed, detail=detail, warnings=warnings or []))

    @property
    def ok(self) -> bool:
        return all(c.passed for c in self.checks)


# ---------------------------------------------------------------------------
# Subprocess, JSON & media helpers
# ---------------------------------------------------------------------------

def run_cmd(
    cmd: list[str],
    cwd: Path | None = None,
    timeout: int = 180,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=merged_env,
    )


def load_json_detect_dupes(path: Path) -> tuple[Any, list[str]]:
    """Parse JSON while recording any duplicate object keys."""
    dupes: list[str] = []

    def _pairs_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        for k, v in pairs:
            if k in obj:
                dupes.append(k)
            obj[k] = v
        return obj

    parsed = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_pairs_hook)
    return parsed, dupes


def find_forbidden_v3_claims(
    text: str,
    location: str,
    *,
    strict_84kw: bool = True,
) -> list[str]:
    """Scan text for forbidden V3 claims (98 W standby, 8.4 kW roof PV, First Floor, Level -1/0/+1)."""
    hits: list[str] = []
    for m in FORBIDDEN_LEVEL_LABEL_RE.finditer(text):
        hits.append(f"{location}: forbidden '{m.group(0)}' (use Basement / Ground Floor / Second Floor)")
    for m in FORBIDDEN_FIRST_FLOOR_RE.finditer(text):
        hits.append(f"{location}: forbidden '{m.group(0)}' (use Ground Floor)")
    for m in FORBIDDEN_98W_RE.finditer(text):
        hits.append(f"{location}: forbidden V3 standby claim '{m.group(0)}' (must use honest 909 W / 568 W vault + 77 W house leak)")
    kw_re = FORBIDDEN_84KW_ANY_RE if strict_84kw else FORBIDDEN_84KW_ROOF_RE
    for m in kw_re.finditer(text):
        hits.append(f"{location}: forbidden V3 rooftop PV claim '{m.group(0)}' (rooftop PV is 4.0 kW)")
    return hits


def ffprobe_json(path: Path) -> dict[str, Any]:
    proc = run_cmd(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        timeout=90,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path.name}: {proc.stderr.strip()}")
    return json.loads(proc.stdout)


def analyze_audio_loudness(path: Path) -> dict[str, float | None]:
    """Run single-pass ebur128 + volumedetect via ffmpeg."""
    proc = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-vn",
            "-af",
            "ebur128=peak=true,volumedetect",
            "-f",
            "null",
            "-",
        ],
        timeout=180,
    )
    stderr = proc.stderr
    result: dict[str, float | None] = {
        "lufs": None,
        "true_peak_dbfs": None,
        "mean_volume_db": None,
        "max_volume_db": None,
    }
    summary_idx = stderr.rfind("Summary:")
    summary_text = stderr[summary_idx:] if summary_idx != -1 else stderr

    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.inf]+)\s*LUFS", summary_text)
    if m_i and "inf" not in m_i.group(1).lower():
        result["lufs"] = float(m_i.group(1))

    m_tp = re.search(r"True peak:\s*\n\s*Peak:\s*([-\d.inf]+)\s*dBFS", summary_text)
    if m_tp and "inf" not in m_tp.group(1).lower():
        result["true_peak_dbfs"] = float(m_tp.group(1))

    m_mean = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    if m_mean:
        result["mean_volume_db"] = float(m_mean.group(1))

    m_max = re.search(r"max_volume:\s*([-\d.]+)\s*dB", stderr)
    if m_max:
        result["max_volume_db"] = float(m_max.group(1))

    return result


def parse_fraction(val: str | None) -> float:
    if not val:
        return 0.0
    if "/" in val:
        num, den = val.split("/", 1)
        d = float(den)
        return float(num) / d if d != 0 else 0.0
    return float(val)


def inspect_png_image(path: Path) -> tuple[bool, str, dict[str, Any]]:
    """Verify valid PNG signature, dimensions, and non-uniform pixel content."""
    if not path.exists():
        return False, f"Missing file: {path}", {}
    size = path.stat().st_size
    if size < 1024:
        return False, f"File too small ({size} bytes): {path.name}", {"size": size}
    raw = path.read_bytes()
    if raw[:8] != b"\x89PNG\r\n\x1a\n":
        return False, f"Invalid PNG signature: {path.name}", {"size": size}
    if len(raw) < 24 or raw[12:16] != b"IHDR":
        return False, f"Missing IHDR chunk: {path.name}", {"size": size}
    width, height = struct.unpack(">II", raw[16:24])

    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-vf",
            "scale=160:90",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        timeout=60,
    )
    if proc.returncode != 0 or not proc.stdout:
        return False, f"FFmpeg failed to decode PNG {path.name}: {proc.stderr.decode(errors='replace')}", {
            "width": width,
            "height": height,
            "size": size,
        }
    buf = proc.stdout
    n_pixels = len(buf) // 3
    if n_pixels == 0:
        return False, f"Empty decoded pixel buffer for {path.name}", {}
    lumas = [
        0.2126 * buf[i] + 0.7152 * buf[i + 1] + 0.0722 * buf[i + 2]
        for i in range(0, n_pixels * 3, 3)
    ]
    mean_luma = sum(lumas) / n_pixels
    var_luma = sum((v - mean_luma) ** 2 for v in lumas) / n_pixels
    std_luma = math.sqrt(var_luma)
    min_luma = min(lumas)
    max_luma = max(lumas)
    stats = {
        "width": width,
        "height": height,
        "size": size,
        "mean_luma": round(mean_luma, 1),
        "std_luma": round(std_luma, 1),
        "range_luma": round(max_luma - min_luma, 1),
    }
    if std_luma < 4.0 or (max_luma - min_luma) < 15.0:
        return False, (
            f"Image appears blank or uniform ({path.name}: {width}x{height}, "
            f"mean={mean_luma:.1f}, std={std_luma:.1f})"
        ), stats
    return True, f"{width}x{height}, {size/1024:.1f} KB, luma mean={mean_luma:.1f} std={std_luma:.1f}", stats


def _extract_expected_clips(story_script: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extract all main-act beats and interactive detours/reactions from story_script.json."""
    main_beats: list[dict[str, Any]] = []
    extra_clips: list[dict[str, Any]] = []

    for act in story_script.get("acts", []):
        act_id = act.get("id", "unknown_act")
        for beat in act.get("beats", []):
            if "id" in beat:
                entry = dict(beat)
                entry["_source"] = f"act:{act_id}"
                main_beats.append(entry)

    for key in ("detours", "calculator_reactions", "calc_reactions", "threshold_reactions", "reactions"):
        val = story_script.get(key)
        if isinstance(val, list):
            for item in val:
                if isinstance(item, dict) and "id" in item:
                    entry = dict(item)
                    entry["_source"] = key
                    extra_clips.append(entry)
        elif isinstance(val, dict):
            for item_id, item in val.items():
                if isinstance(item, dict):
                    entry = dict(item)
                    entry.setdefault("id", item_id)
                    entry["_source"] = key
                    extra_clips.append(entry)

    return main_beats, extra_clips


def _parse_timestamp_s(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    raise ValueError(f"Unrecognized timestamp: {ts}")


def _clean_word(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


# ---------------------------------------------------------------------------
# Stage 1: Reordered Local AI Audio & Alignment Audit (V4)
# ---------------------------------------------------------------------------

def verify_audio(root: Path) -> StageReport:
    report = StageReport(stage="audio")
    script_path = root / "config" / "story_script.json"
    audio_dir = root / "pitch-studio" / "public" / "audio"
    clips_dir = audio_dir / "clips"
    manifest_path = audio_dir / "audio_manifest.json"
    master_wav = audio_dir / "master_narration.wav"
    vtt_path = audio_dir / "captions.vtt"
    srt_path = root / "video" / "captions.srt"

    if not script_path.exists():
        report.add("story_script.json", False, f"Missing {script_path}")
        return report

    try:
        story, script_dupes = load_json_detect_dupes(script_path)
    except Exception as exc:
        report.add("story_script.json", False, f"Invalid JSON: {exc}")
        return report

    # Check Markdown scenes/ <-> config/story_script.json drift guard
    compile_script = root / "scripts" / "compile_scenes.py"
    scenes_dir = root / "scenes"
    if compile_script.exists() and scenes_dir.exists():
        drift_proc = run_cmd(
            [sys.executable, str(compile_script), "--scenes-dir", str(scenes_dir), "--json-path", str(script_path), "--check"],
            cwd=root,
            timeout=30,
        )
        report.add(
            "scenes_markdown_drift_guard",
            drift_proc.returncode == 0,
            (drift_proc.stdout or "").strip() if drift_proc.returncode == 0 else (drift_proc.stderr or drift_proc.stdout or "").strip()[:300],
        )

    acts = story.get("acts", [])
    actual_act_ids = [a.get("id") for a in acts if isinstance(a, dict)]
    voices = story.get("voices", {})
    main_beats, extra_clips = _extract_expected_clips(story)
    all_expected = main_beats + extra_clips
    expected_ids = [c["id"] for c in all_expected]
    dup_ids = [cid for cid in set(expected_ids) if expected_ids.count(cid) > 1]

    detour_ids = [c["id"] for c in extra_clips if c.get("_source") == "detours"]
    calc_ids = [c["id"] for c in extra_clips if c.get("_source") != "detours"]
    missing_detours = [d for d in REQUIRED_DETOUR_IDS if d not in detour_ids]
    unexpected_detours = [d for d in detour_ids if d not in REQUIRED_DETOUR_IDS]

    script_version = str(story.get("version", ""))
    script_errors: list[str] = []
    if script_dupes:
        script_errors.append(f"Duplicate JSON keys in story_script.json: {script_dupes}")
    if not script_version.startswith("4."):
        script_errors.append(f"Expected story_script.json version '4.0.0' ('4.x'), found {script_version!r}")
    if actual_act_ids != EXPECTED_ACT_IDS:
        script_errors.append(
            f"Exact V4 6-act order mismatch: expected {EXPECTED_ACT_IDS}, got {actual_act_ids}"
        )
    if len(main_beats) < 6:
        script_errors.append(f"Expected >= 6 main beats, found {len(main_beats)}")
    if missing_detours:
        script_errors.append(f"Missing required V4 detours: {missing_detours}")
    if unexpected_detours or len(detour_ids) != len(REQUIRED_DETOUR_IDS):
        script_errors.append(
            f"Expected exact 6 V4 detours ({REQUIRED_DETOUR_IDS}), got {detour_ids}"
        )
    if len(calc_ids) < 3:
        script_errors.append(f"Expected >= 3 calculator reactions, found {len(calc_ids)} ({calc_ids})")
    if dup_ids:
        script_errors.append(f"Duplicate clip IDs: {dup_ids}")
    for req_voice in ("narrator", "engineer", "skeptic"):
        if req_voice not in voices:
            script_errors.append(f"Missing voice persona '{req_voice}' in voices config")

    report.add(
        "story_script_v4_schema",
        not script_errors,
        (
            f"v{script_version}: exact 6-act order verified ({len(main_beats)} beats), "
            f"exact {len(detour_ids)} V4 detours, {len(calc_ids)} calc reactions, voices={list(voices.keys())}"
            if not script_errors
            else "; ".join(script_errors)
        ),
    )

    # Audit V4 thesis & ZERO forbidden V3 claims
    spoken_and_display_chunks: list[tuple[str, str]] = []
    for act in acts:
        aid = act.get("id", "act")
        for field_name in ("title", "subtitle"):
            val = act.get(field_name)
            if isinstance(val, str):
                spoken_and_display_chunks.append((f"{aid}.{field_name}", val))
        for beat in act.get("beats", []):
            txt = beat.get("text")
            if isinstance(txt, str):
                spoken_and_display_chunks.append((beat.get("id", aid), txt))
    for item in extra_clips:
        iid = item.get("id", "extra")
        for field_name in ("title", "label", "short_label", "text"):
            val = item.get(field_name)
            if isinstance(val, str):
                spoken_and_display_chunks.append((f"{iid}.{field_name}", val))

    combined_text = "\n".join(txt for _, txt in spoken_and_display_chunks)
    combined_lower = combined_text.lower()
    content_errs: list[str] = []

    missing_floor_labels = [lbl for lbl in REQUIRED_FLOOR_LABELS if lbl.lower() not in combined_lower]
    if missing_floor_labels:
        content_errs.append(f"Missing required V4 floor labels in script: {missing_floor_labels}")

    forbidden_hits: list[str] = []
    for loc, txt in spoken_and_display_chunks:
        forbidden_hits.extend(find_forbidden_v3_claims(txt, loc, strict_84kw=True))
    if forbidden_hits:
        content_errs.append("Forbidden V3 claims found: " + " | ".join(forbidden_hits[:6]))

    # Required V4 mass-manufacturing, logistics, honest physics & beachhead beats
    v4_required_concepts: list[tuple[str, list[str]]] = [
        ("automated factory precast (240 blk/hr / vibro-compaction)", ["240", "precast", "vibro", "factory"]),
        ("pre-charging / formation rack", ["pre-charg", "precharg", "formation", "pogo"]),
        ("universal rail / semi / pickup intermodal", ["rail"]),
        ("semi flatbed logistics", ["semi"]),
        ("pickup truck last-mile", ["pickup"]),
        ("single & double knock-down doors", ["single door", "double door"]),
        ("built-in outlet & front-accessible raceway", ["outlet"]),
        ("water heater / DHW (140 F)", ["water heater", "hot water", "dhw"]),
        ("thermal room & winter damper", ["thermal room", "r-42", "r42"]),
        ("damper isolation", ["damper", "winter"]),
        ("honest two-stage thermal loss (909 W / 568 W / 77 W)", ["909", "568", "77"]),
        ("honest 4 kW rooftop solar", ["4 kilowatt", "4.0 kilowatt", "4 kw", "4.0 kw", "four kilowatt", "four point zero"]),
        ("hardened beachhead GTM (FOB / wildfire / telecom / outpost)", ["wildfire", "telecom", "outpost", "defense", "bunker", "microgrid"]),
    ]
    for concept, kws in v4_required_concepts:
        if not any(kw in combined_lower for kw in kws):
            content_errs.append(f"Missing required V4 thesis beat in story_script.json: {concept}")

    report.add(
        "story_script_v4_content_and_honesty",
        not content_errs,
        (
            "All V4 beats verified (automated precast, pre-charging, Rail/Semi/Pickup, 4 block types + "
            "front-accessible outlets, Basement/Ground Floor/Second Floor, honest 909W/77W thermal room + "
            "140F DHW + 4.0kW PV, hardened beachhead GTM) with ZERO forbidden V3 claims"
            if not content_errs
            else "; ".join(content_errs)
        ),
    )

    # Check manifest existence & parse
    manifest: dict[str, Any] | None = None
    if not manifest_path.exists():
        report.add("audio_manifest.json", False, f"Missing {manifest_path}")
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            engine_used = str(manifest.get("engine", manifest.get("tts_engine", "unknown"))).lower()
            warn = []
            if "macos-say" in engine_used or engine_used == "say":
                warn.append(f"Engine reported as '{engine_used}' rather than local neural AI (Kokoro-82M)")
            report.add(
                "audio_manifest_parse",
                True,
                f"Parsed audio_manifest.json (engine={engine_used}, total_duration_s={manifest.get('total_duration_s')})",
                warnings=warn,
            )
            report.metrics["tts_engine"] = engine_used
            report.metrics["manifest_total_duration_s"] = manifest.get("total_duration_s")
        except Exception as exc:
            report.add("audio_manifest_parse", False, f"Invalid JSON in audio_manifest.json: {exc}")

    # Analyze all expected .m4a clips in parallel
    def _audit_clip(clip_spec: dict[str, Any]) -> dict[str, Any]:
        cid = clip_spec["id"]
        m4a = clips_dir / f"{cid}.m4a"
        res: dict[str, Any] = {"id": cid, "exists": m4a.exists(), "errors": [], "warnings": []}
        if not m4a.exists():
            res["errors"].append(f"Missing {m4a.name}")
            return res
        if m4a.stat().st_size == 0:
            res["errors"].append(f"Empty file {m4a.name}")
            return res
        try:
            probe = ffprobe_json(m4a)
            audio_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "audio"]
            if not audio_streams:
                res["errors"].append("No audio stream in m4a")
                return res
            dur = float(probe.get("format", {}).get("duration") or audio_streams[0].get("duration") or 0.0)
            res["duration_s"] = dur
            if dur <= 0.8:
                res["errors"].append(f"Duration {dur:.2f}s <= 0.8s")
            loud = analyze_audio_loudness(m4a)
            res.update(loud)
            lufs = loud["lufs"]
            mean_db = loud["mean_volume_db"]
            max_db = loud["max_volume_db"]
            if mean_db is None or mean_db <= -35.0:
                res["errors"].append(f"Clip too quiet/silent (mean_volume={mean_db} dB)")
            if max_db is not None and max_db <= -20.0:
                res["errors"].append(f"Peak too low (max_volume={max_db} dB)")
            if lufs is None:
                res["errors"].append("Could not measure integrated LUFS (possible silence)")
            elif not (-18.0 <= lufs <= -14.0):
                res["errors"].append(f"Loudness {lufs:.2f} LUFS outside -16.0 +- 2.0 LUFS")
        except Exception as exc:
            res["errors"].append(str(exc))
        return res

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        clip_results = list(pool.map(_audit_clip, all_expected))

    clip_failures = [f"{r['id']}: {'; '.join(r['errors'])}" for r in clip_results if r["errors"]]
    lufs_vals = [r["lufs"] for r in clip_results if isinstance(r.get("lufs"), (int, float))]
    dur_vals = [r["duration_s"] for r in clip_results if isinstance(r.get("duration_s"), (int, float))]
    report.metrics["clip_count"] = len(clip_results)
    if lufs_vals:
        report.metrics["lufs_min"] = round(min(lufs_vals), 2)
        report.metrics["lufs_max"] = round(max(lufs_vals), 2)
    if dur_vals:
        report.metrics["clip_duration_min_s"] = round(min(dur_vals), 2)
        report.metrics["clip_duration_max_s"] = round(max(dur_vals), 2)

    if clips_dir.exists():
        expected_m4a_names = {f"{cid}.m4a" for cid in expected_ids}
        extra_m4a = sorted(p.name for p in clips_dir.glob("*.m4a") if p.name not in expected_m4a_names)
        if extra_m4a:
            clip_failures.append(f"Stale/unused .m4a clips left in clips/ (remove V3 leftovers): {extra_m4a}")

    report.add(
        "audio_clips_ffprobe_loudness",
        not clip_failures,
        (
            f"All {len(clip_results)}/{len(all_expected)} .m4a clips valid, 0 stale clips "
            f"(dur {min(dur_vals):.2f}-{max(dur_vals):.2f}s, LUFS {min(lufs_vals):.2f} to {max(lufs_vals):.2f})"
            if not clip_failures and dur_vals and lufs_vals
            else f"{len(clip_failures)} clip failures: " + " | ".join(clip_failures[:8])
        ),
    )

    # Audit master_narration.wav
    master_dur: float | None = None
    if not master_wav.exists():
        report.add("master_narration.wav", False, f"Missing {master_wav}")
    else:
        try:
            mp = ffprobe_json(master_wav)
            master_dur = float(mp.get("format", {}).get("duration", 0.0))
            mloud = analyze_audio_loudness(master_wav)
            merrs = []
            mwarns = []
            if master_dur < 100.0:
                merrs.append(f"Master narration unusually short for V4 6-act pitch: {master_dur:.2f}s < 100s")
            elif not (140.0 <= master_dur <= 260.0):
                mwarns.append(f"Master narration duration {master_dur:.1f}s outside typical 140-260s target window")
            if mloud["lufs"] is None or not (-18.0 <= mloud["lufs"] <= -14.0):
                merrs.append(f"Master loudness {mloud['lufs']} LUFS outside -16 +- 2.0 LUFS")
            report.metrics["master_narration_duration_s"] = round(master_dur, 2)
            report.metrics["master_narration_lufs"] = mloud["lufs"]
            report.add(
                "master_narration.wav",
                not merrs,
                (
                    f"dur={master_dur:.2f}s, LUFS={mloud['lufs']}, TP={mloud['true_peak_dbfs']} dBFS"
                    if not merrs
                    else "; ".join(merrs)
                ),
                warnings=mwarns,
            )
        except Exception as exc:
            report.add("master_narration.wav", False, f"ffprobe/ffmpeg error: {exc}")

    # Audit audio_manifest.json word_timings & rms_envelope
    if manifest is not None:
        clips_map = manifest.get("clips", {})
        if not isinstance(clips_map, dict):
            report.add("manifest_clips_schema", False, "'clips' is not a dictionary")
        else:
            manifest_errs: list[str] = []
            manifest_warns: list[str] = []
            dur_by_id = {r["id"]: r.get("duration_s") for r in clip_results}
            trigger_misses: list[str] = []
            total_words = 0

            stale_manifest_keys = sorted(k for k in clips_map.keys() if k not in set(expected_ids))
            if stale_manifest_keys:
                manifest_errs.append(f"Stale keys in audio_manifest.json: {stale_manifest_keys[:6]}")

            for spec in all_expected:
                cid = spec["id"]
                if cid not in clips_map:
                    manifest_errs.append(f"{cid}: missing from manifest.clips")
                    continue
                centry = clips_map[cid]
                mdur = centry.get("duration_s", centry.get("duration"))
                actual_dur = dur_by_id.get(cid)
                if not isinstance(mdur, (int, float)) or mdur <= 0.8:
                    manifest_errs.append(f"{cid}: invalid manifest duration={mdur}")
                elif actual_dur is not None and abs(mdur - actual_dur) > 0.35:
                    manifest_errs.append(
                        f"{cid}: manifest duration {mdur:.2f}s mismatches m4a {actual_dur:.2f}s"
                    )

                wt = centry.get("word_timings")
                if not isinstance(wt, list) or len(wt) == 0:
                    manifest_errs.append(f"{cid}: missing or empty word_timings")
                else:
                    total_words += len(wt)
                    prev_start = -1.0
                    for idx, item in enumerate(wt):
                        if not isinstance(item, dict):
                            manifest_errs.append(f"{cid}: word_timings[{idx}] not an object")
                            break
                        w = item.get("word")
                        s = item.get("start")
                        e = item.get("end")
                        if not isinstance(w, str) or not w.strip():
                            manifest_errs.append(f"{cid}: word_timings[{idx}] empty word")
                            break
                        if not isinstance(s, (int, float)) or not isinstance(e, (int, float)):
                            manifest_errs.append(f"{cid}: word_timings[{idx}] non-numeric start/end")
                            break
                        if s < -1e-3 or e < s - 1e-3:
                            manifest_errs.append(f"{cid}: word_timings[{idx}] invalid span [{s}, {e}]")
                            break
                        if s < prev_start - 1e-3:
                            manifest_errs.append(
                                f"{cid}: non-monotonic word_timings at idx {idx} ({s} < {prev_start})"
                            )
                            break
                        if isinstance(mdur, (int, float)) and e > mdur + 0.75:
                            manifest_errs.append(
                                f"{cid}: word_timings[{idx}] end {e:.2f}s exceeds clip dur {mdur:.2f}s"
                            )
                            break
                        prev_start = s

                    cleaned_words = {_clean_word(item.get("word", "")) for item in wt if isinstance(item, dict)}
                    spec_text = str(spec.get("text", ""))
                    if spec_text.strip():
                        spec_tokens = [
                            _clean_word(tok)
                            for tok in re.findall(r"[A-Za-z0-9]+", spec_text)
                            if len(_clean_word(tok)) >= 4
                        ]
                        if spec_tokens:
                            matched = sum(
                                1
                                for tok in spec_tokens
                                if tok in cleaned_words
                                or any(tok in cw or cw in tok for cw in cleaned_words if len(cw) >= 4)
                            )
                            overlap = matched / len(spec_tokens)
                            if overlap < 0.45:
                                manifest_errs.append(
                                    f"{cid}: word_timings mismatch story_script.json text (overlap={overlap:.0%}, stale clip?)"
                                )
                    for trig in spec.get("word_triggers", []):
                        tw = _clean_word(str(trig.get("word", "")))
                        if tw and tw not in cleaned_words and not any(tw in cw or cw in tw for cw in cleaned_words if cw):
                            trigger_misses.append(f"{cid}: trigger word '{trig.get('word')}' not found in word_timings")

                rms = centry.get("rms_envelope")
                if not isinstance(rms, list) or len(rms) < 5:
                    manifest_errs.append(f"{cid}: missing or too-short rms_envelope")
                else:
                    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in rms):
                        manifest_errs.append(f"{cid}: rms_envelope contains non-finite values")
                    elif max(rms) <= 0.0:
                        manifest_errs.append(f"{cid}: rms_envelope is all zero/non-positive")
                    elif (max(rms) - min(rms)) < 1e-4:
                        manifest_errs.append(f"{cid}: rms_envelope is flat/constant")

            if trigger_misses:
                manifest_warns.extend(trigger_misses[:5])

            report.metrics["manifest_total_words"] = total_words
            report.add(
                "manifest_timings_and_rms",
                not manifest_errs,
                (
                    f"All {len(all_expected)} clips have valid monotonic Whisper word_timings ({total_words} words) "
                    f"and non-degenerate rms_envelope"
                    if not manifest_errs
                    else f"{len(manifest_errs)} manifest errors: " + " | ".join(manifest_errs[:8])
                ),
                warnings=manifest_warns,
            )

    # Parse captions.vtt
    if not vtt_path.exists():
        report.add("captions.vtt", False, f"Missing {vtt_path}")
    else:
        vtt_ok, vtt_msg = _validate_vtt(vtt_path)
        report.add("captions.vtt", vtt_ok, vtt_msg)

    # Parse video/captions.srt
    if not srt_path.exists():
        report.add("video/captions.srt", False, f"Missing {srt_path}")
    else:
        srt_ok, srt_msg = _validate_srt(srt_path, master_dur)
        report.add("video/captions.srt", srt_ok, srt_msg)

    return report


def _check_caption_v4_content(text: str, filename: str) -> str | None:
    forbidden = find_forbidden_v3_claims(text, filename, strict_84kw=True)
    if forbidden:
        return "; ".join(forbidden[:4])
    lower_text = text.lower()
    missing_kw = [
        kw for kw in ("basement", "ground floor", "second floor", "rail", "semi", "pickup", "outlet")
        if kw not in lower_text
    ]
    if missing_kw:
        return f"{filename} appears stale or incomplete for V4 (missing keywords: {missing_kw})"
    if not any(kw in lower_text for kw in ("water heater", "hot water", "dhw")):
        return f"{filename} missing water heater / DHW V4 narration"
    if not any(kw in lower_text for kw in ("factory", "precast", "vibro")):
        return f"{filename} missing automated factory precast V4 narration"
    return None


def _validate_vtt(path: Path) -> tuple[bool, str]:
    text = path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff")
    lines = [ln.rstrip("\r") for ln in text.splitlines()]
    if not lines or not lines[0].startswith("WEBVTT"):
        return False, "File does not start with WEBVTT header"

    ts_re = re.compile(
        r"^(\d{1,2}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}\.\d{3}|\d{2}:\d{2}\.\d{3})"
    )
    cues = 0
    prev_start = -1.0
    i = 1
    while i < len(lines):
        m = ts_re.match(lines[i].strip())
        if m:
            start = _parse_timestamp_s(m.group(1))
            end = _parse_timestamp_s(m.group(2))
            if end <= start:
                return False, f"VTT cue #{cues+1} has end <= start ({start} -> {end})"
            if start < prev_start - 1e-3:
                return False, f"VTT cue #{cues+1} non-monotonic ({start} < {prev_start})"
            j = i + 1
            cue_lines = []
            while j < len(lines) and lines[j].strip() != "":
                cue_lines.append(lines[j].strip())
                j += 1
            if not cue_lines:
                return False, f"VTT cue #{cues+1} has empty caption text"
            cues += 1
            prev_start = start
            i = j
        else:
            i += 1

    if cues < 10:
        return False, f"Too few VTT cues parsed ({cues} < 10)"
    content_err = _check_caption_v4_content(text, "captions.vtt")
    if content_err:
        return False, content_err
    return True, f"Valid V4 WEBVTT with {cues} monotonic cues and 0 forbidden V3 claims"


def _validate_srt(path: Path, master_dur: float | None) -> tuple[bool, str]:
    text = path.read_text(encoding="utf-8", errors="replace").lstrip("\ufeff").strip()
    if not text:
        return False, "Empty SRT file"
    blocks = re.split(r"\r?\n\r?\n+", text)
    ts_re = re.compile(r"^(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})$")
    cues = 0
    prev_start = -1.0
    last_end = 0.0
    for idx, blk in enumerate(blocks, start=1):
        blines = [ln.strip() for ln in blk.splitlines() if ln.strip() != ""]
        if len(blines) < 3:
            return False, f"SRT block #{idx} malformed (expected >=3 lines, got {len(blines)})"
        if not blines[0].isdigit():
            return False, f"SRT block #{idx} missing numeric index (got '{blines[0]}')"
        m = ts_re.match(blines[1])
        if not m:
            return False, f"SRT block #{idx} invalid timestamp line '{blines[1]}'"
        start = _parse_timestamp_s(m.group(1))
        end = _parse_timestamp_s(m.group(2))
        if end <= start:
            return False, f"SRT block #{idx} end <= start ({start} -> {end})"
        if start < prev_start - 1e-3:
            return False, f"SRT block #{idx} non-monotonic ({start} < {prev_start})"
        cues += 1
        prev_start = start
        last_end = max(last_end, end)

    if cues < 10:
        return False, f"Too few SRT cues ({cues} < 10)"
    if master_dur is not None and last_end > master_dur + 3.0:
        return False, f"Last SRT cue ends at {last_end:.2f}s > master audio {master_dur:.2f}s + 3s"
    content_err = _check_caption_v4_content(text, "video/captions.srt")
    if content_err:
        return False, content_err
    return True, f"Valid V4 SRT with {cues} sequential cues (last end {last_end:.2f}s) and 0 forbidden V3 claims"


# ---------------------------------------------------------------------------
# Stage 2: 10-Asset Blender PBR GLB Audit (V4)
# ---------------------------------------------------------------------------

def parse_glb(path: Path) -> tuple[dict[str, Any], int]:
    """Parse a GLB 2.0 binary file header, JSON chunk, and verify BIN chunk framing."""
    data = path.read_bytes()
    file_size = len(data)
    if file_size < 20:
        raise ValueError(f"GLB too small ({file_size} bytes)")
    magic, version, total_length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF":
        raise ValueError(f"Invalid GLB magic {magic!r}")
    if version != 2:
        raise ValueError(f"Unsupported glTF version {version}")
    if total_length != file_size:
        raise ValueError(f"Header length {total_length} != actual file size {file_size}")

    offset = 12
    chunk0_len, chunk0_type = struct.unpack_from("<I4s", data, offset)
    offset += 8
    if chunk0_type != b"JSON":
        raise ValueError(f"Chunk 0 is not JSON ({chunk0_type!r})")
    if offset + chunk0_len > file_size:
        raise ValueError("JSON chunk extends past EOF")
    gltf_json = json.loads(data[offset : offset + chunk0_len].decode("utf-8"))
    offset += chunk0_len

    bin_size = 0
    if offset < file_size:
        if offset + 8 > file_size:
            raise ValueError("Truncated BIN chunk header")
        chunk1_len, chunk1_type = struct.unpack_from("<I4s", data, offset)
        offset += 8
        if chunk1_type != b"BIN\x00":
            raise ValueError(f"Chunk 1 is not BIN ({chunk1_type!r})")
        if offset + chunk1_len > file_size:
            raise ValueError("BIN chunk extends past EOF")
        bin_size = chunk1_len

    return gltf_json, bin_size


def _mat4_identity() -> list[float]:
    return [
        1.0, 0.0, 0.0, 0.0,
        0.0, 1.0, 0.0, 0.0,
        0.0, 0.0, 1.0, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]


def _mat4_mul(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * 16
    for col in range(4):
        for row in range(4):
            out[col * 4 + row] = sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4))
    return out


def _mat4_from_trs(
    t: list[float] | None,
    r: list[float] | None,
    s: list[float] | None,
) -> list[float]:
    tx, ty, tz = (float(t[0]), float(t[1]), float(t[2])) if t and len(t) == 3 else (0.0, 0.0, 0.0)
    qx, qy, qz, qw = (float(r[0]), float(r[1]), float(r[2]), float(r[3])) if r and len(r) == 4 else (0.0, 0.0, 0.0, 1.0)
    sx, sy, sz = (float(s[0]), float(s[1]), float(s[2])) if s and len(s) == 3 else (1.0, 1.0, 1.0)
    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz
    return [
        (1.0 - 2.0 * (yy + zz)) * sx, (2.0 * (xy + wz)) * sx,       (2.0 * (xz - wy)) * sx,       0.0,
        (2.0 * (xy - wz)) * sy,       (1.0 - 2.0 * (xx + zz)) * sy, (2.0 * (yz + wx)) * sy,       0.0,
        (2.0 * (xz + wy)) * sz,       (2.0 * (yz - wx)) * sz,       (1.0 - 2.0 * (xx + yy)) * sz, 0.0,
        tx,                           ty,                           tz,                           1.0,
    ]


def _mat4_transform_pt(m: list[float], pt: list[float]) -> list[float]:
    x, y, z = pt
    return [
        m[0] * x + m[4] * y + m[8] * z + m[12],
        m[1] * x + m[5] * y + m[9] * z + m[13],
        m[2] * x + m[6] * y + m[10] * z + m[14],
    ]


def _compute_node_world_matrices(gltf: dict[str, Any]) -> dict[int, list[float]]:
    nodes = gltf.get("nodes", [])
    parent_of: dict[int, int] = {}
    for idx, node in enumerate(nodes):
        for child_idx in node.get("children", []):
            parent_of[child_idx] = idx

    def _local_mat(idx: int) -> list[float]:
        node = nodes[idx]
        if isinstance(node.get("matrix"), list) and len(node["matrix"]) == 16:
            return [float(v) for v in node["matrix"]]
        return _mat4_from_trs(node.get("translation"), node.get("rotation"), node.get("scale"))

    world: dict[int, list[float]] = {}

    def _resolve(idx: int, seen: set[int]) -> list[float]:
        if idx in world:
            return world[idx]
        if idx in seen:
            return _mat4_identity()
        seen.add(idx)
        lm = _local_mat(idx)
        p = parent_of.get(idx)
        wm = _mat4_mul(_resolve(p, seen), lm) if p is not None else lm
        world[idx] = wm
        return wm

    for idx in range(len(nodes)):
        _resolve(idx, set())
    return world


def _get_mesh_local_bounds(gltf: dict[str, Any], mesh_idx: int) -> tuple[list[float], list[float]] | None:
    meshes = gltf.get("meshes", [])
    accessors = gltf.get("accessors", [])
    if not (0 <= mesh_idx < len(meshes)):
        return None
    mins = [float("inf")] * 3
    maxs = [float("-inf")] * 3
    found = False
    for prim in meshes[mesh_idx].get("primitives", []):
        pos_idx = prim.get("attributes", {}).get("POSITION")
        if pos_idx is not None and 0 <= pos_idx < len(accessors):
            acc = accessors[pos_idx]
            amin = acc.get("min")
            amax = acc.get("max")
            if isinstance(amin, list) and len(amin) == 3 and isinstance(amax, list) and len(amax) == 3:
                for k in range(3):
                    mins[k] = min(mins[k], float(amin[k]))
                    maxs[k] = max(maxs[k], float(amax[k]))
                found = True
    return (mins, maxs) if found else None


def _node_subtree_world_bounds(
    gltf: dict[str, Any],
    world_mats: dict[int, list[float]],
    root_idx: int,
) -> tuple[list[float], list[float]] | None:
    nodes = gltf.get("nodes", [])
    nmins = [float("inf")] * 3
    nmaxs = [float("-inf")] * 3
    got = False
    stack = [root_idx]
    visited: set[int] = set()
    while stack:
        cur = stack.pop()
        if cur in visited or not (0 <= cur < len(nodes)):
            continue
        visited.add(cur)
        nobj = nodes[cur]
        midx = nobj.get("mesh")
        if midx is not None:
            lb = _get_mesh_local_bounds(gltf, midx)
            if lb is not None:
                wm = world_mats.get(cur, _mat4_identity())
                for cx in (lb[0][0], lb[1][0]):
                    for cy in (lb[0][1], lb[1][1]):
                        for cz in (lb[0][2], lb[1][2]):
                            wx, wy, wz = _mat4_transform_pt(wm, [cx, cy, cz])
                            nmins[0] = min(nmins[0], wx)
                            nmins[1] = min(nmins[1], wy)
                            nmins[2] = min(nmins[2], wz)
                            nmaxs[0] = max(nmaxs[0], wx)
                            nmaxs[1] = max(nmaxs[1], wy)
                            nmaxs[2] = max(nmaxs[2], wz)
                            got = True
        for ch in nobj.get("children", []):
            stack.append(ch)
    return (nmins, nmaxs) if got else None


def _node_subtree_has_mesh(gltf: dict[str, Any], root_idx: int) -> bool:
    nodes = gltf.get("nodes", [])
    stack = [root_idx]
    seen_n: set[int] = set()
    while stack:
        cur = stack.pop()
        if cur in seen_n or not (0 <= cur < len(nodes)):
            continue
        seen_n.add(cur)
        if nodes[cur].get("mesh") is not None:
            return True
        stack.extend(nodes[cur].get("children", []))
    return False


def _get_glb_position_bounds(gltf: dict[str, Any]) -> tuple[list[float], list[float]] | None:
    nodes = gltf.get("nodes", [])
    world_mats = _compute_node_world_matrices(gltf)
    mins = [float("inf")] * 3
    maxs = [float("-inf")] * 3
    found = False
    for idx, node in enumerate(nodes):
        mesh_idx = node.get("mesh")
        if mesh_idx is None:
            continue
        lb = _get_mesh_local_bounds(gltf, mesh_idx)
        if lb is None:
            continue
        lmin, lmax = lb
        wm = world_mats.get(idx, _mat4_identity())
        for cx in (lmin[0], lmax[0]):
            for cy in (lmin[1], lmax[1]):
                for cz in (lmin[2], lmax[2]):
                    wx, wy, wz = _mat4_transform_pt(wm, [cx, cy, cz])
                    mins[0] = min(mins[0], wx)
                    mins[1] = min(mins[1], wy)
                    mins[2] = min(mins[2], wz)
                    maxs[0] = max(maxs[0], wx)
                    maxs[1] = max(maxs[1], wy)
                    maxs[2] = max(maxs[2], wz)
                    found = True
    if found:
        return mins, maxs

    for mesh_idx in range(len(gltf.get("meshes", []))):
        lb = _get_mesh_local_bounds(gltf, mesh_idx)
        if lb:
            for k in range(3):
                mins[k] = min(mins[k], lb[0][k])
                maxs[k] = max(maxs[k], lb[1][k])
            found = True
    return (mins, maxs) if found else None


def verify_glb(root: Path) -> StageReport:
    report = StageReport(stage="glb")
    models_dir = root / "pitch-studio" / "public" / "models"
    metrics_path = root / "config" / "tile_metrics.json"
    tile_metrics: dict[str, Any] = {}
    if metrics_path.exists():
        try:
            tile_metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        except Exception:
            tile_metrics = {}

    if not models_dir.exists():
        report.add("models_dir", False, f"Missing {models_dir}")
        return report

    total_bytes = 0
    all_found_nodes: set[str] = set()
    file_sizes: dict[str, int] = {}
    draco_files: list[str] = []

    for filename, req_nodes in EXPECTED_GLB_NODES.items():
        path = models_dir / filename
        if not path.exists():
            report.add(f"glb:{filename}", False, f"Missing {path}")
            continue

        fsize = path.stat().st_size
        total_bytes += fsize
        file_sizes[filename] = fsize

        try:
            gltf, bin_size = parse_glb(path)
        except Exception as exc:
            report.add(f"glb:{filename}", False, f"Invalid GLB binary/JSON: {exc}")
            continue

        asset_ver = gltf.get("asset", {}).get("version")
        nodes = gltf.get("nodes", [])
        meshes = gltf.get("meshes", [])
        materials = gltf.get("materials", [])
        extensions_used = gltf.get("extensionsUsed", [])
        if "KHR_draco_mesh_compression" in extensions_used:
            draco_files.append(filename)

        node_names = {n.get("name") for n in nodes if isinstance(n, dict) and n.get("name")}
        all_found_nodes.update(node_names)
        world_mats = _compute_node_world_matrices(gltf)

        errs: list[str] = []
        warns: list[str] = []
        if asset_ver != "2.0":
            errs.append(f"asset.version={asset_ver!r} != '2.0'")
        if not meshes:
            errs.append("Zero meshes in GLB")
        if not materials:
            warns.append("Zero materials defined in GLB")

        missing_nodes = [n for n in req_nodes if n not in node_names]
        if missing_nodes:
            errs.append(f"Missing required nodes: {missing_nodes} (present: {sorted(node_names)})")

        # Verify every required node carries mesh geometry for core multi-part V4 GLBs
        if filename in KEY_V4_GLBS:
            for cnode in req_nodes:
                idxs = [i for i, n in enumerate(nodes) if isinstance(n, dict) and n.get("name") == cnode]
                if idxs and not _node_subtree_has_mesh(gltf, idxs[0]):
                    errs.append(f"Node '{cnode}' has zero mesh geometry")

        # Meter-scale bounds audit
        min_allowed, max_allowed = GLB_SCALE_BOUNDS_M.get(filename, (0.005, 5.0))
        bounds = _get_glb_position_bounds(gltf)
        bounds_str = "bounds=n/a"
        if bounds:
            bmin, bmax = bounds
            extents = [bmax[i] - bmin[i] for i in range(3)]
            max_ext = max(extents)
            bounds_str = f"extents={[round(e, 3) for e in extents]}m"
            if max_ext > max_allowed:
                errs.append(
                    f"Mesh appears unscaled (max extent {max_ext:.2f}m > {max_allowed:.1f}m; expected meters, not mm!)"
                )
            elif max_ext < min_allowed:
                errs.append(
                    f"Mesh appears degenerate/tiny (max extent {max_ext:.4f}m < {min_allowed:.3f}m)"
                )
            if filename == "lego_home_3level.glb":
                if bmin[1] >= -0.5:
                    errs.append(f"lego_home_3level.glb Y-min {bmin[1]:.2f}m does not extend underground (< -0.5m)")
                if bmax[1] < 5.5:
                    errs.append(f"lego_home_3level.glb Y-max {bmax[1]:.2f}m too low for V4 3-level home + roof flue (>= 5.5m)")

        # Deep V4 spatial audit for lego_home_3level.glb
        if filename == "lego_home_3level.glb":
            for bnode in ("home_thermal_room_partition", "home_water_heater", "home_thermal_dampers", "home_outlet_blocks"):
                idxs = [i for i, n in enumerate(nodes) if isinstance(n, dict) and n.get("name") == bnode]
                if not idxs:
                    continue
                nb = _node_subtree_world_bounds(gltf, world_mats, idxs[0])
                if nb is None:
                    errs.append(f"V4 node '{bnode}' has zero mesh geometry")
                elif bnode in ("home_thermal_room_partition", "home_water_heater") and nb[0][1] >= -0.5:
                    errs.append(f"V4 node '{bnode}' Y-min {nb[0][1]:.2f}m is not seated in Basement (< -0.5m)")

            # Verify V4 NFPA 211 above-roof pellet flue (Z_max >= 6,300 mm -> glTF Y-max >= 6.20 m)
            p_idxs = [i for i, n in enumerate(nodes) if isinstance(n, dict) and n.get("name") == "home_pellet_burner"]
            if p_idxs:
                pb = _node_subtree_world_bounds(gltf, world_mats, p_idxs[0])
                if pb is not None:
                    flue_top_m = pb[1][1]
                    report.metrics["pellet_flue_top_m"] = round(flue_top_m, 3)
                    bounds_str += f", flue_top={flue_top_m:.2f}m"
                    if flue_top_m < 6.2:
                        errs.append(
                            f"home_pellet_burner flue Y-max {flue_top_m:.2f}m < 6.20m (V4 NFPA 211 requires Z >= 6.30m above roof!)"
                        )

            if "home_wind_rotor" in node_names:
                rotor_indices = [i for i, n in enumerate(nodes) if isinstance(n, dict) and n.get("name") == "home_wind_rotor"]
                if rotor_indices:
                    ridx = rotor_indices[0]
                    wm = world_mats.get(ridx, _mat4_identity())
                    rotor_origin = [wm[12], wm[13], wm[14]]
                    mesh_idx = nodes[ridx].get("mesh")
                    lb = _get_mesh_local_bounds(gltf, mesh_idx) if mesh_idx is not None else None
                    if lb is not None:
                        lcenter = [(lb[0][k] + lb[1][k]) * 0.5 for k in range(3)]
                        lcenter_dist = math.sqrt(sum(c * c for c in lcenter))
                        if lcenter_dist > 0.45:
                            warns.append(
                                f"home_wind_rotor local mesh center {[round(c,3) for c in lcenter]}m is offset from pivot origin"
                            )
                    wh_mm = tile_metrics.get("home_3level", {}).get("wind_hub_mm")
                    if isinstance(wh_mm, list) and len(wh_mm) == 3:
                        exp_gltf = [wh_mm[0] / 1000.0, wh_mm[2] / 1000.0, -wh_mm[1] / 1000.0]
                        dist_m = math.sqrt(sum((rotor_origin[k] - exp_gltf[k]) ** 2 for k in range(3)))
                        if dist_m > 0.6:
                            errs.append(
                                f"home_wind_rotor pivot {[round(v,3) for v in rotor_origin]}m deviates "
                                f"{dist_m:.2f}m from wind_hub_mm glTF {[round(v,3) for v in exp_gltf]}m"
                            )
                        else:
                            bounds_str += f", wind_hub_err={dist_m:.3f}m"

        report.add(
            f"glb:{filename}",
            not errs,
            (
                f"{fsize/1024:.1f} KB (bin {bin_size/1024:.1f} KB), {len(meshes)} meshes, "
                f"{len(materials)} mats, {len(req_nodes)}/{len(req_nodes)} req nodes, {bounds_str}"
                + (" [Draco]" if filename in draco_files else "")
                if not errs
                else "; ".join(errs)
            ),
            warnings=warns,
        )

    # Total budget check (< 18.0 MB across all 10 GLBs)
    total_mib = total_bytes / (1024 * 1024)
    total_mb_dec = total_bytes / 1_000_000
    report.metrics["glb_total_bytes"] = total_bytes
    report.metrics["glb_total_mb"] = round(total_mb_dec, 3)
    report.metrics["glb_total_mib"] = round(total_mib, 3)
    report.metrics["glb_sizes_kb"] = {k: round(v / 1024, 1) for k, v in file_sizes.items()}
    report.metrics["draco_compressed_files"] = draco_files

    budget_ok = len(file_sizes) == len(EXPECTED_GLB_NODES) and total_bytes < MAX_TOTAL_GLB_BYTES
    report.add(
        "glb_total_budget",
        budget_ok,
        f"Total GLB size: {total_mb_dec:.3f} MB ({total_mib:.3f} MiB) across "
        f"{len(file_sizes)}/{len(EXPECTED_GLB_NODES)} files (budget < 18.0 MB)",
    )

    missing_global = [n for n in REQUIRED_GLOBAL_GLB_NODES if n not in all_found_nodes]
    report.add(
        "glb_required_named_nodes",
        not missing_global,
        (
            f"All {len(REQUIRED_GLOBAL_GLB_NODES)} required V4 canonical nodes present across the 10 GLBs"
            if not missing_global
            else f"Missing required V4 canonical nodes: {missing_global}"
        ),
    )

    return report


# ---------------------------------------------------------------------------
# Stage 3: Interactive WebGL Pitch App Build & Runtime Verification (V4)
# ---------------------------------------------------------------------------

class _AssetLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        for key in ("src", "href"):
            val = attr_map.get(key)
            if val and not val.startswith(("http://", "https://", "data:", "mailto:", "#", "javascript:")):
                self.urls.append(val)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _http_get(url: str, timeout: float = 30.0, retries: int = 2) -> tuple[int, bytes, str]:
    last_exc: Exception | None = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": "HexCell-V4-Neon-Verifier/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, resp.read(), resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            return e.code, e.read() if e.fp else b"", ""
        except Exception as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(0.5)
    return 0, str(last_exc).encode("utf-8"), ""


def _wait_for_server(base_url: str, timeout_s: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        code, _, _ = _http_get(base_url, timeout=2.0)
        if code == 200:
            return True
        time.sleep(0.25)
    return False


def _capture_webapp_screenshots(
    base_url: str,
    screenshots_dir: Path,
) -> tuple[bool, str, list[str], list[Path]]:
    """Capture 4 verified 1280x720 V4 screenshots:
      (a) webapp_v4_factory.png        - Act 2 Factory Press, Stacking & Pre-Charge Rack
      (b) webapp_v4_logistics.png      - Act 3 Universal Rail <-> Semi <-> Pickup Showcase
      (c) webapp_v4_block_catalog.png  - Act 4 Four Standardized Block Types & Built-In Outlets
      (d) webapp_v4_modular_rooms.png  - Act 5 Modular Room Builder (Basement / Ground Floor /
                                         Second Floor) + R-42 Thermal Room + Shark & PhD Audit button!
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "Playwright not installed (run with `uv run --python 3.12 --with playwright ...`)", [], []

    screenshots_dir.mkdir(parents=True, exist_ok=True)
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    saved_files: list[Path] = []

    chromium_args = [
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--no-sandbox",
    ]

    runtime_notes: list[str] = []
    seen_floor_labels: set[str] = set()
    forbidden_dom_hits: list[str] = []
    diverter_found = False
    diverter_clicked = False

    def _audit_dom_labels(page: Any, stage_tag: str) -> None:
        text = page.evaluate("() => document.body ? (document.body.innerText || '') : ''") or ""
        lower = text.lower()
        for lbl in REQUIRED_FLOOR_LABELS:
            if lbl.lower() in lower:
                seen_floor_labels.add(lbl)
        for hit in find_forbidden_v3_claims(text, stage_tag, strict_84kw=False):
            if hit not in forbidden_dom_hits:
                forbidden_dom_hits.append(hit)

    def _find_visible_control(page: Any, selectors: list[str], text_keywords: list[str]) -> Any:
        for sel in selectors:
            loc = page.locator(sel)
            for idx in range(loc.count()):
                el = loc.nth(idx)
                try:
                    if el.is_visible():
                        return el
                except Exception:
                    continue
        if text_keywords:
            buttons = page.locator("button, input[type='range'], [role='tab'], [role='button']")
            for i in range(buttons.count()):
                try:
                    el = buttons.nth(i)
                    if not el.is_visible():
                        continue
                    txt = (el.inner_text() or "").strip().lower()
                    aria = (el.get_attribute("aria-label") or "").lower()
                    title = (el.get_attribute("title") or "").lower()
                    combined = f"{txt} {aria} {title}"
                    if any(kw in combined for kw in text_keywords):
                        return el
                except Exception:
                    continue
        return None

    def _try_click_diverter(page: Any) -> tuple[bool, bool]:
        explicit_selectors = [
            "[data-testid*='diverter'] button",
            "[data-testid*='airflow-diverter'] button",
            "button[data-testid*='diverter']",
            "button[data-testid*='airflow']",
        ]
        for sel in explicit_selectors:
            loc = page.locator(sel)
            if loc.count() > 0:
                for idx in range(loc.count()):
                    btn = loc.nth(idx)
                    try:
                        if btn.is_visible():
                            txt = (btn.inner_text() or "").strip().lower()
                            if "cool" in txt or "block" in txt or idx == loc.count() - 1:
                                btn.click(force=True)
                                page.wait_for_timeout(250)
                                return True, True
                    except Exception:
                        continue
                try:
                    loc.first.click(force=True)
                    page.wait_for_timeout(250)
                    return True, True
                except Exception:
                    return True, False

        buttons = page.locator("button")
        cool_btn = None
        any_diverter_btn = None
        for i in range(buttons.count()):
            try:
                btn = buttons.nth(i)
                if not btn.is_visible():
                    continue
                txt = (btn.inner_text() or "").strip().lower()
                aria = (btn.get_attribute("aria-label") or "").lower()
                title = (btn.get_attribute("title") or "").lower()
                combined = f"{txt} {aria} {title}"
                if any(kw in combined for kw in ("cool floor", "heat floor", "diverter", "cool blocks", "floor & blocks")):
                    any_diverter_btn = btn
                    if "cool" in combined:
                        cool_btn = btn
            except Exception:
                continue
        target = cool_btn or any_diverter_btn
        if target is not None:
            try:
                target.click(force=True)
                page.wait_for_timeout(250)
                return True, True
            except Exception:
                return True, False
        return False, False

    try:
        with sync_playwright() as p:
            browser = None
            launch_err: Exception | None = None
            cache_dir = Path.home() / "Library" / "Caches" / "ms-playwright"
            candidates = list(cache_dir.glob("chromium-*/**/Google Chrome for Testing")) if cache_dir.exists() else []
            for cand in candidates:
                try:
                    browser = p.chromium.launch(
                        headless=True,
                        executable_path=str(cand),
                        args=chromium_args,
                        timeout=90_000,
                    )
                    break
                except Exception as exc:
                    launch_err = exc
            if browser is None:
                for kwargs in (
                    {"headless": True, "args": chromium_args, "timeout": 90_000},
                    {"headless": True, "channel": "chrome", "args": chromium_args, "timeout": 90_000},
                ):
                    try:
                        browser = p.chromium.launch(**kwargs)
                        break
                    except Exception as exc:
                        launch_err = exc
            if browser is None:
                return False, f"Failed to launch Chromium via Playwright: {launch_err}", [], []

            context = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1)
            page = context.new_page()

            page.on("pageerror", lambda exc: page_errors.append(str(exc)))
            page.on(
                "console",
                lambda msg: (
                    console_errors.append(f"{msg.text} ({msg.location.get('url', '')})")
                    if msg.type == "error"
                    else None
                ),
            )
            page.on(
                "response",
                lambda resp: (
                    failed_requests.append(f"{resp.status} {resp.url}")
                    if resp.status >= 400
                    else None
                ),
            )

            page.goto(base_url, wait_until="domcontentloaded", timeout=120_000)
            page.wait_for_selector("canvas", timeout=120_000)
            page.wait_for_function(
                """() => {
                    const c = document.querySelector('canvas');
                    if (!c) return false;
                    const r = c.getBoundingClientRect();
                    return r.width >= 600 && r.height >= 400 && Boolean(window.__HEXCELL_DIRECTOR__);
                }""",
                timeout=120_000,
            )
            # Allow all 10 GLBs + Draco WASM + shaders + initial camera frame to settle
            page.wait_for_timeout(3200)

            canvas_box = page.locator("canvas").first.bounding_box()
            if not canvas_box or canvas_box["width"] < 600 or canvas_box["height"] < 400:
                browser.close()
                return False, f"WebGL canvas bounding box too small: {canvas_box}", [], []

            # Helper to audit HUD panel alpha (>= 0.65), single-row header & 6-pill Q&A bar, and zero overlap
            panel_audit_js = """(panelSelector) => {
                const errs = [];
                const vw = window.innerWidth || 1280;
                const parseAlpha = (bg) => {
                    if (!bg || bg === 'transparent') return 0;
                    const m = bg.match(/rgba?\\(\\s*\\d+\\s*,\\s*\\d+\\s*,\\s*\\d+(?:\\s*,\\s*([\\d.]+))?\\s*\\)/);
                    if (!m) {
                        const slash = bg.match(/\\/\\s*([\\d.]+)/);
                        return slash ? parseFloat(slash[1]) : 1;
                    }
                    return m[1] === undefined ? 1 : parseFloat(m[1]);
                };
                const hdr = document.querySelector('header');
                const ftr = document.querySelector('footer');
                if (hdr) {
                    const hr = hdr.getBoundingClientRect();
                    if (hr.height > 76) {
                        errs.push(`header wrapped/too tall (${hr.height.toFixed(1)}px > 76px)`);
                    }
                }
                const detourPills = Array.from(document.querySelectorAll('[data-testid^="detour-pill-"]'))
                    .map((el) => ({ id: el.getAttribute('data-testid'), r: el.getBoundingClientRect() }))
                    .filter((item) => item.r.width > 0 && item.r.height > 0);
                if (detourPills.length !== 6) {
                    errs.push(`expected exactly 6 visible Q&A detour pills, found ${detourPills.length}`);
                }
                if (detourPills.length >= 2) {
                    const tops = detourPills.map((d) => d.r.top);
                    if (Math.max(...tops) - Math.min(...tops) > 16) {
                        errs.push(`Q&A detour pills wrapped onto multiple rows (top delta=${(Math.max(...tops) - Math.min(...tops)).toFixed(1)}px)`);
                    }
                    const maxRight = Math.max(...detourPills.map((d) => d.r.right));
                    if (maxRight > vw + 2) {
                        errs.push(`Q&A detour bar overflows viewport right (${maxRight.toFixed(1)}px > ${vw}px)`);
                    }
                }
                const hotspotLayer = document.querySelector('[data-testid="hotspot-overlay"]') || document.querySelector('div.z-10');
                if (hotspotLayer) {
                    const hRects = Array.from(hotspotLayer.querySelectorAll('button'))
                        .map((b) => ({ txt: (b.innerText || '').trim(), r: b.getBoundingClientRect() }))
                        .filter((h) => h.r.width > 0 && h.r.height > 0);
                    if (ftr) {
                        const fr = ftr.getBoundingClientRect();
                        for (const h of hRects) {
                            if (h.r.bottom > fr.top + 4) {
                                errs.push(`hotspot '${h.txt}' overlaps footer (bottom=${h.r.bottom.toFixed(1)} > footer.top=${fr.top.toFixed(1)})`);
                            }
                        }
                    }
                    for (let i = 0; i < hRects.length; i++) {
                        for (let j = i + 1; j < hRects.length; j++) {
                            const a = hRects[i].r;
                            const b = hRects[j].r;
                            const overlapX = Math.min(a.right, b.right) - Math.max(a.left, b.left);
                            const overlapY = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
                            if (overlapX > 6 && overlapY > 6) {
                                errs.push(`hotspots overlap: '${hRects[i].txt}' & '${hRects[j].txt}'`);
                            }
                        }
                    }
                }
                if (panelSelector) {
                    const panel = document.querySelector(panelSelector);
                    if (panel) {
                        const pr = panel.getBoundingClientRect();
                        const pa = parseAlpha(getComputedStyle(panel).backgroundColor);
                        if (pa < 0.65) errs.push(`${panelSelector} bg alpha too low (${pa.toFixed(2)} < 0.65)`);
                        if (hdr) {
                            const hr = hdr.getBoundingClientRect();
                            if (pr.top < hr.bottom - 2) {
                                errs.push(`${panelSelector} overlaps header (top=${pr.top.toFixed(1)} < header.bottom=${hr.bottom.toFixed(1)})`);
                            }
                        }
                        if (ftr) {
                            const fr = ftr.getBoundingClientRect();
                            if (pr.bottom > fr.top + 2) {
                                errs.push(`${panelSelector} overlaps footer (bottom=${pr.bottom.toFixed(1)} > footer.top=${fr.top.toFixed(1)})`);
                            }
                        }
                    } else {
                        errs.push(`${panelSelector} not rendered`);
                    }
                    if (panel) {
                        const ranges = Array.from(panel.querySelectorAll('input[type="range"]'));
                        const textNodes = Array.from(panel.querySelectorAll('span, label, button, p, div'))
                            .filter((el) => {
                                if (el.children.length > 0) return false;
                                const txt = (el.textContent || '').trim();
                                if (!txt) return false;
                                const r = el.getBoundingClientRect();
                                return r.width > 0 && r.height > 0;
                            })
                            .map((el) => ({ txt: (el.textContent || '').trim(), r: el.getBoundingClientRect() }));
                        for (const rng of ranges) {
                            const rr = rng.getBoundingClientRect();
                            if (rr.width <= 0 || rr.height <= 0) continue;
                            const cy = (rr.top + rr.bottom) * 0.5;
                            const thumbTop = Math.min(rr.top, cy - 5.5);
                            const thumbBottom = Math.max(rr.bottom, cy + 5.5);
                            for (const tn of textNodes) {
                                const ox = Math.min(rr.right, tn.r.right) - Math.max(rr.left, tn.r.left);
                                const oy = Math.min(thumbBottom, tn.r.bottom) - Math.max(thumbTop, tn.r.top);
                                if (ox > 4 && oy > 2.5) {
                                    errs.push(`${panelSelector} range slider '${rng.getAttribute('aria-label') || 'range'}' thumb overlaps text '${tn.txt.slice(0, 24)}' (oy=${oy.toFixed(1)}px)`);
                                    break;
                                }
                            }
                        }
                    }
                }
                const cap = document.querySelector('[data-testid="karaoke-captions"]');
                if (cap) {
                    const ka = parseAlpha(getComputedStyle(cap).backgroundColor);
                    if (ka < 0.65) errs.push(`karaoke-captions bg alpha too low (${ka.toFixed(2)} < 0.65)`);
                }
                return errs;
            }"""

            def _jump_to_act(act_num: int, act_ids: list[str], keywords: list[str]) -> bool:
                for aid in act_ids:
                    ok = page.evaluate(
                        """(actId) => {
                            if (window.__HEXCELL_DIRECTOR__ && window.__HEXCELL_DIRECTOR__.seekToAct) {
                                window.__HEXCELL_DIRECTOR__.seekToAct(actId);
                                const snap = window.__HEXCELL_DIRECTOR__.getSnapshot();
                                return snap?.activeAct?.id === actId;
                            }
                            return false;
                        }""",
                        aid,
                    )
                    if ok:
                        return True
                for sel in (
                    f"[data-act-index='{act_num - 1}']",
                    f"[data-act='act{act_num}']",
                    f"[data-testid='act-{act_num}']",
                ):
                    loc = page.locator(sel)
                    if loc.count() > 0:
                        loc.first.click(force=True)
                        return True
                buttons = page.locator("button")
                for i in range(buttons.count()):
                    try:
                        btn = buttons.nth(i)
                        if not btn.is_visible():
                            continue
                        txt = (btn.inner_text() or "").strip().lower()
                        aria = (btn.get_attribute("aria-label") or "").lower()
                        title = (btn.get_attribute("title") or "").lower()
                        combined = f"{txt} {aria} {title}"
                        if any(kw in combined for kw in keywords):
                            btn.click(force=True)
                            return True
                    except Exception:
                        continue
                return False

            # ----------------------------------------------------------------
            # (a) Act 2 — Factory Press, Stacking & Pre-Charge Rack
            # ----------------------------------------------------------------
            if not _jump_to_act(2, ["act2_factory_stack_charge"], ["2.", "act 2", "factory", "pre-charge"]):
                runtime_notes.append("Act2: Could not jump to act2_factory_stack_charge")
            page.wait_for_timeout(700)

            # Briefly inspect CAD Controls drawer to verify V4 quick mode pills
            cad_btn = page.locator("[data-testid='cad-drawer-toggle']")
            if cad_btn.count() > 0:
                cad_btn.first.click(force=True)
                page.wait_for_timeout(400)
                factory_pill = _find_visible_control(
                    page,
                    ["[data-testid='mode-pill-factory_line']", "[data-testid*='factory-line']", "[data-testid*='factory_line']"],
                    ["factory line", "factory", "pre-charge"],
                )
                logistics_pill = _find_visible_control(
                    page,
                    ["[data-testid='mode-pill-universal_logistics']", "[data-testid*='universal-logistics']", "[data-testid*='universal_logistics']"],
                    ["rail/semi/pickup", "rail · semi", "logistics"],
                )
                catalog_pill = _find_visible_control(
                    page,
                    ["[data-testid='mode-pill-block_catalog_plug']", "[data-testid*='block-catalog']", "[data-testid*='block_catalog']"],
                    ["4 block types", "block catalog", "4 types"],
                )
                if factory_pill is None:
                    runtime_notes.append("Act2-CAD: 'Factory Line' quick-mode pill not found in CAD Controls")
                if logistics_pill is None:
                    runtime_notes.append("Act2-CAD: 'Rail/Semi/Pickup' quick-mode pill not found in CAD Controls")
                if catalog_pill is None:
                    runtime_notes.append("Act2-CAD: '4 Block Types' quick-mode pill not found in CAD Controls")
                cad_errs = page.evaluate(panel_audit_js, "[data-testid='cad-controls-drawer']")
                if cad_errs:
                    runtime_notes.extend([f"Act2-CAD: {e}" for e in cad_errs])
                # Close CAD drawer for clean Factory Press + Pre-Charge screenshot
                cad_btn.first.click(force=True)
                page.wait_for_timeout(400)

            page.evaluate(
                """() => {
                    if (window.__HEXCELL_DIRECTOR__) {
                        window.__HEXCELL_DIRECTOR__.setOverride({
                            mode: 'factory_line',
                            explode: 0.0,
                            cutaway: 0.0,
                        });
                    }
                }"""
            )
            page.wait_for_timeout(2000)

            act2_panel = None
            for cand_sel in ("[data-testid='factory-line-card']", "[data-testid='factory-hud']", "[data-testid='factory-spec-card']"):
                if page.locator(cand_sel).count() > 0:
                    act2_panel = cand_sel
                    break
            act2_errs = page.evaluate(panel_audit_js, act2_panel)
            if act2_errs:
                runtime_notes.extend([f"Act2: {e}" for e in act2_errs])
            _audit_dom_labels(page, "Act2")

            shot1 = screenshots_dir / "webapp_v4_factory.png"
            page.screenshot(path=str(shot1), full_page=False, animations="disabled", timeout=90_000)
            saved_files.append(shot1)

            # ----------------------------------------------------------------
            # (b) Act 3 — Universal Rail <-> Semi <-> Pickup Showcase
            # ----------------------------------------------------------------
            if not _jump_to_act(3, ["act3_universal_logistics"], ["3.", "act 3", "logistics", "rail"]):
                runtime_notes.append("Act3: Could not jump to act3_universal_logistics")
            page.wait_for_timeout(700)
            page.evaluate(
                """() => {
                    if (window.__HEXCELL_DIRECTOR__) {
                        window.__HEXCELL_DIRECTOR__.setOverride({
                            mode: 'universal_logistics',
                            explode: 0.0,
                            cutaway: 0.0,
                        });
                    }
                }"""
            )
            page.wait_for_timeout(1600)

            # Exercise interactive Rail / Semi / Pickup / Intermodal switcher if present
            semi_sw = _find_visible_control(
                page,
                [
                    "[data-testid='logistics-focus-semi']",
                    "[data-testid*='logistics-semi']",
                    "[data-testid*='mode-semi']",
                    "[data-testid*='focus-semi']",
                ],
                ["53' semi", "53-ft semi", "semi"],
            )
            flow_sw = _find_visible_control(
                page,
                [
                    "[data-testid='logistics-focus-flow']",
                    "[data-testid*='logistics-flow']",
                    "[data-testid*='logistics-intermodal']",
                    "[data-testid*='logistics-all']",
                ],
                ["intermodal flow", "all modes", "intermodal"],
            )
            if semi_sw is None and flow_sw is None:
                runtime_notes.append("Act3: Rail / Semi / Pickup interactive switcher not found in Universal Logistics view")
            else:
                if semi_sw is not None:
                    try:
                        semi_sw.click(force=True)
                        page.wait_for_timeout(350)
                    except Exception:
                        pass
                if flow_sw is not None:
                    try:
                        flow_sw.click(force=True)
                        page.wait_for_timeout(500)
                    except Exception:
                        pass

            page.wait_for_timeout(1200)
            act3_panel = None
            for cand_sel in ("[data-testid='universal-logistics-card']", "[data-testid='logistics-hud']", "[data-testid='logistics-spec-card']"):
                if page.locator(cand_sel).count() > 0:
                    act3_panel = cand_sel
                    break
            act3_errs = page.evaluate(panel_audit_js, act3_panel)
            if act3_errs:
                runtime_notes.extend([f"Act3: {e}" for e in act3_errs])
            _audit_dom_labels(page, "Act3")

            shot2 = screenshots_dir / "webapp_v4_logistics.png"
            page.screenshot(path=str(shot2), full_page=False, animations="disabled", timeout=90_000)
            saved_files.append(shot2)

            # ----------------------------------------------------------------
            # (c) Act 4 — Four Standardized Block Types & Built-In Outlets
            # ----------------------------------------------------------------
            if not _jump_to_act(4, ["act4_four_types_plug"], ["4.", "act 4", "four", "4 block", "outlet"]):
                runtime_notes.append("Act4: Could not jump to act4_four_types_plug")
            page.wait_for_timeout(700)
            page.evaluate(
                """() => {
                    if (window.__HEXCELL_DIRECTOR__) {
                        window.__HEXCELL_DIRECTOR__.setOverride({
                            mode: 'block_catalog_plug',
                            plug_explode: 0.35,
                            show_outlet_power: true,
                            explode: 0.0,
                            cutaway: 0.0,
                        });
                    }
                }"""
            )
            page.wait_for_timeout(1800)

            # Verify plug-explode and outlet power controls exist inside CAD Controls
            if cad_btn.count() > 0:
                cad_btn.first.click(force=True)
                page.wait_for_timeout(350)
                plug_ctrl = _find_visible_control(
                    page,
                    ["[data-testid='plug-explode-toggle']", "[data-testid*='plug-explode']", "[data-testid*='snap-together']", "input[aria-label*='Plug' i]"],
                    ["snap together", "explode joints", "plug-together", "plug explode"],
                )
                outlet_ctrl = _find_visible_control(
                    page,
                    ["[data-testid='outlet-power-toggle']", "[data-testid*='outlet-power']", "[data-testid*='show-outlet-power']"],
                    ["outlet power", "power trace", "power flow", "live outlet", "raceway"],
                )
                if plug_ctrl is None:
                    runtime_notes.append("Act4-CAD: Plug-Together Snap/Explode control not found")
                if outlet_ctrl is None:
                    runtime_notes.append("Act4-CAD: Built-In Outlet Power Trace toggle not found")
                cad_btn.first.click(force=True)
                page.wait_for_timeout(350)

            outlet_chip = page.locator("[data-testid='catalog-select-cat_outlet_block']")
            if outlet_chip.count() > 0 and outlet_chip.first.is_visible():
                outlet_chip.first.click(force=True)
                page.wait_for_timeout(350)

            card_sel = "[data-testid='block-catalog-card']" if page.locator("[data-testid='block-catalog-card']").count() > 0 else None
            act4_errs = page.evaluate(panel_audit_js, card_sel)
            if act4_errs:
                runtime_notes.extend([f"Act4: {e}" for e in act4_errs])
            _audit_dom_labels(page, "Act4")

            shot3 = screenshots_dir / "webapp_v4_block_catalog.png"
            page.screenshot(path=str(shot3), full_page=False, animations="disabled", timeout=90_000)
            saved_files.append(shot3)

            # Verify Interactive AI Q&A Detour push/return transition
            page.evaluate(
                """() => {
                    if (window.__HEXCELL_DIRECTOR__ && window.__HEXCELL_DIRECTOR__.enterDetour) {
                        window.__HEXCELL_DIRECTOR__.enterDetour('detour_outlet_wiring');
                    }
                }"""
            )
            page.wait_for_timeout(450)
            detour_banner = page.locator("[data-testid='active-detour-banner']")
            if detour_banner.count() == 0:
                runtime_notes.append("Detour banner did not render on enterDetour('detour_outlet_wiring')")
            else:
                ret_btn = page.locator("[data-testid='return-to-pitch-btn']")
                if ret_btn.count() > 0:
                    ret_btn.first.click(force=True)
                    page.wait_for_timeout(350)

            # ----------------------------------------------------------------
            # (d) Act 5 — Modular Rooms (Basement / Ground Floor / Second Floor)
            #     + R-42 Thermal Room + Shark & PhD Audit Button
            # ----------------------------------------------------------------
            if not _jump_to_act(5, ["act5_modular_rooms"], ["5.", "act 5", "modular", "rooms", "basement"]):
                runtime_notes.append("Act5: Could not jump to act5_modular_rooms")
            page.wait_for_timeout(700)

            # Verify Shark & PhD Audit button in top header & test opening/closing modal
            audit_btn = _find_visible_control(
                page,
                [
                    "[data-testid='shark-audit-btn']",
                    "header [data-testid*='audit']",
                    "header [data-testid*='shark']",
                    "[data-testid='shark-phd-audit-btn']",
                    "[data-testid='audit-modal-trigger']",
                ],
                ["shark", "phd audit", "audit"],
            )
            if audit_btn is None:
                runtime_notes.append("Act5: 'Shark & PhD Audit' button not found in top header")
            else:
                try:
                    audit_btn.click(force=True)
                    page.wait_for_timeout(450)
                    modal = page.locator(
                        "[data-testid='shark-audit-modal'], [data-testid*='audit-modal'], [data-testid*='shark-modal'], [role='dialog']"
                    )
                    if modal.count() == 0 or not modal.first.is_visible():
                        runtime_notes.append("Act5: Clicking 'Shark & PhD Audit' button did not open audit modal")
                    else:
                        modal_text = (modal.first.inner_text() or "").lower()
                        if "p0" not in modal_text and "audit" not in modal_text and "remediation" not in modal_text:
                            runtime_notes.append("Act5: Shark & PhD Audit modal missing P0/P1 remediation summary")
                        close_btn = _find_visible_control(
                            page,
                            [
                                "[data-testid='shark-audit-modal'] button[aria-label*='Close' i]",
                                "[data-testid*='audit-modal-close']",
                                "[data-testid*='close-audit']",
                                "[role='dialog'] button[aria-label*='close' i]",
                            ],
                            ["done", "close", "dismiss"],
                        )
                        if close_btn is not None:
                            close_btn.click(force=True)
                            page.wait_for_timeout(300)
                        else:
                            page.keyboard.press("Escape")
                            page.wait_for_timeout(300)
                except Exception as exc:
                    runtime_notes.append(f"Act5: Error exercising Shark & PhD Audit modal: {exc}")

            # Verify Script (.md) viewer drawer loads active scene Markdown cleanly
            try:
                page.evaluate("() => window.__HEXCELL_DIRECTOR__?.setScriptDrawerOpen?.(true)")
                page.wait_for_timeout(600)
                script_drawer = page.locator("[data-testid='scene-script-drawer']")
                if script_drawer.count() == 0 or not script_drawer.first.is_visible():
                    runtime_notes.append("Act5: SceneScriptDrawer did not open")
                else:
                    s_text = (script_drawer.first.inner_text() or "").lower()
                    if "beat" not in s_text or "sync_scenes.sh" not in s_text:
                        runtime_notes.append("Act5: SceneScriptDrawer missing beat or sync_scenes.sh content")
                    close_s = page.locator("[data-testid='scene-script-close-btn']")
                    if close_s.count() > 0:
                        close_s.first.click(force=True)
                    else:
                        page.keyboard.press("Escape")
                    page.wait_for_timeout(250)
            except Exception as exc:
                runtime_notes.append(f"Act5: Error exercising SceneScriptDrawer: {exc}")

            # Verify Modular Room Builder stepper (Basement / Ground Floor / Second Floor)
            room_ctrl = _find_visible_control(
                page,
                [
                    "[data-testid='room-build-stepper'] button",
                    "[data-testid='room-step-ground']",
                    "[data-testid*='room-stage']",
                    "[data-testid*='room-build']",
                    "[data-testid*='modular-room']",
                ],
                ["ground floor", "second floor", "all 3 rooms", "basement"],
            )
            if room_ctrl is None:
                runtime_notes.append("Act5: Modular Room Builder stepper controls not found")

            # Verify Tab 1 (Shelter SKU A) and Tab 2 (3-Level Outpost A+B) in simulator
            shelter_tab = _find_visible_control(
                page,
                ["[data-testid='tab-shelter-simulator']"],
                ["shelter", "sku a"],
            )
            if shelter_tab is None:
                runtime_notes.append("Act5: Tab 1 'Shelter (SKU A)' not found in simulator")

            outpost_tab = _find_visible_control(
                page,
                [
                    "[data-testid='tab-outpost-simulator']",
                    "[data-testid='tab-home-simulator']",
                    "[data-testid*='outpost']",
                ],
                ["3-level outpost", "outpost", "a+b", "thermal room"],
            )
            if outpost_tab is None:
                runtime_notes.append("Act5: Tab 2 '3-Level Outpost (A+B)' not found in simulator")
            else:
                try:
                    outpost_tab.click(force=True)
                    page.wait_for_timeout(300)
                except Exception:
                    pass

            # First verify Winter mode -> Damper OPEN
            page.evaluate(
                """() => {
                    if (window.__HEXCELL_DIRECTOR__) {
                        window.__HEXCELL_DIRECTOR__.setOverride({
                            mode: 'basement_thermal_hvac',
                            season_mode: 'winter_heat',
                            dhw_demand_active: false,
                            thermal_room_xray: true,
                            room_build_stage: 'all',
                            home_swap_offset: 0.0,
                            hotswap_lift: 0.0,
                            explode: 0.0,
                            cutaway: 0.0,
                        });
                    }
                }"""
            )
            page.wait_for_timeout(500)
            winter_panel_text = (
                page.evaluate(
                    "() => document.querySelector('[data-testid=\"scale-calculator-overlay\"]')?.innerText || ''"
                )
                or ""
            )
            if not re.search(r"damper[\s\S]{0,45}\bopen\b|\bopen\b[\s\S]{0,45}damper", winter_panel_text, re.IGNORECASE):
                runtime_notes.append("Act5: Winter Floor Damper badge did not show OPEN in winter_heat mode")

            # Switch to Summer + DHW Active + X-Ray + Diverter
            summer_btn = page.locator("[data-testid='season-mode-summer']")
            if summer_btn.count() > 0 and summer_btn.first.is_visible():
                summer_btn.first.click(force=True)
                page.wait_for_timeout(300)

            dhw_btn = _find_visible_control(
                page,
                ["[data-testid*='dhw-demand']", "[data-testid*='water-heater']", "[data-testid*='dhw-toggle']"],
                ["water heater", "dhw", "hot water", "140"],
            )
            if dhw_btn is None:
                runtime_notes.append("Act5: On-Demand Water Heater (DHW) toggle not found in simulator")
            else:
                try:
                    dhw_btn.click(force=True)
                    page.wait_for_timeout(250)
                except Exception as exc:
                    runtime_notes.append(f"Act5: Failed clicking DHW toggle: {exc}")

            xray_btn = _find_visible_control(
                page,
                ["[data-testid*='thermal-room-xray']", "[data-testid*='partition-xray']", "[data-testid*='xray']"],
                ["x-ray", "xray", "partition"],
            )
            if xray_btn is None:
                runtime_notes.append("Act5: Thermal Room Partition X-Ray toggle not found in simulator")

            fnd5, clk5 = _try_click_diverter(page)
            diverter_found = diverter_found or fnd5
            diverter_clicked = diverter_clicked or clk5

            # Final Act 5 visual state: Basement Thermal Room + Modular Rooms + Summer + DHW Active + X-Ray ON
            page.evaluate(
                """() => {
                    if (window.__HEXCELL_DIRECTOR__) {
                        window.__HEXCELL_DIRECTOR__.setOverride({
                            mode: 'basement_thermal_hvac',
                            season_mode: 'summer_cool',
                            diverter_mode: 'cool_floor_blocks',
                            dhw_demand_active: true,
                            thermal_room_xray: true,
                            room_build_stage: 'all',
                            home_swap_offset: 0.0,
                            hotswap_lift: 0.0,
                            explode: 0.0,
                            cutaway: 0.0,
                        });
                    }
                    const el = document.querySelector('[data-testid="scale-calculator-overlay"]');
                    if (el) el.scrollTop = 0;
                }"""
            )
            page.wait_for_timeout(2200)

            summer_panel_text = (
                page.evaluate(
                    "() => document.querySelector('[data-testid=\"scale-calculator-overlay\"]')?.innerText || ''"
                )
                or ""
            )
            if not re.search(
                r"winter\s+floor\s+damper[\s\S]{0,45}sealed|damper[\s\S]{0,35}sealed",
                summer_panel_text,
                re.IGNORECASE,
            ):
                runtime_notes.append("Act5: 'Winter Floor Damper: SEALED' badge not found in Summer Mode simulator")

            # Verify V4 honest two-stage thermal telemetry (vault 909W/568W AND house leak 77W)
            full_act5_text = page.evaluate("() => document.body ? (document.body.innerText || '') : ''") or ""
            if not (re.search(r"\b(?:909|568)\s*w\b", full_act5_text, re.IGNORECASE) and re.search(r"\b77(?:\.0)?\s*w\b", full_act5_text, re.IGNORECASE)):
                runtime_notes.append(
                    "Act5: Honest V4 two-stage thermal figures (909 W / 568 W vault self-discharge AND 77 W habitable leak) not both displayed"
                )

            act5_errs = page.evaluate(panel_audit_js, "[data-testid='scale-calculator-overlay']")
            if act5_errs:
                runtime_notes.extend([f"Act5: {e}" for e in act5_errs])
            _audit_dom_labels(page, "Act5")

            shot4 = screenshots_dir / "webapp_v4_modular_rooms.png"
            page.screenshot(path=str(shot4), full_page=False, animations="disabled", timeout=90_000)
            saved_files.append(shot4)

            browser.close()
    except Exception as exc:
        return False, f"Playwright runtime exception: {exc}", [str(exc)], saved_files

    missing_ui_floors = [lbl for lbl in REQUIRED_FLOOR_LABELS if lbl not in seen_floor_labels]
    if missing_ui_floors:
        runtime_notes.append(f"Missing required V4 floor labels in rendered UI: {missing_ui_floors}")
    if forbidden_dom_hits:
        runtime_notes.append(
            "Forbidden V3 label/claim rendered in UI: " + " | ".join(forbidden_dom_hits[:6])
        )
    if not diverter_found or not diverter_clicked:
        runtime_notes.append(
            f"Plumber Airflow Diverter toggle not found or not interactive (found={diverter_found}, clicked={diverter_clicked})"
        )

    # Validate all 4 captured PNGs are non-blank and exact 1280x720
    img_errs: list[str] = []
    for sp in saved_files:
        ok, msg, stats = inspect_png_image(sp)
        if not ok:
            img_errs.append(msg)
        elif stats.get("width") != 1280 or stats.get("height") != 720:
            img_errs.append(f"{sp.name}: expected 1280x720, got {stats.get('width')}x{stats.get('height')}")

    runtime_errs = []
    if runtime_notes:
        runtime_errs.append("; ".join(runtime_notes))
    if page_errors:
        runtime_errs.append(f"{len(page_errors)} pageerror(s): {page_errors[:3]}")
    if console_errors:
        runtime_errs.append(f"{len(console_errors)} console error(s): {console_errors[:3]}")
    if failed_requests:
        runtime_errs.append(f"{len(failed_requests)} failed HTTP request(s): {failed_requests[:5]}")
    if img_errs:
        runtime_errs.append("Screenshot validation failed: " + "; ".join(img_errs))

    if runtime_errs:
        return False, " | ".join(runtime_errs), runtime_errs, saved_files
    return (
        True,
        "Captured 4 verified 1280x720 V4 screenshots (Factory Press/Pre-Charge, Universal Rail/Semi/Pickup, "
        "4 Block Types & Built-In Outlets, Modular Rooms + R-42 Thermal Room + Shark/PhD Audit button) with "
        "0 console/page/HTTP errors, opaque HUD (alpha>=0.65), single-row header & 6-pill Q&A bar, 0 overlap, "
        "exact Basement / Ground Floor / Second Floor labels, and 0 forbidden V3 claims",
        [],
        saved_files,
    )


def verify_webapp(root: Path, screenshots_dir: Path, require_screenshots: bool = False) -> StageReport:
    report = StageReport(stage="webapp")
    app_dir = root / "pitch-studio"
    bun = str(BUN_BIN) if BUN_BIN.exists() else "bun"

    # 0a. Root LICENSE check (V4 Remediation Spec §1.2)
    license_path = root / "LICENSE"
    if not license_path.exists():
        report.add("repo_license", False, f"Missing repo root LICENSE file at {license_path}")
    else:
        lic_text = license_path.read_text(encoding="utf-8", errors="replace").strip()
        lic_lower = lic_text.lower()
        lic_warns = []
        if len(lic_text) < 200:
            report.add("repo_license", False, f"LICENSE file unexpectedly short ({len(lic_text)} chars)")
        else:
            if not any(kw in lic_lower for kw in ("proprietary", "patent", "trade secret", "cartridge")):
                lic_warns.append("LICENSE does not explicitly note proprietary cartridge/connector/process IP boundary")
            report.add(
                "repo_license",
                True,
                f"Root LICENSE present ({len(lic_text)} chars)",
                warnings=lic_warns,
            )

    # 0b. V4 config/tile_metrics.json schema & zero duplicate keys check
    metrics_path = root / "config" / "tile_metrics.json"
    if not metrics_path.exists():
        report.add("tile_metrics_v4_schema", False, f"Missing {metrics_path}")
    else:
        try:
            tm, tm_dupes = load_json_detect_dupes(metrics_path)
            tm_errs: list[str] = []
            if tm_dupes:
                tm_errs.append(f"Duplicate JSON keys in tile_metrics.json: {tm_dupes}")
            for req_sec in ("factory_manufacturing", "universal_logistics", "block_catalog", "home_3level"):
                if req_sec not in tm:
                    tm_errs.append(f"Missing V4 section '{req_sec}' in tile_metrics.json")
            h3 = tm.get("home_3level", {}) if isinstance(tm, dict) else {}
            lvl_names = h3.get("level_names")
            if lvl_names != REQUIRED_FLOOR_LABELS:
                tm_errs.append(f"home_3level.level_names={lvl_names!r} != {REQUIRED_FLOOR_LABELS!r}")
            cs = h3.get("charging_sources", {}) if isinstance(h3, dict) else {}
            pv_kw = cs.get("solar_pv_kw", h3.get("solar_pv_kw"))
            if not isinstance(pv_kw, (int, float)) or pv_kw > 4.5 or pv_kw <= 0:
                tm_errs.append(f"home_3level.charging_sources.solar_pv_kw={pv_kw!r} (V4 rooftop limit is 4.0 kW)")
            flue_z = cs.get("pellet_flue_z_max_mm")
            if isinstance(flue_z, (int, float)) and flue_z < 6300:
                tm_errs.append(f"pellet_flue_z_max_mm={flue_z} < 6300 mm (NFPA 211 above-roof flue)")
            tr = h3.get("thermal_room", {}) if isinstance(h3, dict) else {}
            v_loss = tr.get("vault_standby_loss_w")
            h_leak = tr.get("habitable_zone_heat_leak_w")
            dhw_f = tr.get("dhw_setpoint_f")
            if not isinstance(v_loss, (int, float)) or v_loss < 500:
                tm_errs.append(f"thermal_room.vault_standby_loss_w={v_loss!r} (expected honest >= 500 W, e.g. 909 W)")
            if not isinstance(h_leak, (int, float)) or h_leak > 100 or h_leak <= 0:
                tm_errs.append(f"thermal_room.habitable_zone_heat_leak_w={h_leak!r} (expected 1..100 W, e.g. 77 W)")
            if dhw_f is not None and dhw_f != 140:
                tm_errs.append(f"thermal_room.dhw_setpoint_f={dhw_f!r} != 140")
            ul = tm.get("universal_logistics", {}) if isinstance(tm, dict) else {}
            max_pal = ul.get("max_pallet_gross_kg")
            if isinstance(max_pal, (int, float)) and max_pal > 750:
                tm_errs.append(f"universal_logistics.max_pallet_gross_kg={max_pal} > 750 kg half-ton pickup cap")
            report.add(
                "tile_metrics_v4_schema",
                not tm_errs,
                (
                    f"V4 tile_metrics.json valid (0 duplicate keys, levels={lvl_names}, "
                    f"pv={pv_kw} kW, vault={v_loss} W, house_leak={h_leak} W, dhw={dhw_f}F, max_pallet={max_pal} kg)"
                    if not tm_errs
                    else "; ".join(tm_errs)
                ),
            )
        except Exception as exc:
            report.add("tile_metrics_v4_schema", False, f"Failed parsing tile_metrics.json: {exc}")

    if not (app_dir / "package.json").exists():
        report.add("package.json", False, f"Missing {app_dir / 'package.json'}")
        return report

    # 1. bun run typecheck
    tc = run_cmd([bun, "run", "typecheck"], cwd=app_dir, timeout=900)
    report.add(
        "bun_typecheck",
        tc.returncode == 0,
        "typecheck passed (0 errors)" if tc.returncode == 0 else (tc.stderr or tc.stdout).strip()[-600:],
    )

    # 2. bun test
    bt = run_cmd([bun, "test"], cwd=app_dir, timeout=900)
    bt_out = (bt.stdout + "\n" + bt.stderr).strip()
    summary_lines = [ln for ln in bt_out.splitlines() if "pass" in ln.lower() or "fail" in ln.lower() or "ran " in ln.lower()]
    report.add(
        "bun_test",
        bt.returncode == 0,
        " | ".join(summary_lines[-3:]) if bt.returncode == 0 and summary_lines else bt_out[-600:],
    )

    # 3. bun run build
    bb = run_cmd([bun, "run", "build"], cwd=app_dir, timeout=900)
    dist_dir = app_dir / "dist"
    dist_exists = (dist_dir / "index.html").exists()
    dist_bytes = sum(p.stat().st_size for p in dist_dir.rglob("*") if p.is_file()) if dist_dir.exists() else 0
    report.metrics["dist_size_mb"] = round(dist_bytes / (1024 * 1024), 2)
    build_warns: list[str] = []
    if dist_exists:
        dist_html = (dist_dir / "index.html").read_text(encoding="utf-8", errors="replace")
        if re.search(r'(?:src|href)="/(?!/)', dist_html):
            build_warns.append("dist/index.html contains root-relative '/...' asset path (expected './...' for GitHub Pages)")
    report.add(
        "bun_build",
        bb.returncode == 0 and dist_exists,
        (
            f"Build succeeded (dist/ = {dist_bytes/(1024*1024):.2f} MiB)"
            if bb.returncode == 0 and dist_exists
            else (bb.stderr or bb.stdout).strip()[-600:]
        ),
        warnings=build_warns,
    )
    if bb.returncode != 0 or not dist_exists:
        return report

    # 4. Preview HTTP 200 & zero broken asset links across ALL 10 GLBs, V4 JSONs & .m4a clips
    port = _find_free_port()
    base_url = f"http://127.0.0.1:{port}"
    preview_proc = subprocess.Popen(
        [bun, "run", "preview", "--", "--host", "127.0.0.1", "--port", str(port), "--strictPort"],
        cwd=str(app_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        if not _wait_for_server(base_url, timeout_s=60.0):
            preview_proc.terminate()
            preview_proc.wait(timeout=5)
            preview_proc = subprocess.Popen(
                [bun, "x", "vite", "preview", "--host", "127.0.0.1", "--port", str(port), "--strictPort"],
                cwd=str(app_dir),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            if not _wait_for_server(base_url, timeout_s=60.0):
                report.add("preview_server", False, f"Preview server failed to respond on {base_url}")
                return report

        required_endpoints: list[tuple[str, str]] = [
            ("/", "html"),
            ("/data/story_script.json", "json"),
            ("/data/tile_metrics.json", "json"),
            ("/data/toolpath_3dcp.json", "json"),
            ("/scenes/index.json", "json"),
            ("/scenes/01_stop_printing_homes.md", "text"),
            ("/audio/audio_manifest.json", "json"),
            ("/audio/captions.vtt", "text"),
            ("/models/hex_tile_hero.glb", "glb"),
            ("/models/hex_tile_interdigitated.glb", "glb"),
            ("/models/printer_nozzle_head.glb", "glb"),
            ("/models/formwork_mold_kit.glb", "glb"),
            ("/models/curb_bms_tile.glb", "glb"),
            ("/models/shipping_pallet.glb", "glb"),
            ("/models/block_catalog_plug.glb", "glb"),
            ("/models/lego_home_3level.glb", "glb"),
            ("/models/factory_line.glb", "glb"),
            ("/models/universal_logistics.glb", "glb"),
        ]

        endpoint_errs: list[str] = []
        index_html = ""
        manifest_data: dict[str, Any] | None = None

        for path_str, kind in required_endpoints:
            code, body, _ = _http_get(base_url + path_str)
            if code != 200 or not body:
                endpoint_errs.append(f"{path_str} -> HTTP {code} ({len(body)} bytes)")
                continue
            if kind == "html":
                index_html = body.decode("utf-8", errors="replace")
            elif kind == "json":
                try:
                    parsed = json.loads(body.decode("utf-8"))
                    if path_str == "/audio/audio_manifest.json":
                        manifest_data = parsed
                    elif path_str == "/scenes/index.json":
                        if len(parsed.get("scenes", [])) < 6 or len(parsed.get("detours", [])) < 6:
                            endpoint_errs.append(
                                f"/scenes/index.json incomplete: scenes={len(parsed.get('scenes', []))}, detours={len(parsed.get('detours', []))}"
                            )
                    elif path_str == "/data/story_script.json":
                        ver = str(parsed.get("version", ""))
                        if not ver.startswith("4."):
                            endpoint_errs.append(
                                f"/data/story_script.json appears stale (version={ver!r}, expected '4.x')"
                            )
                        served_acts = [a.get("id") for a in parsed.get("acts", []) if isinstance(a, dict)]
                        if served_acts != EXPECTED_ACT_IDS:
                            endpoint_errs.append(
                                f"/data/story_script.json act order mismatch: {served_acts}"
                            )
                        served_detours = {
                            d.get("id") for d in parsed.get("detours", []) if isinstance(d, dict)
                        }
                        miss_d = [d for d in REQUIRED_DETOUR_IDS if d not in served_detours]
                        if miss_d:
                            endpoint_errs.append(
                                f"/data/story_script.json missing V4 detours: {miss_d}"
                            )
                    elif path_str == "/data/tile_metrics.json":
                        for req_k in ("factory_manufacturing", "universal_logistics", "block_catalog", "home_3level"):
                            if req_k not in parsed:
                                endpoint_errs.append(
                                    f"/data/tile_metrics.json appears stale (missing '{req_k}' section)"
                                )
                        if "thermal_room" not in parsed.get("home_3level", {}):
                            endpoint_errs.append(
                                "/data/tile_metrics.json missing 'home_3level.thermal_room'"
                            )
                except Exception as exc:
                    endpoint_errs.append(f"{path_str} -> invalid JSON: {exc}")
            elif kind == "glb":
                if body[:4] != b"glTF":
                    endpoint_errs.append(f"{path_str} -> invalid GLB magic {body[:4]!r}")

        parser = _AssetLinkParser()
        parser.feed(index_html)
        checked_links = 0
        for raw_url in set(parser.urls):
            resolved = urllib.parse.urljoin(base_url + "/", raw_url)
            code, body, _ = _http_get(resolved)
            checked_links += 1
            if code != 200 or not body:
                endpoint_errs.append(f"Broken index.html link {raw_url} -> HTTP {code}")

        clip_urls_checked = 0
        if manifest_data and isinstance(manifest_data.get("clips"), dict):
            for cid, centry in manifest_data["clips"].items():
                clip_url = centry.get("url") or centry.get("audio_url") or centry.get("path") or f"/audio/clips/{cid}.m4a"
                if not clip_url.startswith("/"):
                    clip_url = "/" + clip_url.lstrip("./")
                code, body, _ = _http_get(base_url + clip_url)
                clip_urls_checked += 1
                if code != 200 or len(body) < 256:
                    endpoint_errs.append(f"Broken audio clip {clip_url} -> HTTP {code} ({len(body)} B)")

        report.metrics["http_endpoints_checked"] = len(required_endpoints) + checked_links + clip_urls_checked
        report.add(
            "preview_http_assets",
            not endpoint_errs,
            (
                f"HTTP 200 verified for all {len(required_endpoints)} core endpoints (incl. all 10 GLBs & V4 JSONs), "
                f"{checked_links} index.html assets, and {clip_urls_checked} audio clips (0 broken links)"
                if not endpoint_errs
                else f"{len(endpoint_errs)} HTTP/asset failures: " + " | ".join(endpoint_errs[:8])
            ),
        )

        # 5. Playwright 1280x720 runtime & 4-screenshot verification
        pw_ok, pw_msg, _, saved = _capture_webapp_screenshots(base_url, screenshots_dir)
        if not pw_ok and "Playwright not installed" in pw_msg and not require_screenshots:
            report.add("playwright_runtime_screenshots", True, f"SKIPPED: {pw_msg}", warnings=[pw_msg])
        else:
            report.add("playwright_runtime_screenshots", pw_ok, pw_msg)
            report.metrics["webapp_screenshots"] = [str(p) for p in saved]
    finally:
        preview_proc.terminate()
        try:
            preview_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            preview_proc.kill()

    return report


# ---------------------------------------------------------------------------
# Stage 4: Reordered Linear 1080p MP4 Audit (V4)
# ---------------------------------------------------------------------------

def verify_mp4(root: Path) -> StageReport:
    report = StageReport(stage="mp4")
    mp4_path = root / "video" / "hexcell_pitch_1080p.mp4"
    qa_dir = root / "video" / "qa_frames"

    if not mp4_path.exists():
        report.add("mp4_exists", False, f"Missing {mp4_path}")
        return report

    fsize = mp4_path.stat().st_size
    if fsize < 100_000:
        report.add("mp4_exists", False, f"MP4 unusually small ({fsize} bytes)")
        return report

    try:
        probe = ffprobe_json(mp4_path)
    except Exception as exc:
        report.add("mp4_ffprobe", False, str(exc))
        return report

    streams = probe.get("streams", [])
    fmt = probe.get("format", {})
    vstreams = [s for s in streams if s.get("codec_type") == "video"]
    astreams = [s for s in streams if s.get("codec_type") == "audio"]

    errs: list[str] = []
    if not vstreams:
        errs.append("Missing video stream")
    if not astreams:
        errs.append("Missing audio stream")

    if vstreams and astreams:
        vs = vstreams[0]
        as_ = astreams[0]
        width = int(vs.get("width", 0))
        height = int(vs.get("height", 0))
        pix_fmt = vs.get("pix_fmt", "")
        vcodec = vs.get("codec_name", "")
        acodec = as_.get("codec_name", "")
        fps = parse_fraction(vs.get("avg_frame_rate") or vs.get("r_frame_rate"))
        v_dur = float(vs.get("duration") or fmt.get("duration") or 0.0)
        a_dur = float(as_.get("duration") or fmt.get("duration") or 0.0)
        v_br = int(vs.get("bit_rate") or fmt.get("bit_rate") or 0)
        a_br = int(as_.get("bit_rate") or 0)
        sync_delta = abs(v_dur - a_dur)

        if width != 1920 or height != 1080:
            errs.append(f"Resolution {width}x{height} != 1920x1080")
        if abs(fps - 30.0) > 0.15:
            errs.append(f"FPS {fps:.3f} != 30.0")
        if pix_fmt != "yuv420p":
            errs.append(f"pix_fmt {pix_fmt!r} != 'yuv420p'")
        if vcodec != "h264":
            errs.append(f"video codec {vcodec!r} != 'h264'")
        if acodec != "aac":
            errs.append(f"audio codec {acodec!r} != 'aac'")
        if v_br <= 0:
            errs.append("Video/container bitrate is zero")
        if a_br <= 0:
            errs.append("Audio bitrate is zero")
        if v_dur < 100.0:
            errs.append(f"Video duration {v_dur:.2f}s < 100s (too short for V4 6-act pitch)")
        if sync_delta > 0.25:
            errs.append(f"Audio/video duration mismatch {sync_delta:.3f}s > 0.25s (v={v_dur:.2f}s, a={a_dur:.2f}s)")

        report.metrics.update(
            {
                "mp4_size_mb": round(fsize / (1024 * 1024), 2),
                "resolution": f"{width}x{height}",
                "fps": round(fps, 3),
                "pix_fmt": pix_fmt,
                "video_codec": vcodec,
                "audio_codec": acodec,
                "video_duration_s": round(v_dur, 3),
                "audio_duration_s": round(a_dur, 3),
                "av_sync_delta_s": round(sync_delta, 4),
                "video_bitrate_kbps": round(v_br / 1000, 1),
                "audio_bitrate_kbps": round(a_br / 1000, 1),
            }
        )
        detail = (
            f"{width}x{height} @ {fps:.2f} fps, {vcodec}/{pix_fmt}, {acodec}, "
            f"v={v_dur:.2f}s a={a_dur:.2f}s (Δ={sync_delta:.3f}s), "
            f"v_br={v_br/1000:.0f} kbps, a_br={a_br/1000:.0f} kbps, {fsize/(1024*1024):.2f} MiB"
        )
    else:
        detail = "; ".join(errs)

    report.add("mp4_streams_and_sync", not errs, detail if not errs else "; ".join(errs))

    # Loudness audit on MP4 audio track
    mp4_loud = analyze_audio_loudness(mp4_path)
    lufs = mp4_loud["lufs"]
    l_ok = lufs is not None and (-18.0 <= lufs <= -14.0)
    report.metrics["mp4_lufs"] = lufs
    report.add(
        "mp4_audio_loudness",
        l_ok,
        f"MP4 integrated loudness = {lufs} LUFS, TP={mp4_loud['true_peak_dbfs']} dBFS (target -16 +- 2.0 LUFS)",
    )

    # Check for extended black runs (>= 1.5s) via blackdetect
    bd = run_cmd(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(mp4_path),
            "-vf",
            "blackdetect=d=1.5:pix_th=0.05",
            "-an",
            "-f",
            "null",
            "-",
        ],
        timeout=360,
    )
    black_hits = re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)", bd.stderr)
    report.add(
        "mp4_no_black_runs",
        len(black_hits) == 0,
        (
            "Zero extended black runs (>= 1.5s) detected"
            if not black_hits
            else f"Detected {len(black_hits)} black run(s): {black_hits[:5]}"
        ),
    )

    # Freshness & narration sync check across V4 audio + all 4 key V4 GLBs
    fresh_errs: list[str] = []
    mp4_mtime = mp4_path.stat().st_mtime
    master_wav = root / "pitch-studio" / "public" / "audio" / "master_narration.wav"
    models_dir = root / "pitch-studio" / "public" / "models"

    if master_wav.exists():
        try:
            mw_probe = ffprobe_json(master_wav)
            mw_dur = float(mw_probe.get("format", {}).get("duration", 0.0))
            v_dur_m = float(report.metrics.get("video_duration_s", 0.0))
            if mw_dur > 0 and v_dur_m > 0 and abs(v_dur_m - mw_dur) > 3.0:
                fresh_errs.append(
                    f"MP4 duration {v_dur_m:.2f}s diverges from master_narration.wav {mw_dur:.2f}s (> 3.0s)"
                )
        except Exception as exc:
            fresh_errs.append(f"Could not probe master_narration.wav for sync check: {exc}")
        if mp4_mtime + 5.0 < master_wav.stat().st_mtime:
            fresh_errs.append("hexcell_pitch_1080p.mp4 is older than refreshed V4 master_narration.wav")

    for glb_name in KEY_V4_GLBS:
        gpath = models_dir / glb_name
        if not gpath.exists():
            fresh_errs.append(f"Missing V4 asset {glb_name}")
        elif mp4_mtime + 5.0 < gpath.stat().st_mtime:
            fresh_errs.append(f"hexcell_pitch_1080p.mp4 is older than V4 {glb_name}")

    report.add(
        "mp4_freshness_and_narration_sync",
        not fresh_errs,
        (
            "MP4 matches V4 master narration duration and post-dates refreshed audio & all 4 key V4 GLBs "
            "(factory_line, universal_logistics, block_catalog_plug, lego_home_3level)"
            if not fresh_errs
            else "; ".join(fresh_errs)
        ),
    )

    # QA frames verification
    qa_frames = sorted(qa_dir.glob("act*.png")) if qa_dir.exists() else []
    qa_errs: list[str] = []
    expected_qa_names = [f"act{i}.png" for i in range(1, 7)]
    present_qa_names = {p.name for p in qa_frames}
    missing_qa = [n for n in expected_qa_names if n not in present_qa_names]
    if missing_qa:
        qa_errs.append(f"Missing QA frames in {qa_dir}: {missing_qa}")

    for qf in qa_frames:
        ok, msg, stats = inspect_png_image(qf)
        if not ok:
            qa_errs.append(msg)
        elif stats.get("width") != 1920 or stats.get("height") != 1080:
            qa_errs.append(f"{qf.name}: expected 1920x1080, got {stats.get('width')}x{stats.get('height')}")
        if master_wav.exists() and qf.stat().st_mtime + 5.0 < master_wav.stat().st_mtime:
            qa_errs.append(f"{qf.name} is older than V4 master_narration.wav (stale pre-V4 frame)")
        for glb_name in KEY_V4_GLBS:
            gpath = models_dir / glb_name
            if gpath.exists() and qf.stat().st_mtime + 5.0 < gpath.stat().st_mtime:
                qa_errs.append(f"{qf.name} is older than V4 {glb_name} (stale pre-V4 frame)")
                break

    report.metrics["qa_frames"] = [str(p) for p in qa_frames]
    report.add(
        "mp4_qa_frames",
        not qa_errs,
        (
            f"All {len(qa_frames)} refreshed V4 QA frames (act1..act6) valid 1920x1080 non-blank PNGs"
            if not qa_errs
            else "; ".join(qa_errs)
        ),
    )

    return report


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def print_report(reports: list[StageReport], json_out: bool = False) -> bool:
    all_ok = all(r.ok for r in reports)
    if json_out:
        payload = {
            "passed": all_ok,
            "stages": [
                {
                    "stage": r.stage,
                    "passed": r.ok,
                    "metrics": r.metrics,
                    "checks": [
                        {
                            "name": c.name,
                            "passed": c.passed,
                            "detail": c.detail,
                            "warnings": c.warnings,
                        }
                        for c in r.checks
                    ],
                }
                for r in reports
            ],
        }
        print(json.dumps(payload, indent=2))
        return all_ok

    for r in reports:
        status = "PASS" if r.ok else "FAIL"
        print(f"\n=== [{status}] STAGE: {r.stage.upper()} ===")
        for c in r.checks:
            mark = "PASS" if c.passed else "FAIL"
            print(f"  [{mark}] {c.name}: {c.detail}")
            for w in c.warnings:
                print(f"         WARN: {w}")

    print(f"\nOVERALL: {'ALL CHECKS PASSED' if all_ok else 'VERIFICATION FAILED'}")
    return all_ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="HexCell V4 Neon End-to-End Verification Suite")
    ap.add_argument(
        "--stage",
        choices=["all", "audio", "glb", "webapp", "mp4"],
        default="all",
        help="Verification stage to run (default: all)",
    )
    ap.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Path to hexcell-structural-battery repository root",
    )
    ap.add_argument(
        "--screenshots-dir",
        type=Path,
        default=None,
        help="Output directory for Playwright webapp screenshots",
    )
    ap.add_argument(
        "--require-screenshots",
        action="store_true",
        help="Fail webapp stage if Playwright is unavailable",
    )
    ap.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON report",
    )
    args = ap.parse_args(argv)

    root = args.root.resolve()
    screenshots_dir = (
        args.screenshots_dir.resolve()
        if args.screenshots_dir
        else root / "pitch-studio" / "tests" / ".e2e_screenshots"
    )

    stages = ["audio", "glb", "webapp", "mp4"] if args.stage == "all" else [args.stage]
    reports: list[StageReport] = []

    for st in stages:
        if st == "audio":
            reports.append(verify_audio(root))
        elif st == "glb":
            reports.append(verify_glb(root))
        elif st == "webapp":
            reports.append(verify_webapp(root, screenshots_dir, require_screenshots=args.require_screenshots))
        elif st == "mp4":
            reports.append(verify_mp4(root))

    all_ok = print_report(reports, json_out=args.json)
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
