#!/usr/bin/env python3
"""HexCell V3 Linear 1080p 30 fps Broadcast Pitch Film Exporter (Blender 5.3 EEVEE + Pillow HUD + FFmpeg).

Reads the single-source-of-truth assets:
  - config/story_script.json (v3.0.0)
  - config/tile_metrics.json (v3 block_catalog + home_3level.thermal_room)
  - config/toolpath_3dcp.json
  - pitch-studio/public/audio/audio_manifest.json
  - pitch-studio/public/audio/master_narration.wav
  - pitch-studio/blender/hexcell_scenes.blend

Renders the V3 6-act 1920x1080 30 fps studio-lit EEVEE (AgX) documentary film:
  - Act 1: Factory-printed HexCell LEGO shipping pallet -> glowing 7-tile array
           ("NO ON-SITE GANTRY · PICKUP & SEMI READY")
  - Act 2: Standardized 4-Type Plug-Together Block Catalog (`block_catalog_plug`) —
           Floor/Roof, Structural Wall + Built-In 120V/USB-C Outlet Wall, Single Door
           Frame, and Double Door Frame snapping together with glowing blind-mate AC/DC
           power buses bridging over door lintels to light up the Built-In Wall Outlet
  - Act 3: Live factory 3DCP + continuous CF co-extrusion -> standardized shipping pallet
  - Act 4: Dramatic orbit of 3-Level Stacked LEGO Home (Basement / First Floor / Second Floor)
           with First Floor Type 4 Double Door, Second Floor Type 3 Single Door, interior
           Built-In Outlet Wall Blocks, spinning wind rotor, and First Floor block swap-out
  - Act 5: Camera pushes into the Partitioned Insulated Basement Thermal Room (R-42
           partition wall + Type 3 insulated door separating cool Main Basement from the
           1,200 °C Carbon Battery, 80-gal Indirect Water Heater, and 15 kW 91% Pellet
           Burner), visually gating Winter-Only Floor Damper (SEALED in Summer) vs.
           Year-Round On-Demand 80-gal Water Heater loop
  - Act 6: Hero architectural dusk/studio showcase of the glowing 3-Level LEGO Home +
           Shipping Pallet + DIY Formwork Mold plinth & Open-Source 4-Block Standard CTA

Mixes `master_narration.wav` + subtle ducked procedural ambient bed mastered to -16 LUFS,
encodes `video/hexcell_pitch_1080p.mp4` (H.264 yuv420p bt709 CRF 18 +faststart), and saves
6 act QA stills (`video/qa_frames/act1.png..act6.png`).

Usage:
  uv run --python 3.12 --with pillow --with numpy --with scipy \
      python pitch-studio/pipeline/render_linear_mp4.py [--qa-only | --verify]
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import wave
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = REPO_ROOT / "config"
AUDIO_DIR = REPO_ROOT / "pitch-studio" / "public" / "audio"
BLEND_PATH = REPO_ROOT / "pitch-studio" / "blender" / "hexcell_scenes.blend"
VIDEO_DIR = REPO_ROOT / "video"
QA_FRAMES_DIR = VIDEO_DIR / "qa_frames"
OUT_MP4 = VIDEO_DIR / "hexcell_pitch_1080p.mp4"
BLENDER_BIN = Path("/Applications/Blender.app/Contents/MacOS/Blender")

W, H = 1920, 1080
OUT_FPS = 30

# Okabe-Ito colorblind-safe documentary HUD palette
OI_CYAN = (86, 180, 233)     # #56B4E9 — cooling loop / negative busbar / info accent
OI_AMBER = (230, 159, 0)     # #E69F00 — positive busbar / highlight / hot air / CF tow
OI_GREEN = (0, 158, 115)     # #009E73 — healthy / fireproof / BMS OK / structural shell
OI_CORAL = (213, 94, 0)      # #D55E00 — carbon thermal ember / swap-out / skeptic
OI_GOLD = (240, 228, 66)     # #F0E442 — high-contrast telemetry highlight
OI_INK = (8, 14, 24)
OI_WHITE = (246, 250, 255)
OI_MUTED = (182, 198, 218)


# ---------------------------------------------------------------------------
# Shared Timeline & Config Loader
# ---------------------------------------------------------------------------

def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def load_json_safe(path: Path, default: Any) -> Any:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def probe_wav_duration(wav_path: Path) -> float:
    if not wav_path.is_file():
        return 0.0
    try:
        with wave.open(str(wav_path), "rb") as wf:
            return wf.getnframes() / float(max(1, wf.getframerate()))
    except Exception:
        out = subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(wav_path),
            ],
            text=True,
        ).strip()
        return float(out)


def _as_float(val: Any, default: float) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _as_int(val: Any, default: int) -> int:
    try:
        return int(round(float(val)))
    except (TypeError, ValueError):
        return default


def build_timeline_model() -> dict[str, Any]:
    """Unify story_script.json, audio_manifest.json, tile_metrics.json, and toolpath_3dcp.json."""
    script = load_json_safe(CONFIG_DIR / "story_script.json", {})
    metrics = load_json_safe(CONFIG_DIR / "tile_metrics.json", {})
    toolpath = load_json_safe(CONFIG_DIR / "toolpath_3dcp.json", {})
    manifest = load_json_safe(AUDIO_DIR / "audio_manifest.json", {})
    master_wav = AUDIO_DIR / "master_narration.wav"

    script_acts = script.get("acts", [])
    script_act_by_id: dict[str, dict[str, Any]] = {}
    script_beat_by_id: dict[str, dict[str, Any]] = {}
    for a in script_acts:
        aid = a.get("id", "")
        script_act_by_id[aid] = a
        for b in a.get("beats", []):
            script_beat_by_id[b.get("id", "")] = b

    raw_clips = manifest.get("clips", {})
    clips_by_id: dict[str, dict[str, Any]] = {}
    if isinstance(raw_clips, dict):
        for k, v in raw_clips.items():
            rec = dict(v)
            rec.setdefault("id", k)
            clips_by_id[k] = rec
    elif isinstance(raw_clips, list):
        for v in raw_clips:
            if isinstance(v, dict) and "id" in v:
                clips_by_id[v["id"]] = dict(v)

    wav_dur = probe_wav_duration(master_wav)
    manifest_dur = float(manifest.get("total_duration_s", 0.0) or 0.0)
    total_dur = wav_dur if wav_dur > 1.0 else (manifest_dur if manifest_dur > 1.0 else 165.0)

    canonical_acts = [
        ("act1_hook", "Stop 3D-Printing Whole Buildings"),
        ("act2_four_types", "Four Standardized Block Types & Plug-Together Wiring"),
        ("act3_printing", "Factory 3DCP + Pickup-Truck Logistics"),
        ("act4_lego_home", "Stack Like LEGOs: Basement, First & Second Floor"),
        ("act5_thermal_room", "Insulated Basement Thermal Room: Winter Floors, Hot Water & Pellet"),
        ("act6_pitch_cta", "Standardize Four Blocks, Upgrade Every Building & Bunker"),
    ]

    manifest_acts = manifest.get("acts", [])
    acts_out: list[dict[str, Any]] = []
    beats_out: list[dict[str, Any]] = []

    if manifest_acts and len(manifest_acts) >= 6:
        for idx, ma in enumerate(manifest_acts[:6]):
            aid = ma.get("id") or canonical_acts[idx][0]
            sa = script_act_by_id.get(aid, {})
            title = ma.get("title") or sa.get("title") or canonical_acts[idx][1]
            start_s = float(ma.get("start_s", 0.0))
            end_s = float(ma.get("end_s", start_s + float(ma.get("duration_s", 27.0))))
            acts_out.append({
                "index": idx,
                "id": aid,
                "title": title,
                "start_s": start_s,
                "end_s": end_s,
            })

            act_beat_ids: list[str] = []
            if isinstance(ma.get("beats"), list):
                for item in ma["beats"]:
                    if isinstance(item, str):
                        act_beat_ids.append(item)
                    elif isinstance(item, dict) and item.get("id"):
                        act_beat_ids.append(item["id"])
                        clips_by_id.setdefault(item["id"], dict(item))
            elif isinstance(ma.get("beat_ids"), list):
                act_beat_ids = list(ma["beat_ids"])
            else:
                act_beat_ids = [b.get("id", "") for b in sa.get("beats", []) if b.get("id")]

            cur_t = start_s
            for bid in act_beat_ids:
                c = clips_by_id.get(bid, {})
                sb = script_beat_by_id.get(bid, {})
                b_start = float(c.get("start_s", c.get("offset_s", c.get("timeline_start_s", cur_t))))
                b_dur = float(c.get("duration_s", 5.0))
                b_end = float(c.get("end_s", c.get("timeline_end_s", b_start + b_dur)))
                cur_t = b_end + 0.25
                beats_out.append({
                    "id": bid,
                    "act_index": idx,
                    "act_id": aid,
                    "speaker": c.get("speaker") or sb.get("speaker") or "narrator",
                    "text": c.get("text") or sb.get("text") or "",
                    "start_s": b_start,
                    "end_s": b_end,
                    "duration_s": max(0.2, b_end - b_start),
                    "word_timings": c.get("word_timings") or [],
                    "rms_envelope": c.get("rms_envelope") or [],
                    "scene_state": sb.get("scene_state") or {},
                })
    else:
        hints = [float(a.get("duration_hint_s", 27.0)) for a in script_acts[:6]]
        while len(hints) < 6:
            hints.append(27.0)
        scale = total_dur / max(1.0, sum(hints))
        t_cur = 0.0
        for idx in range(6):
            aid = script_acts[idx]["id"] if idx < len(script_acts) else canonical_acts[idx][0]
            title = script_acts[idx].get("title", canonical_acts[idx][1]) if idx < len(script_acts) else canonical_acts[idx][1]
            dur = hints[idx] * scale
            acts_out.append({"index": idx, "id": aid, "title": title, "start_s": t_cur, "end_s": t_cur + dur})
            sa = script_acts[idx] if idx < len(script_acts) else {}
            s_beats = sa.get("beats", [])
            bt_cur = t_cur
            for bi, sb in enumerate(s_beats):
                bd = dur / max(1, len(s_beats))
                beats_out.append({
                    "id": sb.get("id", f"a{idx+1}_b{bi+1}"),
                    "act_index": idx,
                    "act_id": aid,
                    "speaker": sb.get("speaker", "narrator"),
                    "text": sb.get("text", ""),
                    "start_s": bt_cur,
                    "end_s": bt_cur + bd - 0.15,
                    "duration_s": max(0.5, bd - 0.15),
                    "word_timings": [],
                    "rms_envelope": [],
                    "scene_state": sb.get("scene_state") or {},
                })
                bt_cur += bd
            t_cur += dur

    if acts_out:
        acts_out[0]["start_s"] = 0.0
        acts_out[-1]["end_s"] = total_dur
        for i in range(len(acts_out) - 1):
            if acts_out[i + 1]["start_s"] > acts_out[i]["end_s"]:
                mid = 0.5 * (acts_out[i]["end_s"] + acts_out[i + 1]["start_s"])
                acts_out[i]["end_s"] = mid
                acts_out[i + 1]["start_s"] = mid

    beats_out.sort(key=lambda b: b["start_s"])

    # Normalize both tile & 3-level LEGO home metrics from tile_metrics.json
    presets = metrics.get("presets", {})
    nife = presets.get("chalmers_nife", {})
    ec3 = presets.get("mit_ec3", {})
    interdig = presets.get("interdigitated_3dcp", {})
    tile_area = _as_float(metrics.get("tile_area_m2"), 0.07785)
    tiles_100m2 = _as_int(metrics.get("patio_100m2_tiles"), round(100.0 / max(0.01, tile_area)))
    nife_wh = _as_float(nife.get("wh_per_tile"), 5.62)
    ec3_wh = _as_float(ec3.get("wh_per_tile"), 8.99)
    kwh_nife = _as_float(metrics.get("patio_100m2_nife_kwh"), round(tiles_100m2 * nife_wh / 1000.0, 2))
    kwh_ec3 = _as_float(metrics.get("patio_100m2_ec3_kwh"), round(tiles_100m2 * ec3_wh / 1000.0, 2))

    home = metrics.get("home_3level", {})
    carbon = home.get("carbon_thermal_core", {})
    charge = home.get("charging_sources", {})
    cool = home.get("cooling_loop", {})
    troom = home.get("thermal_room", {})
    cat_layout = (
        metrics.get("block_catalog_layout_mm")
        or (metrics.get("block_catalog") or {}).get("plug_assembly_transforms_mm")
        or {}
    )

    # Extract per-node explode vectors in Blender Z-up meters for Act 2 catalog snapping
    default_cat_explode_m: dict[str, list[float]] = {
        "cat_floor_block":    [0.0, 0.0, -0.32],
        "cat_wall_block":     [-0.42, 0.0, 0.0],
        "cat_outlet_block":   [-0.42, -0.22, 0.24],
        "cat_door_single":    [0.0, 0.0, 0.08],
        "cat_door_double":    [0.48, 0.0, 0.08],
        "cat_roof_block":     [0.0, 0.0, 0.44],
        "cat_plug_connectors": [0.0, -0.26, 0.14],
    }
    cat_explode_m: dict[str, list[float]] = {}
    for cname, def_v in default_cat_explode_m.items():
        entry = cat_layout.get(cname) if isinstance(cat_layout, dict) else None
        vec = None
        if isinstance(entry, dict):
            vec = entry.get("explode_mm") or entry.get("explode_vec_mm") or entry.get("explode_offset_mm")
        if isinstance(vec, list) and len(vec) >= 3:
            cat_explode_m[cname] = [float(vec[0]) * 0.001, float(vec[1]) * 0.001, float(vec[2]) * 0.001]
        else:
            cat_explode_m[cname] = list(def_v)

    # Handle structural_battery_kwh_e & structural_battery_ec3_kwh_e cleanly
    sb_raw = home.get("structural_battery_kwh_e", 10.37)
    sb_ec3 = home.get("structural_battery_ec3_kwh_e")
    if isinstance(sb_raw, dict):
        shell_kwh_lo = _as_float(sb_raw.get("chalmers_nife", sb_raw.get("min", 10.4)), 10.4)
        shell_kwh_hi = _as_float(sb_raw.get("mit_ec3", sb_raw.get("max", 16.6)), 16.6)
    elif sb_ec3 is not None:
        shell_kwh_lo = _as_float(sb_raw, 10.37)
        shell_kwh_hi = _as_float(sb_ec3, 16.59)
    else:
        val = _as_float(sb_raw, 10.37)
        shell_kwh_lo = round(val, 1)
        shell_kwh_hi = round(val * 1.60, 1)

    pellet_eff = _as_float(
        charge.get("pellet_efficiency", charge.get("pellet_burner_efficiency", charge.get("efficiency"))), 0.91
    )
    if pellet_eff > 1.5:
        pellet_eff /= 100.0

    block_mass = _as_float(home.get("block_mass_kg", metrics.get("tile_mass_kg")), 9.76)
    pickup_blocks = _as_int(home.get("pickup_bed_blocks"), 80)
    semi_blocks = _as_int(home.get("semi_truck_blocks"), 1900)

    metrics_norm = {
        "flat_mm": _as_float(metrics.get("tile_flat_to_flat_mm"), 300.0),
        "height_mm": _as_float(metrics.get("tile_height_mm"), 60.0),
        "joint_mm": _as_float(metrics.get("tile_joint_gap_mm"), 3.0),
        "mass_kg": block_mass,
        "tile_area_m2": tile_area,
        "tile_volume_l": _as_float(metrics.get("tile_volume_l"), 4.50),
        "active_volume_l": _as_float(metrics.get("active_volume_l"), 1.83),
        "n_stacks": _as_int(metrics.get("n_cell_stacks"), 3),
        "mpa": _as_float(metrics.get("compressive_strength_mpa"), 38.0),
        "max_load_kn": _as_float(metrics.get("max_load_kn"), 1183.3),
        "nozzle_mm": _as_float(metrics.get("nozzle_diameter_mm"), 12.0),
        "layer_mm": _as_float(metrics.get("layer_height_mm"), 5.0),
        "sep_mm": _as_float(metrics.get("electrolyte_sep_t_mm"), 5.0),
        "nife_tile_v": _as_float(nife.get("tile_v"), 3.6),
        "nife_wh_l": _as_float(nife.get("wh_per_l"), 1.25),
        "nife_wh_tile": nife_wh,
        "nife_cycles": _as_int(nife.get("cycles"), 2500),
        "ec3_tile_v": _as_float(ec3.get("tile_v"), 4.5),
        "ec3_wh_l": _as_float(ec3.get("wh_per_l"), 2.0),
        "ec3_wh_tile": ec3_wh,
        "ec3_cycles": _as_int(ec3.get("cycles"), 12000),
        "interdig_wh_tile": _as_float(interdig.get("wh_per_tile"), 7.19),
        "tiles_100m2": tiles_100m2,
        "kwh_100m2_nife": round(kwh_nife, 1),
        "kwh_100m2_ec3": round(kwh_ec3, 1),
        # 3-Level LEGO Home & Underground Carbon Thermal Core
        "home_footprint_m2": _as_float(home.get("footprint_m2"), 34.0),
        "home_total_blocks": _as_int(home.get("total_blocks"), 1650),
        "pickup_bed_blocks": pickup_blocks,
        "pickup_payload_kg": round(pickup_blocks * block_mass),
        "semi_truck_blocks": semi_blocks,
        "semi_payload_t": round((semi_blocks * block_mass) / 1000.0, 1),
        "shell_kwh_lo": round(shell_kwh_lo, 1),
        "shell_kwh_hi": round(shell_kwh_hi, 1),
        "carbon_vol_m3": _as_float(carbon.get("volume_m3"), 1.8),
        "carbon_peak_c": _as_int(carbon.get("peak_temp_c"), 1200),
        "carbon_min_c": _as_int(carbon.get("min_usable_temp_c"), 250),
        "carbon_kwh_th": _as_float(carbon.get("capacity_kwh_th"), 1180.0),
        "carbon_days_winter": _as_float(carbon.get("days_winter_autonomy"), 16.0),
        "solar_pv_kw": _as_float(charge.get("solar_pv_kw"), 8.4),
        "wind_turbine_kw": _as_float(charge.get("wind_turbine_kw"), 2.5),
        "pellet_kw_th": _as_float(charge.get("pellet_burner_kw_th"), 15.0),
        "pellet_eff_pct": round(pellet_eff * 100.0),
        "pellet_hopper_kg": _as_int(charge.get("hopper_kg", charge.get("pellet_hopper_kg")), 180),
        "subsoil_temp_c": _as_float(cool.get("subsoil_temp_c"), 14.5),
        "cooling_kw": _as_float(cool.get("cooling_capacity_kw"), 3.5),
        "swap_slide_dir": home.get("swap_block_slide_dir", [0.866, -0.5, 0.0]),
        "wind_rotor_axis_scad": home.get("wind_rotor_axis_scad", [0.0, -1.0, 0.0]),
        # V3 Partitioned Insulated Basement Thermal Room + 80-gal Indirect Water Heater
        "partition_r_value": _as_int(troom.get("partition_r_value", troom.get("R_value_imperial")), 42),
        "standby_loss_w": _as_int(troom.get("standby_loss_w"), 98),
        "dhw_tank_gal": _as_int(troom.get("dhw_tank_gal"), 80),
        "dhw_tank_l": _as_int(troom.get("dhw_tank_l"), 300),
        "dhw_setpoint_f": _as_int(troom.get("dhw_setpoint_f"), 135),
        "dhw_tmv_output_f": _as_int(troom.get("dhw_tmv_output_f"), 120),
        "dhw_recovery_kwh_th": _as_float(troom.get("dhw_recovery_kwh_th"), 13.8),
        "dhw_recoveries": _as_int(troom.get("dhw_recoveries_per_carbon_charge"), 85),
        "damper_leakage_pct": _as_float(troom.get("winter_floor_damper_leakage_pct"), 0.4),
        "cat_explode_m": cat_explode_m,
    }

    # Flatten 3DCP toolpath waypoints into meters
    tp_pts: list[tuple[float, float, float, int, bool]] = []
    layers = toolpath.get("layers", [])
    for layer in layers:
        l_idx = int(layer.get("layer_idx", 0))
        cf_act = bool(layer.get("cf_active", False))
        for pt in layer.get("points", []):
            if len(pt) >= 3:
                tp_pts.append((pt[0] * 0.001, pt[1] * 0.001, pt[2] * 0.001, l_idx, cf_act))

    if not tp_pts:
        r_hex = 0.145
        for l_idx in range(12):
            z = (l_idx + 0.5) * 0.005
            cf_act = l_idx in (3, 5, 7, 9)
            for k in range(7):
                ang = math.radians(60.0 * k + 30.0)
                tp_pts.append((r_hex * math.cos(ang), r_hex * math.sin(ang), z, l_idx, cf_act))

    # Representative hero QA frame for each of the 6 acts (synced to voice-v3 v3.0.0 beats):
    #   Act 1 (0.48): a1_b2 — Factory shipping pallet + NO ON-SITE GANTRY callout
    #   Act 2 (0.62): a2_b3 — 4 Standardized Block Types snapped with glowing AC/DC lintel buses & Built-In Outlet
    #   Act 3 (0.48): a3_b2 — Live factory 3DCP + continuous CF nozzle printing
    #   Act 4 (0.52): a4_b2 — Full 3-Level Home (Double Door, Single Door, Outlets, Wind Rotor, Swap-Out)
    #   Act 5 (0.62): a5_b3 — Partitioned Insulated Basement Thermal Room (Summer Sealed Damper + On-Demand 80-gal DHW + Pellet)
    #   Act 6 (0.74): a6_b3 — Hero dusk 3-Level LEGO Home + Pallet + Mold plinth + Open-Source 4-Block CTA
    qa_fracs = [0.48, 0.62, 0.48, 0.52, 0.62, 0.74]
    total_frames = max(OUT_FPS, int(round(total_dur * OUT_FPS)))
    qa_frames_30: list[int] = []
    for idx, act in enumerate(acts_out):
        t_qa = lerp(act["start_s"], act["end_s"], qa_fracs[idx])
        f_qa = max(1, min(total_frames, int(round(t_qa * OUT_FPS)) + 1))
        if f_qa % 2 == 0 and f_qa < total_frames:
            f_qa += 1
        qa_frames_30.append(f_qa)

    return {
        "total_duration_s": total_dur,
        "total_frames_30": total_frames,
        "acts": acts_out,
        "beats": beats_out,
        "metrics": metrics_norm,
        "toolpath_pts": tp_pts,
        "n_toolpath_layers": max(1, len(layers)) if layers else 12,
        "qa_frames_30": qa_frames_30,
        "master_wav": str(master_wav),
    }


def act_at_time(timeline: dict[str, Any], t_s: float) -> tuple[dict[str, Any], float]:
    """Return (act_dict, local_u in [0, 1]) for timestamp t_s."""
    acts = timeline["acts"]
    for act in acts:
        if t_s <= act["end_s"] or act is acts[-1]:
            span = max(1e-4, act["end_s"] - act["start_s"])
            u = max(0.0, min(1.0, (t_s - act["start_s"]) / span))
            return act, u
    return acts[-1], 1.0


# ---------------------------------------------------------------------------
# Blender 5.3 Headless EEVEE 6-Act Scene Choreographer & Renderer
# ---------------------------------------------------------------------------

def _hex_axial_xy(q: int, r: int, pitch: float) -> tuple[float, float]:
    x = pitch * (math.sqrt(3.0) * 0.5 * q)
    y = pitch * (r + 0.5 * q)
    return (x, y)


def _hex_ring_coords(max_ring: int, pitch: float) -> list[tuple[float, float]]:
    coords: list[tuple[float, float]] = [(0.0, 0.0)]
    for rad in range(1, max_ring + 1):
        ring_pts: list[tuple[float, float]] = []
        for q in range(-rad, rad + 1):
            for r in range(-rad, rad + 1):
                s = -q - r
                if max(abs(q), abs(r), abs(s)) == rad:
                    ring_pts.append(_hex_axial_xy(q, r, pitch))
        ring_pts.sort(key=lambda xy: math.atan2(xy[1], xy[0]))
        coords.extend(ring_pts)
    return coords


def _make_hollow_hex_ring(bpy: Any, bmesh: Any, name: str, r_outer: float, r_inner: float, height: float, mat: Any) -> Any:
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    top_out, bot_out, top_in, bot_in = [], [], [], []
    for k in range(6):
        ang = math.radians(k * 60.0)
        ca, sa = math.cos(ang), math.sin(ang)
        bot_out.append(bm.verts.new((r_outer * ca, r_outer * sa, 0.0)))
        top_out.append(bm.verts.new((r_outer * ca, r_outer * sa, height)))
        bot_in.append(bm.verts.new((r_inner * ca, r_inner * sa, 0.0)))
        top_in.append(bm.verts.new((r_inner * ca, r_inner * sa, height)))
    for k in range(6):
        kn = (k + 1) % 6
        bm.faces.new((top_out[k], top_out[kn], top_in[kn], top_in[k]))
        bm.faces.new((bot_in[k], bot_in[kn], bot_out[kn], bot_out[k]))
        bm.faces.new((bot_out[k], bot_out[kn], top_out[kn], top_out[k]))
        bm.faces.new((top_in[k], top_in[kn], bot_in[kn], bot_in[k]))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    return obj


def _world_bbox(mathutils: Any, obj: Any) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    if obj is None or not getattr(obj, "data", None) or not getattr(obj.data, "vertices", None):
        return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def _detect_rotor_spin_axis(obj: Any) -> int:
    """Detect rotor spin axis (0=X, 1=Y, 2=Z) as the axis with minimum local blade-plane span."""
    if obj is None or not getattr(obj, "data", None) or not obj.data.vertices:
        return 1
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    spans = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    return int(min(range(3), key=lambda i: spans[i]))


def run_blender_worker(args: argparse.Namespace) -> None:
    """Open hexcell_scenes.blend, set up upgraded 6-act rig, and render assigned frames via EEVEE AgX."""
    import bmesh
    import bpy
    import mathutils

    timeline = json.loads(Path(args.timeline_json).read_text(encoding="utf-8"))
    out_dir = Path(args.frames_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = W
    scene.render.resolution_y = H
    scene.render.resolution_percentage = 100 if args.qa_mode else args.res_pct
    scene.render.fps = OUT_FPS
    scene.render.image_settings.file_format = "PNG" if args.qa_mode else "JPEG"
    scene.render.image_settings.quality = 93
    scene.render.image_settings.compression = 15

    scene.eevee.taa_render_samples = 14 if args.qa_mode else args.eevee_samples
    scene.eevee.use_raytracing = bool(args.qa_mode or args.raytracing)
    scene.eevee.use_fast_gi = bool(args.qa_mode or args.raytracing)
    scene.eevee.use_shadows = bool(args.qa_mode or args.raytracing)
    scene.eevee.shadow_resolution_scale = 1.0 if args.qa_mode else 0.45

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.78

    bg_node = scene.world.node_tree.nodes.get("Background") if (scene.world and scene.world.node_tree) else None
    if bg_node:
        bg_node.inputs["Color"].default_value = (0.016, 0.025, 0.040, 1.0)
        bg_node.inputs["Strength"].default_value = 0.45

    def get_obj(name: str) -> Any:
        return bpy.data.objects.get(name)

    # Core tile & hardware objects
    hero_names = [
        "tile_base", "tile_walls", "tile_wear_cap", "tile_electrolyte",
        "tile_isolation_rings", "tile_cf_anode", "tile_cf_cathode",
        "tile_epdm_gasket", "busbar_pos", "busbar_neg", "busbar_bridge",
        "tile_airflow_diverter",
    ]
    hero_objs = {n: get_obj(n) for n in hero_names if get_obj(n) is not None}
    nozzle_obj = get_obj("nozzle_head")
    mold_shell = get_obj("mold_shell")
    mold_jig = get_obj("mold_jig")
    curb_housing = get_obj("curb_housing")
    curb_elec = get_obj("curb_electronics")
    smooth_walls = get_obj("tile_walls_smooth") or hero_objs.get("tile_walls")
    floor_obj = get_obj("StudioFloor")

    # 3-Level Stacked LEGO Home (17 V3 objects), Shipping Pallet, and 4-Type Block Catalog (7 objects)
    home_names = [
        "home_earth_cutaway", "home_level_underground", "home_level_ground",
        "home_level_upper", "home_swap_block", "home_carbon_vault",
        "home_carbon_blocks", "home_pellet_burner", "home_hvac_hot_air",
        "home_hvac_cooling", "home_solar_array", "home_wind_mast", "home_wind_rotor",
        "home_thermal_room_partition", "home_water_heater",
        "home_thermal_dampers", "home_outlet_blocks",
    ]
    home_objs = {n: get_obj(n) for n in home_names if get_obj(n) is not None}
    pallet_obj = get_obj("shipping_pallet_stack")

    catalog_names = [
        "cat_floor_block", "cat_wall_block", "cat_outlet_block",
        "cat_door_single", "cat_door_double", "cat_roof_block", "cat_plug_connectors",
    ]
    catalog_objs = {n: get_obj(n) for n in catalog_names if get_obj(n) is not None}

    for coll in bpy.data.collections:
        coll.hide_render = False
        coll.hide_viewport = False

    for extra_n in ("tile_cf_anode_interdig", "tile_cf_cathode_interdig", "tile_walls_smooth"):
        o = get_obj(extra_n)
        if o:
            o.hide_render = True
            o.hide_viewport = True

    rig_coll = bpy.data.collections.new("LinearDirectorRig")
    scene.collection.children.link(rig_coll)

    # Save exact original rest positions (pivots!) before parenting
    diverter_obj = hero_objs.get("tile_airflow_diverter")
    diverter_rest_loc = tuple(diverter_obj.location) if diverter_obj else (0.0, 0.0, 0.0)

    hero_root = bpy.data.objects.new("HeroTileRoot", None)
    rig_coll.objects.link(hero_root)
    for n, o in hero_objs.items():
        rest_loc = diverter_rest_loc if n == "tile_airflow_diverter" else (0.0, 0.0, 0.0)
        o.parent = hero_root
        o.location = rest_loc
        o.rotation_euler = (0.0, 0.0, 0.0)

    # Parent 3-Level Home objects cleanly while preserving exact world pivots (wind rotor & swap block!)
    bpy.context.view_layer.update()
    home_rest_locs = {n: tuple(o.location) for n, o in home_objs.items()}
    home_root = bpy.data.objects.new("LegoHomeRoot", None)
    rig_coll.objects.link(home_root)
    for n, o in home_objs.items():
        o.parent = home_root
        o.location = home_rest_locs[n]
        o.rotation_euler = (0.0, 0.0, 0.0)

    # Parent 4-Type Plug-Together Block Catalog objects cleanly while preserving exact snapped transforms!
    cat_rest_locs = {n: tuple(o.location) for n, o in catalog_objs.items()}
    cat_rest_rots = {n: tuple(o.rotation_euler) for n, o in catalog_objs.items()}
    catalog_root = bpy.data.objects.new("BlockCatalogRoot", None)
    rig_coll.objects.link(catalog_root)
    for n, o in catalog_objs.items():
        o.parent = catalog_root
        o.location = cat_rest_locs[n]
        o.rotation_euler = cat_rest_rots[n]

    # Measure home & catalog bounds dynamically so cameras, lights & power traces never miss!
    bpy.context.view_layer.update()
    earth_lo, earth_hi = _world_bbox(mathutils, home_objs.get("home_earth_cutaway"))
    upper_lo, upper_hi = _world_bbox(mathutils, home_objs.get("home_level_upper"))
    rotor_lo, rotor_hi = _world_bbox(mathutils, home_objs.get("home_wind_rotor"))
    carbon_lo, carbon_hi = _world_bbox(mathutils, home_objs.get("home_carbon_blocks"))
    pellet_lo, pellet_hi = _world_bbox(mathutils, home_objs.get("home_pellet_burner"))
    dhw_lo, dhw_hi = _world_bbox(mathutils, home_objs.get("home_water_heater"))
    part_lo, part_hi = _world_bbox(mathutils, home_objs.get("home_thermal_room_partition"))
    hot_lo, hot_hi = _world_bbox(mathutils, home_objs.get("home_hvac_hot_air"))
    cool_lo, cool_hi = _world_bbox(mathutils, home_objs.get("home_hvac_cooling"))
    pallet_lo, pallet_hi = _world_bbox(mathutils, pallet_obj)

    cat_xs, cat_ys, cat_zs = [], [], []
    cat_bboxes: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {}
    for cn, co in catalog_objs.items():
        clo, chi = _world_bbox(mathutils, co)
        cat_bboxes[cn] = (clo, chi)
        if chi[0] > clo[0] or chi[2] > clo[2]:
            cat_xs.extend([clo[0], chi[0]])
            cat_ys.extend([clo[1], chi[1]])
            cat_zs.extend([clo[2], chi[2]])
    if cat_xs:
        cat_min = (min(cat_xs), min(cat_ys), min(cat_zs))
        cat_max = (max(cat_xs), max(cat_ys), max(cat_zs))
    else:
        cat_min, cat_max = (-1.5, -0.5, 0.0), (2.5, 0.5, 2.6)
    cat_ctr = (
        0.5 * (cat_min[0] + cat_max[0]),
        0.5 * (cat_min[1] + cat_max[1]),
        0.5 * (cat_min[2] + cat_max[2]),
    )
    cat_span_xy = max(cat_max[0] - cat_min[0], cat_max[1] - cat_min[1], 2.4)
    cat_span_z = max(cat_max[2] - cat_min[2], 2.0)

    def _bbox_ctr(b: tuple[tuple[float, float, float], tuple[float, float, float]], fallback: tuple[float, float, float]) -> tuple[float, float, float]:
        if b[1][0] == b[0][0] and b[1][2] == b[0][2]:
            return fallback
        return (0.5 * (b[0][0] + b[1][0]), 0.5 * (b[0][1] + b[1][1]), 0.5 * (b[0][2] + b[1][2]))

    cat_outlet_ctr = _bbox_ctr(cat_bboxes.get("cat_outlet_block", ((0, 0, 0), (0, 0, 0))), (-0.85, -0.14, 0.58))
    cat_wall_ctr = _bbox_ctr(cat_bboxes.get("cat_wall_block", ((0, 0, 0), (0, 0, 0))), (-0.85, -0.14, 0.24))
    cat_dsingle_lo, cat_dsingle_hi = cat_bboxes.get("cat_door_single", ((-0.58, -0.14, 0.06), (0.58, 0.14, 2.53)))
    cat_ddouble_lo, cat_ddouble_hi = cat_bboxes.get("cat_door_double", ((0.58, -0.14, 0.06), (2.90, 0.14, 2.53)))

    earth_z_min = earth_lo[2] if "home_earth_cutaway" in home_objs else -2.75
    home_z_max = max(upper_hi[2], rotor_hi[2], 6.5)
    home_xy_span = max(
        earth_hi[0] - earth_lo[0],
        earth_hi[1] - earth_lo[1],
        upper_hi[0] - upper_lo[0],
        upper_hi[1] - upper_lo[1],
        5.5,
    )
    carbon_ctr = (
        0.5 * (carbon_lo[0] + carbon_hi[0]),
        0.5 * (carbon_lo[1] + carbon_hi[1]),
        0.5 * (carbon_lo[2] + carbon_hi[2]),
    ) if "home_carbon_blocks" in home_objs else (-0.8, 0.6, -1.4)
    pellet_ctr = (
        0.5 * (pellet_lo[0] + pellet_hi[0]),
        0.5 * (pellet_lo[1] + pellet_hi[1]),
        0.5 * (pellet_lo[2] + pellet_hi[2]),
    ) if "home_pellet_burner" in home_objs else (1.1, 0.5, -1.4)
    dhw_ctr = (
        0.5 * (dhw_lo[0] + dhw_hi[0]),
        0.5 * (dhw_lo[1] + dhw_hi[1]),
        min(dhw_lo[2] + 0.85, 0.5 * (dhw_lo[2] + dhw_hi[2])),
    ) if "home_water_heater" in home_objs else (0.14, 1.35, -1.55)
    part_ctr = (
        0.5 * (part_lo[0] + part_hi[0]),
        0.5 * (part_lo[1] + part_hi[1]),
        0.5 * (part_lo[2] + part_hi[2]),
    ) if "home_thermal_room_partition" in home_objs else (0.0, -0.56, -1.35)

    basement_target = (
        0.38 * carbon_ctr[0] + 0.34 * dhw_ctr[0] + 0.28 * pellet_ctr[0],
        0.34 * carbon_ctr[1] + 0.34 * dhw_ctr[1] + 0.22 * pellet_ctr[1] + 0.10 * part_ctr[1],
        0.40 * carbon_ctr[2] + 0.35 * dhw_ctr[2] + 0.25 * pellet_ctr[2],
    )

    swap_obj = home_objs.get("home_swap_block")
    swap_rest = home_rest_locs.get("home_swap_block", (2.92, -0.83, 1.34))
    sd_cfg = timeline["metrics"].get("swap_slide_dir")
    if isinstance(sd_cfg, list) and len(sd_cfg) >= 2 and math.hypot(sd_cfg[0], sd_cfg[1]) > 0.1:
        sl = math.hypot(sd_cfg[0], sd_cfg[1])
        swap_out_dir = (float(sd_cfg[0]) / sl, float(sd_cfg[1]) / sl)
    else:
        swap_norm_len = math.hypot(swap_rest[0], swap_rest[1])
        swap_out_dir = (
            (swap_rest[0] / swap_norm_len, swap_rest[1] / swap_norm_len)
            if swap_norm_len > 0.1 else (0.866, -0.5)
        )

    rotor_obj = home_objs.get("home_wind_rotor")
    rotor_spin_axis = _detect_rotor_spin_axis(rotor_obj)
    ax_cfg = timeline["metrics"].get("wind_rotor_axis_scad")
    if isinstance(ax_cfg, list) and len(ax_cfg) == 3:
        ax_abs = [abs(float(v)) for v in ax_cfg]
        if max(ax_abs) > 0.5:
            rotor_spin_axis = int(max(range(3), key=lambda i: ax_abs[i]))

    pallet_ctr_z = 0.5 * (pallet_lo[2] + pallet_hi[2]) if pallet_obj else 0.42
    pallet_span_xy = max(pallet_hi[0] - pallet_lo[0], pallet_hi[1] - pallet_lo[1], 1.2)

    # Inject GPU Shader Z-Clip + 120° Wedge Cutaway into HeroTile materials (100% glitch-free!)
    clip_z_nodes: list[Any] = []
    cutaway_amt_nodes: list[Any] = []
    seen_mats: set[str] = set()

    def _inject_clip_and_cutaway(mat: Any, allow_cutaway: bool = True) -> None:
        if mat is None or mat.name in seen_mats or not mat.node_tree:
            return
        seen_mats.add(mat.name)
        nt = mat.node_tree
        out_node = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
        if out_node is None or not out_node.inputs["Surface"].is_linked:
            return
        surf_src = out_node.inputs["Surface"].links[0].from_socket

        geom = nt.nodes.new("ShaderNodeNewGeometry")
        sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geom.outputs["Position"], sep_xyz.inputs["Vector"])

        val_z = nt.nodes.new("ShaderNodeValue")
        val_z.outputs[0].default_value = 10.0
        clip_z_nodes.append(val_z)

        gt_z = nt.nodes.new("ShaderNodeMath")
        gt_z.operation = "GREATER_THAN"
        nt.links.new(sep_xyz.outputs["Z"], gt_z.inputs[0])
        nt.links.new(val_z.outputs[0], gt_z.inputs[1])
        mask_sock = gt_z.outputs["Value"]

        if allow_cutaway:
            val_cut = nt.nodes.new("ShaderNodeValue")
            val_cut.outputs[0].default_value = 0.0
            cutaway_amt_nodes.append(val_cut)

            sub1 = nt.nodes.new("ShaderNodeMath")
            sub1.operation = "SUBTRACT"
            sub1.inputs[0].default_value = 1.0
            nt.links.new(val_cut.outputs[0], sub1.inputs[1])

            mul_t = nt.nodes.new("ShaderNodeMath")
            mul_t.operation = "MULTIPLY"
            mul_t.inputs[1].default_value = 0.24
            nt.links.new(sub1.outputs[0], mul_t.inputs[0])

            gt_x = nt.nodes.new("ShaderNodeMath")
            gt_x.operation = "GREATER_THAN"
            nt.links.new(sep_xyz.outputs["X"], gt_x.inputs[0])
            nt.links.new(mul_t.outputs[0], gt_x.inputs[1])

            neg_t = nt.nodes.new("ShaderNodeMath")
            neg_t.operation = "MULTIPLY"
            neg_t.inputs[1].default_value = -1.0
            nt.links.new(mul_t.outputs[0], neg_t.inputs[0])

            lt_y = nt.nodes.new("ShaderNodeMath")
            lt_y.operation = "LESS_THAN"
            nt.links.new(sep_xyz.outputs["Y"], lt_y.inputs[0])
            nt.links.new(neg_t.outputs[0], lt_y.inputs[1])

            wedge_and = nt.nodes.new("ShaderNodeMath")
            wedge_and.operation = "MULTIPLY"
            nt.links.new(gt_x.outputs[0], wedge_and.inputs[0])
            nt.links.new(lt_y.outputs[0], wedge_and.inputs[1])

            comb_max = nt.nodes.new("ShaderNodeMath")
            comb_max.operation = "MAXIMUM"
            nt.links.new(mask_sock, comb_max.inputs[0])
            nt.links.new(wedge_and.outputs[0], comb_max.inputs[1])
            mask_sock = comb_max.outputs["Value"]

        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(mask_sock, mix.inputs["Fac"])
        nt.links.new(surf_src, mix.inputs[1])
        nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out_node.inputs["Surface"])

    # Clone HeroTile materials into private HeroClip_* copies BEFORE injecting Z-clip/cutaway
    # so shared materials on nozzle_head, pellet_burner, and wind_rotor are NEVER clipped!
    cutaway_shell_parts = {"tile_wear_cap", "tile_walls", "tile_electrolyte", "tile_base", "tile_epdm_gasket"}
    hero_clip_cache: dict[tuple[str, bool], Any] = {}
    for pname, obj in hero_objs.items():
        allow_cut = pname in cutaway_shell_parts
        for mi, mat in enumerate(list(obj.data.materials)):
            if mat is None:
                continue
            key = (mat.name, allow_cut)
            if key not in hero_clip_cache:
                mc = mat.copy()
                mc.name = f"HeroClip_{'Cut_' if allow_cut else ''}{mat.name}"
                _inject_clip_and_cutaway(mc, allow_cutaway=allow_cut)
                hero_clip_cache[key] = mc
            obj.data.materials[mi] = hero_clip_cache[key]

    # Also inject a clean Z-clip on home_hvac_hot_air & home_hvac_cooling so Act 5's open-top
    # Basement cutaway cleanly trims upper-floor vertical risers at Z=+0.12 m!
    hvac_clip_z_nodes: list[Any] = []
    for hname in ("home_hvac_hot_air", "home_hvac_cooling"):
        hobj = home_objs.get(hname)
        if hobj is None:
            continue
        for mi, mat in enumerate(list(hobj.data.materials)):
            if mat is None:
                continue
            mc = mat.copy()
            mc.name = f"HVACClip_{hname}_{mi}"
            nt = mc.node_tree
            out_nd = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None) if nt else None
            if out_nd and out_nd.inputs["Surface"].is_linked:
                src = out_nd.inputs["Surface"].links[0].from_socket
                geom = nt.nodes.new("ShaderNodeNewGeometry")
                sep = nt.nodes.new("ShaderNodeSeparateXYZ")
                nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
                vz = nt.nodes.new("ShaderNodeValue")
                vz.outputs[0].default_value = 12.0
                hvac_clip_z_nodes.append(vz)
                gt = nt.nodes.new("ShaderNodeMath")
                gt.operation = "GREATER_THAN"
                nt.links.new(sep.outputs["Z"], gt.inputs[0])
                nt.links.new(vz.outputs[0], gt.inputs[1])
                tr = nt.nodes.new("ShaderNodeBsdfTransparent")
                mx = nt.nodes.new("ShaderNodeMixShader")
                nt.links.new(gt.outputs["Value"], mx.inputs["Fac"])
                nt.links.new(src, mx.inputs[1])
                nt.links.new(tr.outputs["BSDF"], mx.inputs[2])
                nt.links.new(mx.outputs["Shader"], out_nd.inputs["Surface"])
            hobj.data.materials[mi] = mc
    # Build emissive seam, airflow, ion, and architectural practical glow materials
    def make_emissive(name: str, rgba: tuple[float, float, float, float], strength: float) -> Any:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.25
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = strength
        return m

    mat_seam_cyan = make_emissive("SeamGlowCyan", (0.14, 0.76, 1.0, 1.0), 2.4)
    mat_cf_tow_glow = make_emissive("CFTowGlowAmber", (1.0, 0.62, 0.08, 1.0), 4.2)
    mat_ion_blue = make_emissive("IonParticleCyan", (0.18, 0.86, 1.0, 1.0), 5.5)
    mat_hot_air = make_emissive("HotAirParticleAmber", (1.0, 0.42, 0.06, 1.0), 5.2)
    mat_cool_air = make_emissive("CoolAirParticleCyan", (0.16, 0.82, 1.0, 1.0), 4.8)
    mat_ac_emerald = make_emissive("PowerPulse120VAC", (0.06, 0.90, 0.56, 1.0), 6.2)
    mat_dc_amber = make_emissive("PowerPulse48VDC", (1.0, 0.65, 0.08, 1.0), 5.6)
    mat_dhw_coral = make_emissive("DHWExchangeCoral", (1.0, 0.34, 0.12, 1.0), 5.8)

    # Architectural interior practical point lights for 3-Level Home (Acts 4, 5, 6) & Act 2 Outlet
    def make_point_light(name: str, loc: tuple[float, float, float], energy: float, color: tuple[float, float, float], radius: float) -> Any:
        ld = bpy.data.lights.new(name=name, type="POINT")
        ld.energy = energy
        ld.color = color
        ld.shadow_soft_size = radius
        ld.use_shadow = False
        lo = bpy.data.objects.new(name=name, object_data=ld)
        lo.location = loc
        rig_coll.objects.link(lo)
        return lo

    carbon_glow_light = make_point_light(
        "CarbonCoreGlowLight",
        (carbon_ctr[0], carbon_ctr[1] - 0.35, carbon_ctr[2] + 0.15),
        1600.0, (1.0, 0.42, 0.10), 0.55,
    )
    pellet_glow_light = make_point_light(
        "PelletFireboxLight",
        (pellet_ctr[0], pellet_ctr[1] - 0.35, pellet_ctr[2]),
        420.0, (1.0, 0.34, 0.06), 0.25,
    )
    dhw_glow_light = make_point_light(
        "WaterHeaterGlowLight",
        (dhw_ctr[0], dhw_ctr[1] - 0.48, dhw_ctr[2] + 0.10),
        480.0, (1.0, 0.66, 0.38), 0.35,
    )
    cool_basement_light = make_point_light(
        "CoolBasementLight",
        (part_ctr[0], part_ctr[1] - 1.10, part_ctr[2] + 0.25),
        420.0, (0.56, 0.86, 1.00), 0.65,
    )
    interior_l1_light = make_point_light(
        "FirstFloorWarmLight", (0.0, 0.0, 1.45), 650.0, (1.0, 0.86, 0.68), 0.75,
    )
    interior_l2_light = make_point_light(
        "SecondFloorWarmLight", (0.0, 0.0, 4.10), 580.0, (1.0, 0.88, 0.72), 0.75,
    )
    catalog_outlet_light = make_point_light(
        "CatalogOutletAccent",
        (cat_outlet_ctr[0], cat_outlet_ctr[1] - 0.55, cat_outlet_ctr[2] + 0.12),
        120.0, (0.45, 1.0, 0.76), 0.30,
    )

    # Determine which acts this worker renders to keep startup fast
    if args.anim_range:
        r_start, r_end, r_step = [int(x) for x in args.anim_range.split(":")]
        worker_frames = list(range(r_start, r_end + 1, r_step))
    else:
        worker_frames = [int(x) for x in args.frame_list.split(",") if x.strip()]
    worker_acts = {act_at_time(timeline, (f30 - 1) / float(OUT_FPS))[0]["index"] for f30 in worker_frames}

    # Lightweight non-clipped array tile meshes for Act 1 glowing 7-tile array
    pitch_m = (timeline["metrics"]["flat_mm"] + timeline["metrics"]["joint_mm"]) * 0.001
    proto_parts = [
        o for o in (hero_objs.get("tile_base"), smooth_walls, hero_objs.get("tile_wear_cap"),
                    hero_objs.get("busbar_pos"), hero_objs.get("busbar_neg"))
        if o is not None
    ]
    array_mats: dict[str, Any] = {}
    for po in proto_parts:
        for m in po.data.materials:
            if m and m.name not in array_mats:
                mc = m.copy()
                mc.name = f"Arr_{m.name}"
                nt = mc.node_tree
                if nt:
                    bsdf = nt.nodes.get("Principled BSDF")
                    out_nd = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
                    if bsdf and out_nd:
                        nt.links.new(bsdf.outputs["BSDF"], out_nd.inputs["Surface"])
                array_mats[m.name] = mc

    proto_meshes_clean: list[Any] = []
    for po in proto_parts:
        mc_mesh = po.data.copy()
        mc_mesh.name = f"ArrMesh_{po.name}"
        for i, m in enumerate(mc_mesh.materials):
            if m and m.name in array_mats:
                mc_mesh.materials[i] = array_mats[m.name]
        proto_meshes_clean.append(mc_mesh)

    ring1_coll = bpy.data.collections.new("Ring1Coll")
    ion_coll = bpy.data.collections.new("IonColl")
    catalog_power_coll = bpy.data.collections.new("CatalogPowerColl")
    hvac_particles_coll = bpy.data.collections.new("HVACParticlesColl")
    for subc in (ring1_coll, ion_coll, catalog_power_coll, hvac_particles_coll):
        scene.collection.children.link(subc)

    def spawn_array_tile_in(coll: Any, tag: str, xy: tuple[float, float, float], meshes: list[Any]) -> Any:
        root = bpy.data.objects.new(tag, None)
        root.location = xy
        coll.objects.link(root)
        for pi, pm in enumerate(meshes):
            sub = bpy.data.objects.new(f"{tag}_p{pi}", pm)
            sub.parent = root
            coll.objects.link(sub)
        return root

    ring_coords = _hex_ring_coords(1, pitch_m)
    ring1_tiles: list[Any] = []
    if 0 in worker_acts:
        for idx, (rx, ry) in enumerate(ring_coords[1:], start=1):
            ring1_tiles.append(spawn_array_tile_in(ring1_coll, f"HexRing_{idx:02d}", (rx, ry, 0.0), proto_meshes_clean))

    r_hex_m = (timeline["metrics"]["flat_mm"] / math.sqrt(3.0)) * 0.001
    seam_ring = _make_hollow_hex_ring(bpy, bmesh, "HeroSeamGlow", r_hex_m * 1.02, r_hex_m * 0.88, 0.004, mat_seam_cyan)
    seam_ring.location = (0.0, 0.0, 0.001)
    rig_coll.objects.link(seam_ring)

    # Act 2 Ion-flow (single_tile) & 4-Type Catalog Blind-Mate AC/DC Power Bus orbs
    ion_particles: list[tuple[Any, float, float]] = []
    cat_ac_orbs: list[Any] = []
    cat_dc_orbs: list[Any] = []
    if 1 in worker_acts:
        for k in range(18):
            ang = (2.0 * math.pi * k) / 18.0
            rad = 0.035 + 0.065 * ((k * 7) % 11) / 10.0
            bpy.ops.mesh.primitive_uv_sphere_add(
                segments=10, ring_count=8, radius=0.0036,
                location=(rad * math.cos(ang), rad * math.sin(ang), 0.03),
            )
            sp = bpy.context.active_object
            sp.name = f"IonOrb_{k:02d}"
            sp.data.materials.append(mat_ion_blue)
            for c in list(sp.users_collection):
                c.objects.unlink(sp)
            ion_coll.objects.link(sp)
            ion_particles.append((sp, rad, ang))

        for k in range(16):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.024, location=(0.0, 0.0, 0.5))
            sp = bpy.context.active_object
            sp.name = f"CatACOrb_{k:02d}"
            sp.data.materials.append(mat_ac_emerald)
            for c in list(sp.users_collection):
                c.objects.unlink(sp)
            catalog_power_coll.objects.link(sp)
            cat_ac_orbs.append(sp)
        for k in range(16):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.022, location=(0.0, 0.0, 0.5))
            sp = bpy.context.active_object
            sp.name = f"CatDCOrb_{k:02d}"
            sp.data.materials.append(mat_dc_amber)
            for c in list(sp.users_collection):
                c.objects.unlink(sp)
            catalog_power_coll.objects.link(sp)
            cat_dc_orbs.append(sp)

    # Polyline helper for Act 2 glowing AC/DC power buses jumping cleanly over Single & Double Door lintels
    def _sample_polyline(pts: list[tuple[float, float, float]], frac: float) -> tuple[float, float, float]:
        if len(pts) < 2:
            return pts[0] if pts else (0.0, 0.0, 0.0)
        segs: list[float] = []
        tot = 0.0
        for i in range(len(pts) - 1):
            d = math.dist(pts[i], pts[i + 1])
            segs.append(d)
            tot += d
        target_d = max(0.0, min(1.0, frac)) * max(1e-5, tot)
        acc = 0.0
        for i, d in enumerate(segs):
            if acc + d >= target_d or i == len(segs) - 1:
                lt = (target_d - acc) / max(1e-5, d)
                return lerp3(pts[i], pts[i + 1], lt)
            acc += d
        return pts[-1]

    # Exact block_plug_connectors.stl emerald (120V AC) & amber (48V DC) lintel & outlet bus paths!
    # Matches scad/modules/block_catalog.scad coordinates millimeter-for-millimeter:
    #   Outlet block center: X=-1.740, Z=0.585; Single Door X=-0.870 (jambs -1.409/-0.331, lintel Z=2.371/2.327)
    #   Double Door X=+0.870 (jambs -0.219/+1.959, lintel Z=2.442/2.398), Y_face=-0.136 m
    cat_ac_route = [
        (-1.768, -0.146, 0.585),   # Built-In Wall Outlet 120V AC duplex
        (-1.768, -0.136, 0.657),   # Outlet upper AC feeder
        (-1.409, -0.136, 0.307),   # Single Door left jamb AC tap
        (-1.409, -0.136, 2.371),   # Single Door left jamb AC climb
        (-0.331, -0.136, 2.371),   # Single Door lintel AC bridge
        (-0.331, -0.136, 0.307),   # Single Door right jamb AC drop
        (-0.219, -0.136, 0.307),   # Double Door left jamb AC blind-mate
        (-0.219, -0.136, 2.442),   # Double Door left jamb AC climb
        (+1.959, -0.136, 2.442),   # Double Door deep box-lintel AC bridge
        (+1.959, -0.136, 0.307),   # Double Door right jamb AC drop
    ]
    cat_dc_route = [
        (-1.712, -0.146, 0.585),   # Built-In Wall Outlet 100W USB-C PD DC
        (-1.712, -0.136, 0.513),   # Outlet lower 48V DC feeder
        (-1.387, -0.136, 0.163),   # Single Door left jamb 48V DC tap
        (-1.387, -0.136, 2.327),   # Single Door left jamb 48V DC climb
        (-0.353, -0.136, 2.327),   # Single Door lintel 48V DC bridge
        (-0.353, -0.136, 0.163),   # Single Door right jamb 48V DC drop
        (-0.197, -0.136, 0.163),   # Double Door left jamb 48V DC blind-mate
        (-0.197, -0.136, 2.398),   # Double Door left jamb 48V DC climb
        (+1.937, -0.136, 2.398),   # Double Door deep box-lintel 48V DC bridge
        (+1.937, -0.136, 0.163),   # Double Door right jamb 48V DC drop
    ]

    # Check if Act 2 story_script transitions to single_tile on its final beat
    act2_single_tile_u = 1.01
    if len(timeline["acts"]) >= 2:
        a2 = timeline["acts"][1]
        a2_span = max(0.1, a2["end_s"] - a2["start_s"])
        for b in timeline["beats"]:
            if b.get("act_index") == 1 and (b.get("scene_state") or {}).get("mode") == "single_tile":
                cand_u = (b["start_s"] - a2["start_s"]) / a2_span
                if 0.65 <= cand_u <= 0.92:
                    act2_single_tile_u = min(act2_single_tile_u, cand_u)

    # Act 3 Continuous Carbon-Fiber Filament Curve traced behind 3DCP nozzle
    tp_pts = timeline["toolpath_pts"]
    cf_curve_obj = None
    if 2 in worker_acts:
        cf_pts = [p for p in tp_pts if p[4]] or tp_pts[::2]
        if len(cf_pts) >= 2:
            cdata = bpy.data.curves.new("CF_Filament_Trail", type="CURVE")
            cdata.dimensions = "3D"
            cdata.bevel_depth = 0.0020
            cdata.bevel_resolution = 3
            cdata.bevel_factor_mapping_end = "SPLINE"
            spl = cdata.splines.new("POLY")
            spl.points.add(len(cf_pts) - 1)
            for i, p in enumerate(cf_pts):
                spl.points[i].co = (p[0], p[1], p[2], 1.0)
            cf_curve_obj = bpy.data.objects.new("CF_Filament_Trail", cdata)
            cf_curve_obj.data.materials.append(mat_cf_tow_glow)
            rig_coll.objects.link(cf_curve_obj)

    # Act 5 Basement Hot-Air (Winter-Only), Subsoil Cooling (Summer), & On-Demand DHW orbs
    hot_air_orbs: list[Any] = []
    cool_air_orbs: list[Any] = []
    dhw_orbs: list[Any] = []
    if 4 in worker_acts:
        for k in range(12):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.055, location=(0, 0, -1.5))
            sp = bpy.context.active_object
            sp.name = f"HotAirOrb_{k:02d}"
            sp.data.materials.append(mat_hot_air)
            for c in list(sp.users_collection):
                c.objects.unlink(sp)
            hvac_particles_coll.objects.link(sp)
            hot_air_orbs.append(sp)
        for k in range(12):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.050, location=(0, 0, -1.8))
            sp = bpy.context.active_object
            sp.name = f"CoolAirOrb_{k:02d}"
            sp.data.materials.append(mat_cool_air)
            for c in list(sp.users_collection):
                c.objects.unlink(sp)
            hvac_particles_coll.objects.link(sp)
            cool_air_orbs.append(sp)
        for k in range(12):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=8, radius=0.044, location=(0, 0, -1.5))
            sp = bpy.context.active_object
            sp.name = f"DHWLoopOrb_{k:02d}"
            sp.data.materials.append(mat_dhw_coral)
            for c in list(sp.users_collection):
                c.objects.unlink(sp)
            hvac_particles_coll.objects.link(sp)
            dhw_orbs.append(sp)

    # Parent Mold Kit and Curb BMS cleanly for Act 6 foreground showcase
    mold_root = bpy.data.objects.new("MoldKitRoot", None)
    rig_coll.objects.link(mold_root)
    if mold_shell:
        mold_shell.parent = mold_root
        mold_shell.location = (0.0, 0.0, 0.0)
    if mold_jig:
        mold_jig.parent = mold_root
        mold_jig.location = (0.0, 0.0, 0.0)

    curb_root = bpy.data.objects.new("HeroCurbRoot", None)
    rig_coll.objects.link(curb_root)
    if curb_housing:
        curb_housing.parent = curb_root
        curb_housing.location = (0.0, 0.0, 0.0)
    if curb_elec:
        curb_elec.parent = curb_root
        curb_elec.location = (0.0, 0.0, 0.0)

    # Sleek foreground studio plinth for Act 6 DIY Mold + Cutaway Block display
    bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.58, depth=0.14, location=(0.0, 0.0, -50.0))
    showcase_plinth = bpy.context.active_object
    showcase_plinth.name = "Act6ShowcasePlinth"
    plinth_mat = bpy.data.materials.new("Act6PlinthMat")
    plinth_mat.use_nodes = True
    pbsdf = plinth_mat.node_tree.nodes.get("Principled BSDF")
    pbsdf.inputs["Base Color"].default_value = (0.03, 0.05, 0.08, 1.0)
    pbsdf.inputs["Roughness"].default_value = 0.35
    pbsdf.inputs["Metallic"].default_value = 0.25
    showcase_plinth.data.materials.append(plinth_mat)
    for c in list(showcase_plinth.users_collection):
        c.objects.unlink(showcase_plinth)
    rig_coll.objects.link(showcase_plinth)

    def set_obj_vis(obj: Any, visible: bool) -> None:
        if obj is None:
            return
        hv = not visible
        if obj.hide_render != hv:
            obj.hide_render = hv
        if obj.hide_viewport != hv:
            obj.hide_viewport = hv

    def set_group_vis(root_obj: Any, visible: bool) -> None:
        if root_obj is None:
            return
        set_obj_vis(root_obj, visible)
        for ch in root_obj.children:
            set_obj_vis(ch, visible)

    def set_coll_vis(coll: Any, visible: bool) -> None:
        hv = not visible
        if coll.hide_render != hv:
            coll.hide_render = hv
        if coll.hide_viewport != hv:
            coll.hide_viewport = hv

    cam = get_obj("DirectorCam")
    cam_target = get_obj("CamTarget")
    key_light = get_obj("KeySoftbox")
    fill_light = get_obj("FillSoftbox")
    rim_light = get_obj("RimSoftbox")
    top_light = get_obj("TopSoftbox")

    explode_dz = {
        "tile_base": 0.000,
        "tile_epdm_gasket": 0.022,
        "tile_walls": 0.044,
        "busbar_pos": 0.060,
        "busbar_neg": 0.060,
        "busbar_bridge": 0.078,
        "tile_isolation_rings": 0.092,
        "tile_cf_anode": 0.122,
        "tile_electrolyte": 0.158,
        "tile_cf_cathode": 0.194,
        "tile_wear_cap": 0.240,
        "tile_airflow_diverter": 0.272,
    }

    def set_studio_scale(
        scale: float,
        target: tuple[float, float, float] = (0.0, 0.0, 0.03),
        dusk: bool = False,
    ) -> None:
        """Adapt directional architectural softbox rig to either small tile, pallet, or 3-level home."""
        tgt = mathutils.Vector(target)
        if key_light:
            key_light.location = (tgt.x + 0.85 * scale, tgt.y - 0.72 * scale, tgt.z + 0.56 * scale)
            key_light.data.energy = (32.0 if dusk else 44.0) * (scale ** 2)
            key_light.data.color = (1.00, 0.84, 0.64) if dusk else (1.00, 0.96, 0.90)
            key_light.data.size = 0.56 * scale
            key_light.data.size_y = 0.40 * scale
            key_light.data.use_shadow = True
            key_light.rotation_euler = (tgt - key_light.location).to_track_quat("-Z", "Y").to_euler()
        if fill_light:
            fill_light.location = (tgt.x - 0.90 * scale, tgt.y - 0.50 * scale, tgt.z + 0.44 * scale)
            fill_light.data.energy = (18.0 if dusk else 17.0) * (scale ** 2)
            fill_light.data.color = (0.58, 0.78, 1.00) if dusk else (0.76, 0.88, 1.00)
            fill_light.data.size = 0.92 * scale
            fill_light.data.size_y = 0.60 * scale
            fill_light.data.use_shadow = False
            fill_light.rotation_euler = (tgt - fill_light.location).to_track_quat("-Z", "Y").to_euler()
        if rim_light:
            rim_light.location = (tgt.x - 0.30 * scale, tgt.y + 0.95 * scale, tgt.z + 0.50 * scale)
            rim_light.data.energy = (36.0 if dusk else 32.0) * (scale ** 2)
            rim_light.data.color = (0.72, 0.86, 1.00) if dusk else (0.84, 0.93, 1.00)
            rim_light.data.size = 0.82 * scale
            rim_light.data.size_y = 0.36 * scale
            rim_light.data.use_shadow = False
            rim_light.rotation_euler = (tgt - rim_light.location).to_track_quat("-Z", "Y").to_euler()
        if top_light:
            top_light.location = (tgt.x + 0.05 * scale, tgt.y - 0.05 * scale, tgt.z + 1.35 * scale)
            top_light.data.energy = (8.0 if dusk else 11.0) * (scale ** 2)
            top_light.data.size = 1.15 * scale
            top_light.data.size_y = 1.15 * scale
            top_light.data.use_shadow = False
            top_light.rotation_euler = (tgt - top_light.location).to_track_quat("-Z", "Y").to_euler()

    def set_home_practicals(
        visible: bool,
        carbon_e: float = 1800.0,
        interior_e: float = 650.0,
        dhw_e: float = 520.0,
        cool_e: float = 420.0,
    ) -> None:
        set_obj_vis(carbon_glow_light, visible)
        set_obj_vis(pellet_glow_light, visible)
        set_obj_vis(dhw_glow_light, visible)
        set_obj_vis(cool_basement_light, visible)
        set_obj_vis(interior_l1_light, visible)
        set_obj_vis(interior_l2_light, visible)
        if visible:
            carbon_glow_light.data.energy = carbon_e
            pellet_glow_light.data.energy = carbon_e * 0.26
            dhw_glow_light.data.energy = dhw_e
            cool_basement_light.data.energy = cool_e
            interior_l1_light.data.energy = interior_e
            interior_l2_light.data.energy = interior_e * 0.88

    def spin_wind_rotor(t_s: float, speed_rad_s: float = 2.8) -> None:
        if rotor_obj is None:
            return
        eul = [0.0, 0.0, 0.0]
        eul[rotor_spin_axis] = t_s * speed_rad_s
        rotor_obj.rotation_euler = tuple(eul)

    def set_scene_for_time(t_s: float) -> None:
        act, u = act_at_time(timeline, t_s)
        a_idx = act["index"]

        # Deterministic full state reset
        if bg_node:
            bg_node.inputs["Color"].default_value = (0.016, 0.025, 0.040, 1.0)
            bg_node.inputs["Strength"].default_value = 0.45
        scene.view_settings.exposure = -0.78

        set_group_vis(hero_root, False)
        hero_root.location = (0.0, 0.0, 0.0)
        hero_root.rotation_euler = (0.0, 0.0, 0.0)
        hero_root.scale = (1.0, 1.0, 1.0)
        for n, o in hero_objs.items():
            o.location = diverter_rest_loc if n == "tile_airflow_diverter" else (0.0, 0.0, 0.0)
            o.rotation_euler = (0.0, 0.0, 0.0)

        for nd in clip_z_nodes:
            nd.outputs[0].default_value = 10.0
        for nd in cutaway_amt_nodes:
            nd.outputs[0].default_value = 0.0
        for nd in hvac_clip_z_nodes:
            nd.outputs[0].default_value = 12.0

        set_group_vis(home_root, False)
        home_root.location = (0.0, 0.0, 0.0)
        home_root.rotation_euler = (0.0, 0.0, 0.0)
        for n, o in home_objs.items():
            o.location = home_rest_locs[n]
            o.rotation_euler = (0.0, 0.0, 0.0)

        set_group_vis(catalog_root, False)
        catalog_root.location = (0.0, 0.0, 0.0)
        catalog_root.rotation_euler = (0.0, 0.0, 0.0)
        for n, o in catalog_objs.items():
            o.location = cat_rest_locs[n]
            o.rotation_euler = cat_rest_rots[n]

        set_obj_vis(pallet_obj, False)
        if pallet_obj:
            pallet_obj.location = (0.0, 0.0, 0.0)
            pallet_obj.rotation_euler = (0.0, 0.0, 0.0)

        set_coll_vis(ring1_coll, False)
        set_coll_vis(ion_coll, False)
        set_coll_vis(catalog_power_coll, False)
        set_coll_vis(hvac_particles_coll, False)
        set_group_vis(mold_root, False)
        mold_root.location = (0.0, 0.0, 0.0)
        mold_root.rotation_euler = (0.0, 0.0, 0.0)
        mold_root.scale = (1.0, 1.0, 1.0)
        if mold_jig:
            mold_jig.location = (0.0, 0.0, 0.0)
        set_group_vis(curb_root, False)
        set_obj_vis(nozzle_obj, False)
        set_obj_vis(cf_curve_obj, False)
        set_obj_vis(seam_ring, False)
        set_obj_vis(showcase_plinth, False)
        set_obj_vis(catalog_outlet_light, False)
        set_home_practicals(False)

        if floor_obj:
            set_obj_vis(floor_obj, True)
            floor_obj.location = (0.0, 0.0, -0.0005)

        # --- ACT 1: FACTORY SHIPPING PALLET (a1_b1..b2) -> GLOWING 7-TILE LEGO ARRAY (a1_b3) ---
        if a_idx == 0:
            if u < 0.69 and pallet_obj is not None:
                p = smoothstep(u / 0.69)
                set_obj_vis(pallet_obj, True)
                set_studio_scale(2.8, target=(0.0, 0.0, pallet_ctr_z))
                ang = lerp(math.radians(-68.0), math.radians(-28.0), p)
                rad = lerp(pallet_span_xy * 2.05, pallet_span_xy * 1.55, p)
                cz = lerp(pallet_ctr_z + 1.05, pallet_ctr_z + 0.65, p)
                cam.location = (rad * math.cos(ang), rad * math.sin(ang), cz)
                cam_target.location = (0.0, 0.0, pallet_ctr_z * 0.92)
                cam.data.lens = 38.0
            else:
                p = smoothstep((u - 0.69) / 0.31)
                set_group_vis(hero_root, True)
                set_coll_vis(ring1_coll, True)
                for i, tr in enumerate(ring1_tiles):
                    rx, ry = ring_coords[i + 1]
                    tr.location = (rx, ry, 0.0)
                set_studio_scale(1.65)
                lift = smoothstep((p - 0.14) / 0.45) * 0.115
                hero_root.location = (0.0, 0.0, lift)
                hero_root.rotation_euler = (0.0, 0.0, p * math.radians(28.0))
                set_obj_vis(seam_ring, True)
                seam_ring.location = (0.0, 0.0, 0.002)

                ang = lerp(math.radians(-58.0), math.radians(-26.0), p)
                rad = lerp(1.16, 0.88, p)
                cz = lerp(0.68, 0.42, p)
                cam.location = (rad * math.cos(ang), rad * math.sin(ang), cz)
                cam_target.location = (0.0, 0.0, 0.03 + lift * 0.55)
                cam.data.lens = 38.0

        # --- ACT 2: V3 4 STANDARDIZED BLOCK TYPES PLUGGING TOGETHER + BUILT-IN OUTLET POWER BUS ---
        elif a_idx == 1:
            if catalog_objs and u < act2_single_tile_u:
                u_cat = u / max(0.01, min(1.0, act2_single_tile_u))
                set_group_vis(catalog_root, True)
                set_studio_scale(max(2.6, cat_span_xy * 1.15), target=(cat_ctr[0], cat_ctr[1], cat_ctr[2]))

                # Smooth snap-together curve synced to a2_b1 (exploded) -> a2_b2 (closing) -> a2_b3 ("plug straight in")
                if u_cat < 0.30:
                    exp_f = lerp(1.0, 0.82, smoothstep(u_cat / 0.30))
                elif u_cat < 0.68:
                    exp_f = lerp(0.82, 0.0, smoothstep((u_cat - 0.30) / 0.38))
                else:
                    exp_f = 0.0

                cat_explode_m = timeline["metrics"].get("cat_explode_m", {})
                for cn, co in catalog_objs.items():
                    rl = cat_rest_locs[cn]
                    ev = cat_explode_m.get(cn, [0.0, 0.0, 0.0])
                    co.location = (
                        rl[0] + ev[0] * exp_f,
                        rl[1] + ev[1] * exp_f,
                        rl[2] + ev[2] * exp_f,
                    )
                    co.rotation_euler = cat_rest_rots[cn]

                # Glowing blind-mate 120V AC (emerald) & 48V DC (amber) power pulses lighting up Built-In Outlet!
                if exp_f < 0.25 and (cat_ac_orbs or cat_dc_orbs):
                    set_coll_vis(catalog_power_coll, True)
                    set_obj_vis(catalog_outlet_light, True)
                    pulse = 0.78 + 0.22 * math.sin(t_s * 6.0)
                    catalog_outlet_light.data.energy = 140.0 * pulse * (1.0 - exp_f * 3.0)
                    for k, sp in enumerate(cat_ac_orbs):
                        ph = (u_cat * 2.8 + k / float(max(1, len(cat_ac_orbs)))) % 1.0
                        sp.location = _sample_polyline(cat_ac_route, ph)
                    for k, sp in enumerate(cat_dc_orbs):
                        ph = (u_cat * 2.4 + 0.5 + k / float(max(1, len(cat_dc_orbs)))) % 1.0
                        sp.location = _sample_polyline(cat_dc_route, ph)

                # Frame all 4 standardized block types cleanly on left ~62%, leaving crisp margin before right HUD!
                p = smoothstep(u_cat)
                ang = lerp(math.radians(-104.0), math.radians(-80.0), p)
                rad = lerp(max(cat_span_xy, cat_span_z) * 1.82, max(cat_span_xy, cat_span_z) * 1.58, p)
                cz = lerp(cat_ctr[2] + 0.95, cat_ctr[2] + 0.52, p)
                x_shift = cat_span_xy * 0.28
                cam.location = (
                    cat_ctr[0] + x_shift + rad * math.cos(ang),
                    cat_ctr[1] + rad * math.sin(ang),
                    cz,
                )
                cam_target.location = (cat_ctr[0] + x_shift, cat_ctr[1], cat_ctr[2] + 0.08)
                cam.data.lens = 35.0
            else:
                # Cutaway HeroTile detail + plumber diverter (if final Act 2 beat switches to single_tile)
                u_st = (u - act2_single_tile_u) / max(0.05, 1.0 - act2_single_tile_u) if catalog_objs else u
                set_group_vis(hero_root, True)
                set_studio_scale(1.05)
                exp_f = lerp(0.55, 0.24, smoothstep(u_st))
                cut_f = 1.0
                for pname, obj in hero_objs.items():
                    base_loc = diverter_rest_loc if pname == "tile_airflow_diverter" else (0.0, 0.0, 0.0)
                    dz = explode_dz.get(pname, 0.0) * exp_f
                    obj.location = (base_loc[0], base_loc[1], base_loc[2] + dz)
                if diverter_obj is not None:
                    diverter_obj.rotation_euler = (0.0, 0.0, smoothstep(u_st) * math.radians(90.0))
                for nd in cutaway_amt_nodes:
                    nd.outputs[0].default_value = cut_f
                if ion_particles:
                    set_coll_vis(ion_coll, True)
                    z_lo = 0.015 + explode_dz["tile_cf_anode"] * exp_f
                    z_hi = 0.040 + explode_dz["tile_cf_cathode"] * exp_f
                    for k, (sp, irad, iang) in enumerate(ion_particles):
                        phase = (u_st * 3.5 + k * 0.17) % 1.0
                        sp.location = (
                            irad * math.cos(iang + u_st * 0.8),
                            irad * math.sin(iang + u_st * 0.8),
                            lerp(z_lo, z_hi, phase),
                        )
                ang = lerp(math.radians(-52.0), math.radians(-18.0), u_st)
                rad = lerp(0.60, 0.52, smoothstep(u_st))
                cz = lerp(0.28, 0.22, smoothstep(u_st)) + 0.08 * exp_f
                cam.location = (rad * math.cos(ang), rad * math.sin(ang), cz)
                cam_target.location = (0.0, 0.0, 0.032 + 0.095 * exp_f)
                cam.data.lens = 48.0

        # --- ACT 3: LIVE FACTORY 3DCP + CF CO-EXTRUSION (a3_b1..b2) -> SHIPPING PALLET (a3_b3) ---
        elif a_idx == 2:
            if u < 0.725:
                set_group_vis(hero_root, True)
                set_studio_scale(1.15)
                p = u / 0.725
                idx_f = p * (len(tp_pts) - 1)
                i0 = int(math.floor(idx_f))
                i1 = min(len(tp_pts) - 1, i0 + 1)
                frac = idx_f - i0
                nx = lerp(tp_pts[i0][0], tp_pts[i1][0], frac)
                ny = lerp(tp_pts[i0][1], tp_pts[i1][1], frac)
                nz = lerp(tp_pts[i0][2], tp_pts[i1][2], frac)
                for nd in clip_z_nodes:
                    nd.outputs[0].default_value = nz + 0.0025

                if nozzle_obj:
                    set_obj_vis(nozzle_obj, True)
                    nozzle_obj.location = (nx, ny, nz + 0.001)
                    nozzle_obj.rotation_euler = (0.0, 0.0, 0.0)
                if cf_curve_obj:
                    set_obj_vis(cf_curve_obj, True)
                    cf_curve_obj.data.bevel_factor_end = max(0.01, min(1.0, p * 1.05))

                ang = lerp(math.radians(-58.0), math.radians(-16.0), p)
                cam.location = (0.72 * math.cos(ang), 0.72 * math.sin(ang), 0.37 + 0.06 * p)
                cam_target.location = (nx * 0.20, ny * 0.20, 0.075 + nz * 0.45)
                cam.data.lens = 42.0
            else:
                # Transition to factory-stacked shipping pallet beside finished LEGO block (a3_b3)
                p = smoothstep((u - 0.725) / 0.275)
                set_group_vis(hero_root, True)
                set_obj_vis(pallet_obj, True)
                for nd in clip_z_nodes:
                    nd.outputs[0].default_value = 10.0
                if pallet_obj:
                    pallet_obj.location = (0.28, 0.0, 0.0)
                    pallet_obj.rotation_euler = (0.0, 0.0, math.radians(-14.0))
                hero_root.location = (-0.78, -0.32, 0.0)
                set_studio_scale(2.9, target=(0.0, 0.0, pallet_ctr_z))
                ang = lerp(math.radians(-78.0), math.radians(-52.0), p)
                rad = lerp(2.45, 2.15, p)
                cam.location = (rad * math.cos(ang), rad * math.sin(ang), lerp(1.18, 0.96, p))
                cam_target.location = (0.0, -0.05, pallet_ctr_z * 0.85)
                cam.data.lens = 38.0

        # --- ACT 4: DRAMATIC ORBIT OF 3-LEVEL STACKED LEGO HOME + BLOCK SWAP-OUT (a4_b2) ---
        elif a_idx == 3:
            set_group_vis(home_root, True)
            if floor_obj:
                floor_obj.location = (0.0, 0.0, earth_z_min - 0.02)
            mid_z = 0.5 * (earth_z_min + home_z_max)
            set_studio_scale(home_xy_span * 1.9, target=(0.0, 0.0, mid_z))
            set_home_practicals(True, carbon_e=1800.0, interior_e=680.0)
            spin_wind_rotor(t_s, speed_rad_s=2.6)

            # Animated First Floor single-block wall swap-out synced to a4_b2 (u = 0.35..0.66)
            if swap_obj is not None and 0.34 <= u <= 0.72:
                if u < 0.56:
                    sp = smoothstep((u - 0.34) / 0.16)
                else:
                    sp = 1.0 - smoothstep((u - 0.56) / 0.14)
                slide_m = 0.95 * sp
                swap_obj.location = (
                    swap_rest[0] + swap_out_dir[0] * slide_m,
                    swap_rest[1] + swap_out_dir[1] * slide_m,
                    swap_rest[2] + 0.04 * sp,
                )

            # Sweep architectural 3/4 orbit, elevating smoothly on a4_b3 to crown solar PV & wind turbine
            ang = lerp(math.radians(-112.0), math.radians(-42.0), smoothstep(u))
            rad = lerp(home_xy_span * 2.52, home_xy_span * 2.22, smoothstep(u))
            cz = lerp(2.85, 4.45, smoothstep(u))
            cam.location = (rad * math.cos(ang), rad * math.sin(ang), cz)
            cam_target.location = (0.0, 0.0, lerp(1.90, 2.45, smoothstep((u - 0.60) / 0.40)))
            cam.data.lens = 33.0

        # --- ACT 5: PARTITIONED INSULATED BASEMENT THERMAL ROOM (CARBON + 80-GAL DHW + PELLET) ---
        elif a_idx == 4:
            set_group_vis(home_root, True)
            if floor_obj:
                floor_obj.location = (0.0, 0.0, earth_z_min - 0.02)

            # Smoothly peel First Floor, Second Floor & upper interior outlets upward so the
            # partitioned Basement (Cool Main Basement | R-42 Wall + Type 3 Door | Carbon + DHW + Pellet)
            # opens completely unobstructed!
            peel_p = smoothstep((u - 0.06) / 0.16)
            upper_peel_names = (
                "home_level_ground", "home_level_upper", "home_swap_block",
                "home_outlet_blocks", "home_solar_array", "home_wind_mast", "home_wind_rotor",
            )
            for pname in upper_peel_names:
                pobj = home_objs.get(pname)
                if pobj is not None:
                    if peel_p >= 0.99:
                        set_obj_vis(pobj, False)
                    else:
                        rl = home_rest_locs[pname]
                        pobj.location = (rl[0], rl[1], rl[2] + 9.5 * peel_p)

            # Clip upper-floor vertical HVAC risers cleanly at Basement ceiling slab (Z = +0.08 m) once peeled!
            for nd in hvac_clip_z_nodes:
                nd.outputs[0].default_value = lerp(12.0, 0.08, peel_p)

            is_winter_phase = u >= 0.77
            set_studio_scale(home_xy_span * 1.48, target=basement_target)
            set_home_practicals(
                True,
                carbon_e=2800.0,
                interior_e=260.0,
                dhw_e=680.0,
                cool_e=180.0 if is_winter_phase else 580.0,
            )
            spin_wind_rotor(t_s, speed_rad_s=3.4)

            set_coll_vis(hvac_particles_coll, True)

            # 1. Winter-Only Floor Heat orbs: STRICTLY HIDDEN in Summer (Floor Damper SEALED CLOSED!)
            hot_cx = 0.5 * (hot_lo[0] + hot_hi[0]) if hot_hi[0] > hot_lo[0] else 0.0
            hot_cy = 0.5 * (hot_lo[1] + hot_hi[1]) if hot_hi[1] > hot_lo[1] else 0.4
            for k, sp in enumerate(hot_air_orbs):
                set_obj_vis(sp, is_winter_phase)
                if is_winter_phase:
                    ph = (u * 2.4 + k / float(max(1, len(hot_air_orbs)))) % 1.0
                    if k % 2 == 0:
                        if ph < 0.45:
                            f = ph / 0.45
                            sp.location = (
                                lerp(carbon_ctr[0], hot_cx, f),
                                lerp(carbon_ctr[1], part_ctr[1] + 0.25, f),
                                lerp(carbon_ctr[2] + 0.35, -0.35, f),
                            )
                        else:
                            f = (ph - 0.45) / 0.55
                            sp.location = (lerp(-1.10, 1.10, f), part_ctr[1] + 0.15, -0.195)
                    else:
                        sp.location = (hot_cx, max(0.8, hot_hi[1] - 0.18), lerp(-0.48, 1.25, ph))

            # 2. Year-Round On-Demand DHW Loop orbs: strictly inside Insulated Thermal Room -> 80-gal Tank!
            for k, sp in enumerate(dhw_orbs):
                set_obj_vis(sp, u >= 0.16)
                if u >= 0.16:
                    ph = (u * 2.8 + k / float(max(1, len(dhw_orbs)))) % 1.0
                    if k % 3 == 0:
                        # Carbon Core -> 80-gal Indirect Water Heater internal copper coil
                        sp.location = lerp3(
                            (carbon_ctr[0] + 0.35, carbon_ctr[1], carbon_ctr[2] + 0.10),
                            (dhw_ctr[0] - 0.18, dhw_ctr[1], dhw_ctr[2]),
                            ph,
                        )
                    elif k % 3 == 1:
                        # Pellet Burner backup -> 80-gal Water Heater manifold
                        sp.location = lerp3(
                            (pellet_ctr[0] - 0.25, pellet_ctr[1], pellet_ctr[2] + 0.15),
                            (dhw_ctr[0] + 0.18, dhw_ctr[1], dhw_ctr[2] + 0.15),
                            ph,
                        )
                    else:
                        # Insulated domestic hot water supply rising straight from 80-gal TMV to ceiling bulkhead (Z < 0)
                        sp.location = (0.27, 1.30, lerp(-0.78, -0.06, ph))

            # 3. Cool Subsoil orbs: active in cool Main Basement during Summer (zero floor heat leakage!)
            cool_x0 = cool_lo[0] + 0.20 if cool_hi[0] > cool_lo[0] else -2.15
            cool_y = min(part_ctr[1] - 0.30, 0.5 * (cool_lo[1] + cool_hi[1])) if cool_hi[1] > cool_lo[1] else -0.85
            for k, sp in enumerate(cool_air_orbs):
                set_obj_vis(sp, not is_winter_phase)
                if not is_winter_phase:
                    ph = (u * 2.2 + k / float(max(1, len(cool_air_orbs)))) % 1.0
                    if ph < 0.45:
                        f = ph / 0.45
                        sp.location = (cool_x0, cool_y, lerp(-1.75, -0.52, f))
                    else:
                        f = (ph - 0.45) / 0.55
                        sp.location = (lerp(cool_x0, -0.46, f), cool_y, -0.52)

            # Camera smoothly pushes into the open Partitioned Basement cutaway showing Cool Main Basement,
            # R-42 Partition Wall + Type 3 Door, 1,200 °C Carbon Battery, 80-gal Water Heater & Pellet Burner!
            p = smoothstep(u)
            ang = lerp(math.radians(-86.0), math.radians(-68.0), p)
            rad = lerp(home_xy_span * 1.56, home_xy_span * 1.12, p)
            cz = lerp(2.25, basement_target[2] + 2.80, p)
            cam.location = (
                basement_target[0] + rad * math.cos(ang),
                basement_target[1] + rad * math.sin(ang),
                cz,
            )
            cam_target.location = (
                lerp(basement_target[0] + 0.72, basement_target[0] + 0.98, p),
                lerp(basement_target[1] - 0.12, basement_target[1] + 0.08, p),
                lerp(-1.10, basement_target[2] + 0.08, p),
            )
            cam.data.lens = 34.0

        # --- ACT 6: DESKTOP FDM MOLD TRIPTYCH (a6_b1) -> HERO DUSK 3-LEVEL HOME + PALLET + MOLD (a6_b2..b3) ---
        else:
            if u < 0.40:
                # a6_b1: Crisp close-up of open-source Desktop-FDM Formwork Mold + Cutaway LEGO Block + BMS
                p = smoothstep(u / 0.40)
                set_studio_scale(1.65)
                set_group_vis(hero_root, True)
                hero_root.location = (0.0, 0.0, 0.012)
                hero_root.rotation_euler = (0.0, 0.0, p * math.radians(32.0))
                for nd in cutaway_amt_nodes:
                    nd.outputs[0].default_value = 0.65
                if "tile_wear_cap" in hero_objs:
                    hero_objs["tile_wear_cap"].location = (0.0, 0.0, 0.045)
                set_obj_vis(seam_ring, True)

                set_group_vis(mold_root, True)
                mold_root.location = (-0.42, 0.04, 0.0)
                mold_root.rotation_euler = (0.0, 0.0, math.radians(20.0))
                if mold_jig:
                    mold_jig.location = (0.0, 0.0, 0.055 * p)

                set_group_vis(curb_root, True)
                curb_root.location = (0.42, 0.04, 0.0)
                curb_root.rotation_euler = (0.0, 0.0, math.radians(-22.0))

                ang = lerp(math.radians(-96.0), math.radians(-80.0), p)
                rad = lerp(1.06, 1.20, p)
                cam.location = (rad * math.cos(ang), rad * math.sin(ang), lerp(0.38, 0.44, p))
                cam_target.location = (0.0, 0.02, 0.08)
                cam.data.lens = 38.0
            else:
                # a6_b2..b3: Hero architectural dusk showcase of glowing 3-Level Home + Pallet + Foreground Mold Plinth
                if bg_node:
                    bg_node.inputs["Color"].default_value = (0.012, 0.020, 0.038, 1.0)
                    bg_node.inputs["Strength"].default_value = 0.42
                scene.view_settings.exposure = -0.68

                set_group_vis(home_root, True)
                if floor_obj:
                    floor_obj.location = (0.0, 0.0, earth_z_min - 0.02)
                mid_z = 0.5 * (earth_z_min + home_z_max)
                set_studio_scale(home_xy_span * 2.0, target=(0.0, 0.0, mid_z), dusk=True)
                set_home_practicals(True, carbon_e=2600.0, interior_e=950.0)
                spin_wind_rotor(t_s, speed_rad_s=2.4)

                # True-scale shipping pallet grounded solidly ON TOP of the front-left earth terrace (Z=0)!
                # Left front turf terrace spans X in [-5.40, -2.85], Y in [-4.30, -1.50], Z = 0.0
                if pallet_obj is not None:
                    set_obj_vis(pallet_obj, True)
                    pallet_obj.location = (-3.95, -2.35, 0.0)
                    pallet_obj.rotation_euler = (0.0, 0.0, math.radians(18.0))

                # Grounded DIY Formwork Mold Kit + Cutaway LEGO Block right on the same front-left terrace (Z=0)!
                set_group_vis(mold_root, True)
                mold_root.location = (-4.25, -3.55, 0.0)
                mold_root.scale = (1.45, 1.45, 1.45)
                mold_root.rotation_euler = (0.0, 0.0, math.radians(18.0) + u * 0.4)
                if mold_jig:
                    mold_jig.location = (0.0, 0.0, 0.052)

                set_group_vis(hero_root, True)
                hero_root.location = (-3.35, -3.65, 0.01)
                hero_root.scale = (1.45, 1.45, 1.45)
                hero_root.rotation_euler = (0.0, 0.0, u * math.radians(36.0))
                for nd in cutaway_amt_nodes:
                    nd.outputs[0].default_value = 0.65
                if "tile_wear_cap" in hero_objs:
                    hero_objs["tile_wear_cap"].location = (0.0, 0.0, 0.042)

                # Frame full 3-Level Home + Grounded Pallet & Mold cleanly on left 62%, leaving right clear for CTA!
                p = smoothstep((u - 0.40) / 0.60)
                ang = lerp(math.radians(-88.0), math.radians(-70.0), p)
                rad = lerp(home_xy_span * 2.75, home_xy_span * 2.52, p)
                cam.location = (1.85 + rad * math.cos(ang), rad * math.sin(ang), lerp(3.4, 2.9, p))
                cam_target.location = (1.85, -0.35, 2.05)
                cam.data.lens = 33.0

    t0 = time.time()
    if args.anim_range:
        r_start, r_end, r_step = [int(x) for x in args.anim_range.split(":")]
        rendered_cnt = [0]
        total_cnt = len(worker_frames)

        def _on_frame_pre(scn: Any, _deps: Any = None) -> None:
            f30 = scn.frame_current
            set_scene_for_time((f30 - 1) / float(OUT_FPS))

        def _on_frame_post(scn: Any, _deps: Any = None) -> None:
            rendered_cnt[0] += 1
            if rendered_cnt[0] % 60 == 0 or rendered_cnt[0] == total_cnt:
                print(
                    f"  [Worker {args.worker_id}] rendered {rendered_cnt[0]}/{total_cnt} frames "
                    f"({time.time() - t0:.1f}s)",
                    flush=True,
                )

        bpy.app.handlers.frame_change_pre.clear()
        bpy.app.handlers.render_post.clear()
        bpy.app.handlers.frame_change_pre.append(_on_frame_pre)
        bpy.app.handlers.render_post.append(_on_frame_post)
        scene.frame_start = r_start
        scene.frame_end = r_end
        scene.frame_step = r_step
        scene.render.filepath = str(out_dir / "raw_#####")
        set_scene_for_time((r_start - 1) / float(OUT_FPS))
        bpy.ops.render.render(animation=True)
    else:
        ext = "png" if args.qa_mode else "jpg"
        for idx, f30 in enumerate(worker_frames, start=1):
            t_s = (f30 - 1) / float(OUT_FPS)
            set_scene_for_time(t_s)
            scene.frame_set(f30)
            out_file = out_dir / f"raw_{f30:05d}.{ext}"
            scene.render.filepath = str(out_file)
            bpy.ops.render.render(write_still=True)
            if idx % 50 == 0 or idx == len(worker_frames):
                elapsed = time.time() - t0
                print(f"  [Worker {args.worker_id}] rendered {idx}/{len(worker_frames)} frames ({elapsed:.1f}s)", flush=True)


# ---------------------------------------------------------------------------
# Pillow Clean Documentary HUD Compositor (1920x1080 Native 30 fps)
# ---------------------------------------------------------------------------

def _load_font(size: int, bold: bool = False, mono: bool = False) -> Any:
    from PIL import ImageFont

    if mono:
        cands = ["/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/SFNSMono.ttf"]
    elif bold:
        cands = [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/System/Library/Fonts/HelveticaNeue.ttc",
        ]
    else:
        cands = [
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
    for p in cands:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


class HUDCompositor:
    """Renders crisp, clutter-free 1080p broadcast overlays with exact Basement/First/Second Floor labels."""

    def __init__(self, timeline: dict[str, Any]) -> None:
        self.tl = timeline
        self.metrics = timeline["metrics"]
        self.acts = timeline["acts"]
        self.beats = timeline["beats"]
        self.total_dur = float(timeline["total_duration_s"])

        self.f_hero = _load_font(54, bold=True)
        self.f_title = _load_font(34, bold=True)
        self.f_sub = _load_font(23, bold=False)
        self.f_cap = _load_font(27, bold=True)
        self.f_head = _load_font(20, bold=True)
        self.f_body = _load_font(19, bold=False)
        self.f_badge = _load_font(16, bold=True)
        self.f_mono_b = _load_font(17, mono=True)
        self.f_mono = _load_font(15, mono=True)

    @staticmethod
    def _tw(d: Any, txt: str, fnt: Any) -> int:
        bb = d.textbbox((0, 0), txt, font=fnt)
        return int(bb[2] - bb[0])

    @staticmethod
    def _draw_pill(
        d: Any, x: int, y: int, txt: str, fnt: Any,
        bg: tuple[int, int, int, int],
        border: tuple[int, int, int, int],
        fg: tuple[int, int, int, int],
        px: int = 14, py: int = 7, r: int = 7, width: int = 2,
    ) -> tuple[int, int]:
        bb = d.textbbox((0, 0), txt, font=fnt)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        w, h = int(tw + px * 2), int(th + py * 2)
        d.rounded_rectangle([x, y, x + w, y + h], radius=r, fill=bg, outline=border, width=width)
        d.text((x + px, y + py - bb[1]), txt, fill=fg, font=fnt)
        return w, h

    def _active_beat(self, t_s: float) -> dict[str, Any] | None:
        for b in self.beats:
            if b["start_s"] - 0.05 <= t_s <= b["end_s"] + 0.15:
                return b
        return None

    def _voice_rms(self, beat: dict[str, Any] | None, t_s: float) -> float:
        if not beat:
            return 0.0
        env = beat.get("rms_envelope") or []
        if not env:
            return 0.45 + 0.35 * abs(math.sin(t_s * 11.5))
        rel = max(0.0, min(1.0, (t_s - beat["start_s"]) / max(0.05, beat["duration_s"])))
        idx = min(len(env) - 1, int(rel * len(env)))
        return max(0.0, min(1.0, float(env[idx])))

    def composite(self, raw_rgb_img: Any, f30: int) -> Any:
        from PIL import Image, ImageDraw

        t_s = (f30 - 1) / float(OUT_FPS)
        act, u = act_at_time(self.tl, t_s)
        a_idx = act["index"]
        beat = self._active_beat(t_s)
        m = self.metrics

        base = raw_rgb_img.convert("RGBA")
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # 1. Clean Top Documentary Header Bar (height 58 px)
        d.rectangle([0, 0, W, 58], fill=(6, 11, 20, 218))
        d.line([0, 58, W, 58], fill=(*OI_AMBER, 185), width=2)

        pw, _ = self._draw_pill(
            d, 24, 11, "HEXCELL", self.f_head,
            (24, 58, 92, 245), (*OI_CYAN, 240), (255, 255, 255, 255), px=14, py=7, r=6,
        )
        act_title_clean = act["title"].upper()
        if len(act_title_clean) > 60:
            act_title_clean = act_title_clean[:59] + "…"
        act_label = f"ACT {a_idx + 1} / 6  ·  {act_title_clean}"
        d.text((24 + pw + 16, 19), act_label, fill=(235, 244, 255, 248), font=self.f_badge)

        # Top-right live honest telemetry pill
        if a_idx == 0:
            telem = "NO ON-SITE GANTRY  ·  PICKUP & SEMI READY  ·  4 STANDARDIZED BLOCKS"
            t_col = OI_AMBER
        elif a_idx == 1:
            telem = "4 BLOCK TYPES  ·  BUILT-IN 120V/USB-C OUTLETS  ·  LINTEL POWER BRIDGES"
            t_col = OI_GREEN
        elif a_idx == 2:
            telem = f"FACTORY 3DCP Ø{int(m['nozzle_mm'])} mm  ·  CONTINUOUS CF TOW  ·  PALLET FREIGHT"
            t_col = OI_AMBER
        elif a_idx == 3:
            telem = "BASEMENT · FIRST FLOOR · SECOND FLOOR  ·  DOORS, OUTLETS & SWAP-OUT"
            t_col = OI_GREEN
        elif a_idx == 4:
            telem = (
                f"R-{m['partition_r_value']} THERMAL ROOM  ·  {m['carbon_peak_c']:,} °C CARBON  ·  "
                f"{m['dhw_tank_gal']}-GAL DHW  ·  {m['pellet_eff_pct']}% PELLET"
            )
            t_col = OI_CORAL
        else:
            telem = "OPEN-SOURCE 4-BLOCK STANDARD  ·  RESILIENT HOMES & BUNKERS"
            t_col = OI_CYAN

        tw_t = self._tw(d, telem, self.f_mono) + 28
        self._draw_pill(
            d, W - tw_t - 24, 13, telem, self.f_mono,
            (11, 20, 34, 236), (*t_col, 220), (242, 248, 255, 252), px=14, py=6, r=6, width=1,
        )

        # 2. Active AI Speaker Pill + Live Voice-Reactive Waveform (top-left below header)
        if beat and not (a_idx == 0 and t_s < 3.6):
            spk = str(beat.get("speaker", "narrator")).lower()
            if "skeptic" in spk:
                s_lbl, s_col = "MARCUS VANCE · INVESTOR", OI_CORAL
            elif "engineer" in spk:
                s_lbl, s_col = "DR. MAYA CHEN · ENGINEER", OI_GREEN
            else:
                s_lbl, s_col = "FOUNDER · LEAD NARRATOR", OI_AMBER

            rms = self._voice_rms(beat, t_s)
            bx0, by0 = 24, 74
            pill_w = self._tw(d, s_lbl, self.f_badge) + 104
            d.rounded_rectangle(
                [bx0, by0, bx0 + pill_w, by0 + 36], radius=8,
                fill=(8, 14, 24, 226), outline=(*s_col, 225), width=2,
            )
            d.text((bx0 + 14, by0 + 9), s_lbl, fill=(*s_col, 255), font=self.f_badge)
            wx0 = bx0 + pill_w - 72
            for bi in range(7):
                wave_mod = 0.45 + 0.55 * abs(math.sin(t_s * 14.0 + bi * 1.05))
                bh = max(4, int(20 * rms * wave_mod))
                d.rounded_rectangle(
                    [wx0 + bi * 8, by0 + 18 - bh // 2, wx0 + bi * 8 + 5, by0 + 18 + bh // 2],
                    radius=2, fill=(*s_col, 245),
                )

        # 3. Act-Specific High-Value Informational Overlays (opaque dark glass, zero overlap!)
        # Act 1: Opening Title Card (t < 3.8s) -> Factory Pallet Logistics Callout Card
        if a_idx == 0:
            if t_s < 3.8:
                fade = 1.0 if t_s < 2.6 else max(0.0, (3.8 - t_s) / 1.2)
                cx0, cy0 = W // 2 - 590, H // 2 - 145
                d.rounded_rectangle(
                    [cx0, cy0, cx0 + 1180, cy0 + 275], radius=16,
                    fill=(6, 12, 22, int(226 * fade)), outline=(*OI_AMBER, int(240 * fade)), width=3,
                )
                rows = [
                    ("HEXCELL", self.f_hero, (*OI_AMBER, int(255 * fade)), -114),
                    ("Four Standardized Structural Battery LEGO Blocks", self.f_title, (248, 252, 255, int(255 * fade)), -44),
                    ("Plug-Together Built-In Outlets  ·  Pickup & Semi Ready  ·  Zero Demolition Swap-Out", self.f_sub, (*OI_CYAN, int(255 * fade)), 18),
                    ("Basement R-42 Thermal Room  ·  1,200 °C Carbon + 80-Gal DHW + 91% Pellet Backup", self.f_body, (218, 232, 246, int(245 * fade)), 66),
                ]
                for txt, fnt, col, dy in rows:
                    d.text(((W - self._tw(d, txt, fnt)) // 2, H // 2 + dy), txt, fill=col, font=fnt)
            elif u < 0.69:
                cw, ch = 556, 216
                cx0, cy0 = W - cw - 24, 82
                d.rounded_rectangle(
                    [cx0, cy0, cx0 + cw, cy0 + ch], radius=12,
                    fill=(7, 13, 24, 228), outline=(*OI_AMBER, 225), width=2,
                )
                d.text((cx0 + 18, cy0 + 14), "NO ON-SITE GANTRY  ·  PICKUP & SEMI READY", fill=(*OI_AMBER, 255), font=self.f_badge)
                d.line([cx0 + 18, cy0 + 40, cx0 + cw - 18, cy0 + 40], fill=(95, 120, 150, 150), width=1)
                specs = [
                    ("Pickup Bed Load", f"{m['pickup_bed_blocks']} blocks  (≈ {m['pickup_payload_kg']:,} kg)", OI_WHITE),
                    ("53-ft Semi Flatbed", f"{m['semi_truck_blocks']:,} blocks  (≈ {m['semi_payload_t']:.1f} tonnes)", OI_CYAN),
                    ("Standard LEGO Block", f"{int(m['flat_mm'])}×{int(m['height_mm'])} mm · {m['mass_kg']:.1f} kg · {m['mpa']:.0f} MPa", OI_GREEN),
                    ("Modular Durability", "Swap any block — zero demolition", OI_GOLD),
                ]
                for si, (sk, sv, sc) in enumerate(specs):
                    yy = cy0 + 52 + si * 38
                    d.text((cx0 + 18, yy), sk + ":", fill=(186, 204, 226, 245), font=self.f_mono)
                    d.text((cx0 + 210, yy), sv, fill=(*sc, 255), font=self.f_mono)

        # Act 2: V3 Four Standardized Plug-Together Block Types + Built-In Wall Outlet Power Bus
        if a_idx == 1 and u > 0.08:
            lw, lh_card = 564, 336
            lx0, ly0 = W - lw - 24, 82
            d.rounded_rectangle(
                [lx0, ly0, lx0 + lw, ly0 + lh_card], radius=12,
                fill=(7, 13, 24, 232), outline=(*OI_GREEN, 225), width=2,
            )
            d.text((lx0 + 18, ly0 + 14), "4 STANDARDIZED PLUG-TOGETHER BLOCK TYPES", fill=(*OI_AMBER, 255), font=self.f_badge)
            d.line([lx0 + 18, ly0 + 40, lx0 + lw - 18, ly0 + 40], fill=(90, 120, 150, 145), width=1)
            cat_rows = [
                (OI_CYAN,        "TYPE 1 · FLOOR / ROOF DECK", "Underfloor plenums · EPDM seal · Plumber diverter"),
                ((16, 185, 129), "TYPE 2 · WALL + BUILT-IN OUTLET", "120V NEMA duplex + 100W USB-C PD (≥12mm isolated)"),
                (OI_AMBER,       "TYPE 3 · SINGLE DOOR FRAME", "914×2,080 mm · CF lintel + over-door power bridge"),
                (OI_CORAL,       "TYPE 4 · DOUBLE DOOR FRAME", "1,828×2,080 mm · Deep CF box lintel + twin bridges"),
            ]
            for li, (sw, lhead, lsub) in enumerate(cat_rows):
                yy = ly0 + 52 + li * 62
                d.rounded_rectangle([lx0 + 18, yy + 3, lx0 + 27, yy + 46], radius=3, fill=(*sw, 255))
                d.text((lx0 + 38, yy), lhead, fill=(*sw, 255), font=self.f_badge)
                d.text((lx0 + 38, yy + 22), lsub, fill=(234, 243, 252, 248), font=self.f_mono)

            d.line([lx0 + 18, ly0 + 300, lx0 + lw - 18, ly0 + 300], fill=(90, 120, 150, 130), width=1)
            d.text(
                (lx0 + 18, ly0 + 308),
                "EMERALD: 120V AC QUICK-CONNECT   ·   AMBER: 48V SELV DC BUS",
                fill=(*OI_GOLD, 255), font=self.f_mono,
            )

            if u >= 0.50:
                msg = "BUILT-IN WALL OUTLET LIVE  ·  120V AC + 100W USB-C PD"
                pw_s = self._tw(d, msg, self.f_badge) + 32
                self._draw_pill(
                    d, W - pw_s - 24, ly0 + lh_card + 12, msg,
                    self.f_badge, (10, 38, 28, 236), (*OI_GREEN, 245), (225, 255, 240, 255), px=16, py=9, r=8,
                )
            else:
                msg = "SNAP-TOGETHER BLIND-MATE PLUGS  ·  ZERO WALL CHASING"
                pw_s = self._tw(d, msg, self.f_badge) + 32
                self._draw_pill(
                    d, W - pw_s - 24, ly0 + lh_card + 12, msg,
                    self.f_badge, (14, 28, 46, 234), (*OI_CYAN, 235), (235, 248, 255, 255), px=16, py=9, r=8,
                )

        # Act 3: Live Factory 3DCP Telemetry Bar (a3_b1..b2) -> Shipping Pallet Callout (a3_b3)
        if a_idx == 2:
            if u < 0.725:
                p = u / 0.725
                n_lay = int(self.tl["n_toolpath_layers"])
                cur_l = min(n_lay, max(1, int(p * n_lay) + 1))
                cur_z = p * m["height_mm"]
                bx0, by0, bw_card = W - 442, 82, 418
                d.rounded_rectangle(
                    [bx0, by0, bx0 + bw_card, by0 + 116], radius=10,
                    fill=(8, 14, 24, 230), outline=(*OI_AMBER, 225), width=2,
                )
                d.text((bx0 + 16, by0 + 12), f"FACTORY 3DCP LINE  ·  LAYER {cur_l:02d}/{n_lay:02d}", fill=(*OI_AMBER, 255), font=self.f_badge)
                d.text((bx0 + 16, by0 + 40), f"Z = {cur_z:4.1f} / {m['height_mm']:.0f} mm  ·  NOZZLE Ø{int(m['nozzle_mm'])} mm + CF", fill=(238, 245, 252, 255), font=self.f_mono)
                d.rounded_rectangle([bx0 + 16, by0 + 74, bx0 + bw_card - 16, by0 + 94], radius=5, fill=(26, 36, 52, 230))
                fw = max(10, int((bw_card - 32) * p))
                d.rounded_rectangle([bx0 + 16, by0 + 74, bx0 + 16 + fw, by0 + 94], radius=5, fill=(*OI_AMBER, 255))
            else:
                msg = f"PALLETIZED FREIGHT  ·  {m['pickup_bed_blocks']} BLOCKS/PICKUP · {m['semi_truck_blocks']:,}/SEMI"
                pw_s = self._tw(d, msg, self.f_badge) + 32
                self._draw_pill(
                    d, W - pw_s - 24, 82, msg,
                    self.f_badge, (10, 28, 46, 234), (*OI_CYAN, 235), (255, 255, 255, 255), px=16, py=10, r=8,
                )

        # Act 4: 3-Level Stacked Architecture Callout (EXACT floor names: Basement, First Floor, Second Floor!)
        if a_idx == 3:
            cw, ch = 528, 224
            cx0, cy0 = W - cw - 24, 82
            d.rounded_rectangle(
                [cx0, cy0, cx0 + cw, cy0 + ch], radius=12,
                fill=(7, 13, 24, 230), outline=(*OI_GREEN, 225), width=2,
            )
            d.text((cx0 + 18, cy0 + 14), "3-LEVEL STACKED LEGO HOME  ·  ALL 4 BLOCK TYPES", fill=(*OI_GREEN, 255), font=self.f_badge)
            d.line([cx0 + 18, cy0 + 40, cx0 + cw - 18, cy0 + 40], fill=(90, 120, 150, 140), width=1)
            floors = [
                ("SECOND FLOOR", f"Solar ({m['solar_pv_kw']:.1f} kW) + Wind ({m['wind_turbine_kw']:.1f} kW) · Type 3 Single Door", OI_CYAN),
                ("FIRST FLOOR",  "Type 4 Double Door · Built-In Outlets · Wall Swap-Out", OI_AMBER),
                ("BASEMENT",     f"Cool Main Basement | R-{m['partition_r_value']} Thermal Room + {m['dhw_tank_gal']}-Gal DHW", OI_CORAL),
            ]
            for fi, (fl_lbl, fl_desc, fl_col) in enumerate(floors):
                yy = cy0 + 52 + fi * 54
                d.rounded_rectangle([cx0 + 18, yy + 3, cx0 + 26, yy + 40], radius=3, fill=(*fl_col, 255))
                d.text((cx0 + 36, yy), fl_lbl, fill=(*fl_col, 255), font=self.f_badge)
                d.text((cx0 + 36, yy + 21), fl_desc, fill=(236, 244, 252, 248), font=self.f_mono)

            if 0.34 <= u <= 0.72:
                if u < 0.56:
                    msg = "FIRST FLOOR WALL SWAP-OUT  ·  ZERO DEMOLITION"
                    pw_s = self._tw(d, msg, self.f_badge) + 32
                    self._draw_pill(
                        d, W - pw_s - 24, cy0 + ch + 14, msg,
                        self.f_badge, (44, 18, 10, 236), (*OI_CORAL, 245), (255, 236, 220, 255), px=16, py=9, r=8,
                    )
                else:
                    msg = "NEW LEGO BLOCK LOCKED  ·  120V AC + 48V DC RESTORED"
                    pw_s = self._tw(d, msg, self.f_badge) + 32
                    self._draw_pill(
                        d, W - pw_s - 24, cy0 + ch + 14, msg,
                        self.f_badge, (10, 38, 28, 236), (*OI_GREEN, 245), (225, 255, 240, 255), px=16, py=9, r=8,
                    )

        # Act 5: Partitioned Insulated Basement Thermal Room & Strict Demand-Only Gating Card
        if a_idx == 4 and u >= 0.14:
            fade = min(1.0, (u - 0.14) / 0.12)
            is_winter_phase = u >= 0.77
            cw, ch = 688, 412
            cx0, cy0 = W - cw - 24, 82
            d.rounded_rectangle(
                [cx0, cy0, cx0 + cw, cy0 + ch], radius=14,
                fill=(7, 13, 24, int(236 * fade)), outline=(*OI_CORAL, int(234 * fade)), width=2,
            )
            d.text(
                (cx0 + 22, cy0 + 16),
                f"PARTITIONED BASEMENT THERMAL ROOM (R-{m['partition_r_value']} WALL + TYPE 3 DOOR)",
                fill=(*OI_AMBER, int(255 * fade)), font=self.f_badge,
            )
            d.line([cx0 + 22, cy0 + 44, cx0 + cw - 22, cy0 + 44], fill=(90, 120, 150, int(145 * fade)), width=1)

            damper_val = (
                f"OPEN IN WINTER · Radiant Floor Heat Active (<{m['damper_leakage_pct']:.1f}% seal)"
                if is_winter_phase
                else f"SEALED CLOSED (0% Floor Heat) · Cool {m['subsoil_temp_c']:.1f} °C Subsoil Active"
            )
            rows = [
                (
                    "WINTER-ONLY FLOOR DAMPER (SEALED IN SUMMER)",
                    damper_val,
                    OI_AMBER if is_winter_phase else OI_CYAN,
                ),
                (
                    f"YEAR-ROUND ON-DEMAND {m['dhw_tank_gal']}-GAL WATER HEATER",
                    f"{m['dhw_tank_l']} L Indirect · {m['dhw_tmv_output_f']} °F TMV · ~{m['dhw_recoveries']} recoveries/charge (0 floor leak)",
                    OI_GOLD,
                ),
                (
                    f"{m['pellet_eff_pct']}% PELLET BACKUP ({m['pellet_kw_th']:.0f} kW_th SEALED DIRECT-VENT)",
                    f"Backs up Carbon Core, On-Demand DHW & Winter Floors ({m['pellet_hopper_kg']} kg)",
                    OI_CORAL,
                ),
                (
                    f"{m['carbon_peak_c']:,} °C SUPERHEATED CARBON BATTERY ({m['carbon_kwh_th']:,.0f} kWh_th)",
                    f"Isolated inside R-{m['partition_r_value']} vault (< {m['standby_loss_w']} W standby loss to Main Basement)",
                    OI_AMBER,
                ),
                (
                    "48V STRUCTURAL SHELL (BASEMENT / FIRST / SECOND FLOOR)",
                    f"{m['shell_kwh_lo']:.1f}–{m['shell_kwh_hi']:.1f} kWh_e Fireproof Backup · {m['solar_pv_kw']:.1f} kW PV + {m['wind_turbine_kw']:.1f} kW Wind",
                    OI_GREEN,
                ),
            ]
            for ri, (k_txt, v_txt, v_col) in enumerate(rows):
                ry = cy0 + 56 + ri * 68
                d.rounded_rectangle([cx0 + 22, ry + 3, cx0 + 30, ry + 48], radius=3, fill=(*v_col, int(255 * fade)))
                d.text((cx0 + 42, ry), k_txt, fill=(*v_col, int(255 * fade)), font=self.f_badge)
                d.text((cx0 + 42, ry + 23), v_txt, fill=(232, 242, 252, int(248 * fade)), font=self.f_mono)

            # Live mode badge right below card
            mode_badge = (
                "SEASON: WINTER HEAT  ·  FLOOR DAMPER OPEN + DHW ACTIVE"
                if is_winter_phase
                else "SEASON: SUMMER COOL  ·  FLOOR DAMPER SEALED · ON-DEMAND DHW ONLY"
            )
            mb_col = OI_AMBER if is_winter_phase else OI_CYAN
            mb_bg = (42, 24, 10, int(236 * fade)) if is_winter_phase else (10, 30, 46, int(236 * fade))
            pw_m = self._tw(d, mode_badge, self.f_badge) + 32
            self._draw_pill(
                d, W - pw_m - 24, cy0 + ch + 12, mode_badge,
                self.f_badge, mb_bg, (*mb_col, int(242 * fade)), (248, 252, 255, int(255 * fade)), px=16, py=9, r=8,
            )

        # Act 6: Open-Source Roadmap CTA Card (clean right-hand glass panel — zero overlap with rooftop!)
        if a_idx == 5 and u >= 0.41:
            fade = min(1.0, (u - 0.41) / 0.12)
            cw, ch = 648, 396
            cx0, cy0 = W - cw - 24, 82
            d.rounded_rectangle(
                [cx0, cy0, cx0 + cw, cy0 + ch], radius=14,
                fill=(6, 13, 24, int(234 * fade)), outline=(*OI_CYAN, int(235 * fade)), width=2,
            )
            d.text((cx0 + 22, cy0 + 18), "STANDARDIZE FOUR BLOCKS  ·  OPEN-SOURCE ROADMAP", fill=(*OI_AMBER, int(255 * fade)), font=self.f_head)
            d.line([cx0 + 22, cy0 + 50, cx0 + cw - 22, cy0 + 50], fill=(90, 120, 150, int(145 * fade)), width=1)
            cta_steps = [
                ("01  4 STANDARDIZED PLUG-TOGETHER BLOCKS", "Floor/Roof, Wall + Built-In Outlet, Single & Double Doors", OI_WHITE),
                ("02  FACTORY 3DCP, PALLETS & DIY FDM MOLD", "80 blocks/pickup · 1,920/semi — zero on-site gantry", OI_CYAN),
                ("03  R-42 BASEMENT THERMAL ROOM", "1,200 °C Carbon + 80-gal DHW + 91% Pellet · Winter-only floors", OI_GREEN),
                ("04  INTERACTIVE HEXCELL V3 STUDIO", "Snap blocks, trace outlet power & test summer DHW live", OI_GOLD),
            ]
            for si, (st_h, st_b, st_c) in enumerate(cta_steps):
                yy = cy0 + 66 + si * 78
                d.rounded_rectangle([cx0 + 22, yy + 4, cx0 + 30, yy + 52], radius=3, fill=(*st_c, int(255 * fade)))
                d.text((cx0 + 42, yy), st_h, fill=(*st_c, int(255 * fade)), font=self.f_badge)
                d.text((cx0 + 42, yy + 25), st_b, fill=(230, 240, 250, int(248 * fade)), font=self.f_mono)

        # 4. Crisp Burned-In Synced Subtitles (bottom-center, max 2 clean lines)
        if beat and beat.get("text"):
            sub_txt = self._subtitle_slice(beat, t_s)
            if sub_txt:
                wrapped = textwrap.wrap(sub_txt, width=68)[:2]
                lh = 37
                max_tw = max(self._tw(d, ln, self.f_cap) for ln in wrapped)
                bw = max_tw + 52
                bh = len(wrapped) * lh + 22
                xb = (W - bw) // 2
                yb = H - 30 - bh
                d.rounded_rectangle(
                    [xb, yb, xb + bw, yb + bh], radius=10,
                    fill=(4, 8, 16, 224), outline=(120, 152, 188, 128), width=1,
                )
                for k, ln in enumerate(wrapped):
                    d.text(((W - self._tw(d, ln, self.f_cap)) // 2, yb + 11 + k * lh), ln, fill=(252, 254, 255, 255), font=self.f_cap)

        # 5. Bottom Hairline Chapter Progress Bar with 6-Act Tick Markers
        d.rectangle([0, H - 6, W, H], fill=(18, 28, 42, 220))
        prog_x = int(W * max(0.0, min(1.0, t_s / max(0.1, self.total_dur))))
        d.rectangle([0, H - 6, prog_x, H], fill=(*OI_AMBER, 255))
        for a in self.acts[1:]:
            tx = int(W * (a["start_s"] / max(0.1, self.total_dur)))
            d.rectangle([tx - 1, H - 8, tx + 1, H], fill=(240, 248, 255, 210))

        return Image.alpha_composite(base, ov).convert("RGB")

    @staticmethod
    def _subtitle_slice(beat: dict[str, Any], t_s: float) -> str:
        full_text = str(beat.get("text", "")).strip()
        if not full_text:
            return ""
        words = full_text.split()
        if len(words) <= 18:
            return full_text

        n_chunks = max(2, math.ceil(len(words) / 15.0))
        chunk_sz = math.ceil(len(words) / n_chunks)
        chunks = [" ".join(words[i : i + chunk_sz]) for i in range(0, len(words), chunk_sz)]

        wt = beat.get("word_timings") or []
        rel_t = t_s - beat["start_s"]
        if wt and len(wt) >= len(words) // 2:
            w_idx = 0
            for i, w in enumerate(wt):
                w_start = float(w.get("start", 0.0))
                if rel_t >= w_start:
                    w_idx = i
            prop = w_idx / max(1, len(wt))
            c_idx = min(len(chunks) - 1, int(prop * len(chunks)))
            return chunks[c_idx]

        prop = max(0.0, min(0.999, rel_t / max(0.2, beat["duration_s"])))
        c_idx = min(len(chunks) - 1, int(prop * len(chunks)))
        return chunks[c_idx]


# ---------------------------------------------------------------------------
# Procedural Ducked Ambient Music Bed + -16 LUFS Audio Master
# ---------------------------------------------------------------------------

def build_mastered_soundtrack(timeline: dict[str, Any], out_wav: Path, sr: int = 48000) -> None:
    """Mix local AI master_narration.wav with a subtle ducked architectural synth bed at -16 LUFS."""
    master_narration = Path(timeline["master_wav"])
    dur_s = float(timeline["total_duration_s"])
    n_tot = int(round(dur_s * sr))

    with tempfile.TemporaryDirectory() as tmp:
        mono_wav = Path(tmp) / "narr_48k.wav"
        subprocess.run(
            [
                "ffmpeg", "-loglevel", "error", "-y",
                "-i", str(master_narration),
                "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le",
                str(mono_wav),
            ],
            check=True,
        )
        with wave.open(str(mono_wav), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        vo_raw = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0

    vo = np.zeros(n_tot, dtype=np.float64)
    n_copy = min(n_tot, len(vo_raw))
    vo[:n_copy] = vo_raw[:n_copy]

    t = np.linspace(0.0, dur_s, n_tot, endpoint=False, dtype=np.float64)
    L = np.zeros(n_tot, dtype=np.float64)
    R = np.zeros(n_tot, dtype=np.float64)

    def add_pad(t0: float, t1: float, freqs: list[float], amp: float = 0.085, swell: float = 2.4) -> None:
        i0 = max(0, int(t0 * sr))
        i1 = min(n_tot, int(t1 * sr))
        if i1 <= i0:
            return
        tt = np.linspace(0.0, (i1 - i0) / float(sr), i1 - i0, endpoint=False)
        env = np.clip(np.minimum(tt / swell, (tt[-1] - tt) / swell), 0.0, 1.0)
        sl = np.zeros_like(tt)
        sr_ = np.zeros_like(tt)
        for k, f0 in enumerate(freqs):
            det = 0.0025 * (k + 1)
            lfo = 1.0 + 0.04 * np.sin(2.0 * math.pi * (0.11 + 0.025 * k) * tt)
            sl += (np.sin(2.0 * math.pi * f0 * (1.0 - det) * tt) + 0.28 * np.sin(4.0 * math.pi * f0 * (1.0 - det) * tt)) * lfo
            sr_ += (np.sin(2.0 * math.pi * f0 * (1.0 + det) * tt) + 0.28 * np.sin(4.0 * math.pi * f0 * (1.0 + det) * tt)) * lfo
        norm = max(1, len(freqs))
        L[i0:i1] += (sl / norm) * env * amp
        R[i0:i1] += (sr_ / norm) * env * amp

    def add_chime(tc: float, freq: float, amp: float = 0.055, dur: float = 1.1, pan: float = 0.0) -> None:
        i0 = int(tc * sr)
        cl = min(n_tot - i0, int(dur * sr))
        if i0 < 0 or cl <= 0:
            return
        tt = np.linspace(0.0, cl / float(sr), cl, endpoint=False)
        env = np.minimum(1.0, tt / 0.015) * np.exp(-tt * 3.4)
        sig = (np.sin(2.0 * math.pi * freq * tt) + 0.30 * np.sin(4.0 * math.pi * freq * tt)) * env * amp
        L[i0 : i0 + cl] += sig * math.cos((pan + 1.0) * math.pi * 0.25)
        R[i0 : i0 + cl] += sig * math.sin((pan + 1.0) * math.pi * 0.25)

    act_chords = [
        [110.00, 164.81, 220.00, 329.63],
        [130.81, 196.00, 246.94, 329.63],
        [146.83, 220.00, 293.66, 369.99],
        [123.47, 185.00, 246.94, 329.63],
        [98.00,  146.83, 196.00, 293.66],
        [130.81, 164.81, 196.00, 293.66, 392.00],
    ]
    chime_freqs = [523.25, 587.33, 659.25, 783.99, 659.25, 880.00]
    for idx, act in enumerate(timeline["acts"]):
        add_pad(max(0.0, act["start_s"] - 1.2), min(dur_s, act["end_s"] + 1.2), act_chords[idx % 6])
        if idx > 0:
            add_chime(act["start_s"], chime_freqs[idx % 6], amp=0.048, pan=-0.25 + 0.1 * idx)

    fo = np.clip((dur_s - t) / 2.2, 0.0, 1.0)
    L *= fo
    R *= fo

    win = int(0.08 * sr)
    rms_env = np.sqrt(np.convolve(vo * vo, np.ones(win) / win, mode="same"))
    speech = np.clip(rms_env / 0.038, 0.0, 1.0)
    duck = np.empty_like(speech)
    cur = 0.0
    aa = math.exp(-1.0 / (0.035 * sr))
    ar = math.exp(-1.0 / (0.28 * sr))
    for i in range(0, len(speech), 64):
        mx = float(np.max(speech[i : i + 64]))
        c = aa if mx > cur else ar
        cur = mx + (cur - mx) * (c ** 64)
        duck[i : i + 64] = cur

    music_gain = 1.0 - 0.78 * duck
    mix_l = L * music_gain * 0.42 + vo * 0.92
    mix_r = R * music_gain * 0.42 + vo * 0.92
    pk = max(1e-6, float(np.max(np.abs([mix_l, mix_r]))))
    pcm = (np.clip(np.stack([mix_l, mix_r], axis=1) * (0.85 / pk), -1.0, 1.0) * 32767.0).astype(np.int16)

    with tempfile.TemporaryDirectory() as tmp:
        raw_mix = Path(tmp) / "mix_raw.wav"
        with wave.open(str(raw_mix), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-loglevel", "error", "-y",
                "-i", str(raw_mix),
                "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
                "-ar", str(sr), "-ac", "2",
                str(out_wav),
            ],
            check=True,
        )
    print(f"[Audio] Mastered broadcast soundtrack -> {out_wav} (-16 LUFS, {dur_s:.2f}s)")


# ---------------------------------------------------------------------------
# Full Orchestrator: Parallel Blender EEVEE -> Pillow HUD -> FFmpeg Pipe MP4
# ---------------------------------------------------------------------------

def launch_parallel_blender_renders(
    timeline_json: Path,
    frames_dir: Path,
    frames_to_render: list[int],
    workers: int,
    eevee_samples: int,
    qa_mode: bool = False,
    raytracing: bool = False,
    res_pct: int = 75,
    anim_step: int = 0,
) -> None:
    """Split frame list across parallel Blender 5.3 headless EEVEE processes."""
    n_workers = max(1, min(workers, len(frames_to_render)))
    chunks: list[list[int]] = []
    chunk_sz = math.ceil(len(frames_to_render) / n_workers)
    for k in range(0, len(frames_to_render), chunk_sz):
        chunks.append(frames_to_render[k : k + chunk_sz])

    print(
        f"[Blender] Rendering {len(frames_to_render)} EEVEE frames ({res_pct if not qa_mode else 100}% of 1080p) "
        f"across {len(chunks)} worker(s) (samples={eevee_samples}, qa={qa_mode})..."
    )
    t0 = time.time()
    procs: list[tuple[int, subprocess.Popen[str]]] = []
    for wi, ch in enumerate(chunks):
        cmd = [
            str(BLENDER_BIN),
            "--background",
            "--python", str(Path(__file__).resolve()),
            "--",
            "--blender-worker",
            "--worker-id", str(wi),
            "--timeline-json", str(timeline_json),
            "--frames-dir", str(frames_dir),
            "--eevee-samples", str(eevee_samples),
            "--res-pct", str(res_pct),
        ]
        if anim_step > 0 and not qa_mode:
            cmd.extend(["--anim-range", f"{ch[0]}:{ch[-1]}:{anim_step}"])
        else:
            cmd.extend(["--frame-list", ",".join(str(x) for x in ch)])
        if qa_mode:
            cmd.append("--qa-mode")
        if raytracing:
            cmd.append("--raytracing")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        procs.append((wi, p))

    import threading

    failed = False
    tail_bufs: dict[int, list[str]] = {wi: [] for wi, _ in procs}

    def _drain(wi: int, proc: subprocess.Popen[str]) -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            s = line.rstrip("\r\n")
            tail_bufs[wi].append(s)
            if len(tail_bufs[wi]) > 40:
                tail_bufs[wi].pop(0)
            if "[Worker" in s or "Error" in s or "Traceback" in s:
                print(s, flush=True)

    threads = [threading.Thread(target=_drain, args=(wi, p), daemon=True) for wi, p in procs]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    for wi, p in procs:
        p.wait()
        if p.returncode != 0:
            print(f"[ERROR] Blender worker {wi} exited with code {p.returncode}", flush=True)
            print("\n".join(tail_bufs[wi]), flush=True)
            failed = True
    if failed:
        raise RuntimeError("One or more Blender EEVEE workers failed!")
    dt = time.time() - t0
    print(f"[Blender] Finished {len(frames_to_render)} frames in {dt:.1f}s ({dt / max(1, len(frames_to_render)):.3f}s/frame)")


def run_qa_only(timeline: dict[str, Any], workers: int = 3) -> None:
    """Render ONLY the 6 act QA stills + Pillow HUD into video/qa_frames/act1.png..act6.png."""
    from PIL import Image

    QA_FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    hud = HUDCompositor(timeline)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        tl_json = tmp_dir / "timeline.json"
        tl_json.write_text(json.dumps(timeline), encoding="utf-8")
        raw_dir = tmp_dir / "qa_raw"
        qa_f30s = timeline["qa_frames_30"]
        launch_parallel_blender_renders(
            tl_json, raw_dir, qa_f30s, workers=min(workers, 3), eevee_samples=14, qa_mode=True, raytracing=True
        )
        for idx, f30 in enumerate(qa_f30s, start=1):
            src = raw_dir / f"raw_{f30:05d}.png"
            img = Image.open(src).convert("RGB")
            comp = hud.composite(img, f30)
            dst = QA_FRAMES_DIR / f"act{idx}.png"
            comp.save(dst, compress_level=3)
            print(f"[QA] Saved {dst} (f={f30}, t={(f30-1)/OUT_FPS:.2f}s)")


def run_full_render(
    timeline: dict[str, Any],
    render_fps: int = 10,
    workers: int = 3,
    eevee_samples: int = 6,
    raytracing: bool = False,
    res_pct: int = 75,
) -> None:
    """Render full 1080p 30 fps pitch film, 6 high-res QA frames, and broadcast -16 LUFS H.264 MP4."""
    from PIL import Image

    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    QA_FRAMES_DIR.mkdir(parents=True, exist_ok=True)

    total_f30 = int(timeline["total_frames_30"])
    step = max(1, round(OUT_FPS / max(1, render_fps)))
    frames_to_render = list(range(1, total_f30 + 1, step))

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        tl_json = tmp_dir / "timeline.json"
        tl_json.write_text(json.dumps(timeline), encoding="utf-8")
        raw_dir = tmp_dir / "raw_frames"
        soundtrack_wav = tmp_dir / "soundtrack_16lufs.wav"

        build_mastered_soundtrack(timeline, soundtrack_wav)

        launch_parallel_blender_renders(
            tl_json, raw_dir, frames_to_render,
            workers=workers, eevee_samples=eevee_samples, qa_mode=False,
            raytracing=raytracing, res_pct=res_pct, anim_step=step,
        )

        qa_raw_dir = tmp_dir / "qa_raw"
        qa_f30s = timeline["qa_frames_30"]
        launch_parallel_blender_renders(
            tl_json, qa_raw_dir, qa_f30s,
            workers=min(workers, 3), eevee_samples=14, qa_mode=True, raytracing=True, res_pct=100,
        )

        hud = HUDCompositor(timeline)
        for idx, qf in enumerate(qa_f30s, start=1):
            q_im = Image.open(qa_raw_dir / f"raw_{qf:05d}.png").convert("RGB")
            hud.composite(q_im, qf).save(QA_FRAMES_DIR / f"act{idx}.png", compress_level=3)

        ffmpeg_cmd = [
            "ffmpeg", "-loglevel", "error", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(OUT_FPS),
            "-i", "pipe:0",
            "-i", str(soundtrack_wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-x264-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart",
            str(OUT_MP4),
        ]
        print(f"[Composite+Encode] Streaming {total_f30} 1080p 30fps HUD frames -> {OUT_MP4} ...")
        ff_proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
        assert ff_proc.stdin is not None

        t0 = time.time()
        img_cache: dict[int, Any] = {}

        def load_raw(f_idx: int) -> Any:
            if f_idx in img_cache:
                return img_cache[f_idx]
            p = raw_dir / f"raw_{f_idx:05d}.jpg"
            im = Image.open(p).convert("RGB")
            if im.size != (W, H):
                im = im.resize((W, H), Image.LANCZOS)
            if len(img_cache) > 4:
                oldest = next(iter(img_cache))
                del img_cache[oldest]
            img_cache[f_idx] = im
            return im

        r_idx = 0
        for f30 in range(1, total_f30 + 1):
            while r_idx + 1 < len(frames_to_render) and frames_to_render[r_idx + 1] <= f30:
                r_idx += 1
            f_lo = frames_to_render[r_idx]
            if f_lo == f30 or r_idx + 1 >= len(frames_to_render):
                bg_img = load_raw(f_lo)
            else:
                f_hi = frames_to_render[r_idx + 1]
                alpha = (f30 - f_lo) / float(max(1, f_hi - f_lo))
                bg_img = Image.blend(load_raw(f_lo), load_raw(f_hi), alpha)

            comp_img = hud.composite(bg_img, f30)
            ff_proc.stdin.write(comp_img.tobytes())

            if f30 % 400 == 0 or f30 == total_f30:
                print(f"  [Encode] {f30:4d}/{total_f30} frames ({time.time() - t0:.1f}s)", flush=True)

        ff_proc.stdin.close()
        ret = ff_proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg exited with status {ret}")

    sz_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"[DONE] Encoded {OUT_MP4} ({sz_mb:.2f} MB) + 6 QA frames in {QA_FRAMES_DIR}")


# ---------------------------------------------------------------------------
# Automated Verification (--verify): ffprobe Stream, Loudness, Sync & QA Checks
# ---------------------------------------------------------------------------

def verify_mp4_and_qa() -> bool:
    """Verify video/hexcell_pitch_1080p.mp4 via ffprobe, ebur128 loudness, blackdetect & 6 QA PNGs."""
    from PIL import Image

    ok = True
    print("=" * 84)
    print("HexCell Linear 1080p MP4 & QA Frame Verification")
    print("=" * 84)

    if not OUT_MP4.is_file() or OUT_MP4.stat().st_size < 100_000:
        print(f"[FAIL] Missing or tiny MP4: {OUT_MP4}")
        return False

    probe_raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(OUT_MP4),
        ],
        text=True,
    )
    info = json.loads(probe_raw)
    streams = info.get("streams", [])
    fmt = info.get("format", {})

    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    if not v_stream:
        print("[FAIL] No video stream found!")
        ok = False
    else:
        w = int(v_stream.get("width", 0))
        h = int(v_stream.get("height", 0))
        pix = v_stream.get("pix_fmt", "")
        codec = v_stream.get("codec_name", "")
        fps_str = v_stream.get("avg_frame_rate", "0/1")
        num, den = (int(x) for x in fps_str.split("/")) if "/" in fps_str else (float(fps_str), 1)
        fps = num / max(1.0, den)
        v_dur = float(v_stream.get("duration") or fmt.get("duration") or 0.0)
        if (w, h) != (W, H) or pix != "yuv420p" or codec != "h264" or abs(fps - OUT_FPS) > 0.25:
            print(f"[FAIL] Video spec mismatch: {codec} {w}x{h} {pix} @ {fps:.2f} fps")
            ok = False
        else:
            print(f"[PASS] Video: {codec} {w}x{h} {pix} @ {fps:.2f} fps | dur={v_dur:.2f}s")

    if not a_stream:
        print("[FAIL] No audio stream found!")
        ok = False
    else:
        acodec = a_stream.get("codec_name", "")
        asr = int(a_stream.get("sample_rate", 0))
        ch = int(a_stream.get("channels", 0))
        a_dur = float(a_stream.get("duration") or fmt.get("duration") or 0.0)
        v_dur = float((v_stream or {}).get("duration") or fmt.get("duration") or 0.0)
        drift = abs(v_dur - a_dur)
        if acodec != "aac" or ch < 1 or drift > 0.25:
            print(f"[FAIL] Audio spec/sync issue: {acodec} {asr}Hz {ch}ch dur={a_dur:.2f}s drift={drift:.3f}s")
            ok = False
        else:
            print(f"[PASS] Audio: {acodec} {asr} Hz {ch}ch | dur={a_dur:.2f}s | A/V drift={drift:.3f}s")

    # Integrated LUFS loudness check (-16 +- 2.0 LUFS)
    loud_proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(OUT_MP4), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    sum_idx = loud_proc.stderr.rfind("Summary:")
    sum_txt = loud_proc.stderr[sum_idx:] if sum_idx != -1 else loud_proc.stderr
    m_i = re.search(r"Integrated loudness:\s*\n\s*I:\s*([-\d.]+)\s*LUFS", sum_txt)
    if not m_i:
        print("[FAIL] Could not measure integrated LUFS on MP4")
        ok = False
    else:
        lufs = float(m_i.group(1))
        if not (-18.0 <= lufs <= -14.0):
            print(f"[FAIL] MP4 integrated loudness {lufs:.2f} LUFS outside -16.0 +- 2.0 LUFS")
            ok = False
        else:
            print(f"[PASS] Audio loudness: {lufs:.2f} LUFS (within -16 +- 2 LUFS)")

    # Black-frame detector (zero extended black runs >= 1.5 s)
    blk_proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(OUT_MP4), "-an", "-vf", "blackdetect=d=1.5:pix_th=0.05", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    black_hits = [ln for ln in blk_proc.stderr.splitlines() if "black_duration:" in ln]
    if black_hits:
        print(f"[FAIL] Extended black runs detected: {black_hits[:3]}")
        ok = False
    else:
        print("[PASS] Black-frame audit: 0 extended black runs (>= 1.5s)")

    narr_dur = probe_wav_duration(AUDIO_DIR / "master_narration.wav")
    mp4_dur = float(fmt.get("duration") or 0.0)
    if narr_dur > 1.0 and abs(mp4_dur - narr_dur) > 0.35:
        print(f"[FAIL] MP4 duration ({mp4_dur:.2f}s) diverges from master_narration.wav ({narr_dur:.2f}s)")
        ok = False
    elif narr_dur > 1.0:
        print(f"[PASS] Narration sync: MP4={mp4_dur:.2f}s vs master_narration.wav={narr_dur:.2f}s")

    sz_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    bitrate_kbps = float(fmt.get("bit_rate") or 0.0) / 1000.0
    print(f"[PASS] File size: {sz_mb:.2f} MB | Bitrate: {bitrate_kbps:.0f} kbps")

    for act_i in range(1, 7):
        qp = QA_FRAMES_DIR / f"act{act_i}.png"
        if not qp.is_file():
            print(f"[FAIL] Missing QA still: {qp}")
            ok = False
            continue
        im = Image.open(qp).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        mean_l = float(arr.mean())
        std_l = float(arr.std())
        if im.size != (W, H) or mean_l < 8.0 or std_l < 10.0:
            print(f"[FAIL] QA still {qp.name}: size={im.size} mean={mean_l:.1f} std={std_l:.1f} (blank/invalid)")
            ok = False
        else:
            print(f"[PASS] QA still {qp.name}: {im.size[0]}x{im.size[1]} mean={mean_l:.1f} std={std_l:.1f}")

    print("=" * 84)
    return ok


def parse_args() -> argparse.Namespace:
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
    elif "bpy" in sys.modules or "Blender" in Path(sys.argv[0]).name:
        argv = []
    else:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(description="HexCell Linear 1080p 30fps Pitch Film Exporter")
    ap.add_argument("--verify", action="store_true", help="Verify MP4 and 6 QA stills only")
    ap.add_argument("--qa-only", action="store_true", help="Render only the 6 act QA stills + HUD")
    ap.add_argument("--render-fps", type=int, default=10, choices=[5, 6, 10, 15, 30], help="Blender EEVEE native FPS")
    ap.add_argument("--workers", type=int, default=3, help="Parallel Blender 5.3 EEVEE worker count")
    ap.add_argument("--eevee-samples", type=int, default=6, help="EEVEE TAA render samples per frame")
    ap.add_argument("--res-pct", type=int, default=75, help="3D background scale percent before 1080p HUD composite")
    ap.add_argument("--raytracing", action="store_true", help="Enable EEVEE raytracing on full render")
    ap.add_argument("--blender-worker", action="store_true")
    ap.add_argument("--worker-id", type=int, default=0)
    ap.add_argument("--timeline-json", default="")
    ap.add_argument("--frames-dir", default="")
    ap.add_argument("--frame-list", default="")
    ap.add_argument("--anim-range", default="")
    ap.add_argument("--qa-mode", action="store_true")
    return ap.parse_args(argv)


def main() -> None:
    args = parse_args()
    if args.blender_worker:
        run_blender_worker(args)
        return

    if args.verify:
        sys.exit(0 if verify_mp4_and_qa() else 1)

    if not BLEND_PATH.is_file():
        print(f"[ERROR] Studio blend file not found: {BLEND_PATH}. Run scad_to_glb.py first!", file=sys.stderr)
        sys.exit(1)

    timeline = build_timeline_model()
    print(
        f"[Timeline] {len(timeline['acts'])} acts, {len(timeline['beats'])} beats, "
        f"total={timeline['total_duration_s']:.2f}s ({timeline['total_frames_30']} frames @ {OUT_FPS} fps)"
    )

    if args.qa_only:
        run_qa_only(timeline, workers=args.workers)
        return

    run_full_render(
        timeline,
        render_fps=args.render_fps,
        workers=args.workers,
        eevee_samples=args.eevee_samples,
        raytracing=args.raytracing,
        res_pct=args.res_pct,
    )
    sys.exit(0 if verify_mp4_and_qa() else 1)


if __name__ == "__main__":
    main()
