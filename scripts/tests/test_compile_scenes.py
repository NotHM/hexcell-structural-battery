"""Unit tests for lossless Markdown <-> JSON scene compilation (`scripts/compile_scenes.py`)."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import compile_scenes  # noqa: E402


def test_live_repo_scenes_check_passes() -> None:
    rc = compile_scenes.main(
        [
            "--scenes-dir",
            str(REPO_ROOT / "scenes"),
            "--json-path",
            str(REPO_ROOT / "config" / "story_script.json"),
            "--check",
        ]
    )
    assert rc == 0


def test_lossless_round_trip_matches_story_script_json() -> None:
    original = json.loads((REPO_ROOT / "config" / "story_script.json").read_text(encoding="utf-8"))
    compiled, index_data, warnings = compile_scenes.compile_scenes_to_dict(
        REPO_ROOT / "scenes", strict=True
    )
    assert warnings == []
    assert compiled == original
    assert len(index_data["scenes"]) == 6
    assert len(index_data["detours"]) == 6
    assert len(index_data["reactions"]) == 3


def test_strip_comments_blockquotes_and_inline_markdown(tmp_path: Path) -> None:
    scenes_dir = tmp_path / "scenes"
    shutil.copytree(REPO_ROOT / "scenes", scenes_dir)

    scene_file = scenes_dir / "01_stop_printing_homes.md"
    raw = scene_file.read_text(encoding="utf-8")
    updated = raw.replace(
        "Remote outposts burn costly diesel, lithium containers catch fire, and wildfires wipe out fragile sheds.",
        "> Director note: pause slightly before wildfire line.\n"
        "<!-- hidden editor comment -->\n"
        "Remote outposts burn **costly** diesel, *lithium* containers catch fire, and `wildfires` wipe out fragile 40 kWh_e sheds.",
    )
    assert updated != raw
    scene_file.write_text(updated, encoding="utf-8")

    compiled, _, warnings = compile_scenes.compile_scenes_to_dict(scenes_dir, strict=True)
    assert warnings == []
    text = compiled["acts"][0]["beats"][0]["text"]
    assert "Director note" not in text
    assert "hidden editor" not in text
    assert "**" not in text and "*" not in text and "`" not in text
    assert "40 kWh_e" in text
    assert "Remote outposts burn costly diesel, lithium containers catch fire, and wildfires wipe out fragile 40 kWh_e sheds." == text


def test_zero_boilerplate_new_beat_and_reorder(tmp_path: Path) -> None:
    scenes_dir = tmp_path / "scenes"
    shutil.copytree(REPO_ROOT / "scenes", scenes_dir)

    # Append a brand-new beat with NO id and NO <!-- stage: ... --> comment
    scene_file = scenes_dir / "01_stop_printing_homes.md"
    scene_file.write_text(
        scene_file.read_text(encoding="utf-8")
        + "\n## Beat — @engineer (speed: 1.05)\n\n"
        "Every palletized block drops straight into production without a site gantry.\n",
        encoding="utf-8",
    )

    # Swap filenames 02_* <-> 03_* to verify numeric prefix dictates order
    f2 = scenes_dir / "02_factory_stack_charge.md"
    f3 = scenes_dir / "03_universal_logistics.md"
    f2.rename(scenes_dir / "03_factory_stack_charge.md")
    f3.rename(scenes_dir / "02_universal_logistics.md")

    compiled, index_data, _ = compile_scenes.compile_scenes_to_dict(scenes_dir, strict=False)
    acts = compiled["acts"]
    assert acts[1]["id"] == "act3_universal_logistics"
    assert acts[2]["id"] == "act2_factory_stack_charge"
    assert index_data["scenes"][1]["id"] == "act3_universal_logistics"

    act1_beats = acts[0]["beats"]
    assert len(act1_beats) == 4
    new_beat = act1_beats[-1]
    prev_beat = act1_beats[-2]
    assert new_beat["id"] == "act1_b4"
    assert new_beat["speaker"] == "engineer"
    assert new_beat["speed"] == pytest.approx(1.05)
    assert new_beat["camera"] == prev_beat["camera"]
    assert new_beat["scene_state"] == prev_beat["scene_state"]


def test_stale_cue_warns_and_skips_by_default_and_fails_strict(tmp_path: Path) -> None:
    scenes_dir = tmp_path / "scenes"
    shutil.copytree(REPO_ROOT / "scenes", scenes_dir)

    scene_file = scenes_dir / "01_stop_printing_homes.md"
    raw = scene_file.read_text(encoding="utf-8")
    updated = raw.replace("costly diesel", "pricey generator fuel")
    assert updated != raw
    scene_file.write_text(updated, encoding="utf-8")

    # Default mode: warn with file:line and drop stale trigger
    compiled, _, warnings = compile_scenes.compile_scenes_to_dict(scenes_dir, strict=False)
    assert len(warnings) == 1
    assert "scenes/01_stop_printing_homes.md:" in warnings[0]
    assert "diesel" in warnings[0]
    triggers = compiled["acts"][0]["beats"][0]["word_triggers"]
    assert all(t["word"] != "diesel" for t in triggers)

    # Strict mode: fail with SceneCompileError
    with pytest.raises(compile_scenes.SceneCompileError, match="diesel"):
        compile_scenes.compile_scenes_to_dict(scenes_dir, strict=True)
