#!/usr/bin/env python3
"""Blender 5.3 Headless SCAD-to-GLB PBR Asset Bridge for HexCell Structural Battery.

Imports all 34 watertight binary STL parts exported by OpenSCAD (`scad/exports/parts/`):
  - 19 core tile, interdigitated, 3DCP printhead, DIY mold, and curbside BMS STLs
  - 1 new plumber-accessible airflow diverter valve STL (`tile_airflow_diverter.stl`)
  - 13 new 3-level stacked LEGO home & underground thermal-core STLs
  - 1 new standardized pickup/semi freight pallet STL (`shipping_pallet_stack.stl`)

Scales 1 mm -> 0.001 m, welds vertices, builds seamless metric triplanar/box UVs,
smooths normals cleanly by 35 degrees, generates tileable procedural PBR maps
(albedo + ORM + tangent-space normal + incandescent carbon emission) packed directly
into each material, exports 7 Draco-compressed glTF 2.0 `.glb` assets (Y-up meters,
total size < 12 MB) into `pitch-studio/public/models/`, and saves a studio-lit
`pitch-studio/blender/hexcell_scenes.blend` ready for 1080p AgX EEVEE rendering.

Usage:
  /Applications/Blender.app/Contents/MacOS/Blender --background \
      --python pitch-studio/pipeline/scad_to_glb.py -- [--verify] [--no-draco]
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCAD_PARTS_DIR = REPO_ROOT / "scad" / "exports" / "parts"
DEFAULT_MODELS_DIR = REPO_ROOT / "pitch-studio" / "public" / "models"
DEFAULT_BLEND_PATH = REPO_ROOT / "pitch-studio" / "blender" / "hexcell_scenes.blend"
DEFAULT_METRICS_PATH = REPO_ROOT / "config" / "tile_metrics.json"

MM_TO_M = 0.001
SMOOTH_ANGLE_DEG = 35.0
MAX_TOTAL_GLB_BYTES = 12 * 1024 * 1024  # Strict < 12 MB web bundle budget across all 7 GLBs

# Canonical 34 STL inputs exported by scad-lego
EXPECTED_STLS = [
    # Core 19 tile, printhead, DIY mold & BMS STLs
    "tile_base_concrete.stl",
    "tile_walls_concrete_beads.stl",
    "tile_walls_concrete_smooth.stl",
    "tile_wear_cap.stl",
    "tile_electrolyte_core.stl",
    "tile_isolation_rings.stl",
    "tile_cf_anode.stl",
    "tile_cf_cathode.stl",
    "tile_cf_anode_interdig.stl",
    "tile_cf_cathode_interdig.stl",
    "tile_epdm_gasket.stl",
    "tile_busbar_pos.stl",
    "tile_busbar_neg.stl",
    "tile_bridge_clip.stl",
    "curb_bms_housing.stl",
    "curb_bms_electronics.stl",
    "printer_nozzle_head.stl",
    "formwork_mold_shell.stl",
    "formwork_mold_jig.stl",
    # Plumber-accessible rotary airflow diverter valve
    "tile_airflow_diverter.stl",
    # 3-Level Stacked LEGO Home & Underground Superheated Carbon Core + HVAC (13 STLs)
    "home_earth_cutaway.stl",
    "home_level_underground.stl",
    "home_level_ground.stl",
    "home_level_upper.stl",
    "home_swap_block.stl",
    "home_carbon_vault.stl",
    "home_carbon_blocks.stl",
    "home_pellet_burner.stl",
    "home_hvac_hot_air.stl",
    "home_hvac_cooling.stl",
    "home_solar_array.stl",
    "home_wind_mast.stl",
    "home_wind_rotor.stl",
    # Standardized pickup / semi freight shipping pallet
    "shipping_pallet_stack.stl",
]

# Canonical 7 GLB deliverables & EXACT required node names
GLB_CONTRACTS: dict[str, list[str]] = {
    "hex_tile_hero.glb": [
        "tile_base",
        "tile_walls",
        "tile_wear_cap",
        "tile_electrolyte",
        "tile_isolation_rings",
        "tile_cf_anode",
        "tile_cf_cathode",
        "tile_epdm_gasket",
        "busbar_pos",
        "busbar_neg",
        "busbar_bridge",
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
    ],
    "shipping_pallet.glb": [
        "shipping_pallet_stack",
    ],
}


# ---------------------------------------------------------------------------
# Metrics Helper & Standalone GLB Binary Header / Contract Verifier
# ---------------------------------------------------------------------------

def load_tile_metrics(metrics_path: Path = DEFAULT_METRICS_PATH) -> dict[str, Any]:
    if metrics_path.is_file():
        return json.loads(metrics_path.read_text(encoding="utf-8"))
    return {}


def parse_glb_json(glb_path: Path) -> dict[str, Any]:
    """Read and parse the JSON chunk from a binary glTF 2.0 (.glb) file."""
    data = glb_path.read_bytes()
    if len(data) < 20:
        raise ValueError(f"{glb_path.name}: file too small ({len(data)} bytes)")
    magic, version, length = struct.unpack_from("<4sII", data, 0)
    if magic != b"glTF" or version != 2:
        raise ValueError(f"{glb_path.name}: invalid glTF header (magic={magic!r}, v={version})")
    if length != len(data):
        raise ValueError(f"{glb_path.name}: declared length {length} != actual {len(data)}")
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    if chunk_type != 0x4E4F534A:  # ASCII "JSON"
        raise ValueError(f"{glb_path.name}: first chunk is not JSON (type=0x{chunk_type:08x})")
    return json.loads(data[20 : 20 + chunk_len].decode("utf-8"))


def compute_glb_world_y_bounds(gltf: dict[str, Any]) -> tuple[float, float] | None:
    """Compute approximate world Y [min, max] from POSITION accessors + node translations."""
    accessors = gltf.get("accessors", [])
    meshes = gltf.get("meshes", [])
    nodes = gltf.get("nodes", [])
    ymin = float("inf")
    ymax = float("-inf")
    for node in nodes:
        if "mesh" not in node:
            continue
        mesh = meshes[node["mesh"]]
        ty = float(node.get("translation", [0.0, 0.0, 0.0])[1])
        sy = float(node.get("scale", [1.0, 1.0, 1.0])[1])
        for prim in mesh.get("primitives", []):
            pos_idx = prim.get("attributes", {}).get("POSITION")
            if pos_idx is None:
                continue
            acc = accessors[pos_idx]
            if "min" in acc and "max" in acc:
                ymin = min(ymin, acc["min"][1] * sy + ty)
                ymax = max(ymax, acc["max"][1] * sy + ty)
    if not math.isfinite(ymin):
        return None
    return (ymin, ymax)


def verify_glbs(
    models_dir: Path,
    blend_path: Path,
    max_total_mb: float = 12.0,
    require_draco: bool = True,
    metrics_path: Path = DEFAULT_METRICS_PATH,
) -> bool:
    """Audit all 7 exported GLBs for existence, total size < 12 MB, node contracts, pivots, and Y-up bounds."""
    ok = True
    total_bytes = 0
    metrics = load_tile_metrics(metrics_path)
    home_meta = metrics.get("home_3level", {})
    wind_hub_mm = home_meta.get("wind_hub_mm")

    print("=" * 84)
    print("HexCell 7-Asset GLB & Studio Blend Verification Report")
    print("=" * 84)

    for filename, required_nodes in GLB_CONTRACTS.items():
        glb_path = models_dir / filename
        if not glb_path.is_file():
            print(f"[FAIL] Missing GLB: {glb_path}")
            ok = False
            continue
        sz = glb_path.stat().st_size
        total_bytes += sz
        try:
            gltf = parse_glb_json(glb_path)
        except Exception as exc:
            print(f"[FAIL] {filename}: corrupt GLB ({exc})")
            ok = False
            continue

        nodes_list = gltf.get("nodes", [])
        nodes_by_name = {n.get("name", ""): n for n in nodes_list if n.get("name")}
        present_nodes = set(nodes_by_name.keys())
        missing = [n for n in required_nodes if n not in present_nodes]
        exts = gltf.get("extensionsUsed", [])
        has_draco = "KHR_draco_mesh_compression" in exts
        n_mats = len(gltf.get("materials", []))
        n_imgs = len(gltf.get("images", []))
        y_bounds = compute_glb_world_y_bounds(gltf)
        yb_str = f"Y=[{y_bounds[0]:.3f}, {y_bounds[1]:.3f}]m" if y_bounds else "Y=n/a"

        status = "PASS"
        notes: list[str] = []
        if missing:
            status = "FAIL"
            ok = False
            notes.append(f"missing nodes={missing}")
        if require_draco and not has_draco:
            status = "FAIL"
            ok = False
            notes.append("Draco compression missing")

        # Dimensional sanity checks per asset
        if filename == "hex_tile_hero.glb" and y_bounds is not None:
            if not (-0.025 <= y_bounds[0] <= 0.020 and 0.045 <= y_bounds[1] <= 0.110):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected Y-up tile bounds {yb_str}")
        elif filename == "lego_home_3level.glb" and y_bounds is not None:
            if not (y_bounds[0] <= -1.2 and y_bounds[1] >= 4.5):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected 3-level home Y bounds {yb_str}")
            # Verify wind rotor pivot matches wind_hub_mm in glTF Y-up meters [x/1000, z/1000, -y/1000]
            rotor_node = nodes_by_name.get("home_wind_rotor")
            if rotor_node and isinstance(wind_hub_mm, list) and len(wind_hub_mm) == 3:
                exp_t = [wind_hub_mm[0] * MM_TO_M, wind_hub_mm[2] * MM_TO_M, -wind_hub_mm[1] * MM_TO_M]
                act_t = rotor_node.get("translation", [0.0, 0.0, 0.0])
                err = math.sqrt(sum((a - b) ** 2 for a, b in zip(act_t, exp_t)))
                if err > 0.015:
                    status = "FAIL"
                    ok = False
                    notes.append(f"wind_rotor pivot mismatch err={err:.4f}m (got {act_t}, exp {exp_t})")
                else:
                    notes.append(f"wind_hub=[{act_t[0]:.3f},{act_t[1]:.3f},{act_t[2]:.3f}]m")
        elif filename == "shipping_pallet.glb" and y_bounds is not None:
            if not (-0.05 <= y_bounds[0] <= 0.05 and 0.25 <= y_bounds[1] <= 2.2):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected shipping pallet Y bounds {yb_str}")

        note_s = f" | {'; '.join(notes)}" if notes else ""
        print(
            f"[{status}] {filename:28s} {sz / 1024:7.1f} KB | "
            f"nodes={len(present_nodes):2d} mats={n_mats:2d} imgs={n_imgs:2d} "
            f"draco={'Y' if has_draco else 'N'} | {yb_str}{note_s}"
        )

    total_mb = total_bytes / (1024 * 1024)
    if total_mb >= max_total_mb:
        print(f"[FAIL] Total GLB size {total_mb:.2f} MB exceeds {max_total_mb:.2f} MB budget!")
        ok = False
    else:
        print(f"[PASS] Total GLB size (7 assets): {total_mb:.2f} MB / {max_total_mb:.2f} MB budget")

    if blend_path.is_file() and blend_path.stat().st_size > 10_000:
        print(f"[PASS] Studio Blend: {blend_path} ({blend_path.stat().st_size / (1024 * 1024):.2f} MB)")
    else:
        print(f"[FAIL] Studio Blend missing or empty: {blend_path}")
        ok = False

    print("=" * 84)
    return ok


# ---------------------------------------------------------------------------
# Seamless Procedural PBR Texture Generators (Vectorized NumPy, Tileable)
# ---------------------------------------------------------------------------

def _hex_to_srgb_rgb(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]


def _hex_to_lin_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    r, g, b = _hex_to_srgb_rgb(hex_str)

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(r), to_lin(g), to_lin(b), alpha)


def _periodic_fbm(
    size: int,
    seed: int,
    beta: float = 1.85,
    aniso_x: float = 1.0,
    aniso_y: float = 1.0,
    min_freq: float = 1.0,
    max_freq: float | None = None,
) -> np.ndarray:
    """Generate a mathematically seamless tileable 2D periodic fBm field in [0, 1]."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((size, size))
    spec = np.fft.rfft2(white)
    fy = np.fft.fftfreq(size)[:, None] * size * aniso_y
    fx = np.fft.rfftfreq(size)[None, :] * size * aniso_x
    f = np.sqrt(fx * fx + fy * fy)
    with np.errstate(divide="ignore"):
        filt = np.where(f >= min_freq, f ** (-beta * 0.5), 0.0)
    if max_freq is not None:
        filt = np.where(f <= max_freq, filt, 0.0)
    filt[0, 0] = 0.0
    field = np.fft.irfft2(spec * filt, s=(size, size)).astype(np.float32)
    lo, hi = float(field.min()), float(field.max())
    if hi - lo < 1e-8:
        return np.full((size, size), 0.5, dtype=np.float32)
    return (field - lo) / (hi - lo)


