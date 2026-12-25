#!/usr/bin/env python3
"""Blender 5.3 Headless SCAD-to-GLB PBR Asset Bridge for HexCell Structural Battery (V4).

Imports all 49+ watertight binary STL parts exported by OpenSCAD (`scad/exports/parts/`):
  - 19 core tile, interdigitated, 3DCP printhead, DIY mold, and curbside BMS STLs
  - 1 plumber-accessible airflow diverter valve STL (`tile_airflow_diverter.stl`)
  - 17 3-level stacked LEGO home, partitioned insulated Basement Thermal Room (R-42),
    hermetic N2-inerted 1,200 °C carbon canister, 80-gal 140 °F DHW, above-roof pellet flue,
    closed-loop 60 m cooling, shoring jack pockets, and front-accessible outlet STLs
  - 1 standardized universal 1,200x1,000 mm freight pallet STL (`shipping_pallet_stack.stl`)
  - 6+ standardized 4-Type Plug-Together Block Catalog STLs (Floor/Roof, Hollow-Core Wall,
    Front-Accessible NEC Art. 604 Outlet Wall, Knock-Down Single & Double Door Kits,
    Separated AC/DC Plug Connectors, plus optional `block_type1b_cassette.stl`)
  - 2 Automated Factory Mass-Mfg & Pre-Charging Rack STLs (`factory_press_station.stl`,
    `factory_charge_rack.stl`)
  - 3 Universal Intermodal Logistics STLs (`logistics_rail_car.stl`, `logistics_semi_flatbed.stl`,
    `logistics_pickup_truck.stl`)

Exports **10 Draco-compressed glTF 2.0 `.glb` assets** (Y-up meters, total size < 18 MB)
into `pitch-studio/public/models/`, and saves a studio-lit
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
MAX_TOTAL_GLB_BYTES = 18 * 1024 * 1024  # Strict < 18 MB web bundle budget across all 10 V4 GLBs

# Canonical 49+ STL inputs exported by scad-v4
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
    # 3-Level Stacked LEGO Home & Partitioned Basement Thermal Room (17 STLs)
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
    "home_thermal_room_partition.stl",
    "home_water_heater.stl",
    "home_thermal_dampers.stl",
    "home_outlet_blocks.stl",
    # Standardized universal 1,200 x 1,000 mm freight shipping pallet
    "shipping_pallet_stack.stl",
    # V4 Standardized 4-Type Plug-Together Block Catalog + Front-Accessible Outlet (6 STLs)
    "block_type1_floor_roof.stl",
    "block_type2_wall.stl",
    "block_type2_wall_outlet.stl",
    "block_type3_door_single.stl",
    "block_type4_door_double.stl",
    "block_plug_connectors.stl",
    # V4 Automated Factory Mass-Manufacturing & Pre-Charging Rack (2 new STLs)
    "factory_press_station.stl",
    "factory_charge_rack.stl",
    # V4 Universal Intermodal Logistics: Rail, Semi & Pickup (3 new STLs)
    "logistics_rail_car.stl",
    "logistics_semi_flatbed.stl",
    "logistics_pickup_truck.stl",
]

OPTIONAL_V4_STLS = [
    "block_type1b_cassette.stl",
    "factory_pallet_unit.stl",
    "logistics_transfer_pallet.stl",
]

# Canonical 10 GLB deliverables & EXACT required node names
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
        "home_thermal_room_partition",
        "home_water_heater",
        "home_thermal_dampers",
        "home_outlet_blocks",
    ],
    "shipping_pallet.glb": [
        "shipping_pallet_stack",
    ],
    "block_catalog_plug.glb": [
        "cat_floor_block",
        "cat_wall_block",
        "cat_outlet_block",
        "cat_door_single",
        "cat_door_double",
        "cat_roof_block",
        "cat_plug_connectors",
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
    max_total_mb: float = 18.0,
    require_draco: bool = True,
    metrics_path: Path = DEFAULT_METRICS_PATH,
) -> bool:
    """Audit all 10 exported V4 GLBs for existence, total size < 18 MB, node contracts, pivots, and Y-up bounds."""
    ok = True
    total_bytes = 0
    metrics = load_tile_metrics(metrics_path)
    home_meta = metrics.get("home_3level", {})
    wind_hub_mm = home_meta.get("wind_hub_mm")

    print("=" * 88)
    print("HexCell V4 10-Asset GLB & Studio Blend Verification Report")
    print("=" * 88)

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
            notes.append("V4 thermal_room+dhw+outlets OK" if not missing else "")
        elif filename == "shipping_pallet.glb" and y_bounds is not None:
            if not (-0.05 <= y_bounds[0] <= 0.05 and 0.25 <= y_bounds[1] <= 2.2):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected shipping pallet Y bounds {yb_str}")
        elif filename == "block_catalog_plug.glb" and y_bounds is not None:
            if not (-0.25 <= y_bounds[0] <= 0.35 and 1.20 <= y_bounds[1] <= 4.50):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected block catalog Y bounds {yb_str}")
            else:
                extra_1b = " + T1B cassette" if "cat_type1b_cassette" in present_nodes else ""
                notes.append(f"4-type catalog + outlet + plugs{extra_1b} OK")
        elif filename == "factory_line.glb" and y_bounds is not None:
            if not (-0.15 <= y_bounds[0] <= 0.15 and 0.80 <= y_bounds[1] <= 8.0):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected factory_line Y bounds {yb_str}")
            else:
                notes.append("press+rack+pallet OK")
        elif filename == "universal_logistics.glb" and y_bounds is not None:
            if not (-0.20 <= y_bounds[0] <= 0.20 and 1.00 <= y_bounds[1] <= 7.5):
                status = "FAIL"
                ok = False
                notes.append(f"unexpected universal_logistics Y bounds {yb_str}")
            else:
                notes.append("rail+semi+pickup+transfer OK")

        notes = [n for n in notes if n]
        note_s = f" | {'; '.join(notes)}" if notes else ""
        print(
            f"[{status}] {filename:28s} {sz / 1024:7.1f} KB | "
            f"nodes={len(present_nodes):2d} mats={n_mats:2d} imgs={n_imgs:2d} "
            f"draco={'Y' if has_draco else 'N'} | {yb_str}{note_s}"
        )

        # Print exact Y-up node translations for key multi-node V4 assets to aid WebGL binding
        if filename in ("block_catalog_plug.glb", "factory_line.glb", "universal_logistics.glb") and not missing:
            for rname in sorted(present_nodes):
                if rname not in required_nodes and rname != "cat_type1b_cassette":
                    continue
                nd = nodes_by_name.get(rname, {})
                t = nd.get("translation", [0.0, 0.0, 0.0])
                r = nd.get("rotation", [0.0, 0.0, 0.0, 1.0])
                print(
                    f"       -> {rname:26s} glTF t=[{t[0]:+.4f}, {t[1]:+.4f}, {t[2]:+.4f}]m "
                    f"q=[{r[0]:+.3f},{r[1]:+.3f},{r[2]:+.3f},{r[3]:+.3f}]"
                )

    total_mb = total_bytes / (1024 * 1024)
    if total_mb >= max_total_mb:
        print(f"[FAIL] Total GLB size {total_mb:.2f} MB exceeds {max_total_mb:.2f} MB budget!")
        ok = False
    else:
        print(f"[PASS] Total GLB size ({len(GLB_CONTRACTS)} assets): {total_mb:.2f} MB / {max_total_mb:.2f} MB budget")

    if blend_path.is_file() and blend_path.stat().st_size > 10_000:
        print(f"[PASS] Studio Blend: {blend_path} ({blend_path.stat().st_size / (1024 * 1024):.2f} MB)")
    else:
        print(f"[FAIL] Studio Blend missing or empty: {blend_path}")
        ok = False

    print("=" * 88)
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


def _generate_rockwool_maps(
    size: int = 256,
    seed: int = 1505,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize golden fibrous R-42 mineral rockwool thermal-break cutaway PBR maps."""
    fib_a = _periodic_fbm(size, seed, beta=1.3, aniso_x=4.5, aniso_y=0.9, min_freq=4.0)
    fib_b = _periodic_fbm(size, seed + 37, beta=1.2, aniso_x=0.8, aniso_y=4.2, min_freq=5.0)
    tuft = _periodic_fbm(size, seed + 71, beta=1.9, min_freq=2.0, max_freq=18.0)

    height = np.clip(0.42 * fib_a + 0.36 * fib_b + 0.22 * tuft, 0.0, 1.0)
    c_deep = np.array(_hex_to_srgb_rgb("#9E7628"), dtype=np.float32)
    c_gold = np.array(_hex_to_srgb_rgb("#D8A644"), dtype=np.float32)
    c_hi = np.array(_hex_to_srgb_rgb("#ECC46E"), dtype=np.float32)

    albedo = c_deep * (1.0 - height[:, :, None]) + c_gold * height[:, :, None]
    albedo = 0.78 * albedo + 0.22 * c_hi * (0.5 + 0.5 * tuft[:, :, None])
    albedo = np.clip(albedo, 0.0, 1.0)

    ao = np.clip(0.62 + 0.38 * height, 0.48, 1.0)
    rough = np.clip(0.88 + 0.10 * (1.0 - height), 0.80, 0.99)
    metal = np.zeros((size, size), dtype=np.float32)

    orm = np.stack([ao, rough, metal], axis=-1)
    normal = _height_to_normal_rgb(height, strength=3.2)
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

        # --- V3 Thermal Room & DHW Coil Textured PBR Materials (256px lean budget) ---
        v3_tex = min(tex_size, 256)
        # 17. Golden Fibrous R-42 Mineral Rockwool Thermal-Break Core
        a, o, n = _generate_rockwool_maps(v3_tex, 1505)
        mats["thermal_rockwool_gold"] = build_textured_pbr_material(
            bpy, "HexCell_V3_ThermalRockwool_R42", a, o, n, tmp_dir, normal_strength=0.52
        )

        # 18. Brushed Warm Copper Indirect DHW Helical Heat-Exchanger Coil
        a, o, n = _generate_brushed_metal_maps(v3_tex, 1606, "#DA7638", metallic=0.94, rough_range=(0.20, 0.34))
        mats["dhw_copper_coil"] = build_textured_pbr_material(
            bpy, "HexCell_V3_DHW_CopperCoil", a, o, n, tmp_dir, normal_strength=0.34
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

    # V3 Standardized Block Catalog, Built-In Outlet, Blind-Mate Plugs & Thermal Room Solids
    mats["outlet_faceplate_white"] = build_solid_pbr_material(
        bpy, "HexCell_V3_OutletFaceplate_White", "#EEF2F7", roughness=0.25, metallic=0.02, coat_weight=0.36
    )
    mats["outlet_bezel_nickel"] = build_solid_pbr_material(
        bpy, "HexCell_V3_OutletBezel_BrushedNickel", "#CBD4DE", roughness=0.24, metallic=0.88, coat_weight=0.14
    )
    mats["outlet_slot_dark"] = build_solid_pbr_material(
        bpy, "HexCell_V3_OutletRecess_Dark", "#151A22", roughness=0.65, metallic=0.10
    )
    mats["plug_ac_emerald"] = build_solid_pbr_material(
        bpy, "HexCell_V3_Plug_120VAC_Emerald", "#10B981", roughness=0.26, metallic=0.12, coat_weight=0.28,
        emission_hex="#10B981", emission_strength=0.85,
    )
    mats["outlet_led_emerald"] = build_solid_pbr_material(
        bpy, "HexCell_V3_OutletLED_Emerald", "#10B981", roughness=0.18, metallic=0.0,
        emission_hex="#10B981", emission_strength=2.8,
    )
    mats["plug_dc_amber"] = build_solid_pbr_material(
        bpy, "HexCell_V3_Plug_48VDC_Amber", "#F59E0B", roughness=0.26, metallic=0.22, coat_weight=0.26,
        emission_hex="#F59E0B", emission_strength=0.75,
    )
    mats["plug_dc_cyan"] = build_solid_pbr_material(
        bpy, "HexCell_V3_Plug_48VDC_Cyan", "#38BDF8", roughness=0.26, metallic=0.22, coat_weight=0.26,
        emission_hex="#38BDF8", emission_strength=0.75,
    )
    mats["damper_anodized_steel"] = build_solid_pbr_material(
        bpy, "HexCell_V3_Damper_AnodizedSteel", "#2C3542", roughness=0.30, metallic=0.84, coat_weight=0.14
    )
    mats["dhw_expansion_slate"] = build_solid_pbr_material(
        bpy, "HexCell_V3_DHW_ExpansionSlate", "#384759", roughness=0.36, metallic=0.46, coat_weight=0.18
    )

    # --- V4 Automated Factory Mass-Manufacturing & Universal Intermodal Logistics Materials ---
    mats["factory_steel_blue"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Factory_SteelBlue", "#245E8C", roughness=0.34, metallic=0.64, coat_weight=0.22
    )
    mats["factory_safety_amber"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Factory_SafetyAmber", "#F59E0B", roughness=0.28, metallic=0.18, coat_weight=0.28
    )
    mats["factory_rack_slate"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Factory_RackSlate", "#27313E", roughness=0.36, metallic=0.78, coat_weight=0.14
    )
    mats["factory_led_green"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Factory_LED_Green", "#10B981", roughness=0.18, metallic=0.0,
        emission_hex="#10B981", emission_strength=3.6,
    )
    mats["factory_led_amber"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Factory_LED_Amber", "#F59E0B", roughness=0.18, metallic=0.0,
        emission_hex="#F59E0B", emission_strength=3.2,
    )
    mats["logistics_rail_charcoal"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Rail_Charcoal", "#232A34", roughness=0.42, metallic=0.74
    )
    mats["logistics_iso_blue"] = build_solid_pbr_material(
        bpy, "HexCell_V4_ISO_ContainerBlue", "#1D4E7A", roughness=0.40, metallic=0.34, coat_weight=0.18
    )
    mats["logistics_semi_white"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Semi_CabWhite", "#DCE3EC", roughness=0.30, metallic=0.32, coat_weight=0.24
    )
    mats["logistics_pickup_slate"] = build_solid_pbr_material(
        bpy, "HexCell_V4_Pickup_MetallicSlate", "#3C4F63", roughness=0.26, metallic=0.68, coat_weight=0.58,
        coat_roughness=0.12,
    )
    mats["logistics_tire_rubber"] = build_solid_pbr_material(
        bpy, "HexCell_V4_TireRubber", "#15191F", roughness=0.88, metallic=0.0
    )
    mats["logistics_steel_deck"] = build_solid_pbr_material(
        bpy, "HexCell_V4_TrailerDeckSteel", "#525D6A", roughness=0.44, metallic=0.78
    )
    mats["logistics_cab_glass"] = build_solid_pbr_material(
        bpy, "HexCell_V4_CabGlass", "#1C2E42", roughness=0.08, metallic=0.18, coat_weight=0.85,
        coat_roughness=0.05,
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
    """Assign charcoal furnace body, brass door/flanges/lid, stainless above-roof flue stack, and firebox."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_charcoal)  # 0
    mesh.materials.append(mat_brass)     # 1
    mesh.materials.append(mat_steel)     # 2
    mesh.materials.append(mat_ember)     # 3
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(0.5, z1 - z0)
    # Adaptive threshold works for both V3 basement-only flue and V4 NFPA 211 above-roof flue (Z >= 6.3 m)
    flue_z_start = -1.24 if z1 < 1.0 else -1.15
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        # 1. Double-wall insulated stainless flue riser extending cleanly above roofline (Z >= 6.3 m in V4)
        if cz > flue_z_start and poly.normal.z < 0.995 and (cx < x1 - 0.35 or cz > -0.60):
            poly.material_index = 2  # brushed 316L stainless Class-A flue
        # 2. Recessed front glowing firebox backplane
        elif (
            0.120 <= cy <= 0.195
            and 1.05 <= cx <= 1.50
            and -1.80 <= cz <= -1.45
            and poly.normal.y < -0.65
        ):
            poly.material_index = 3  # glowing biomass firebox viewing glass
        # 3. Brushed brass accents: front firebox door frame, coupling flanges, hopper fill lid
        elif (
            (cy < 0.120 and 1.04 <= cx <= 1.52 and -1.82 <= cz <= -1.44)
            or (0.60 <= cx <= 1.00 and -1.52 <= cz <= -1.14)
            or (cx > 1.62 and -0.85 <= cz <= -0.55 and span_z > 0.8)
        ):
            poly.material_index = 1  # brushed brass trim
        else:
            poly.material_index = 0  # industrial matte charcoal cast-iron furnace & fire-separated hopper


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
# V3 Multi-Material Shaders (4-Type Block Catalog, Built-In Outlets & Thermal Room)
# ---------------------------------------------------------------------------

def shade_catalog_floor_multimat(
    obj: Any, mat_concrete: Any, mat_cf: Any, mat_brass: Any, mat_epdm: Any
) -> None:
    """Type 1 Floor/Roof Deck: structural concrete + exposed CF mesh ribs + plumber brass diverter + EPDM rim."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_concrete)  # 0
    mesh.materials.append(mat_cf)        # 1
    mesh.materials.append(mat_brass)     # 2
    mesh.materials.append(mat_epdm)      # 3
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    mx, my = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    r_max = max(0.05, 0.5 * max(x1 - x0, y1 - y0))
    span_z = max(1e-4, z1 - z0)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        r = math.hypot(cx - mx, cy - my)
        # Central plumber quarter-turn diverter cap on top deck
        if r < min(0.045, r_max * 0.24) and zn > 0.72:
            poly.material_index = 2
        # Underside tensile CF reinforcement & airflow rib zone
        elif zn < 0.14 and poly.normal.z < -0.4:
            poly.material_index = 1
        # Perimeter EPDM seal groove along mid-edge
        elif r > r_max * 0.94 and 0.40 <= zn <= 0.62 and abs(poly.normal.z) < 0.45:
            poly.material_index = 3
        else:
            poly.material_index = 0


def shade_catalog_wall_multimat(
    obj: Any, mat_concrete: Any, mat_cf: Any, mat_concrete_dark: Any
) -> None:
    """Type 2 Structural Wall Block: architectural concrete + subtle CF reinforcement & vertical LEGO bosses."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_concrete)       # 0
    mesh.materials.append(mat_cf)             # 1
    mesh.materials.append(mat_concrete_dark)  # 2
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(1e-4, z1 - z0)
    span_y = max(1e-4, y1 - y0)
    my = 0.5 * (y0 + y1)
    for poly in mesh.polygons:
        _, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        # Top alignment bosses stand proud above main course top
        if zn > 0.93:
            poly.material_index = 2
        # Exposed internal CF vertical spine / recess edges near core plane
        elif abs(cy - my) < span_y * 0.12 and 0.12 < zn < 0.88 and abs(poly.normal.y) < 0.35:
            poly.material_index = 1
        else:
            poly.material_index = 0


def shade_catalog_outlet_multimat(
    obj: Any,
    mat_concrete: Any,
    mat_faceplate: Any,
    mat_nickel: Any,
    mat_slot_dark: Any,
    mat_led_emerald: Any,
    mat_usb_cyan: Any,
    mat_box_amber: Any,
) -> None:
    """Type 2-O Hollow-Core Built-In Outlet Block: concrete + NEC Art. 604 steel raceway + NEMA/USB-C."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_concrete)     # 0
    mesh.materials.append(mat_faceplate)    # 1
    mesh.materials.append(mat_nickel)       # 2
    mesh.materials.append(mat_slot_dark)    # 3
    mesh.materials.append(mat_led_emerald)  # 4
    mesh.materials.append(mat_usb_cyan)     # 5
    mesh.materials.append(mat_box_amber)    # 6

    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        dz = cz - 0.175
        # 1. Proud color-coded LED lenses on frontmost face
        if cy <= y0 + 0.012 and 0.024 <= dz <= 0.042:
            if -0.036 <= cx <= -0.018:
                poly.material_index = 4  # emerald 120V AC AFCI/GFCI ready LED
            elif 0.018 <= cx <= 0.036:
                poly.material_index = 5  # cyan 100W USB-C PD DC LED
            else:
                poly.material_index = 1
        # 2. Front-accessible beveled NEMA dual-gang faceplate & proud receptacles
        elif cy <= -0.145 and abs(cx) <= 0.072 and abs(dz) <= 0.072:
            if 0.008 <= cx <= 0.048 and abs(dz) <= 0.040 and cy <= -0.155:
                poly.material_index = 3 if (abs(abs(dz) - 0.015) < 0.005 and abs(cx - 0.028) < 0.009 and poly.normal.y > -0.5) else 2
            elif -0.048 <= cx <= -0.008 and abs(dz) <= 0.040 and cy <= -0.155:
                poly.material_index = 3 if abs(poly.normal.y) < 0.45 and cy > y0 + 0.004 else 1
            else:
                poly.material_index = 1
        # 3. Grounded steel NEC Art. 604 dado raceway / recessed dual-gang divider box
        elif cy <= -0.125 and abs(dz) <= 0.085 and abs(cx) > 0.072:
            poly.material_index = 2  # brushed steel snap-cover raceway fascia
        elif -0.145 < cy <= -0.065 and abs(cx) <= 0.064 and abs(dz) <= 0.064:
            poly.material_index = 6
        else:
            poly.material_index = 0


def shade_catalog_door_multimat(
    obj: Any, mat_concrete: Any, mat_cf: Any, mat_epdm: Any, mat_steel: Any, is_double: bool = False
) -> None:
    """Type 3 Single / Type 4 Double Door Frame: concrete jambs + exposed CF lintel ribs + EPDM threshold."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_concrete)  # 0
    mesh.materials.append(mat_cf)        # 1
    mesh.materials.append(mat_epdm)      # 2
    mesh.materials.append(mat_steel)     # 3
    # Exact block_catalog.scad lintel CF ribs & threshold EPDM coordinates:
    #   Single door: z_open_top=2.120, 3 CF ribs Z=2.146..2.242, Y=-0.142..-0.118; EPDM Z=0.030..0.042
    #   Double door: z_open_top=2.115, 5 CF ribs Z=2.140..2.446, Y=-0.143..-0.117; EPDM Z=0.025..0.037
    cf_z_lo = 2.136 if is_double else 2.142
    cf_z_hi = 2.452 if is_double else 2.250
    epdm_z_hi = 0.041 if is_double else 0.046
    clear_half_x = 0.925 if is_double else 0.466

    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        # Exposed continuous-CF tension lintel chords on front face
        if cy <= -0.116 and cf_z_lo <= cz <= cf_z_hi and abs(cx) < (clear_half_x + 0.19):
            poly.material_index = 1
        # Thermal-break EPDM weather-sealed threshold strip
        elif cz <= epdm_z_hi and -0.047 <= cy <= 0.012 and abs(cx) <= clear_half_x and poly.normal.z > 0.35:
            poly.material_index = 2
        else:
            poly.material_index = 0


def shade_catalog_connectors_multimat(
    obj: Any,
    mat_ac_emerald: Any,
    mat_dc_amber: Any,
    mat_dc_cyan: Any,
    mat_steel: Any,
    mat_sleeve: Any,
) -> None:
    """Exact coordinate shader for block_plug_connectors.stl: emerald 120V AC vs amber/cyan 48V DC."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_ac_emerald)  # 0
    mesh.materials.append(mat_dc_amber)    # 1
    mesh.materials.append(mat_dc_cyan)     # 2
    mesh.materials.append(mat_steel)       # 3
    mesh.materials.append(mat_sleeve)      # 4

    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        # 1. Top Roof-Deck vertical tap plugs (X ≈ +0.870, Z > 2.49)
        if cz > 2.49:
            poly.material_index = 0 if cx > 0.870 else 1
        # 2. Built-In Outlet vertical feeder risers (X in [-1.79,-1.69], Y < -0.01, Z in [0.49, 0.68])
        elif -1.80 <= cx <= -1.68 and cy < -0.015 and 0.49 <= cz <= 0.68:
            poly.material_index = 0 if cx < -1.740 else 2  # left emerald AC, right cyan USB-C DC
        # 3. Vertical floor-to-wall & wall-to-outlet plugs (X in [-1.82,-1.66], Z near 0.06 or 0.41)
        elif -1.82 <= cx <= -1.66 and (cz < 0.115 or 0.36 <= cz <= 0.465):
            poly.material_index = 0 if cx > -1.740 else 1
        # 4. Single Door Jamb-Lintel-Jamb Dual Bridge (X in [-1.43, -0.31], Y < -0.095)
        elif -1.43 <= cx <= -0.31 and cy < -0.095:
            # Upper lintel AC rail sits at Z=2.371 vs DC at Z=2.327; outer jamb AC at |x+0.870| > 0.528
            if cz > 2.349 or abs(cx + 0.870) > 0.528:
                poly.material_index = 0  # emerald 120V AC bridge
            else:
                poly.material_index = 1  # amber 48V DC bridge
        # 5. Double Door Twin-Jamb & Box-Lintel Dual Bridge (X in [-0.25, +2.02], Y < -0.095)
        elif -0.25 <= cx <= 2.02 and cy < -0.095:
            # Upper lintel AC rail sits at Z=2.442 vs DC at Z=2.398; outer jamb AC at |x-0.870| > 1.078
            if cz > 2.420 or abs(cx - 0.870) > 1.078:
                poly.material_index = 0  # emerald 120V AC bridge
            else:
                poly.material_index = 1  # amber 48V DC bridge
        # 6. Horizontal wall/outlet busbars, mating blind-mate plugs & side door jumpers
        else:
            # Course 1: DC Z=0.163, AC Z=0.307; Course 2: DC Z=0.513, AC Z=0.657
            if (0.240 <= cz <= 0.375) or (cz >= 0.585):
                poly.material_index = 0  # emerald 120V AC busbar & plug
            else:
                poly.material_index = 1  # amber 48V DC busbar & plug


def shade_thermal_partition_multimat(
    obj: Any,
    mat_concrete: Any,
    mat_rockwool: Any,
    mat_door_steel: Any,
    mat_stainless: Any,
    mat_epdm: Any,
) -> None:
    """Exact shader for home_thermal_room_partition.stl: concrete + golden R-42 rockwool + Type 3 door."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_concrete)    # 0
    mesh.materials.append(mat_rockwool)    # 1
    mesh.materials.append(mat_door_steel)  # 2
    mesh.materials.append(mat_stainless)   # 3
    mesh.materials.append(mat_epdm)        # 4

    # Exact lego_home_3level.scad coords: y_part=-0.560, wt=0.220, dx_door=+0.420, z_cut=-1.380, z_hdr=-0.195
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        dy = abs(cy - (-0.560))
        # 1. Golden R-42 rockwool thermal-break reveal ledges (horizontal at z=-1.394 & vertical reveals x=-0.24/+1.08)
        if dy <= 0.055 and (
            (-1.425 <= cz <= -1.355 and (cx < -0.225 or cx > 1.065))
            or ((abs(cx - (-0.240)) <= 0.020 or abs(cx - 1.080) <= 0.020) and -1.40 <= cz <= -0.18)
        ):
            poly.material_index = 1  # golden fibrous R-42 mineral rockwool core!
        # 2. Embedded Type 3 Insulated Service Door casing, CF lintel chords & thermal threshold (dx_door=+0.420)
        elif -0.18 <= cx <= 1.02 and (
            dy >= 0.1105
            or cz <= -2.395
            or (abs(cx - (-0.073)) <= 0.042 and cz < -0.32)
            or (abs(cx - 0.913) <= 0.042 and cz < -0.32)
            or (-0.30 <= cz <= -0.15 and dy >= 0.105)
        ):
            poly.material_index = 2  # anodized Type 3 insulated thermal service door casing & CF lintel
        else:
            poly.material_index = 0  # structural insulated bunker concrete


def shade_water_heater_multimat(
    obj: Any,
    mat_stainless: Any,
    mat_copper: Any,
    mat_brass: Any,
    mat_slate: Any,
    mat_cool_cyan: Any,
    mat_hot_coral: Any,
) -> None:
    """Exact shader for home_water_heater.stl: brushed stainless jacket + copper coil + brass TMV + DHW risers."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_stainless)  # 0
    mesh.materials.append(mat_copper)     # 1
    mesh.materials.append(mat_brass)      # 2
    mesh.materials.append(mat_slate)      # 3
    mesh.materials.append(mat_cool_cyan)  # 4
    mesh.materials.append(mat_hot_coral)  # 5

    # Exact lego_home_3level.scad coords: wx=+0.380, wy=+1.340, z_b=-2.360, z_t=-0.780, td=0.610
    wx, wy = 0.380, 1.340
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        r_tank = math.hypot(cx - wx, cy - wy)
        # 1. Rear potable thermal expansion tank (Y > 1.645)
        if cy > 1.645:
            poly.material_index = 3  # slate thermal expansion tank
        # 2. Insulated Ceiling Bulkhead DHW Supply & Cold Feed Risers (Z > -0.575)
        elif cz > -0.575:
            poly.material_index = 5 if cx < wx else 4  # hot coral supply (X=0.27) vs cold cyan feed (X=0.49)
        # 3. Top 120°F Brass TMV Mixing Valve, nipples & side T&P safety discharge pipe
        elif (-0.75 <= cz <= -0.575 and r_tank < 0.28) or cx > (wx + 0.302):
            poly.material_index = 2  # brushed brass TMV valve & T&P relief
        # 4. Internal cutaway helical copper heat-exchanger coil & front stubs (r < 0.250 inside cavity)
        elif -2.23 <= cz <= -0.92 and (r_tank < 0.248 or (abs(cx - wx) < 0.04 and cy < wy - 0.16 and (-2.12 <= cz <= -2.04 or -1.52 <= cz <= -1.44))):
            poly.material_index = 1  # warm brushed copper internal helical coil
        else:
            poly.material_index = 0  # brushed 316L stainless 80-gal indirect tank jacket


def shade_thermal_dampers_multimat(
    obj: Any,
    mat_damper_steel: Any,
    mat_copper_loop: Any,
    mat_amber_blade: Any,
    mat_pump_dark: Any,
) -> None:
    """Exact shader for home_thermal_dampers.stl: Winter-Only Floor Damper + On-Demand Copper DHW Loop."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_damper_steel)  # 0
    mesh.materials.append(mat_copper_loop)   # 1
    mesh.materials.append(mat_amber_blade)   # 2
    mesh.materials.append(mat_pump_dark)     # 3

    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        # 1. Winter-Only Floor Heat Isolation Damper at ceiling bulkhead (Z > -0.38)
        if cz > -0.38:
            # Highlight the motorized spring-return actuator & twin sealed blades in high-contrast amber
            if (0.235 <= cx <= 0.340 and cy < -0.55) or (0.005 <= cx <= 0.235 and -0.60 <= cy <= -0.52 and -0.245 <= cz <= -0.125):
                poly.material_index = 2  # high-contrast amber Winter-Only damper blades & actuator
            else:
                poly.material_index = 0  # heavy anodized steel damper frame
        # 2. Insulated Copper Hydronic DHW Supply/Return Loop & ECM Circulator Pump (X >= 0.345, Y >= 0.625, Z <= -1.43)
        elif cx >= 0.345 and cy >= 0.625 and cz <= -1.42:
            if cx >= 0.430 and -1.61 <= cz <= -1.43:
                poly.material_index = 3  # ECM brushless circulator motor housing
            else:
                poly.material_index = 1  # insulated copper DHW heat-exchange loop & volute
        else:
            poly.material_index = 0  # insulated DHW air-to-water coil cabinet & collars


def shade_home_outlets_multimat(
    obj: Any,
    mat_faceplate: Any,
    mat_nickel: Any,
    mat_led_emerald: Any,
    mat_usb_amber: Any,
    mat_concrete: Any,
) -> None:
    """Exact shader for home_outlet_blocks.stl: white/nickel NEMA faceplates + emerald AC & amber DC strips."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_faceplate)    # 0
    mesh.materials.append(mat_nickel)       # 1
    mesh.materials.append(mat_led_emerald)  # 2
    mesh.materials.append(mat_usb_amber)    # 3
    mesh.materials.append(mat_concrete)     # 4

    # Units sit at Z centers: First Floor 0.640 (Face 1) / 0.620 (Face 3); Second Floor 3.320 (Face 1) / 3.300 (Face 2)
    # Local offsets inside each unit:
    #   - 120V AC emerald bus strip: dz = +0.072 (±0.011 m)
    #   - 48V DC amber bus strip:    dz = -0.072 (±0.011 m)
    #   - NEMA faceplate:            |dz| <= 0.075 m, protruding furthest inward toward origin!
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        if cz < 2.0:
            zc = 0.620 if cx < -1.5 else 0.640
        else:
            zc = 3.300 if cx > 1.0 else 3.320
        dz = cz - zc
        r_xy = math.hypot(cx, cy)
        # Busbar strips sit at dz = +0.072 (AC emerald) and dz = -0.072 (DC amber) along full 620 mm block width
        if 0.060 <= dz <= 0.084 and r_xy < 2.515:
            poly.material_index = 2  # glowing emerald 120V AC busbar trace
        elif -0.084 <= dz <= -0.060 and r_xy < 2.515:
            poly.material_index = 3  # glowing amber 48V DC busbar trace
        elif abs(dz) <= 0.076 and poly.area < 0.008:
            poly.material_index = 0 if abs(poly.normal.z) < 0.5 else 1  # white NEMA faceplate & nickel trim
        else:
            poly.material_index = 4  # architectural wall block surround


def build_tiled_catalog_deck(
    bpy: Any,
    bmesh: Any,
    base_tile_obj: Any,
    new_name: str,
    tile_offsets_mm: list[list[float]],
) -> Any:
    """Replicate a shaded Type 1 hex block across all tile_offsets_mm into ONE single merged mesh."""
    if not tile_offsets_mm:
        mesh_copy = base_tile_obj.data.copy()
        mesh_copy.name = f"{new_name}_mesh"
        obj = bpy.data.objects.new(new_name, mesh_copy)
        bpy.context.scene.collection.objects.link(obj)
        return obj

    src_mesh = base_tile_obj.data
    bm_out = bmesh.new()
    uv_out = bm_out.loops.layers.uv.verify()

    bm_src = bmesh.new()
    bm_src.from_mesh(src_mesh)
    uv_src = bm_src.loops.layers.uv.verify()
    bm_src.verts.ensure_lookup_table()
    bm_src.faces.ensure_lookup_table()

    src_verts = [(v.co.x, v.co.y, v.co.z) for v in bm_src.verts]
    src_faces = [
        (
            [l.vert.index for l in f.loops],
            [tuple(l[uv_src].uv) for l in f.loops],
            f.material_index,
            f.smooth,
        )
        for f in bm_src.faces
    ]
    bm_src.free()

    for off in tile_offsets_mm:
        ox = float(off[0]) * MM_TO_M
        oy = float(off[1]) * MM_TO_M
        oz = float(off[2]) * MM_TO_M if len(off) >= 3 else 0.0
        new_vs = [bm_out.verts.new((vx + ox, vy + oy, vz + oz)) for (vx, vy, vz) in src_verts]
        for v_idxs, uvs, mat_idx, is_sm in src_faces:
            try:
                nf = bm_out.faces.new([new_vs[i] for i in v_idxs])
                nf.material_index = mat_idx
                nf.smooth = is_sm
                for lp, uv_val in zip(nf.loops, uvs):
                    lp[uv_out].uv = uv_val
            except ValueError:
                pass

    bm_out.normal_update()
    out_mesh = bpy.data.meshes.new(f"{new_name}_mesh")
    bm_out.to_mesh(out_mesh)
    bm_out.free()

    for mat in src_mesh.materials:
        out_mesh.materials.append(mat)

    obj = bpy.data.objects.new(new_name, out_mesh)
    bpy.context.scene.collection.objects.link(obj)
    print(f"  [CatalogDeck] {new_name:18s}: tiled {len(tile_offsets_mm)} hex blocks -> {len(out_mesh.polygons)} polys")
    return obj


# ---------------------------------------------------------------------------
# V4 Automated Factory & Universal Intermodal Logistics Multi-Material Shaders
# ---------------------------------------------------------------------------

def shade_factory_press_multimat(
    obj: Any,
    mat_steel_blue: Any,
    mat_safety_amber: Any,
    mat_stainless: Any,
    mat_dark_base: Any,
    mat_concrete: Any,
) -> None:
    """Vibro-compaction press station: industrial steel blue frame, safety-amber gantry, stainless rams."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_steel_blue)    # 0
    mesh.materials.append(mat_safety_amber)  # 1
    mesh.materials.append(mat_stainless)     # 2
    mesh.materials.append(mat_dark_base)     # 3
    mesh.materials.append(mat_concrete)      # 4
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(0.2, z1 - z0)
    span_x = max(0.2, x1 - x0)
    mx = 0.5 * (x0 + x1)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        # Heavy base skid / vibro table plinth
        if zn < 0.10:
            poly.material_index = 3
        # Overhead gantry crossbeam & safety guards / robotic end-effector accents
        elif (zn > 0.72) or (0.36 <= zn <= 0.48 and abs(cx - mx) > span_x * 0.28):
            poly.material_index = 1
        # Central hydraulic rams, guide columns & precision tooling head
        elif abs(cx - mx) < span_x * 0.16 and 0.22 <= zn <= 0.72:
            poly.material_index = 2
        # Molded concrete block stream on conveyor bed
        elif 0.16 <= zn <= 0.30 and abs(cy - 0.5 * (y0 + y1)) < 0.32 and poly.normal.z > 0.4:
            poly.material_index = 4
        else:
            poly.material_index = 0


def shade_factory_charge_rack_multimat(
    obj: Any,
    mat_rack_slate: Any,
    mat_led_green: Any,
    mat_led_amber: Any,
    mat_stainless: Any,
    mat_concrete: Any,
) -> None:
    """Multi-tier pogo-pin formation rack with glowing green/amber charging-status LED busbars."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_rack_slate)  # 0
    mesh.materials.append(mat_led_green)   # 1
    mesh.materials.append(mat_led_amber)   # 2
    mesh.materials.append(mat_stainless)   # 3
    mesh.materials.append(mat_concrete)    # 4
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(0.2, z1 - z0)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        tier_frac = (zn * 4.0) % 1.0
        # Front-facing charging LED busbar strips along each shelf fascia
        if cy <= y0 + 0.08 and poly.normal.y < -0.55 and 0.72 <= tier_frac <= 0.92 and zn > 0.12:
            tier_idx = int(zn * 4.0)
            poly.material_index = 1 if (tier_idx % 2 == 1) else 2
        # Vertical stainless pogo-pin rails & EIS contact headers
        elif poly.normal.z < -0.45 and zn > 0.18 and poly.area < 0.015:
            poly.material_index = 3
        # Seated concrete blocks/pallets inside rack bays
        elif 0.10 <= zn <= 0.90 and (y0 + 0.14 < cy < y1 - 0.14) and poly.normal.z > 0.5:
            poly.material_index = 4
        else:
            poly.material_index = 0


def shade_logistics_rail_multimat(
    obj: Any,
    mat_charcoal: Any,
    mat_iso_blue: Any,
    mat_timber: Any,
    mat_concrete: Any,
    mat_steel_deck: Any,
) -> None:
    """Intermodal rail flatcar + cutaway 40-ft ISO High-Cube container loaded w/ universal pallets."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_charcoal)    # 0
    mesh.materials.append(mat_iso_blue)    # 1
    mesh.materials.append(mat_timber)      # 2
    mesh.materials.append(mat_concrete)    # 3
    mesh.materials.append(mat_steel_deck)  # 4
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(0.5, z1 - z0)
    span_y = max(0.5, y1 - y0)
    my = 0.5 * (y0 + y1)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        if zn < 0.24:
            poly.material_index = 0  # rail bogies, wheels, chassis sill
        elif zn < 0.30 and poly.normal.z > 0.5:
            poly.material_index = 4  # steel flatcar deck
        elif abs(cy - my) > span_y * 0.39 or zn > 0.89 or (abs(cx - x0) < 0.25 or abs(cx - x1) < 0.25):
            poly.material_index = 1  # corrugated 40-ft ISO High-Cube container shell
        elif zn < 0.36:
            poly.material_index = 2  # pallet timber runners inside container
        else:
            poly.material_index = 3  # concrete HexCell pallet cargo inside container


def shade_logistics_semi_multimat(
    obj: Any,
    mat_tire: Any,
    mat_steel_deck: Any,
    mat_semi_white: Any,
    mat_timber: Any,
    mat_concrete: Any,
    mat_glass: Any,
) -> None:
    """53-ft flatbed semi trailer loaded w/ universal HexCell pallets."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_tire)        # 0
    mesh.materials.append(mat_steel_deck)  # 1
    mesh.materials.append(mat_semi_white)  # 2
    mesh.materials.append(mat_timber)      # 3
    mesh.materials.append(mat_concrete)    # 4
    mesh.materials.append(mat_glass)       # 5
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(0.5, z1 - z0)
    span_x = max(1.0, x1 - x0)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        xn = (cx - x0) / span_x
        if zn < 0.26:
            poly.material_index = 0  # rubber dual tires & undercarriage
        elif xn < 0.14 and span_x > 10.0:
            # Optional integrated tractor cab if present
            if 0.56 <= zn <= 0.78 and abs(poly.normal.z) < 0.45:
                poly.material_index = 5  # tinted windshield / side cab glass
            else:
                poly.material_index = 2  # white/silver tractor cab
        elif zn < 0.42:
            poly.material_index = 1  # steel flatbed deck & rub rail
        elif zn < 0.49:
            poly.material_index = 3  # timber pallet runners
        else:
            poly.material_index = 4  # banded concrete HexCell pallets on deck


def shade_logistics_pickup_multimat(
    obj: Any,
    mat_tire: Any,
    mat_pickup_slate: Any,
    mat_glass: Any,
    mat_timber: Any,
    mat_concrete: Any,
    mat_stainless: Any,
) -> None:
    """Clean architectural cutaway pickup truck w/ 1 universal pallet in bed."""
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(mat_tire)          # 0
    mesh.materials.append(mat_pickup_slate)  # 1
    mesh.materials.append(mat_glass)         # 2
    mesh.materials.append(mat_timber)        # 3
    mesh.materials.append(mat_concrete)      # 4
    mesh.materials.append(mat_stainless)     # 5
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(mesh)
    span_z = max(0.5, z1 - z0)
    span_x = max(1.0, x1 - x0)
    span_y = max(0.5, y1 - y0)
    mx = 0.5 * (x0 + x1)
    my = 0.5 * (y0 + y1)
    for poly in mesh.polygons:
        cx, cy, cz = _poly_centroid(mesh, poly)
        zn = (cz - z0) / span_z
        xn = (cx - x0) / span_x
        if zn < 0.24:
            poly.material_index = 0  # pickup tires & wheels
        # Cargo pallet seated inside pickup bed (rear half, inside bed walls)
        elif xn > 0.50 and abs(cy - my) < span_y * 0.34 and zn > 0.36:
            poly.material_index = 3 if zn < 0.46 else 4
        # Cab greenhouse windows
        elif 0.24 <= xn <= 0.52 and 0.62 <= zn <= 0.90 and abs(poly.normal.z) < 0.65:
            poly.material_index = 2
        # Subtle metallic bumper/trim
        elif zn < 0.34 and (xn < 0.05 or xn > 0.95):
            poly.material_index = 5
        else:
            poly.material_index = 1  # metallic slate cutaway pickup body


def _make_mesh_clone(bpy: Any, src_obj: Any, new_name: str, loc: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Any:
    """Clone an already-shaded mesh object cleanly with its own transform."""
    mesh_copy = src_obj.data.copy()
    mesh_copy.name = f"{new_name}_mesh"
    obj = bpy.data.objects.new(new_name, mesh_copy)
    obj.location = loc
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------------------
# V4 Block Catalog Layout Transform Helper
# ---------------------------------------------------------------------------

DEFAULT_CATALOG_LAYOUT_MM: dict[str, dict[str, Any]] = {
    "cat_floor_block":    {"pos_mm": [0.0, 0.0, 0.0],       "rot_deg": [0.0, 0.0, 0.0]},
    "cat_wall_block":     {"pos_mm": [-870.0, 0.0, 60.0],   "rot_deg": [0.0, 0.0, 0.0]},
    "cat_outlet_block":   {"pos_mm": [-870.0, 0.0, 410.0],  "rot_deg": [0.0, 0.0, 0.0]},
    "cat_door_single":    {"pos_mm": [0.0, 0.0, 60.0],      "rot_deg": [0.0, 0.0, 0.0]},
    "cat_door_double":    {"pos_mm": [1740.0, 0.0, 60.0],   "rot_deg": [0.0, 0.0, 0.0]},
    "cat_roof_block":     {"pos_mm": [0.0, 0.0, 2535.0],    "rot_deg": [0.0, 0.0, 0.0]},
    "cat_plug_connectors": {"pos_mm": [0.0, 0.0, 0.0],      "rot_deg": [0.0, 0.0, 0.0]},
}


def _extract_catalog_layout_entry(metrics: dict[str, Any], node_name: str) -> dict[str, Any]:
    """Read catalog placement transform from tile_metrics.json (supporting both V3 layout keys)."""
    sources = [
        metrics.get("block_catalog_layout_mm"),
        (metrics.get("block_catalog") or {}).get("plug_assembly_transforms_mm"),
        (metrics.get("block_catalog") or {}).get("layout_mm"),
    ]
    raw_entry: Any = None
    for src in sources:
        if isinstance(src, dict) and node_name in src:
            raw_entry = src[node_name]
            break

    default_e = DEFAULT_CATALOG_LAYOUT_MM.get(node_name, {"pos_mm": [0.0, 0.0, 0.0], "rot_deg": [0.0, 0.0, 0.0]})
    if isinstance(raw_entry, list) and len(raw_entry) >= 3:
        return {"pos_mm": [float(raw_entry[0]), float(raw_entry[1]), float(raw_entry[2])], "rot_deg": [0.0, 0.0, 0.0]}
    if isinstance(raw_entry, dict):
        pos = (
            raw_entry.get("pos_mm")
            or raw_entry.get("position_mm")
            or raw_entry.get("translate_mm")
            or raw_entry.get("translation_mm")
            or raw_entry.get("snapped_mm")
            or raw_entry.get("home_mm")
            or default_e["pos_mm"]
        )
        rot = raw_entry.get("rot_deg") or raw_entry.get("rotation_deg") or [0.0, 0.0, float(raw_entry.get("rot_z_deg", 0.0))]
        if isinstance(rot, (int, float)):
            rot = [0.0, 0.0, float(rot)]
        return {
            "pos_mm": [float(pos[0]), float(pos[1]), float(pos[2])],
            "rot_deg": [float(rot[0]), float(rot[1]), float(rot[2])],
            "already_world": bool(raw_entry.get("already_world", False)),
            "tile_offsets_mm": raw_entry.get("tile_offsets_mm") or [],
        }
    return dict(default_e)


def _place_catalog_object(mathutils: Any, obj: Any, layout_entry: dict[str, Any], node_name: str) -> None:
    """Position a catalog STL object cleanly in assembly coordinates with clean pivot for WebGL/Blender explode."""
    pos_m = tuple(float(v) * MM_TO_M for v in layout_entry["pos_mm"])
    rot_rad = tuple(math.radians(float(v)) for v in layout_entry.get("rot_deg", [0.0, 0.0, 0.0]))
    (x0, y0, z0), (x1, y1, z1) = _mesh_xyz_bounds(obj.data)
    b_ctr = (0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1))

    # If the STL vertices are already placed at the target assembly location (distance < 0.25m from pos_m
    # while pos_m itself is non-zero), recenter vertices to local pivot and set obj.location = pos_m!
    pos_norm = math.sqrt(pos_m[0] ** 2 + pos_m[1] ** 2 + pos_m[2] ** 2)
    ctr_norm = math.sqrt(b_ctr[0] ** 2 + b_ctr[1] ** 2 + b_ctr[2] ** 2)
    already_world = bool(layout_entry.get("already_world", False))
    if not already_world and pos_norm > 0.25 and ctr_norm > 0.25 and math.dist(b_ctr, pos_m) < 0.35:
        already_world = True

    if already_world:
        _recenter_object_pivot(mathutils, obj, pos_m)
    else:
        obj.location = pos_m
        obj.rotation_euler = rot_rad

    print(
        f"  [Catalog] {node_name:22s} loc_scad=[{obj.location.x:+.3f},{obj.location.y:+.3f},{obj.location.z:+.3f}]m "
        f"rot_deg={tuple(round(math.degrees(r), 1) for r in obj.rotation_euler)} "
        f"bounds_local=[({x0:.2f},{y0:.2f},{z0:.2f})..({x1:.2f},{y1:.2f},{z1:.2f})]"
    )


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
    max_total_mb: float = 18.0,
    metrics_path: Path = DEFAULT_METRICS_PATH,
) -> bool:
    """Import all 49+ STLs, build PBR materials, export 10 V4 GLBs, and save studio .blend."""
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

    # --- 4b. V3 Partitioned Basement Thermal Room, 80-gal Water Heater, Dampers & Interior Outlets ---
    home_thermal_room_partition = import_stl_part(
        bpy, bmesh, scad_dir / "home_thermal_room_partition.stl", "home_thermal_room_partition",
        mats["home_bunker_concrete"], uv_scale=1.6, max_tris=24000,
    )
    shade_thermal_partition_multimat(
        home_thermal_room_partition,
        mats["home_bunker_concrete"],
        mats["thermal_rockwool_gold"],
        mats["home_vault_steel"],
        mats["stainless_316l"],
        mats["epdm_gasket"],
    )

    home_water_heater = import_stl_part(
        bpy, bmesh, scad_dir / "home_water_heater.stl", "home_water_heater",
        mats["stainless_316l"], uv_scale=2.2, max_tris=24000,
    )
    shade_water_heater_multimat(
        home_water_heater,
        mats["stainless_316l"],
        mats["dhw_copper_coil"],
        mats["plumber_brass"],
        mats["dhw_expansion_slate"],
        mats["home_hvac_cool_cyan"],
        mats["home_hvac_hot_copper"],
    )

    home_thermal_dampers = import_stl_part(
        bpy, bmesh, scad_dir / "home_thermal_dampers.stl", "home_thermal_dampers",
        mats["damper_anodized_steel"], uv_scale=2.2, max_tris=22000,
    )
    shade_thermal_dampers_multimat(
        home_thermal_dampers,
        mats["damper_anodized_steel"],
        mats["home_hvac_hot_copper"],
        mats["home_swap_amber"],
        mats["curb_electronics"],
    )

    home_outlet_blocks = import_stl_part(
        bpy, bmesh, scad_dir / "home_outlet_blocks.stl", "home_outlet_blocks",
        mats["outlet_faceplate_white"], uv_scale=4.0, max_tris=22000,
    )
    shade_home_outlets_multimat(
        home_outlet_blocks,
        mats["outlet_faceplate_white"],
        mats["outlet_bezel_nickel"],
        mats["outlet_led_emerald"],
        mats["plug_dc_amber"],
        mats["home_lego_concrete"],
    )

    # --- 5. Standardized Pickup / Semi Freight Shipping Pallet ---
    shipping_pallet_stack = import_stl_part(
        bpy, bmesh, scad_dir / "shipping_pallet_stack.stl", "shipping_pallet_stack",
        mats["pallet_timber"], uv_scale=2.4, max_tris=46000,
    )
    shade_shipping_pallet_multimat(
        shipping_pallet_stack, mats["pallet_timber"], mats["home_lego_concrete"], mats["pallet_steel_strap"]
    )

    # --- 6. V3 Standardized 4-Type Plug-Together Block Catalog + Built-In Outlet (7 canonical nodes) ---
    # Lightly decimate single Type 1 hex block (~1,600 tris) before tiling 37 floor / 20 roof hexes cleanly!
    cat_type1_unit = import_stl_part(
        bpy, bmesh, scad_dir / "block_type1_floor_roof.stl", "_cat_type1_unit",
        mats["home_lego_concrete"], uv_scale=3.2, max_tris=1800,
    )
    shade_catalog_floor_multimat(
        cat_type1_unit, mats["home_lego_concrete"], mats["cf_anode"], mats["plumber_brass"], mats["epdm_gasket"]
    )
    floor_entry = _extract_catalog_layout_entry(metrics, "cat_floor_block")
    roof_entry = _extract_catalog_layout_entry(metrics, "cat_roof_block")
    cat_floor_block = build_tiled_catalog_deck(
        bpy, bmesh, cat_type1_unit, "cat_floor_block", floor_entry.get("tile_offsets_mm", [])
    )
    _place_catalog_object(mathutils, cat_floor_block, floor_entry, "cat_floor_block")

    cat_roof_block = build_tiled_catalog_deck(
        bpy, bmesh, cat_type1_unit, "cat_roof_block", roof_entry.get("tile_offsets_mm", [])
    )
    _place_catalog_object(mathutils, cat_roof_block, roof_entry, "cat_roof_block")
    bpy.data.objects.remove(cat_type1_unit, do_unlink=True)

    cat_wall_block = import_stl_part(
        bpy, bmesh, scad_dir / "block_type2_wall.stl", "cat_wall_block",
        mats["home_lego_concrete"], uv_scale=2.4, max_tris=22000,
    )
    shade_catalog_wall_multimat(
        cat_wall_block, mats["home_lego_concrete"], mats["cf_anode"], mats["concrete_base"]
    )

    cat_outlet_block = import_stl_part(
        bpy, bmesh, scad_dir / "block_type2_wall_outlet.stl", "cat_outlet_block",
        mats["home_lego_concrete"], uv_scale=2.4, max_tris=26000,
    )
    shade_catalog_outlet_multimat(
        cat_outlet_block,
        mats["home_lego_concrete"],
        mats["outlet_faceplate_white"],
        mats["outlet_bezel_nickel"],
        mats["outlet_slot_dark"],
        mats["outlet_led_emerald"],
        mats["plug_dc_cyan"],
        mats["isolation_rings"],
    )

    cat_door_single = import_stl_part(
        bpy, bmesh, scad_dir / "block_type3_door_single.stl", "cat_door_single",
        mats["home_lego_concrete"], uv_scale=1.6, max_tris=24000,
    )
    shade_catalog_door_multimat(
        cat_door_single, mats["home_lego_concrete"], mats["cf_anode"], mats["epdm_gasket"], mats["stainless_316l"],
        is_double=False,
    )

    cat_door_double = import_stl_part(
        bpy, bmesh, scad_dir / "block_type4_door_double.stl", "cat_door_double",
        mats["home_lego_concrete"], uv_scale=1.5, max_tris=26000,
    )
    shade_catalog_door_multimat(
        cat_door_double, mats["home_lego_concrete"], mats["cf_anode"], mats["epdm_gasket"], mats["stainless_316l"],
        is_double=True,
    )

    cat_plug_connectors = import_stl_part(
        bpy, bmesh, scad_dir / "block_plug_connectors.stl", "cat_plug_connectors",
        mats["plug_ac_emerald"], uv_scale=4.0, max_tris=24000,
    )
    shade_catalog_connectors_multimat(
        cat_plug_connectors,
        mats["plug_ac_emerald"],
        mats["plug_dc_amber"],
        mats["plug_dc_cyan"],
        mats["stainless_316l"],
        mats["bridge_tpu"],
    )

    catalog_objs = [
        cat_floor_block,
        cat_wall_block,
        cat_outlet_block,
        cat_door_single,
        cat_door_double,
        cat_roof_block,
        cat_plug_connectors,
    ]
    for cobj in catalog_objs:
        if cobj.name in ("cat_floor_block", "cat_roof_block"):
            continue
        entry = _extract_catalog_layout_entry(metrics, cobj.name)
        _place_catalog_object(mathutils, cobj, entry, cobj.name)

    # V4 Type 1B 160 mm Ribbed Spanning Cassette inside block_catalog_plug.glb
    # Note: config/tile_metrics.json uses key "cat_cassette_block"; we export node as "cat_type1b_cassette"
    t1b_stl = scad_dir / "block_type1b_cassette.stl"
    if t1b_stl.is_file():
        cat_type1b_cassette = import_stl_part(
            bpy, bmesh, t1b_stl, "cat_type1b_cassette",
            mats["home_lego_concrete"], uv_scale=2.6, max_tris=20000,
        )
        shade_catalog_wall_multimat(
            cat_type1b_cassette, mats["home_lego_concrete"], mats["cf_anode"], mats["concrete_base"]
        )
        layout_map = metrics.get("block_catalog_layout_mm") or {}
        if "cat_type1b_cassette" in layout_map:
            t1b_entry = _extract_catalog_layout_entry(metrics, "cat_type1b_cassette")
        elif "cat_cassette_block" in layout_map:
            t1b_entry = _extract_catalog_layout_entry(metrics, "cat_cassette_block")
        else:
            t1b_entry = {"pos_mm": [0.0, 0.0, 2535.0], "rot_deg": [0.0, 0.0, 0.0]}
        _place_catalog_object(mathutils, cat_type1b_cassette, t1b_entry, "cat_type1b_cassette")
        # Place Type 1A roof cap neatly clear above Type 1B cassette so zero Z-fighting occurs
        if abs(cat_roof_block.location.z - cat_type1b_cassette.location.z) < 0.05:
            cat_roof_block.location.z = cat_type1b_cassette.location.z + 0.165
        catalog_objs.append(cat_type1b_cassette)

    # --- 7. V4 Automated Factory Mass-Manufacturing & Pre-Charging Rack (3 canonical nodes) ---
    factory_meta = metrics.get("factory_manufacturing") or {}
    factory_layout = factory_meta.get("layout_mm") or {}

    factory_press_station = import_stl_part(
        bpy, bmesh, scad_dir / "factory_press_station.stl", "factory_press_station",
        mats["factory_steel_blue"], uv_scale=1.2, max_tris=32000,
    )
    shade_factory_press_multimat(
        factory_press_station,
        mats["factory_steel_blue"],
        mats["factory_safety_amber"],
        mats["stainless_316l"],
        mats["curb_electronics"],
        mats["home_lego_concrete"],
    )

    factory_charge_rack = import_stl_part(
        bpy, bmesh, scad_dir / "factory_charge_rack.stl", "factory_charge_rack",
        mats["factory_rack_slate"], uv_scale=1.4, max_tris=32000,
    )
    shade_factory_charge_rack_multimat(
        factory_charge_rack,
        mats["factory_rack_slate"],
        mats["factory_led_green"],
        mats["factory_led_amber"],
        mats["stainless_316l"],
        mats["home_lego_concrete"],
    )

    f_pal_stl = scad_dir / "factory_pallet_unit.stl"
    if f_pal_stl.is_file():
        factory_pallet_unit = import_stl_part(
            bpy, bmesh, f_pal_stl, "factory_pallet_unit",
            mats["pallet_timber"], uv_scale=2.4, max_tris=24000,
        )
        shade_shipping_pallet_multimat(
            factory_pallet_unit, mats["pallet_timber"], mats["home_lego_concrete"], mats["pallet_steel_strap"]
        )
    else:
        factory_pallet_unit = _make_mesh_clone(bpy, shipping_pallet_stack, "factory_pallet_unit")

    # Place factory nodes cleanly along X unless STL vertices are already laid out wide apart
    (fp0, _, _), (fp1, _, _) = _mesh_xyz_bounds(factory_press_station.data)
    (fr0, _, _), (fr1, _, _) = _mesh_xyz_bounds(factory_charge_rack.data)
    fp_ctr_x = 0.5 * (fp0 + fp1)
    fr_ctr_x = 0.5 * (fr0 + fr1)
    if abs(fr_ctr_x - fp_ctr_x) < 1.5 and "factory_charge_rack" not in factory_layout:
        factory_press_station.location = (-3.4, 0.0, 0.0)
        factory_pallet_unit.location = (0.0, -2.0, 0.0)
        factory_charge_rack.location = (3.4, 0.0, 0.0)
    else:
        for fn, fobj, def_loc in (
            ("factory_press_station", factory_press_station, (0.0, 0.0, 0.0)),
            ("factory_charge_rack", factory_charge_rack, (0.0, 0.0, 0.0)),
            ("factory_pallet_unit", factory_pallet_unit, (0.0, -1.6, 0.0)),
        ):
            pos = (factory_layout.get(fn) or {}).get("pos_mm") if isinstance(factory_layout.get(fn), dict) else None
            if isinstance(pos, list) and len(pos) >= 3:
                fobj.location = (float(pos[0]) * MM_TO_M, float(pos[1]) * MM_TO_M, float(pos[2]) * MM_TO_M)
            else:
                fobj.location = def_loc
    factory_objs = [factory_press_station, factory_charge_rack, factory_pallet_unit]

    # --- 8. V4 Universal Intermodal Logistics: Rail, Semi, Pickup & Transfer Pallet (4 canonical nodes) ---
    log_meta = metrics.get("universal_logistics") or {}
    log_layout = log_meta.get("layout_mm") or {}

    logistics_rail_car = import_stl_part(
        bpy, bmesh, scad_dir / "logistics_rail_car.stl", "logistics_rail_car",
        mats["logistics_iso_blue"], uv_scale=0.65, max_tris=36000,
    )
    shade_logistics_rail_multimat(
        logistics_rail_car,
        mats["logistics_rail_charcoal"],
        mats["logistics_iso_blue"],
        mats["pallet_timber"],
        mats["home_lego_concrete"],
        mats["logistics_steel_deck"],
    )

    logistics_semi_flatbed = import_stl_part(
        bpy, bmesh, scad_dir / "logistics_semi_flatbed.stl", "logistics_semi_flatbed",
        mats["logistics_steel_deck"], uv_scale=0.65, max_tris=36000,
    )
    shade_logistics_semi_multimat(
        logistics_semi_flatbed,
        mats["logistics_tire_rubber"],
        mats["logistics_steel_deck"],
        mats["logistics_semi_white"],
        mats["pallet_timber"],
        mats["home_lego_concrete"],
        mats["logistics_cab_glass"],
    )

    logistics_pickup_truck = import_stl_part(
        bpy, bmesh, scad_dir / "logistics_pickup_truck.stl", "logistics_pickup_truck",
        mats["logistics_pickup_slate"], uv_scale=1.0, max_tris=28000,
    )
    shade_logistics_pickup_multimat(
        logistics_pickup_truck,
        mats["logistics_tire_rubber"],
        mats["logistics_pickup_slate"],
        mats["logistics_cab_glass"],
        mats["pallet_timber"],
        mats["home_lego_concrete"],
        mats["stainless_316l"],
    )

    l_pal_stl = scad_dir / "logistics_transfer_pallet.stl"
    if l_pal_stl.is_file():
        logistics_transfer_pallet = import_stl_part(
            bpy, bmesh, l_pal_stl, "logistics_transfer_pallet",
            mats["pallet_timber"], uv_scale=2.4, max_tris=24000,
        )
        shade_shipping_pallet_multimat(
            logistics_transfer_pallet, mats["pallet_timber"], mats["home_lego_concrete"], mats["pallet_steel_strap"]
        )
    else:
        logistics_transfer_pallet = _make_mesh_clone(bpy, shipping_pallet_stack, "logistics_transfer_pallet")

    # Separate vehicles cleanly side-by-side along Y if STL centers overlap
    (_, ry0, _), (_, ry1, _) = _mesh_xyz_bounds(logistics_rail_car.data)
    (_, sy0, _), (_, sy1, _) = _mesh_xyz_bounds(logistics_semi_flatbed.data)
    (_, py0, _), (_, py1, _) = _mesh_xyz_bounds(logistics_pickup_truck.data)
    r_cy, s_cy, p_cy = 0.5 * (ry0 + ry1), 0.5 * (sy0 + sy1), 0.5 * (py0 + py1)
    if (abs(r_cy - s_cy) < 1.5 or abs(s_cy - p_cy) < 1.5) and not log_layout:
        logistics_rail_car.location = (0.0, 3.6, 0.0)
        logistics_semi_flatbed.location = (0.0, 0.0, 0.0)
        logistics_pickup_truck.location = (0.0, -3.4, 0.0)
        logistics_transfer_pallet.location = (0.0, -1.75, 0.0)
    else:
        for ln, lobj, def_loc in (
            ("logistics_rail_car", logistics_rail_car, (0.0, 0.0, 0.0)),
            ("logistics_semi_flatbed", logistics_semi_flatbed, (0.0, 0.0, 0.0)),
            ("logistics_pickup_truck", logistics_pickup_truck, (0.0, 0.0, 0.0)),
            ("logistics_transfer_pallet", logistics_transfer_pallet, (0.0, -2.3, 0.0)),
        ):
            pos = (log_layout.get(ln) or {}).get("pos_mm") if isinstance(log_layout.get(ln), dict) else None
            if isinstance(pos, list) and len(pos) >= 3:
                lobj.location = (float(pos[0]) * MM_TO_M, float(pos[1]) * MM_TO_M, float(pos[2]) * MM_TO_M)
            else:
                lobj.location = def_loc
    logistics_objs = [
        logistics_rail_car,
        logistics_semi_flatbed,
        logistics_pickup_truck,
        logistics_transfer_pallet,
    ]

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
        home_thermal_room_partition,
        home_water_heater,
        home_thermal_dampers,
        home_outlet_blocks,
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
    for o in catalog_objs:
        _move_to_collection(bpy, o, "BlockCatalogPlug", hide=True)
    for o in factory_objs:
        _move_to_collection(bpy, o, "FactoryLine", hide=True)
    for o in logistics_objs:
        _move_to_collection(bpy, o, "UniversalLogistics", hide=True)

    # --- Export All 10 Canonical V4 Draco-Compressed GLBs ---
    print(f"[Bridge] Exporting 10 Draco-compressed glTF 2.0 Y-up GLBs to {models_dir}...")
    export_glb_asset(bpy, hero_objs, models_dir / "hex_tile_hero.glb", use_draco=use_draco)
    export_glb_asset(bpy, interdig_objs, models_dir / "hex_tile_interdigitated.glb", use_draco=use_draco)
    export_glb_asset(bpy, [nozzle_head], models_dir / "printer_nozzle_head.glb", use_draco=use_draco)
    export_glb_asset(bpy, [mold_shell, mold_jig], models_dir / "formwork_mold_kit.glb", use_draco=use_draco)
    export_glb_asset(bpy, [curb_housing, curb_electronics], models_dir / "curb_bms_tile.glb", use_draco=use_draco)
    export_glb_asset(bpy, home_objs, models_dir / "lego_home_3level.glb", use_draco=use_draco)
    export_glb_asset(bpy, [shipping_pallet_stack], models_dir / "shipping_pallet.glb", use_draco=use_draco)
    export_glb_asset(bpy, catalog_objs, models_dir / "block_catalog_plug.glb", use_draco=use_draco)
    export_glb_asset(bpy, factory_objs, models_dir / "factory_line.glb", use_draco=use_draco)
    export_glb_asset(bpy, logistics_objs, models_dir / "universal_logistics.glb", use_draco=use_draco)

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
    ap = argparse.ArgumentParser(description="HexCell V4 SCAD-to-GLB 10-Asset PBR Pipeline (Blender 5.3)")
    ap.add_argument("--verify", action="store_true", help="Verify exported 10 GLBs & .blend only")
    ap.add_argument("--no-draco", action="store_true", help="Disable Draco compression (debug)")
    ap.add_argument("--tex-size", type=int, default=512, help="Procedural PBR map resolution (default 512)")
    ap.add_argument("--max-total-mb", type=float, default=18.0, help="Total GLB bundle size cap in MB")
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