def _height_to_normal_rgb(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Convert seamless 2D height field in [0, 1] to tangent-space RGB normal map in [0, 1]."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    out = np.empty((*height.shape, 3), dtype=np.float32)
    out[:, :, 0] = np.clip(nx * inv_len * 0.5 + 0.5, 0.0, 1.0)
    out[:, :, 1] = np.clip(ny * inv_len * 0.5 + 0.5, 0.0, 1.0)
    out[:, :, 2] = np.clip(nz * inv_len * 0.5 + 0.5, 0.0, 1.0)
    return out


def _generate_concrete_maps(
    size: int,
    seed: int,
    base_hex: str,
    dark_hex: str,
    light_hex: str,
    rough_range: tuple[float, float],
    pit_density: float = 0.08,
    striation: float = 0.0,
    normal_strength: float = 3.2,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize seamless Portland/alkaline concrete Albedo, ORM, and Normal maps."""
    macro = _periodic_fbm(size, seed, beta=2.1, min_freq=1.5, max_freq=22.0)
    fine = _periodic_fbm(size, seed + 17, beta=1.25, min_freq=10.0, max_freq=size * 0.45)
    speck = _periodic_fbm(size, seed + 41, beta=0.6, min_freq=28.0)

    pits_raw = _periodic_fbm(size, seed + 73, beta=1.0, min_freq=16.0, max_freq=90.0)
    pit_mask = np.clip((pit_density - pits_raw) / max(1e-4, pit_density), 0.0, 1.0) ** 1.6

    height = 0.48 * macro + 0.42 * fine + 0.10 * speck - 0.58 * pit_mask
    if striation > 0.0:
        yy = np.linspace(0.0, 2.0 * math.pi * 14.0, size, endpoint=False, dtype=np.float32)[:, None]
        wobble = _periodic_fbm(size, seed + 99, beta=2.4, min_freq=1.0, max_freq=10.0)
        stripe = 0.5 + 0.5 * np.sin(yy + wobble * 2.2)
        height = height + striation * (stripe - 0.5)

    height = np.clip((height - height.min()) / max(1e-6, height.max() - height.min()), 0.0, 1.0)

    c_base = np.array(_hex_to_srgb_rgb(base_hex), dtype=np.float32)
    c_dark = np.array(_hex_to_srgb_rgb(dark_hex), dtype=np.float32)
    c_light = np.array(_hex_to_srgb_rgb(light_hex), dtype=np.float32)

    blend_t = np.clip(0.55 * macro + 0.45 * fine, 0.0, 1.0)[:, :, None]
    albedo = c_dark * (1.0 - blend_t) + c_light * blend_t
    albedo = 0.55 * albedo + 0.45 * c_base
    albedo *= (1.0 - 0.34 * pit_mask[:, :, None])
    albedo += (speck[:, :, None] - 0.5) * 0.055
    albedo = np.clip(albedo, 0.0, 1.0)

    ao = np.clip(1.0 - 0.42 * pit_mask - 0.12 * (1.0 - fine), 0.45, 1.0)
    r_lo, r_hi = rough_range
    rough = np.clip(r_lo + (r_hi - r_lo) * (0.55 * (1.0 - macro) + 0.45 * fine) + 0.08 * pit_mask, 0.08, 0.99)
    metal = np.zeros((size, size), dtype=np.float32)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=normal_strength)
    return albedo, orm, normal


def _generate_carbon_twill_maps(
    size: int,
    seed: int,
    crest_hex: str,
    valley_hex: str,
    metallic: float,
    rough_range: tuple[float, float],
    cells_per_tile: int = 16,
    normal_strength: float = 5.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize seamless 2x2 woven carbon-fiber twill PBR maps (anode Fe / cathode Ni)."""
    u = np.linspace(0.0, cells_per_tile, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, cells_per_tile, size, endpoint=False, dtype=np.float32)[:, None]

    iu = np.floor(u).astype(np.int32)
    iv = np.floor(v).astype(np.int32)
    fu = u - iu
    fv = v - iv

    warp_top = ((iu + iv) % 4) < 2
    warp_arch = np.sin(math.pi * fu) ** 0.72 * (0.82 + 0.18 * np.cos(2.0 * math.pi * (fv - 0.5)))
    weft_arch = np.sin(math.pi * fv) ** 0.72 * (0.82 + 0.18 * np.cos(2.0 * math.pi * (fu - 0.5)))

    warp_fil = 0.5 + 0.5 * np.sin(2.0 * math.pi * fu * 10.0)
    weft_fil = 0.5 + 0.5 * np.sin(2.0 * math.pi * fv * 10.0)

    arch = np.where(warp_top, warp_arch, weft_arch)
    fil = np.where(warp_top, warp_fil, weft_fil)
    micro = _periodic_fbm(size, seed, beta=1.4, min_freq=8.0, max_freq=64.0)

    height = np.clip(0.76 * arch + 0.14 * fil + 0.10 * micro, 0.0, 1.0)

    c_crest = np.array(_hex_to_srgb_rgb(crest_hex), dtype=np.float32)
    c_valley = np.array(_hex_to_srgb_rgb(valley_hex), dtype=np.float32)

    aniso_bias = np.where(warp_top, 1.07, 0.89).astype(np.float32)[:, :, None]
    albedo = (c_valley * (1.0 - arch[:, :, None]) + c_crest * arch[:, :, None]) * aniso_bias
    albedo += (fil[:, :, None] - 0.5) * 0.04
    albedo = np.clip(albedo, 0.0, 1.0)

    ao = np.clip(0.55 + 0.45 * arch, 0.45, 1.0)
    r_lo, r_hi = rough_range
    rough = np.clip(
        r_hi - (r_hi - r_lo) * arch + np.where(warp_top, -0.03, 0.03) + (micro - 0.5) * 0.04,
        0.10,
        0.95,
    )
    metal = np.clip(metallic * (0.82 + 0.22 * arch), 0.0, 1.0)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=normal_strength)
    return albedo, orm, normal


def _generate_brushed_metal_maps(
    size: int,
    seed: int,
    base_hex: str,
    metallic: float = 0.94,
    rough_range: tuple[float, float] = (0.20, 0.34),
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize seamless anisotropic brushed metal PBR maps (stainless / brass / copper)."""
    streaks = _periodic_fbm(size, seed, beta=1.3, aniso_x=10.0, aniso_y=0.7, min_freq=4.0)
    micro = _periodic_fbm(size, seed + 23, beta=1.1, min_freq=18.0)
    height = np.clip(0.80 * streaks + 0.20 * micro, 0.0, 1.0)

    c_base = np.array(_hex_to_srgb_rgb(base_hex), dtype=np.float32)
    albedo = np.clip(c_base * (0.90 + 0.16 * height[:, :, None]), 0.0, 1.0)

    ao = np.full((size, size), 1.0, dtype=np.float32)
    r_lo, r_hi = rough_range
    rough = np.clip(r_lo + (r_hi - r_lo) * (1.0 - streaks), 0.12, 0.75)
    metal = np.full((size, size), metallic, dtype=np.float32)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=1.4)
    return albedo, orm, normal


def _generate_elastomer_maps(
    size: int,
    seed: int,
    base_hex: str = "#16191E",
    rough_range: tuple[float, float] = (0.82, 0.90),
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize seamless matte micro-grain EPDM elastomer PBR maps."""
    grain = _periodic_fbm(size, seed, beta=1.0, min_freq=20.0)
    c_base = np.array(_hex_to_srgb_rgb(base_hex), dtype=np.float32)
    albedo = np.clip(c_base * (0.88 + 0.22 * grain[:, :, None]), 0.0, 1.0)
    ao = np.clip(0.88 + 0.12 * grain, 0.75, 1.0)
    r_lo, r_hi = rough_range
    rough = np.clip(r_lo + (r_hi - r_lo) * grain, 0.5, 0.98)
    metal = np.zeros((size, size), dtype=np.float32)
    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(grain, strength=1.2)
    return albedo, orm, normal


def _generate_earth_strata_maps(
    size: int,
    seed: int = 1101,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize layered dark topsoil, warm clay loam, and rocky subsoil cutaway PBR maps."""
    wobble = _periodic_fbm(size, seed, beta=2.2, min_freq=1.0, max_freq=12.0)
    granule = _periodic_fbm(size, seed + 19, beta=1.1, min_freq=12.0, max_freq=size * 0.42)
    pebbles = _periodic_fbm(size, seed + 47, beta=0.9, min_freq=20.0, max_freq=85.0)
    pebble_mask = np.clip((pebbles - 0.72) / 0.28, 0.0, 1.0)

    # Periodic wavy geological bands along vertical axis (seamless!)
    yy = np.linspace(0.0, 2.0 * math.pi, size, endpoint=False, dtype=np.float32)[:, None]
    band1 = 0.5 + 0.5 * np.sin(yy * 2.0 + wobble * 2.6)
    band2 = 0.5 + 0.5 * np.sin(yy * 5.0 - wobble * 1.9 + 1.1)

    c_topsoil = np.array(_hex_to_srgb_rgb("#2C221A"), dtype=np.float32)
    c_clay = np.array(_hex_to_srgb_rgb("#5A402E"), dtype=np.float32)
    c_subsoil = np.array(_hex_to_srgb_rgb("#3C342E"), dtype=np.float32)
    c_rock = np.array(_hex_to_srgb_rgb("#6E6862"), dtype=np.float32)

    albedo = c_topsoil * (1.0 - band1[:, :, None]) + c_clay * band1[:, :, None]
    albedo = 0.65 * albedo + 0.35 * (c_subsoil * (1.0 - band2[:, :, None]) + c_clay * band2[:, :, None])
    albedo = albedo * (0.84 + 0.30 * granule[:, :, None])
    albedo = albedo * (1.0 - 0.45 * pebble_mask[:, :, None]) + c_rock * (0.45 * pebble_mask[:, :, None])
    albedo = np.clip(albedo, 0.0, 1.0)

    height = np.clip(0.45 * granule + 0.30 * wobble + 0.25 * pebble_mask, 0.0, 1.0)
    ao = np.clip(0.70 + 0.30 * granule, 0.55, 1.0)
    rough = np.clip(0.86 + 0.12 * (1.0 - pebble_mask) + 0.04 * (granule - 0.5), 0.72, 0.99)
    metal = np.zeros((size, size), dtype=np.float32)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=3.8)
    return albedo, orm, normal


def _generate_incandescent_carbon_maps(
    size: int,
    seed: int = 1202,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize 1,200 °C superheated graphite/carbon thermal block Albedo, ORM, Normal & Emission."""
    u = np.linspace(0.0, 6.0, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 6.0, size, endpoint=False, dtype=np.float32)[:, None]

    # Running-bond graphite brick courses with radiant heating crevices
    row = np.floor(v).astype(np.int32)
    u_stagger = u + (row % 2) * 0.5
    fu = u_stagger - np.floor(u_stagger)
    fv = v - np.floor(v)

    edge_u = np.minimum(fu, 1.0 - fu)
    edge_v = np.minimum(fv, 1.0 - fv)
    seam = np.clip(1.0 - np.minimum(edge_u, edge_v) / 0.075, 0.0, 1.0) ** 1.4

    grain = _periodic_fbm(size, seed, beta=1.35, min_freq=10.0, max_freq=size * 0.4)
    heat_wave = _periodic_fbm(size, seed + 31, beta=2.2, min_freq=1.5, max_freq=10.0)

    # Dark sintered graphite body
    c_dark = np.array(_hex_to_srgb_rgb("#1C1615"), dtype=np.float32)
    c_graph = np.array(_hex_to_srgb_rgb("#3A2C26"), dtype=np.float32)
    albedo = c_dark * (1.0 - grain[:, :, None]) + c_graph * grain[:, :, None]
    albedo = np.clip(albedo * (1.0 - 0.35 * seam[:, :, None]), 0.0, 1.0)

    # Incandescent blackbody-inspired orange-amber thermal core emission
    c_ember = np.array(_hex_to_srgb_rgb("#C83804"), dtype=np.float32)
    c_orange = np.array(_hex_to_srgb_rgb("#FF7414"), dtype=np.float32)
    c_whitehot = np.array(_hex_to_srgb_rgb("#FFD466"), dtype=np.float32)

    body_glow = np.clip(0.35 + 0.55 * heat_wave + 0.15 * grain, 0.0, 1.0)[:, :, None]
    emission = c_ember * (1.0 - body_glow) + c_orange * body_glow
    # Hot radiant heater crevices glow amber-white
    emission = emission * (1.0 - 0.72 * seam[:, :, None]) + c_whitehot * (0.95 * seam[:, :, None])
    emission = np.clip(emission, 0.0, 1.0)

    height = np.clip(0.75 * (1.0 - seam) + 0.25 * grain, 0.0, 1.0)
    ao = np.clip(1.0 - 0.45 * seam, 0.45, 1.0)
    rough = np.clip(0.45 + 0.24 * (1.0 - grain) + 0.15 * seam, 0.25, 0.90)
    metal = np.clip(0.36 * (1.0 - seam), 0.0, 0.6)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=3.6)
    return albedo, orm, normal, emission


def _generate_solar_pv_maps(
    size: int,
    seed: int = 1303,
    cells_per_tile: int = 6,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize monocrystalline deep-blue silicon PV panel Albedo, ORM, and Normal maps."""
    u = np.linspace(0.0, cells_per_tile, size, endpoint=False, dtype=np.float32)[None, :]
    v = np.linspace(0.0, cells_per_tile, size, endpoint=False, dtype=np.float32)[:, None]

    fu = u - np.floor(u)
    fv = v - np.floor(v)

    # Cell border gaps + monocrystalline octagonal corner chamfers
    border = (np.minimum(fu, 1.0 - fu) < 0.032) | (np.minimum(fv, 1.0 - fv) < 0.032)
    corner_dist = np.minimum(fu, 1.0 - fu) + np.minimum(fv, 1.0 - fv)
    chamfer = corner_dist < 0.14

    # Twin vertical silver busbars + fine horizontal collector fingers
    busbar = (np.abs(fu - 0.28) < 0.014) | (np.abs(fu - 0.72) < 0.014)
    finger = np.sin(2.0 * math.pi * fv * 14.0) > 0.88

    shimmer = _periodic_fbm(size, seed, beta=2.0, min_freq=1.0, max_freq=10.0)
    c_si_dark = np.array(_hex_to_srgb_rgb("#0A1D3D"), dtype=np.float32)
    c_si_mid = np.array(_hex_to_srgb_rgb("#133468"), dtype=np.float32)
    c_silver = np.array(_hex_to_srgb_rgb("#CBD6E4"), dtype=np.float32)
    c_backsheet = np.array(_hex_to_srgb_rgb("#DCE3EC"), dtype=np.float32)

    albedo = c_si_dark * (1.0 - shimmer[:, :, None]) + c_si_mid * shimmer[:, :, None]
    albedo = np.where(finger[:, :, None], 0.78 * albedo + 0.22 * c_silver, albedo)
    albedo = np.where(busbar[:, :, None], c_silver, albedo)
    albedo = np.where((border | chamfer)[:, :, None], c_backsheet, albedo)
    albedo = np.clip(albedo, 0.0, 1.0)

    ao = np.where(border, 0.82, 1.0).astype(np.float32)
    rough = np.where(border | chamfer, 0.34, np.where(busbar, 0.20, 0.12 + 0.06 * shimmer)).astype(np.float32)
    metal = np.where(busbar, 0.88, np.where(border | chamfer, 0.10, 0.26)).astype(np.float32)
    height = np.where(border, 0.25, np.where(busbar, 0.85, 0.65)).astype(np.float32)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=1.2)
    return albedo, orm, normal


def _generate_wood_pallet_maps(
    size: int,
    seed: int = 1404,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize warm kiln-dried pine timber shipping pallet PBR maps."""
    grain = _periodic_fbm(size, seed, beta=1.7, aniso_x=0.6, aniso_y=8.5, min_freq=2.0)
    fine = _periodic_fbm(size, seed + 29, beta=1.1, aniso_x=1.0, aniso_y=12.0, min_freq=10.0)
    # Subtle plank seam lines
    v = np.linspace(0.0, 4.0, size, endpoint=False, dtype=np.float32)[:, None]
    fv = v - np.floor(v)
    plank_seam = np.broadcast_to(
        np.clip(1.0 - np.minimum(fv, 1.0 - fv) / 0.025, 0.0, 1.0), (size, size)
    ).astype(np.float32)

    ring = 0.5 + 0.5 * np.sin(grain * 18.0 + fine * 3.0)
    c_light = np.array(_hex_to_srgb_rgb("#C99E67"), dtype=np.float32)
    c_mid = np.array(_hex_to_srgb_rgb("#A87A45"), dtype=np.float32)
    c_dark = np.array(_hex_to_srgb_rgb("#734E27"), dtype=np.float32)

    albedo = c_mid * (1.0 - ring[:, :, None]) + c_light * ring[:, :, None]
    albedo = albedo * (0.86 + 0.22 * fine[:, :, None])
    albedo = albedo * (1.0 - 0.55 * plank_seam[:, :, None]) + c_dark * (0.35 * plank_seam[:, :, None])
    albedo = np.clip(albedo, 0.0, 1.0)

    height = np.clip(0.55 * grain + 0.30 * fine + 0.15 * ring - 0.65 * plank_seam, 0.0, 1.0)
    ao = np.clip(1.0 - 0.45 * plank_seam, 0.5, 1.0)
    rough = np.clip(0.68 + 0.18 * (1.0 - ring) + 0.10 * plank_seam, 0.55, 0.96)
    metal = np.zeros((size, size), dtype=np.float32)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=2.4)
    return albedo, orm, normal


# ---------------------------------------------------------------------------
# Blender 5.3 Material, UV, STL Import & GLB Export Pipeline
# ---------------------------------------------------------------------------

def _make_packed_blender_image(
    bpy: Any, name: str, rgb: np.ndarray, is_srgb: bool, tmp_dir: Path
) -> Any:
    """Create a permanently packed Blender Image from an (H, W, 3) float32 array in [0, 1]."""
    h, w, _ = rgb.shape
    tmp_img = bpy.data.images.new(name=f"_tmp_{name}", width=w, height=h, alpha=True, float_buffer=False)
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.flipud(rgb)
    tmp_img.pixels.foreach_set(rgba.ravel())
    tmp_img.update()

    png_path = tmp_dir / f"{name}.png"
    tmp_img.filepath_raw = str(png_path)
    tmp_img.file_format = "PNG"
    tmp_img.save()
    bpy.data.images.remove(tmp_img)

    img = bpy.data.images.load(str(png_path))
    img.name = name
    img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    img.pack()
    if img.packed_file is None or len(img.packed_file.data) < 100:
        raise RuntimeError(f"Failed to pack procedural texture: {name}")
    return img


def _set_sock(node: Any, name: str, val: Any) -> None:
    sock = node.inputs.get(name)
    if sock is not None:
        sock.default_value = val


def build_textured_pbr_material(
    bpy: Any,
    name: str,
    albedo_rgb: np.ndarray,
    orm_rgb: np.ndarray,
    normal_rgb: np.ndarray,
    tmp_dir: Path,
    normal_strength: float = 0.55,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.2,
    emission_hex: str | None = None,
    emission_rgb: np.ndarray | None = None,
    emission_strength: float = 0.0,
) -> Any:
    """Create a glTF 2.0 & EEVEE compatible Principled BSDF material with packed textures."""
    mat = bpy.data.materials.new(name=name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")

    img_albedo = _make_packed_blender_image(bpy, f"{name}_albedo", albedo_rgb, is_srgb=True, tmp_dir=tmp_dir)
    tex_albedo = nt.nodes.new("ShaderNodeTexImage")
    tex_albedo.image = img_albedo
    nt.links.new(tex_coord.outputs["UV"], tex_albedo.inputs["Vector"])
    nt.links.new(tex_albedo.outputs["Color"], bsdf.inputs["Base Color"])

    img_orm = _make_packed_blender_image(bpy, f"{name}_orm", orm_rgb, is_srgb=False, tmp_dir=tmp_dir)
    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = img_orm
    nt.links.new(tex_coord.outputs["UV"], tex_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    img_norm = _make_packed_blender_image(bpy, f"{name}_normal", normal_rgb, is_srgb=False, tmp_dir=tmp_dir)
    tex_norm = nt.nodes.new("ShaderNodeTexImage")
    tex_norm.image = img_norm
    nt.links.new(tex_coord.outputs["UV"], tex_norm.inputs["Vector"])
    norm_node = nt.nodes.new("ShaderNodeNormalMap")
    norm_node.inputs["Strength"].default_value = normal_strength
    nt.links.new(tex_norm.outputs["Color"], norm_node.inputs["Color"])
    nt.links.new(norm_node.outputs["Normal"], bsdf.inputs["Normal"])

    _set_sock(bsdf, "Coat Weight", coat_weight)
    _set_sock(bsdf, "Coat Roughness", coat_roughness)
    if emission_rgb is not None and emission_strength > 0.0:
        img_emit = _make_packed_blender_image(bpy, f"{name}_emit", emission_rgb, is_srgb=True, tmp_dir=tmp_dir)
        tex_emit = nt.nodes.new("ShaderNodeTexImage")
        tex_emit.image = img_emit
        nt.links.new(tex_coord.outputs["UV"], tex_emit.inputs["Vector"])
        nt.links.new(tex_emit.outputs["Color"], bsdf.inputs["Emission Color"])
        _set_sock(bsdf, "Emission Strength", emission_strength)
    elif emission_hex and emission_strength > 0.0:
        _set_sock(bsdf, "Emission Color", _hex_to_lin_rgba(emission_hex, 1.0))
        _set_sock(bsdf, "Emission Strength", emission_strength)

    return mat


def build_solid_pbr_material(
    bpy: Any,
    name: str,
    hex_color: str,
    roughness: float = 0.4,
    metallic: float = 0.0,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.18,
    emission_hex: str | None = None,
    emission_strength: float = 0.0,
) -> Any:
    """Create a sleek solid Principled BSDF material (insulators, ducts, accents, furnace steel)."""
    mat = bpy.data.materials.new(name=name)
    if getattr(mat, "node_tree", None) is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    _set_sock(bsdf, "Base Color", _hex_to_lin_rgba(hex_color, 1.0))
    _set_sock(bsdf, "Roughness", roughness)
    _set_sock(bsdf, "Metallic", metallic)
    _set_sock(bsdf, "Coat Weight", coat_weight)
    _set_sock(bsdf, "Coat Roughness", coat_roughness)
    if emission_hex and emission_strength > 0.0:
        _set_sock(bsdf, "Emission Color", _hex_to_lin_rgba(emission_hex, 1.0))
        _set_sock(bsdf, "Emission Strength", emission_strength)
    return mat


def build_material_library(bpy: Any, tex_size: int = 512) -> dict[str, Any]:
    """Generate the complete HexCell PBR material suite with permanently packed textures."""
    mats: dict[str, Any] = {}
    arch_tex = min(tex_size, 384)  # Crisp architectural maps while keeping 7 GLBs comfortably < 12 MB

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)

        # --- Core Tile & Hardware Materials ---
        # 1. Portland Architectural Concrete Wear Cap
        a, o, n = _generate_concrete_maps(
            tex_size, 101, "#B2B5AF", "#9B9E98", "#C8CBC4",
            rough_range=(0.78, 0.91), pit_density=0.075, striation=0.0, normal_strength=3.0,
        )
        mats["concrete_wear_cap"] = build_textured_pbr_material(
            bpy, "HexCell_Portland_WearCap", a, o, n, tmp_dir, normal_strength=0.45
        )

        # 2. 3DCP Extruded Structural Concrete Walls
        a, o, n = _generate_concrete_maps(
            tex_size, 202, "#A2A6AA", "#8C9095", "#B8BCC0",
            rough_range=(0.80, 0.93), pit_density=0.095, striation=0.22, normal_strength=3.4,
        )
        mats["concrete_walls"] = build_textured_pbr_material(
            bpy, "HexCell_3DCP_MortarWalls", a, o, n, tmp_dir, normal_strength=0.52
        )

        # 3. Hydrophobic Sealed Structural Concrete Base
        a, o, n = _generate_concrete_maps(
            tex_size, 303, "#8A9096", "#747A81", "#9FA4AA",
            rough_range=(0.68, 0.82), pit_density=0.06, striation=0.0, normal_strength=2.6,
        )
        mats["concrete_base"] = build_textured_pbr_material(
            bpy, "HexCell_Hydrophobic_Base", a, o, n, tmp_dir, normal_strength=0.38, coat_weight=0.08, coat_roughness=0.45
        )

        # 4. Dark Porous Alkaline Cement Electrolyte
        a, o, n = _generate_concrete_maps(
            tex_size, 404, "#545D68", "#3E4650", "#6B7582",
            rough_range=(0.86, 0.96), pit_density=0.16, striation=0.0, normal_strength=4.2,
        )
        mats["electrolyte"] = build_textured_pbr_material(
            bpy, "HexCell_Alkaline_Electrolyte", a, o, n, tmp_dir, normal_strength=0.62,
            emission_hex="#0EA5E9", emission_strength=0.04,
        )

        # 5. Woven Fe-Graphite Carbon Fiber Anode
        a, o, n = _generate_carbon_twill_maps(
            tex_size, 505, crest_hex="#3A4352", valley_hex="#181D25",
            metallic=0.38, rough_range=(0.30, 0.48), cells_per_tile=16, normal_strength=5.0,
        )
        mats["cf_anode"] = build_textured_pbr_material(
            bpy, "HexCell_CF_Anode_FeGraphite", a, o, n, tmp_dir, normal_strength=0.70,
            coat_weight=0.22, coat_roughness=0.26,
        )

        # 6. Woven Ni-Oxide Carbon Fiber Cathode
        a, o, n = _generate_carbon_twill_maps(
            tex_size, 606, crest_hex="#C6D0DC", valley_hex="#636E7C",
            metallic=0.80, rough_range=(0.24, 0.38), cells_per_tile=16, normal_strength=4.6,
        )
        mats["cf_cathode"] = build_textured_pbr_material(
            bpy, "HexCell_CF_Cathode_NiOxide", a, o, n, tmp_dir, normal_strength=0.66,
            coat_weight=0.16, coat_roughness=0.22,
        )

        # 7. Matte EPDM Compression Gasket
        a, o, n = _generate_elastomer_maps(tex_size, 707, "#1C2026", rough_range=(0.83, 0.91))
        mats["epdm_gasket"] = build_textured_pbr_material(
            bpy, "HexCell_EPDM_Gasket", a, o, n, tmp_dir, normal_strength=0.30
        )

        # 8. Brushed 316L Stainless Steel
        a, o, n = _generate_brushed_metal_maps(tex_size, 808, "#D8DEE6", metallic=0.95, rough_range=(0.20, 0.32))
        mats["stainless_316l"] = build_textured_pbr_material(
            bpy, "HexCell_Stainless_316L", a, o, n, tmp_dir, normal_strength=0.35
        )

        # 9. Architectural Precast Concrete Curb Housing
        a, o, n = _generate_concrete_maps(
            tex_size, 909, "#7C838C", "#666D76", "#939AA3",
            rough_range=(0.76, 0.89), pit_density=0.07, striation=0.0, normal_strength=2.8,
        )
        mats["curb_housing"] = build_textured_pbr_material(
            bpy, "HexCell_Curb_PrecastConcrete", a, o, n, tmp_dir, normal_strength=0.45
        )

        # 10. Plumber-Accessible Brushed Brass (Airflow Diverter & Pellet Trim)
        a, o, n = _generate_brushed_metal_maps(arch_tex, 1010, "#D4A642", metallic=0.90, rough_range=(0.22, 0.35))
        mats["plumber_brass"] = build_textured_pbr_material(
            bpy, "HexCell_Plumber_BrushedBrass", a, o, n, tmp_dir, normal_strength=0.32
        )

        # --- 3-Level LEGO Home & Shipping Pallet Textured PBR Materials ---
        # 11. Stratified Earth Cutaway (Topsoil / Clay Loam / Subsoil)
        a, o, n = _generate_earth_strata_maps(arch_tex, 1101)
        mats["home_earth_strata"] = build_textured_pbr_material(
            bpy, "HexCell_Home_EarthStrata", a, o, n, tmp_dir, normal_strength=0.58
        )

        # 12. Basement Heavy Fortified Precast Bunker Concrete
        a, o, n = _generate_concrete_maps(
            arch_tex, 1102, "#747B84", "#5D646D", "#8B929B",
            rough_range=(0.78, 0.92), pit_density=0.08, striation=0.14, normal_strength=3.0,
        )
        mats["home_bunker_concrete"] = build_textured_pbr_material(
            bpy, "HexCell_Home_BasementBunker", a, o, n, tmp_dir, normal_strength=0.48
        )

        # 13. First/Second Floor Architectural LEGO Structural Concrete
        a, o, n = _generate_concrete_maps(
            arch_tex, 1103, "#B4B7B1", "#9DA19B", "#CBCFC9",
            rough_range=(0.76, 0.89), pit_density=0.065, striation=0.18, normal_strength=2.8,
        )
        mats["home_lego_concrete"] = build_textured_pbr_material(
            bpy, "HexCell_Home_LegoConcrete", a, o, n, tmp_dir, normal_strength=0.44
        )

        # 14. Incandescent 1,200 °C Superheated Carbon/Graphite Thermal Blocks
        a, o, n, e = _generate_incandescent_carbon_maps(arch_tex, 1202)
        mats["home_carbon_blocks"] = build_textured_pbr_material(
            bpy, "HexCell_Home_SuperheatedCarbon", a, o, n, tmp_dir, normal_strength=0.55,
            emission_rgb=e, emission_strength=2.8,
        )

        # 15. Deep-Blue Monocrystalline Silicon Solar PV Array
        a, o, n = _generate_solar_pv_maps(arch_tex, 1303, cells_per_tile=6)
        mats["home_solar_pv"] = build_textured_pbr_material(
            bpy, "HexCell_Home_SolarPV_MonoSi", a, o, n, tmp_dir, normal_strength=0.28,
            coat_weight=0.85, coat_roughness=0.06,
        )

        # 16. Heat-Treated Kiln-Dried Timber Shipping Pallet
        a, o, n = _generate_wood_pallet_maps(arch_tex, 1404)
        mats["pallet_timber"] = build_textured_pbr_material(
            bpy, "HexCell_Pallet_Timber", a, o, n, tmp_dir, normal_strength=0.45
        )

    # --- Solid Technical & Architectural Materials (Zero Extra Texture Footprint!) ---
    mats["isolation_rings"] = build_solid_pbr_material(
        bpy, "HexCell_Dielectric_Isolation", "#D97706", roughness=0.38, metallic=0.05, coat_weight=0.18
    )
    mats["insulator_pos_amber"] = build_solid_pbr_material(
        bpy, "HexCell_Insulator_Pos_Amber", "#E69F00", roughness=0.32, metallic=0.15, coat_weight=0.22
    )
    mats["insulator_neg_cyan"] = build_solid_pbr_material(
        bpy, "HexCell_Insulator_Neg_Cyan", "#56B4E9", roughness=0.32, metallic=0.15, coat_weight=0.22
    )
    mats["bridge_tpu"] = build_solid_pbr_material(
        bpy, "HexCell_Bridge_TPU_Slate", "#202731", roughness=0.58, metallic=0.04
    )
    mats["bridge_accent_green"] = build_solid_pbr_material(
        bpy, "HexCell_Bridge_Indicator_Green", "#009E73", roughness=0.32, metallic=0.10, coat_weight=0.20
    )
    mats["nozzle_ceramic"] = build_solid_pbr_material(
        bpy, "HexCell_Printhead_Ceramic", "#E7ECF2", roughness=0.26, metallic=0.04, coat_weight=0.38
    )
    mats["nozzle_frame"] = build_solid_pbr_material(
        bpy, "HexCell_Printhead_Anodized", "#2A323D", roughness=0.36, metallic=0.72
    )
    mats["mold_petg_blue"] = build_solid_pbr_material(
        bpy, "HexCell_Formwork_PETG_Blue", "#0088CC", roughness=0.28, metallic=0.02, coat_weight=0.35
    )
    mats["mold_petg_amber"] = build_solid_pbr_material(
        bpy, "HexCell_Formwork_PETG_Amber", "#F09B00", roughness=0.30, metallic=0.02, coat_weight=0.30
    )
    mats["curb_electronics"] = build_solid_pbr_material(
        bpy, "HexCell_BMS_AnodizedAlum", "#242D38", roughness=0.32, metallic=0.78, coat_weight=0.15
    )
    mats["curb_led_green"] = build_solid_pbr_material(
        bpy, "HexCell_BMS_SHM_LED", "#10B981", roughness=0.22, metallic=0.0,
        emission_hex="#10B981", emission_strength=2.2,
    )

    # 3-Level Home Solid Architectural & Mechanical Materials
    mats["home_earth_turf"] = build_solid_pbr_material(
        bpy, "HexCell_Home_GroundGradeTurf", "#3C4C39", roughness=0.92, metallic=0.0
    )
    mats["home_mullion_dark"] = build_solid_pbr_material(
        bpy, "HexCell_Home_GlazingMullion", "#232A34", roughness=0.34, metallic=0.72, coat_weight=0.15
    )
    mats["home_swap_amber"] = build_solid_pbr_material(
        bpy, "HexCell_Home_SwapAccentAmber", "#F59E0B", roughness=0.28, metallic=0.22, coat_weight=0.28,
        emission_hex="#F59E0B", emission_strength=0.65,
    )
    mats["home_vault_steel"] = build_solid_pbr_material(
        bpy, "HexCell_Home_RefractorySteel", "#353D48", roughness=0.40, metallic=0.74
    )
    mats["home_vault_rockwool"] = build_solid_pbr_material(
        bpy, "HexCell_Home_RockwoolLining", "#C8B696", roughness=0.92, metallic=0.0
    )
    mats["home_pellet_charcoal"] = build_solid_pbr_material(
        bpy, "HexCell_Home_PelletFurnace", "#242A32", roughness=0.44, metallic=0.58
    )
    mats["home_pellet_ember"] = build_solid_pbr_material(
        bpy, "HexCell_Home_PelletFirebox", "#FF5C0A", roughness=0.25, metallic=0.0,
        emission_hex="#FF5A0A", emission_strength=3.8,
    )
    mats["home_hvac_hot_copper"] = build_solid_pbr_material(
        bpy, "HexCell_Home_HVACHotAirCopper", "#D97524", roughness=0.30, metallic=0.72, coat_weight=0.20,
        emission_hex="#FF6A14", emission_strength=0.18,
    )
    mats["home_hvac_cool_cyan"] = build_solid_pbr_material(
        bpy, "HexCell_Home_HVACCoolingCyan", "#3BA8D8", roughness=0.32, metallic=0.48, coat_weight=0.22,
        emission_hex="#38BDF8", emission_strength=0.16,
    )
    mats["home_solar_racking"] = build_solid_pbr_material(
        bpy, "HexCell_Home_SolarAlumRacking", "#B8C2CE", roughness=0.32, metallic=0.86
    )
    mats["home_wind_white"] = build_solid_pbr_material(
        bpy, "HexCell_Home_WindTurbineWhite", "#E6EBF2", roughness=0.28, metallic=0.24, coat_weight=0.32
    )
    mats["home_wind_hub"] = build_solid_pbr_material(
        bpy, "HexCell_Home_WindNacelleDark", "#2A3340", roughness=0.34, metallic=0.76
    )
    mats["pallet_steel_strap"] = build_solid_pbr_material(
        bpy, "HexCell_Pallet_SteelBanding", "#1B222C", roughness=0.38, metallic=0.68
    )

    return mats


def apply_triplanar_box_uvs(bmesh: Any, mesh: Any, uv_scale: float) -> None:
    """Project seamless metric triplanar/box UVs onto all faces (100% headless-safe)."""
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    bm.faces.ensure_lookup_table()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if az >= ax and az >= ay:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * uv_scale, co.y * uv_scale)
        elif ax >= ay:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.y * uv_scale, co.z * uv_scale)
        else:
            for loop in face.loops:
                co = loop.vert.co
                loop[uv_layer].uv = (co.x * uv_scale, co.z * uv_scale)
    bm.to_mesh(mesh)
    bm.free()


def _mesh_xyz_bounds(mesh: Any) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    if not mesh.vertices:
        return ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))


def _recenter_object_pivot(mathutils: Any, obj: Any, target_pivot: tuple[float, float, float]) -> None:
    """Shift mesh vertices so local origin sits at target_pivot while keeping world position identical."""
    px, py, pz = target_pivot
    obj.data.transform(mathutils.Matrix.Translation((-px, -py, -pz)))
    obj.location = (px, py, pz)


def import_stl_part(
    bpy: Any,
    bmesh: Any,
    stl_path: Path,
    obj_name: str,
    mat: Any,
    uv_scale: float = 12.0,
    max_tris: int = 35000,
    smooth_angle_deg: float = SMOOTH_ANGLE_DEG,
) -> Any:
    """Import an OpenSCAD STL (mm -> m), weld vertices, decimate if dense, add box UVs & 35° normals."""
    if not stl_path.is_file():
        raise FileNotFoundError(f"Required STL not found: {stl_path}")

    before = set(bpy.data.objects.keys())
    bpy.ops.wm.stl_import(filepath=str(stl_path))
    created = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
    if not created:
        raise RuntimeError(f"No mesh created when importing {stl_path}")

    obj = created[0]
    obj.name = obj_name
    obj.data.name = f"{obj_name}_mesh"
    obj.scale = (MM_TO_M, MM_TO_M, MM_TO_M)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Weld STL coincident vertices so 35° normal smoothing & collapse decimation stay manifold
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()

    if hasattr(obj.data, "validate"):
        obj.data.validate(verbose=False)

    # Decimate ultra-dense meshes cleanly before edge-splitting to stay well under 12 MB total
    n_polys = len(obj.data.polygons)
    if n_polys > max_tris:
        ratio = max(0.08, float(max_tris) / float(n_polys))
        dec = obj.modifiers.new(name="GLBDecimate", type="DECIMATE")
        dec.decimate_type = "COLLAPSE"
        dec.ratio = ratio
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec.name)
        if hasattr(obj.data, "validate"):
            obj.data.validate(verbose=False)
        print(f"  [Decimate] {obj_name}: {n_polys} -> {len(obj.data.polygons)} tris (ratio={ratio:.3f})")

    # Build clean triplanar/box UVs at physical metric scale
    apply_triplanar_box_uvs(bmesh, obj.data, uv_scale=uv_scale)

    # Smooth normals cleanly by angle (35°)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    es = obj.modifiers.new(name="EdgeSplit35", type="EDGE_SPLIT")
    es.split_angle = math.radians(smooth_angle_deg)
    bpy.ops.object.modifier_apply(modifier=es.name)

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def _poly_centroid(mesh: Any, poly: Any) -> tuple[float, float, float]:
    verts = mesh.vertices
    n = max(1, len(poly.vertices))
    sx = sy = sz = 0.0
    for vi in poly.vertices:
        co = verts[vi].co
        sx += co.x
        sy += co.y
        sz += co.z
    return (sx / n, sy / n, sz / n)


def _mesh_z_bounds(mesh: Any) -> tuple[float, float]:
    if not mesh.vertices:
        return (0.0, 0.06)
    zs = [v.co.z for v in mesh.vertices]
    return (min(zs), max(zs))


# ---------------------------------------------------------------------------
# Multi-Material Technical & Architectural Shaders
# ---------------------------------------------------------------------------

def shade_busbar_multimat(obj: Any, mat_steel: Any, mat_insulator: Any) -> None:
    """Assign brushed 316L stainless steel contact faces + Okabe-Ito anodized insulator collars."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_steel)
    mesh.materials.append(mat_insulator)
    z0, z1 = _mesh_z_bounds(mesh)
    span = max(1e-5, z1 - z0)
    for poly in mesh.polygons:
        _, _, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span
        poly.material_index = 1 if (zn > 0.72 or zn < 0.22) else 0


def shade_bridge_multimat(obj: Any, mat_tpu: Any, mat_steel: Any, mat_green: Any) -> None:
    """Assign insulated TPU body, stainless lower contact prongs, and emerald top indicator."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_tpu)
    mesh.materials.append(mat_steel)
    mesh.materials.append(mat_green)
    z0, z1 = _mesh_z_bounds(mesh)
    span = max(1e-5, z1 - z0)
    for poly in mesh.polygons:
        _, _, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span
        if zn < 0.30:
            poly.material_index = 1
        elif zn > 0.85 and poly.normal.z > 0.5:
            poly.material_index = 2
        else:
            poly.material_index = 0


def shade_airflow_diverter_multimat(obj: Any, mat_brass: Any, mat_steel: Any, mat_cyan: Any) -> None:
    """Assign brushed plumber brass manifold cap, stainless damper vane, and directional indicator."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_brass)
    mesh.materials.append(mat_steel)
    mesh.materials.append(mat_cyan)
    z0, z1 = _mesh_z_bounds(mesh)
    span = max(1e-5, z1 - z0)
    for poly in mesh.polygons:
        cx, _, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span
        if zn > 0.90 and poly.normal.z > 0.65 and abs(cx) < 0.005:
            poly.material_index = 2  # crisp directional notch accent on wrench head
        elif zn >= 0.54:
            poly.material_index = 0  # flush brushed plumber brass cap & collar
        else:
            poly.material_index = 1  # stainless steel internal rotary baffle vane


def shade_nozzle_multimat(obj: Any, mat_steel: Any, mat_ceramic: Any, mat_amber: Any, mat_frame: Any) -> None:
    """Assign stainless nozzle tip, satin ceramic barrel, anodized collar, and amber CF spool."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_steel)
    mesh.materials.append(mat_ceramic)
    mesh.materials.append(mat_amber)
    mesh.materials.append(mat_frame)
    z0, z1 = _mesh_z_bounds(mesh)
    span = max(1e-5, z1 - z0)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        r = math.hypot(cx, cy)
        zn = (cz - z0) / span
        if zn < 0.20 and r < 0.025:
            poly.material_index = 0
        elif r > 0.036:
            poly.material_index = 2
        elif zn > 0.76:
            poly.material_index = 3
        else:
            poly.material_index = 1


def shade_curb_electronics_multimat(obj: Any, mat_alum: Any, mat_led: Any) -> None:
    """Assign dark anodized aluminum BMS housing + glowing green SHM/EIS status LED bar."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_alum)
    mesh.materials.append(mat_led)
    z0, z1 = _mesh_z_bounds(mesh)
    span = max(1e-5, z1 - z0)
    for poly in mesh.polygons:
        _, _, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span
        poly.material_index = 1 if (zn > 0.88 and poly.normal.z > 0.65) else 0


def shade_earth_cutaway_multimat(obj: Any, mat_strata: Any, mat_turf: Any) -> None:
    """Assign stratified dark topsoil/subsoil on cutaway faces and muted ground turf at grade Z≈0."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_strata)
    mesh.materials.append(mat_turf)
    _, z1 = _mesh_z_bounds(mesh)
    for poly in mesh.polygons:
        _, _, cz = _poly_centroid(mesh, poly)
        if cz > z1 - 0.08 and poly.normal.z > 0.70:
            poly.material_index = 1
        else:
            poly.material_index = 0


def shade_swap_block_multimat(obj: Any, mat_concrete: Any, mat_amber: Any) -> None:
    """Assign LEGO architectural concrete body with glowing amber-gold swap-out rim highlight."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_concrete)
    mesh.materials.append(mat_amber)
    z0, z1 = _mesh_z_bounds(mesh)
    span = max(1e-5, z1 - z0)
    for poly in mesh.polygons:
        _, _, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span
        if zn > 0.82 or zn < 0.16:
            poly.material_index = 1
        else:
            poly.material_index = 0


def shade_carbon_vault_multimat(obj: Any, mat_steel: Any, mat_rockwool: Any) -> None:
    """Assign dark refractory steel exterior shell + warm mineral-wool interior insulation lining."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_steel)
    mesh.materials.append(mat_rockwool)
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    mx, my, mz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        vx, vy, vz = cx - mx, cy - my, cz - mz
        dot = vx * poly.normal.x + vy * poly.normal.y + vz * poly.normal.z
        # Inward-facing insulation surfaces point toward the core center (dot < 0)
        poly.material_index = 1 if dot < -0.02 else 0


def shade_pellet_burner_multimat(
    obj: Any, mat_charcoal: Any, mat_brass: Any, mat_steel: Any, mat_ember: Any
) -> None:
    """Assign charcoal furnace body, brass door/flanges/lid, stainless flue stack, and crisp recessed firebox."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_charcoal)
    mesh.materials.append(mat_brass)
    mesh.materials.append(mat_steel)
    mesh.materials.append(mat_ember)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        # 1. Exact recessed front glowing firebox backplane (X=0.80..1.12, Y≈0.38, Z=-1.75..-1.51)
        if (
            0.362 <= cy <= 0.398
            and 0.805 <= cx <= 1.115
            and -1.750 <= cz <= -1.515
            and poly.normal.y < -0.75
        ):
            poly.material_index = 3  # glowing biomass firebox viewing glass
        # 2. Double-wall insulated stainless flue riser & rear exhaust (X≈0.96, Y>1.08, Z>-1.28)
        elif 0.78 <= cx <= 1.14 and cy > 1.08 and cz > -1.28:
            poly.material_index = 2  # brushed 316L stainless flue
        # 3. Brushed brass accents: front firebox door frame, vault coupling flanges, hopper fill lid
        elif (
            (cy < 0.352 and 0.75 <= cx <= 1.17 and -1.80 <= cz <= -1.46)
            or (0.01 <= cx <= 0.63 and -1.48 <= cz <= -1.10)
            or (cx > 1.30 and cz > -0.81)
        ):
            poly.material_index = 1  # brushed brass trim
        else:
            poly.material_index = 0  # industrial matte charcoal cast-iron furnace & hopper


def shade_solar_array_multimat(obj: Any, mat_pv: Any, mat_racking: Any) -> None:
    """Assign monocrystalline deep-blue PV glass on sun-facing tops and aluminum racking underneath."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_pv)
    mesh.materials.append(mat_racking)
    for poly in mesh.polygons:
        poly.material_index = 0 if poly.normal.z > 0.35 else 1


def shade_wind_rotor_multimat(obj: Any, mat_white: Any, mat_tip_amber: Any, mat_hub: Any) -> None:
    """Assign gloss-satin composite white blades, Okabe-Ito amber tips, and dark hub spinner."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_white)
    mesh.materials.append(mat_tip_amber)
    mesh.materials.append(mat_hub)
    radii = [math.sqrt(v.co.x ** 2 + v.co.y ** 2 + v.co.z ** 2) for v in mesh.vertices]
    r_max = max(radii) if radii else 1.0
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        r = math.sqrt(cx * cx + cy * cy + cz * cz)
        if r < r_max * 0.16:
            poly.material_index = 2  # dark anodized hub nose
        elif r > r_max * 0.84:
            poly.material_index = 1  # high-visibility amber safety blade tips
        else:
            poly.material_index = 0  # aerodynamic composite white blades


def shade_shipping_pallet_multimat(obj: Any, mat_timber: Any, mat_concrete: Any, mat_strap: Any) -> None:
    """Assign kiln-dried timber freight pallet (Z<=144 mm), dark steel tension straps, and concrete LEGO blocks."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_timber)
    mesh.materials.append(mat_concrete)
    mesh.materials.append(mat_strap)
    verts = mesh.vertices
    for poly in mesh.polygons:
        pverts = [verts[vi].co for vi in poly.vertices]
        max_z = max(v.z for v in pverts)
        min_z = min(v.z for v in pverts)
        cx, cy, cz = _poly_centroid(mesh, poly)

        # Exact vertex-bounded strapping tests matching scad/modules/shipping_pallet.scad:
        #   - Band width = 26 mm (half-width = 13 mm); shoulder pad width = 40 mm (half-width = 20 mm)
        all_in_trans_band = (
            all(abs(v.x - (-0.1312)) <= 0.0145 for v in pverts)
            or all(abs(v.x - 0.3936) <= 0.0145 for v in pverts)
        )
        all_in_long_band = (
            all(abs(v.y - (-0.1515)) <= 0.0145 for v in pverts)
            or all(abs(v.y - 0.1515) <= 0.0145 for v in pverts)
        )
        all_in_trans_pad = (
            all(abs(v.x - (-0.1312)) <= 0.0215 for v in pverts)
            or all(abs(v.x - 0.3936) <= 0.0215 for v in pverts)
        )
        all_in_long_pad = (
            all(abs(v.y - (-0.1515)) <= 0.0215 for v in pverts)
            or all(abs(v.y - 0.1515) <= 0.0215 for v in pverts)
        )

        is_top_strap = min_z >= 0.6238
        is_trans_leg = min_z >= 0.110 and all_in_trans_band and abs(cy) >= 0.4530
        is_long_leg = min_z >= 0.104 and all_in_long_band and (cx <= -0.5635 or cx >= 0.5455)
        is_shoulder_pad = (
            min_z >= 0.608
            and (
                (all_in_trans_pad and abs(cy) >= 0.436)
                or (all_in_long_pad and (cx <= -0.546 or cx >= 0.528))
            )
        )

        if is_top_strap or is_trans_leg or is_long_leg or is_shoulder_pad:
            poly.material_index = 2  # matte dark industrial steel/poly strapping
        elif max_z <= 0.1445:
            poly.material_index = 0  # warm heat-treated timber pallet (strictly Z = 0..144 mm)
        else:
            poly.material_index = 1  # factory-printed HexCell structural concrete blocks


# ---------------------------------------------------------------------------
# glTF 2.0 Export & Studio Blend Scene Setup
# ---------------------------------------------------------------------------

def export_glb_asset(
    bpy: Any,
    objects: list[Any],
    out_path: Path,
    use_draco: bool = True,
) -> int:
    """Export selected objects cleanly to Draco-compressed glTF 2.0 Y-up meters GLB."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    prev_vis: list[tuple[Any, bool, bool]] = []
    for obj in objects:
        prev_vis.append((obj, obj.hide_viewport, obj.hide_render))
        obj.hide_viewport = False
        obj.hide_render = False

    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    if objects:
        bpy.context.view_layer.objects.active = objects[0]

    kwargs: dict[str, Any] = dict(
        filepath=str(out_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_texcoords=True,
        export_materials="EXPORT",
        export_image_format="JPEG",
        export_image_quality=86,
        export_animations=False,
    )
    if use_draco:
        kwargs.update(
            export_draco_mesh_compression_enable=True,
            export_draco_mesh_compression_level=6,
            export_draco_position_quantization=14,
            export_draco_normal_quantization=10,
            export_draco_texcoord_quantization=12,
        )

    bpy.ops.export_scene.gltf(**kwargs)

    for obj, hv, hr in prev_vis:
        obj.hide_viewport = hv
        obj.hide_render = hr

    sz = out_path.stat().st_size
    print(f"[Export] {out_path.name:28s} -> {sz / 1024:7.1f} KB ({len(objects)} nodes)")
    return sz


def _move_to_collection(bpy: Any, obj: Any, coll_name: str, hide: bool = False) -> Any:
    if coll_name in bpy.data.collections:
        coll = bpy.data.collections[coll_name]
    else:
        coll = bpy.data.collections.new(coll_name)
        bpy.context.scene.collection.children.link(coll)
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)
    obj.hide_viewport = hide
    obj.hide_render = hide
    return coll


def setup_studio_blend_scene(bpy: Any, mathutils: Any) -> None:
    """Configure Blender 5.3 AgX EEVEE studio softbox lighting, floor & camera for 1080p renders."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.image_settings.file_format = "PNG"

    scene.eevee.taa_render_samples = 16
    scene.eevee.use_raytracing = True
    scene.eevee.use_fast_gi = True

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = 0.05

    world = bpy.data.worlds.new("HexCellStudioWorld")
    scene.world = world
    if getattr(world, "node_tree", None) is None:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = _hex_to_lin_rgba("#121A26", 1.0)
    bg.inputs["Strength"].default_value = 0.55
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    studio_coll = bpy.data.collections.new("StudioRig")
    scene.collection.children.link(studio_coll)

    # Architectural dark matte concrete studio floor at Z = -0.0005 m
    bpy.ops.mesh.primitive_plane_add(size=42.0, location=(0.0, 0.0, -0.0005))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor_mat = build_solid_pbr_material(
        bpy, "HexCell_StudioFloor", "#141B25", roughness=0.58, metallic=0.08, coat_weight=0.12, coat_roughness=0.35
    )
    floor.data.materials.append(floor_mat)
    for c in list(floor.users_collection):
        c.objects.unlink(floor)
    studio_coll.objects.link(floor)

    target_pt = mathutils.Vector((0.0, 0.0, 0.03))
    lights = [
        ("KeySoftbox",  (0.68, -0.72, 0.62),  48.0, (1.00, 0.97, 0.93), 0.72, 0.48),
        ("FillSoftbox", (-0.82, -0.45, 0.44), 24.0, (0.78, 0.89, 1.00), 0.95, 0.62),
        ("RimSoftbox",  (-0.35,  0.85, 0.50), 36.0, (0.86, 0.94, 1.00), 0.85, 0.34),
        ("TopSoftbox",  (0.05,  -0.05, 1.15), 22.0, (0.96, 0.98, 1.00), 1.10, 1.10),
    ]
    for lname, loc, energy, color, sx, sy in lights:
        ld = bpy.data.lights.new(name=lname, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.shape = "RECTANGLE"
        ld.size = sx
        ld.size_y = sy
        lo = bpy.data.objects.new(name=lname, object_data=ld)
        lo.location = loc
        lo.rotation_euler = (target_pt - lo.location).to_track_quat("-Z", "Y").to_euler()
        studio_coll.objects.link(lo)

    cam_target = bpy.data.objects.new("CamTarget", None)
    cam_target.location = (0.0, 0.0, 0.03)
    studio_coll.objects.link(cam_target)

    cam_data = bpy.data.cameras.new("DirectorCam")
    cam_data.lens = 45.0
    cam_data.clip_start = 0.005
    cam_data.clip_end = 400.0
    cam_obj = bpy.data.objects.new("DirectorCam", cam_data)
    cam_obj.location = (0.36, -0.42, 0.28)
    track = cam_obj.constraints.new("TRACK_TO")
    track.target = cam_target
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"
    studio_coll.objects.link(cam_obj)
    scene.camera = cam_obj


def run_build(
    scad_dir: Path,
    models_dir: Path,
    blend_path: Path,
    tex_size: int = 512,
    use_draco: bool = True,
    max_total_mb: float = 12.0,
    metrics_path: Path = DEFAULT_METRICS_PATH,
) -> bool:
    """Import all 34 STLs, build PBR materials, export 7 GLBs, and save studio .blend."""
    import bmesh
    import bpy
    import mathutils

    missing_stls = [s for s in EXPECTED_STLS if not (scad_dir / s).is_file()]
    if missing_stls:
        print(f"[ERROR] Missing {len(missing_stls)} STL part(s) in {scad_dir}:")
        for m in missing_stls:
            print(f"  - {m}")
        return False

    metrics = load_tile_metrics(metrics_path)
    home_meta = metrics.get("home_3level", {})
    wind_hub_mm = home_meta.get("wind_hub_mm", [1800.0, 0.0, 7200.0])
    swap_home_mm = home_meta.get("swap_block_home_mm")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    print(f"[Bridge] Generating seamless {tex_size}x{tex_size} procedural PBR material library...")
    mats = build_material_library(bpy, tex_size=tex_size)

    print(f"[Bridge] Importing {len(EXPECTED_STLS)} watertight OpenSCAD STLs from {scad_dir} (1 mm -> 0.001 m)...")

    # --- 1. Hero Tile Parts (12 named nodes including plumber-accessible airflow diverter) ---
    tile_base = import_stl_part(
        bpy, bmesh, scad_dir / "tile_base_concrete.stl", "tile_base",
        mats["concrete_base"], uv_scale=11.0, max_tris=24000,
    )
    tile_walls = import_stl_part(
        bpy, bmesh, scad_dir / "tile_walls_concrete_beads.stl", "tile_walls",
        mats["concrete_walls"], uv_scale=13.0, max_tris=44000,
    )
    tile_wear_cap = import_stl_part(
        bpy, bmesh, scad_dir / "tile_wear_cap.stl", "tile_wear_cap",
        mats["concrete_wear_cap"], uv_scale=11.0, max_tris=24000,
    )
    tile_electrolyte = import_stl_part(
        bpy, bmesh, scad_dir / "tile_electrolyte_core.stl", "tile_electrolyte",
        mats["electrolyte"], uv_scale=15.0, max_tris=22000,
    )
    tile_isolation_rings = import_stl_part(
        bpy, bmesh, scad_dir / "tile_isolation_rings.stl", "tile_isolation_rings",
        mats["isolation_rings"], uv_scale=12.0, max_tris=18000,
    )
    tile_cf_anode = import_stl_part(
        bpy, bmesh, scad_dir / "tile_cf_anode.stl", "tile_cf_anode",
        mats["cf_anode"], uv_scale=44.0, max_tris=40000,
    )
    tile_cf_cathode = import_stl_part(
        bpy, bmesh, scad_dir / "tile_cf_cathode.stl", "tile_cf_cathode",
        mats["cf_cathode"], uv_scale=44.0, max_tris=40000,
    )
    tile_epdm_gasket = import_stl_part(
        bpy, bmesh, scad_dir / "tile_epdm_gasket.stl", "tile_epdm_gasket",
        mats["epdm_gasket"], uv_scale=22.0, max_tris=18000,
    )
    busbar_pos = import_stl_part(
        bpy, bmesh, scad_dir / "tile_busbar_pos.stl", "busbar_pos",
        mats["stainless_316l"], uv_scale=28.0, max_tris=16000,
    )
    shade_busbar_multimat(busbar_pos, mats["stainless_316l"], mats["insulator_pos_amber"])

    busbar_neg = import_stl_part(
        bpy, bmesh, scad_dir / "tile_busbar_neg.stl", "busbar_neg",
        mats["stainless_316l"], uv_scale=28.0, max_tris=16000,
    )
    shade_busbar_multimat(busbar_neg, mats["stainless_316l"], mats["insulator_neg_cyan"])

    busbar_bridge = import_stl_part(
        bpy, bmesh, scad_dir / "tile_bridge_clip.stl", "busbar_bridge",
        mats["bridge_tpu"], uv_scale=24.0, max_tris=14000,
    )
    shade_bridge_multimat(
        busbar_bridge, mats["bridge_tpu"], mats["stainless_316l"], mats["bridge_accent_green"]
    )

    # Plumber-accessible rotary airflow diverter valve (centered local pivot for clean quarter-turn rotation!)
    tile_airflow_diverter = import_stl_part(
        bpy, bmesh, scad_dir / "tile_airflow_diverter.stl", "tile_airflow_diverter",
        mats["plumber_brass"], uv_scale=26.0, max_tris=16000,
    )
    (dx0, dy0, dz0), (dx1, dy1, dz1) = _mesh_xyz_bounds(tile_airflow_diverter.data)
    div_pivot = (0.5 * (dx0 + dx1), 0.5 * (dy0 + dy1), 0.5 * (dz0 + dz1))
    _recenter_object_pivot(mathutils, tile_airflow_diverter, div_pivot)
    shade_airflow_diverter_multimat(
        tile_airflow_diverter, mats["plumber_brass"], mats["stainless_316l"], mats["insulator_neg_cyan"]
    )
    print(
        f"  [Pivot] tile_airflow_diverter glTF Y-up=[{div_pivot[0]:.4f}, {div_pivot[2]:.4f}, {-div_pivot[1]:.4f}]m"
    )

    # --- 2. Interdigitated CF Cores & Smooth Walls ---
    tile_cf_anode_interdig = import_stl_part(
        bpy, bmesh, scad_dir / "tile_cf_anode_interdig.stl", "tile_cf_anode_interdig",
        mats["cf_anode"], uv_scale=44.0, max_tris=36000,
    )
    tile_cf_cathode_interdig = import_stl_part(
        bpy, bmesh, scad_dir / "tile_cf_cathode_interdig.stl", "tile_cf_cathode_interdig",
        mats["cf_cathode"], uv_scale=44.0, max_tris=36000,
    )
    tile_walls_smooth = import_stl_part(
        bpy, bmesh, scad_dir / "tile_walls_concrete_smooth.stl", "tile_walls_smooth",
        mats["concrete_walls"], uv_scale=11.0, max_tris=16000,
    )

    # --- 3. 3DCP Printhead, DIY Formwork Mold Kit, and Curbside BMS ---
    nozzle_head = import_stl_part(
        bpy, bmesh, scad_dir / "printer_nozzle_head.stl", "nozzle_head",
        mats["stainless_316l"], uv_scale=22.0, max_tris=30000,
    )
    shade_nozzle_multimat(
        nozzle_head,
        mats["stainless_316l"],
        mats["nozzle_ceramic"],
        mats["insulator_pos_amber"],
        mats["nozzle_frame"],
    )

    mold_shell = import_stl_part(
        bpy, bmesh, scad_dir / "formwork_mold_shell.stl", "mold_shell",
        mats["mold_petg_blue"], uv_scale=12.0, max_tris=34000,
    )
    mold_jig = import_stl_part(
        bpy, bmesh, scad_dir / "formwork_mold_jig.stl", "mold_jig",
        mats["mold_petg_amber"], uv_scale=14.0, max_tris=22000,
    )

    curb_housing = import_stl_part(
        bpy, bmesh, scad_dir / "curb_bms_housing.stl", "curb_housing",
        mats["curb_housing"], uv_scale=10.0, max_tris=22000,
    )
    curb_electronics = import_stl_part(
        bpy, bmesh, scad_dir / "curb_bms_electronics.stl", "curb_electronics",
        mats["curb_electronics"], uv_scale=18.0, max_tris=18000,
    )
    shade_curb_electronics_multimat(curb_electronics, mats["curb_electronics"], mats["curb_led_green"])

    # --- 4. 3-Level Stacked LEGO Home & Underground Carbon Thermal Core (13 named nodes) ---
    home_earth_cutaway = import_stl_part(
        bpy, bmesh, scad_dir / "home_earth_cutaway.stl", "home_earth_cutaway",
        mats["home_earth_strata"], uv_scale=0.65, max_tris=20000,
    )
    shade_earth_cutaway_multimat(home_earth_cutaway, mats["home_earth_strata"], mats["home_earth_turf"])

    home_level_underground = import_stl_part(
        bpy, bmesh, scad_dir / "home_level_underground.stl", "home_level_underground",
        mats["home_bunker_concrete"], uv_scale=1.1, max_tris=42000,
    )
    home_level_ground = import_stl_part(
        bpy, bmesh, scad_dir / "home_level_ground.stl", "home_level_ground",
        mats["home_lego_concrete"], uv_scale=1.2, max_tris=46000,
    )
    home_level_upper = import_stl_part(
        bpy, bmesh, scad_dir / "home_level_upper.stl", "home_level_upper",
        mats["home_lego_concrete"], uv_scale=1.2, max_tris=44000,
    )

    home_swap_block = import_stl_part(
        bpy, bmesh, scad_dir / "home_swap_block.stl", "home_swap_block",
        mats["home_lego_concrete"], uv_scale=2.2, max_tris=18000,
    )
    (sx0, sy0, sz0), (sx1, sy1, sz1) = _mesh_xyz_bounds(home_swap_block.data)
    swap_center = (0.5 * (sx0 + sx1), 0.5 * (sy0 + sy1), 0.5 * (sz0 + sz1))
    if isinstance(swap_home_mm, list) and len(swap_home_mm) == 3:
        cand = (swap_home_mm[0] * MM_TO_M, swap_home_mm[1] * MM_TO_M, swap_home_mm[2] * MM_TO_M)
        if math.dist(cand, swap_center) < 0.75:
            swap_center = cand
    _recenter_object_pivot(mathutils, home_swap_block, swap_center)
    shade_swap_block_multimat(home_swap_block, mats["home_lego_concrete"], mats["home_swap_amber"])
    print(
        f"  [Pivot] home_swap_block glTF Y-up=[{swap_center[0]:.3f}, {swap_center[2]:.3f}, {-swap_center[1]:.3f}]m"
    )

    home_carbon_vault = import_stl_part(
        bpy, bmesh, scad_dir / "home_carbon_vault.stl", "home_carbon_vault",
        mats["home_vault_steel"], uv_scale=1.5, max_tris=18000,
    )
    shade_carbon_vault_multimat(home_carbon_vault, mats["home_vault_steel"], mats["home_vault_rockwool"])

    home_carbon_blocks = import_stl_part(
        bpy, bmesh, scad_dir / "home_carbon_blocks.stl", "home_carbon_blocks",
        mats["home_carbon_blocks"], uv_scale=1.35, max_tris=22000,
    )

    home_pellet_burner = import_stl_part(
        bpy, bmesh, scad_dir / "home_pellet_burner.stl", "home_pellet_burner",
        mats["home_pellet_charcoal"], uv_scale=2.0, max_tris=22000,
    )
    shade_pellet_burner_multimat(
        home_pellet_burner,
        mats["home_pellet_charcoal"],
        mats["plumber_brass"],
        mats["stainless_316l"],
        mats["home_pellet_ember"],
    )

    home_hvac_hot_air = import_stl_part(
        bpy, bmesh, scad_dir / "home_hvac_hot_air.stl", "home_hvac_hot_air",
        mats["home_hvac_hot_copper"], uv_scale=2.0, max_tris=24000,
    )
    home_hvac_cooling = import_stl_part(
        bpy, bmesh, scad_dir / "home_hvac_cooling.stl", "home_hvac_cooling",
        mats["home_hvac_cool_cyan"], uv_scale=2.0, max_tris=24000,
    )

    home_solar_array = import_stl_part(
        bpy, bmesh, scad_dir / "home_solar_array.stl", "home_solar_array",
        mats["home_solar_pv"], uv_scale=1.35, max_tris=22000,
    )
    shade_solar_array_multimat(home_solar_array, mats["home_solar_pv"], mats["home_solar_racking"])

    home_wind_mast = import_stl_part(
        bpy, bmesh, scad_dir / "home_wind_mast.stl", "home_wind_mast",
        mats["home_wind_white"], uv_scale=1.5, max_tris=16000,
    )

    home_wind_rotor = import_stl_part(
        bpy, bmesh, scad_dir / "home_wind_rotor.stl", "home_wind_rotor",
        mats["home_wind_white"], uv_scale=2.0, max_tris=18000,
    )
    # Place wind rotor at exact wind_hub_mm with local pivot at [0, 0, 0] for clean spinning
    wx_m = float(wind_hub_mm[0]) * MM_TO_M
    wy_m = float(wind_hub_mm[1]) * MM_TO_M
    wz_m = float(wind_hub_mm[2]) * MM_TO_M
    (rx0, ry0, rz0), (rx1, ry1, rz1) = _mesh_xyz_bounds(home_wind_rotor.data)
    r_center = (0.5 * (rx0 + rx1), 0.5 * (ry0 + ry1), 0.5 * (rz0 + rz1))
    if math.sqrt(r_center[0] ** 2 + r_center[1] ** 2 + r_center[2] ** 2) > 0.5:
        # Defensive re-center if STL vertices were exported in world coords instead of hub-local coords
        _recenter_object_pivot(mathutils, home_wind_rotor, (wx_m, wy_m, wz_m))
    else:
        home_wind_rotor.location = (wx_m, wy_m, wz_m)
    shade_wind_rotor_multimat(
        home_wind_rotor, mats["home_wind_white"], mats["insulator_pos_amber"], mats["home_wind_hub"]
    )
    (l0, l1) = _mesh_xyz_bounds(home_wind_rotor.data)
    print(
        f"  [Pivot] home_wind_rotor glTF Y-up=[{wx_m:.3f}, {wz_m:.3f}, {-wy_m:.3f}]m | "
        f"local spans X={l1[0]-l0[0]:.3f}m Y={l1[1]-l0[1]:.3f}m Z={l1[2]-l0[2]:.3f}m"
    )

    # --- 5. Standardized Pickup / Semi Freight Shipping Pallet ---
    shipping_pallet_stack = import_stl_part(
        bpy, bmesh, scad_dir / "shipping_pallet_stack.stl", "shipping_pallet_stack",
        mats["pallet_timber"], uv_scale=2.4, max_tris=46000,
    )
    shade_shipping_pallet_multimat(
        shipping_pallet_stack, mats["pallet_timber"], mats["home_lego_concrete"], mats["pallet_steel_strap"]
    )

    # --- Organize Collections Cleanly for hexcell_scenes.blend ---
    hero_objs = [
        tile_base,
        tile_walls,
        tile_wear_cap,
        tile_electrolyte,
        tile_isolation_rings,
        tile_cf_anode,
        tile_cf_cathode,
        tile_epdm_gasket,
        busbar_pos,
        busbar_neg,
        busbar_bridge,
        tile_airflow_diverter,
    ]
    interdig_objs = [
        tile_base,
        tile_walls,
        tile_wear_cap,
        tile_electrolyte,
        tile_cf_anode_interdig,
        tile_cf_cathode_interdig,
        tile_epdm_gasket,
        busbar_pos,
        busbar_neg,
        tile_airflow_diverter,
    ]
    home_objs = [
        home_earth_cutaway,
        home_level_underground,
        home_level_ground,
        home_level_upper,
        home_swap_block,
        home_carbon_vault,
        home_carbon_blocks,
        home_pellet_burner,
        home_hvac_hot_air,
        home_hvac_cooling,
        home_solar_array,
        home_wind_mast,
        home_wind_rotor,
    ]

    for o in hero_objs:
        _move_to_collection(bpy, o, "HeroTile", hide=False)
    for o in (tile_cf_anode_interdig, tile_cf_cathode_interdig):
        _move_to_collection(bpy, o, "InterdigitatedExtra", hide=True)
    _move_to_collection(bpy, tile_walls_smooth, "ArraySmoothTile", hide=True)
    _move_to_collection(bpy, nozzle_head, "PrinterNozzle", hide=True)
    for o in (mold_shell, mold_jig):
        _move_to_collection(bpy, o, "FormworkMold", hide=True)
    for o in (curb_housing, curb_electronics):
        _move_to_collection(bpy, o, "CurbBMS", hide=True)
    for o in home_objs:
        _move_to_collection(bpy, o, "LegoHome3Level", hide=True)
    _move_to_collection(bpy, shipping_pallet_stack, "ShippingPallet", hide=True)

    # --- Export All 7 Canonical Draco-Compressed GLBs ---
    print(f"[Bridge] Exporting 7 Draco-compressed glTF 2.0 Y-up GLBs to {models_dir}...")
    export_glb_asset(bpy, hero_objs, models_dir / "hex_tile_hero.glb", use_draco=use_draco)
    export_glb_asset(bpy, interdig_objs, models_dir / "hex_tile_interdigitated.glb", use_draco=use_draco)
    export_glb_asset(bpy, [nozzle_head], models_dir / "printer_nozzle_head.glb", use_draco=use_draco)
    export_glb_asset(bpy, [mold_shell, mold_jig], models_dir / "formwork_mold_kit.glb", use_draco=use_draco)
    export_glb_asset(bpy, [curb_housing, curb_electronics], models_dir / "curb_bms_tile.glb", use_draco=use_draco)
    export_glb_asset(bpy, home_objs, models_dir / "lego_home_3level.glb", use_draco=use_draco)
    export_glb_asset(bpy, [shipping_pallet_stack], models_dir / "shipping_pallet.glb", use_draco=use_draco)

    # Configure studio AgX EEVEE rig and save self-contained .blend
    print(f"[Bridge] Building studio EEVEE rig & saving {blend_path}...")
    setup_studio_blend_scene(bpy, mathutils)
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    return verify_glbs(
        models_dir, blend_path, max_total_mb=max_total_mb, require_draco=use_draco, metrics_path=metrics_path
    )


def parse_args() -> argparse.Namespace:
    if "--" in sys.argv:
        argv = sys.argv[sys.argv.index("--") + 1 :]
    elif "bpy" in sys.modules or "Blender" in Path(sys.argv[0]).name:
        argv = []
    else:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(description="HexCell SCAD-to-GLB 7-Asset PBR Pipeline (Blender 5.3)")
    ap.add_argument("--verify", action="store_true", help="Verify exported 7 GLBs & .blend only")
    ap.add_argument("--no-draco", action="store_true", help="Disable Draco compression (debug)")
    ap.add_argument("--tex-size", type=int, default=512, help="Procedural PBR map resolution (default 512)")
    ap.add_argument("--max-total-mb", type=float, default=12.0, help="Total GLB bundle size cap in MB")
    ap.add_argument("--scad-dir", type=Path, default=DEFAULT_SCAD_PARTS_DIR)
    ap.add_argument("--out-models", type=Path, default=DEFAULT_MODELS_DIR)
    ap.add_argument("--out-blend", type=Path, default=DEFAULT_BLEND_PATH)
    ap.add_argument("--metrics-json", type=Path, default=DEFAULT_METRICS_PATH)
    return ap.parse_args(argv)


def main() -> None:
    args = parse_args()
    if args.verify:
        passed = verify_glbs(
            args.out_models,
            args.out_blend,
            max_total_mb=args.max_total_mb,
            require_draco=not args.no_draco,
            metrics_path=args.metrics_json,
        )
        sys.exit(0 if passed else 1)

    passed = run_build(
        scad_dir=args.scad_dir,
        models_dir=args.out_models,
        blend_path=args.out_blend,
        tex_size=args.tex_size,
        use_draco=not args.no_draco,
        max_total_mb=args.max_total_mb,
        metrics_path=args.metrics_json,
    )
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
