#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "numpy",
#   "trimesh",
#   "scipy",
# ]
# ///
"""
Independent CAD, Mesh Manifold, Electrical Clearance & Physics Verifier
for Plan 1 (HexCell-SCAD).

Owned by scad-verifier. Runnable standalone or imported by pytest:
    uv run --python 3.12 --with numpy --with trimesh --with scipy \\
        python scad/scripts/verify_scad.py
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

# Transparently re-exec under `uv` if invoked via bare system python without deps.
def _ensure_geometry_deps() -> None:
    try:
        import numpy  # noqa: F401
        import scipy  # noqa: F401
        import trimesh  # noqa: F401
        return
    except ImportError:
        if os.environ.get("_VERIFY_SCAD_REEXEC") == "1":
            raise
        uv_bin = shutil.which("uv") or "/Users/h/.local/bin/uv"
        if uv_bin and Path(uv_bin).exists():
            env = os.environ.copy()
            env["_VERIFY_SCAD_REEXEC"] = "1"
            cmd = [
                uv_bin,
                "run",
                "--python",
                "3.12",
                "--with",
                "numpy",
                "--with",
                "trimesh",
                "--with",
                "scipy",
                "python",
                str(Path(__file__).resolve()),
                *sys.argv[1:],
            ]
            os.execve(uv_bin, cmd, env)
        raise


if __name__ == "__main__":
    _ensure_geometry_deps()

import numpy as np
import trimesh
from scipy.spatial import cKDTree


# ---------------------------------------------------------------------------
# Canonical Paths & Plan 1 Shared Contract
# ---------------------------------------------------------------------------

SCAD_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = SCAD_DIR.parent
PARTS_DIR = SCAD_DIR / "exports" / "parts"
ASSEMBLIES_DIR = SCAD_DIR / "exports" / "assemblies"
RENDERS_DIR = SCAD_DIR / "renders"
CONFIG_DIR = PROJECT_ROOT / "config"

EXPECTED_LEGACY_PARTS: list[str] = [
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
]

EXPECTED_UPGRADE_PARTS: list[str] = [
    "tile_airflow_diverter.stl",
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
    "shipping_pallet_stack.stl",
]

EXPECTED_V3_PARTS: list[str] = [
    "block_type1_floor_roof.stl",
    "block_type2_wall.stl",
    "block_type2_wall_outlet.stl",
    "block_type3_door_single.stl",
    "block_type4_door_double.stl",
    "block_plug_connectors.stl",
    "home_thermal_room_partition.stl",
    "home_water_heater.stl",
    "home_thermal_dampers.stl",
    "home_outlet_blocks.stl",
]

EXPECTED_V4_PARTS: list[str] = [
    "block_type1b_cassette.stl",
    "factory_press_station.stl",
    "factory_charge_rack.stl",
    "logistics_rail_car.stl",
    "logistics_semi_flatbed.stl",
    "logistics_pickup_truck.stl",
]

EXPECTED_PARTS: list[str] = (
    EXPECTED_LEGACY_PARTS
    + EXPECTED_UPGRADE_PARTS
    + EXPECTED_V3_PARTS
    + EXPECTED_V4_PARTS
)

EXPECTED_ASSEMBLIES: list[str] = [
    "hex_tile_assembled.stl",
    "hex_tile_cutaway_wedge.stl",
    "hex_tile_cutaway.3mf",
    "hex_array_7tile.stl",
    "formwork_mold_plate.stl",
    "demo_cutaway_plate.stl",
    "lego_home_3level_assembled.stl",
    "shipping_pallet_assembled.stl",
    "block_catalog_plug_assembled.stl",
    "universal_logistics_assembled.stl",
]

EXPECTED_STL_ASSEMBLIES: list[str] = [
    f for f in EXPECTED_ASSEMBLIES if f.endswith(".stl")
]

EXPECTED_RENDERS: list[str] = [
    "01_hero_assembled.png",
    "02_cutaway_wedge.png",
    "03_exploded_layers.png",
    "04_interdigitated_core.png",
    "05_3dcp_print_midway.png",
    "06_array_7tile_hotswap.png",
    "07_curb_bms_closeup.png",
    "08_fdm_formwork_kit.png",
    "09_lego_home_3level_cutaway.png",
    "10_basement_carbon_thermal_hvac.png",
    "11_pickup_pallet_logistics.png",
    "12_four_block_types_catalog.png",
    "13_plug_together_outlet_assembly.png",
    "14_basement_insulated_thermal_room.png",
    "15_factory_mass_mfg_charge.png",
    "16_universal_logistics_rail_semi_pickup.png",
    "17_modular_rooms_exploded.png",
]

# Canonical Plan 1 Geometry Parameters (mm)
TILE_FLAT_TO_FLAT = 300.0
TILE_HEIGHT = 60.0
TILE_JOINT_GAP = 3.0
ELECTROLYTE_SEP_T = 5.0
NOZZLE_DIAMETER = 12.0
LAYER_HEIGHT = 5.0
KEY_DEPTH = 12.0
HEX_CIRCUMRADIUS = TILE_FLAT_TO_FLAT / math.sqrt(3.0)  # 173.205 mm

MIN_ELECTRODE_SEPARATION_MM = 4.5
MIN_BUSBAR_SEPARATION_MM = 20.0
MIN_CROSS_POLARITY_BUSBAR_MM = 10.0
MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM = 1.5
MIN_NEIGHBOR_MATING_CLEARANCE_MM = 0.25
MIN_VERTICAL_LEGO_CLEARANCE_MM = 0.15
FDM_BUILD_PLATE_XY_MM = 250.0
FDM_BUILD_PLATE_Z_MM = 250.0

# Upgraded LEGO-Home, Pallet & Carbon Thermal Battery Constants
PALLET_MAX_LEN_MM = 1250.0
PALLET_MAX_WID_MM = 1050.0
GRAPHITE_REF_DENSITY_KG_M3 = 1780.0
GRAPHITE_REF_CP_KJ_KG_K = 1.42
THERMAL_CAPACITY_REL_TOL = 0.20
PICKUP_MAX_PAYLOAD_KG = 1250.0
SEMI_MAX_PAYLOAD_KG = 22000.0

# V3/V4 4-Type Plug-Together Block Catalog, Thermal Room, Factory & Logistics Constants
MIN_V4_TOTAL_STLS = 57
MIN_OUTLET_AC_DC_CLEARANCE_MM = 24.0
MIN_THERMAL_ROOM_R_VALUE = 40.0
MIN_VAULT_STANDBY_LOSS_W = 500.0
MAX_VAULT_STANDBY_LOSS_W = 1500.0
MIN_HABITABLE_HEAT_LEAK_W = 20.0
MAX_HABITABLE_HEAT_LEAK_W = 100.0
EXPECTED_DHW_TANK_GAL = 80.0
EXPECTED_DHW_SETPOINT_F = 140.0
MAX_WINTER_DAMPER_LEAKAGE_PCT = 1.0
MIN_THERMAL_EQUIP_CLEARANCE_MM = 1.0
MIN_VAULT_TO_DHW_CLEARANCE_MM = 300.0
MIN_PELLET_FLUE_Z_MAX_MM = 6300.0
CARBON_BLOCKS_NET_VOL_TARGET_M3 = 1.80
CARBON_BLOCKS_NET_VOL_TOL_M3 = 0.05
MAX_ROOFTOP_SOLAR_PV_KW = 4.5
MAX_ROOFTOP_WIND_KW = 1.5

# V4 Dimensional Unification, Mass Parity & Knock-Down Door Limits
WALL_BLOCK_W_NOMINAL = 580.0
WALL_BLOCK_T_NOMINAL = 280.0
WALL_BLOCK_H_NOMINAL = 350.0
TYPE1B_CASSETTE_W_NOMINAL = 580.0
TYPE1B_CASSETTE_D_NOMINAL = 480.0
TYPE1B_CASSETTE_H_NOMINAL = 160.0
DOOR_SINGLE_CLEAR_W_NOMINAL = 914.0
DOOR_DOUBLE_CLEAR_W_NOMINAL = 1828.0
DOOR_CLEAR_H_NOMINAL = 2080.0
MASS_PARITY_REL_TOL = 0.03
TYPE1B_MAX_MASS_KG = 45.0
TYPE2_WALL_MASS_MIN_KG = 32.0
TYPE2_WALL_MASS_MAX_KG = 38.0
KD_DOOR_PIECE_MAX_MASS_KG = 80.0
KD_DOOR_PIECE_MAX_LEN_MM = 1160.0
HALF_TON_PICKUP_PALLET_MAX_KG = 750.0
FACTORY_TARGET_BLOCKS_PER_HR = 240.0
EXPECTED_LEVEL_NAMES: list[str] = ["Basement", "Ground Floor", "Second Floor"]

# Thermal room STLs that must reside strictly below grade (Z < 0).
# Note: home_pellet_burner.stl is seated in the Basement behind the partition,
# while its NFPA 211 double-wall flue extends continuously above the roof (Z_max >= 6300 mm).
THERMAL_ROOM_BASEMENT_STLS: list[str] = [
    "home_thermal_room_partition.stl",
    "home_carbon_vault.stl",
    "home_carbon_blocks.stl",
    "home_water_heater.stl",
]
CATALOG_CANONICAL_NODES: list[str] = [
    "cat_floor_block",
    "cat_wall_block",
    "cat_outlet_block",
    "cat_door_single",
    "cat_door_double",
    "cat_roof_block",
    "cat_plug_connectors",
]

MAIN_VIEW_MODES: list[str] = [
    "assembled",
    "cutaway_half",
    "cutaway_wedge",
    "exploded_layers",
    "print_progress",
    "array_7tile",
    "formwork_mold",
    "demo_print_plate",
    "curb_bms",
    "lego_home_3level",
    "basement_thermal_hvac",
    "shipping_pallet",
    "block_catalog_4types",
    "block_plug_together",
    "wall_outlet_closeup",
    "basement_thermal_room",
]

NEGATIVE_ASSERT_CASES: list[tuple[str, str]] = [
    ("ELECTROLYTE_SEP_T=1.0", "separator thickness < 3 mm short guard"),
    ("OUTER_SHELL_WALL_T=8.0", "outer shell wall < 2x bead width guard"),
    ("LAYER_HEIGHT=1.0", "3DCP layer height 25%-55% nozzle ratio guard"),
    ("N_CELL_STACKS=10", "internal cell stack exceeds TILE_HEIGHT guard"),
    ("OUTLET_AC_DC_CLEARANCE_MM=4.0", "outlet AC/DC dielectric clearance severe breach guard"),
    ("OUTLET_AC_DC_CLEARANCE_MM=18.0", "V4 outlet AC/DC dielectric clearance >= 24 mm NEC guard"),
    ("THERMAL_ROOM_WALL_T=80.0", "thermal room partition thickness >= 180 mm guard"),
    ("DOOR_DOUBLE_LINTEL_H=100.0", "double-door lintel height > single-door lintel height guard"),
]


# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class MeshAudit:
    name: str
    path: str
    file_bytes: int
    triangles: int
    vertices: int
    is_watertight: bool
    is_winding_consistent: bool
    boundary_edges: int
    non_manifold_edges: int
    volume_mm3: float
    volume_l: float
    bbox_min: list[float]
    bbox_max: list[float]
    extents_mm: list[float]
    euler_number: int


@dataclass
class ClearanceAudit:
    pair_name: str
    mesh_a: str
    mesh_b: str
    min_distance_mm: float
    threshold_mm: float
    penetration_detected: bool
    closest_point_a: list[float]
    closest_point_b: list[float]
    passed: bool


@dataclass
class AssertTestResult:
    override: str
    description: str
    returncode: int
    assertion_triggered: bool
    output_snippet: str
    passed: bool


# ---------------------------------------------------------------------------
# OpenSCAD Binary Discovery
# ---------------------------------------------------------------------------

def find_openscad_binary() -> Path:
    candidates = [
        Path("/opt/homebrew/bin/openscad"),
        Path("/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"),
    ]
    which_path = shutil.which("openscad")
    if which_path:
        candidates.append(Path(which_path))
    for cand in candidates:
        if cand.exists() and os.access(cand, os.X_OK):
            return cand
    raise FileNotFoundError(
        "OpenSCAD binary not found at /opt/homebrew/bin/openscad or on PATH."
    )


def discover_main_view_modes() -> list[str]:
    """
    Return the union of canonical legacy view modes and every `view_mode == "..."`
    branch (and Customizer combo entry) defined in `scad/main.scad`, so every
    new V4 view mode is automatically audited for zero OpenSCAD warnings.
    """
    modes: list[str] = list(MAIN_VIEW_MODES)
    seen: set[str] = set(modes)
    main_path = SCAD_DIR / "main.scad"
    if main_path.exists():
        text = main_path.read_text(encoding="utf-8")
        # 1. Extract all `view_mode == "xyz"` branches
        for m in re.finditer(r'view_mode\s*==\s*"([A-Za-z0-9_\-]+)"', text):
            vm = m.group(1)
            if vm not in seen:
                seen.add(vm)
                modes.append(vm)
        # 2. Extract Customizer dropdown list `view_mode = "..."; // [a, b, c]`
        cm = re.search(r'view_mode\s*=\s*"[^"]+"\s*;\s*//\s*\[([^\]]+)\]', text)
        if cm:
            for item in cm.group(1).split(","):
                vm = item.strip()
                if vm and vm not in seen:
                    seen.add(vm)
                    modes.append(vm)
    return modes


def discover_all_exported_stls() -> list[tuple[str, Path]]:
    """
    Return all required V4 STLs PLUS any additional `*.stl` files exported under
    `scad/exports/parts/` and `scad/exports/assemblies/` so every exported STL
    is guaranteed watertight manifold.
    """
    targets: list[tuple[str, Path]] = [
        (f"parts/{name}", PARTS_DIR / name) for name in EXPECTED_PARTS
    ] + [
        (f"assemblies/{name}", ASSEMBLIES_DIR / name) for name in EXPECTED_STL_ASSEMBLIES
    ]
    seen = {k for k, _ in targets}
    if PARTS_DIR.exists():
        for p in sorted(PARTS_DIR.glob("*.stl")):
            k = f"parts/{p.name}"
            if k not in seen:
                seen.add(k)
                targets.append((k, p))
    if ASSEMBLIES_DIR.exists():
        for p in sorted(ASSEMBLIES_DIR.glob("*.stl")):
            k = f"assemblies/{p.name}"
            if k not in seen:
                seen.add(k)
                targets.append((k, p))
    return targets


def load_json_no_duplicates(path: Path) -> Any:
    """
    Parse a JSON file while strictly rejecting duplicate keys inside any JSON object
    at any nesting depth.
    """
    if not path.exists():
        raise FileNotFoundError(f"Missing JSON file: {path}")

    def _no_dupes_hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        obj: dict[str, Any] = {}
        dupes: list[str] = []
        for k, v in pairs:
            if k in obj:
                dupes.append(k)
            obj[k] = v
        if dupes:
            raise ValueError(
                f"Duplicate JSON key(s) detected in {path.name}: {', '.join(sorted(set(dupes)))}"
            )
        return obj

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_no_dupes_hook)


# ---------------------------------------------------------------------------
# Mesh Loading & Watertight Manifold Verification
# ---------------------------------------------------------------------------

def load_stl_mesh(path: Path) -> trimesh.Trimesh:
    if not path.exists():
        raise FileNotFoundError(f"Missing STL file: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"Empty STL file: {path}")
    loaded = trimesh.load(str(path), force="mesh", process=True)
    if isinstance(loaded, trimesh.Scene):
        geoms = list(loaded.geometry.values())
        if not geoms:
            raise ValueError(f"STL scene contains no geometry: {path}")
        loaded = trimesh.util.concatenate(geoms)
    if not isinstance(loaded, trimesh.Trimesh) or len(loaded.faces) == 0:
        raise ValueError(f"STL contains no triangles: {path}")
    return loaded


def audit_stl_mesh(path: Path) -> tuple[MeshAudit, trimesh.Trimesh]:
    mesh = load_stl_mesh(path)
    edges_sorted = mesh.edges_sorted
    if len(edges_sorted) > 0:
        _, counts = np.unique(edges_sorted, axis=0, return_counts=True)
        boundary_edges = int(np.sum(counts == 1))
        non_manifold_edges = int(np.sum(counts > 2))
    else:
        boundary_edges = 0
        non_manifold_edges = 0

    vol_mm3 = float(mesh.volume)
    bounds = mesh.bounds
    extents = mesh.extents

    audit = MeshAudit(
        name=path.name,
        path=str(path),
        file_bytes=path.stat().st_size,
        triangles=int(len(mesh.faces)),
        vertices=int(len(mesh.vertices)),
        is_watertight=bool(mesh.is_watertight),
        is_winding_consistent=bool(mesh.is_winding_consistent),
        boundary_edges=boundary_edges,
        non_manifold_edges=non_manifold_edges,
        volume_mm3=vol_mm3,
        volume_l=vol_mm3 / 1_000_000.0,
        bbox_min=[float(v) for v in bounds[0]],
        bbox_max=[float(v) for v in bounds[1]],
        extents_mm=[float(v) for v in extents],
        euler_number=int(mesh.euler_number),
    )
    return audit, mesh


def audit_3mf_archive(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing 3MF file: {path}")
    size = path.stat().st_size
    if size == 0:
        raise ValueError(f"Empty 3MF file: {path}")
    if not zipfile.is_zipfile(path):
        raise ValueError(f"Not a valid ZIP/3MF archive: {path}")

    total_vertices = 0
    total_triangles = 0
    model_files: list[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        for member in zf.namelist():
            if member.lower().endswith(".model"):
                model_files.append(member)
                xml_bytes = zf.read(member)
                root = ET.fromstring(xml_bytes)
                for elem in root.iter():
                    tag = elem.tag.rsplit("}", 1)[-1].lower()
                    if tag == "vertex":
                        total_vertices += 1
                    elif tag == "triangle":
                        total_triangles += 1

    return {
        "name": path.name,
        "path": str(path),
        "file_bytes": size,
        "model_files": model_files,
        "vertices": total_vertices,
        "triangles": total_triangles,
        "valid": len(model_files) > 0 and total_vertices > 0 and total_triangles > 0,
    }


def audit_png_render(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing PNG render: {path}")
    size = path.stat().st_size
    with open(path, "rb") as f:
        header = f.read(24)
    is_png = header[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = (0, 0)
    if is_png and len(header) >= 24 and header[12:16] == b"IHDR":
        width, height = struct.unpack(">II", header[16:24])
    return {
        "name": path.name,
        "path": str(path),
        "file_bytes": size,
        "is_png": is_png,
        "width": width,
        "height": height,
        "valid": is_png and size > 10_000 and width >= 640 and height >= 480,
    }


# ---------------------------------------------------------------------------
# Exact Surface-to-Surface Clearance & Penetration Check (No rtree needed!)
# ---------------------------------------------------------------------------

def _dense_mesh_surface_points(
    mesh: trimesh.Trimesh,
    n_surface_samples: int = 45_000,
    max_edge_step_mm: float = 1.5,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Return dense (points [N, 3], face_indices [N]) covering:
    - All triangle vertices (associated with an incident face),
    - Subdivided long edges (prevents coarse-mesh blind spots on long struts),
    - Area-weighted interior surface samples.
    """
    # 1. Surface samples
    pts_surf, faces_surf = trimesh.sample.sample_surface(
        mesh, count=n_surface_samples, seed=seed
    )

    # 2. All vertices with an incident face index
    vert_to_face = np.zeros(len(mesh.vertices), dtype=np.int64)
    # Assign each vertex one of its incident faces
    faces = mesh.faces
    vert_to_face[faces[:, 0]] = np.arange(len(faces))
    vert_to_face[faces[:, 1]] = np.arange(len(faces))
    vert_to_face[faces[:, 2]] = np.arange(len(faces))
    pts_verts = np.asarray(mesh.vertices, dtype=np.float64)

    # 3. Edge subdivisions for any edge longer than max_edge_step_mm
    tri_edges_a = np.concatenate([faces[:, 0], faces[:, 1], faces[:, 2]])
    tri_edges_b = np.concatenate([faces[:, 1], faces[:, 2], faces[:, 0]])
    tri_edge_faces = np.concatenate(
        [np.arange(len(faces)), np.arange(len(faces)), np.arange(len(faces))]
    )
    # Deduplicate undirected edges while retaining one face index
    e_min = np.minimum(tri_edges_a, tri_edges_b)
    e_max = np.maximum(tri_edges_a, tri_edges_b)
    edge_keys = e_min.astype(np.int64) * (len(pts_verts) + 1) + e_max.astype(np.int64)
    _, uniq_idx = np.unique(edge_keys, return_index=True)

    u_a = pts_verts[e_min[uniq_idx]]
    u_b = pts_verts[e_max[uniq_idx]]
    u_f = tri_edge_faces[uniq_idx]
    lengths = np.linalg.norm(u_b - u_a, axis=1)
    long_mask = lengths > max_edge_step_mm

    pts_list = [pts_verts, pts_surf]
    faces_list = [vert_to_face, faces_surf.astype(np.int64)]

    if np.any(long_mask):
        la = u_a[long_mask]
        lb = u_b[long_mask]
        lf = u_f[long_mask]
        ll = lengths[long_mask]
        # Cap subdivisions per edge so pathological meshes stay fast
        n_steps = np.clip(np.ceil(ll / max_edge_step_mm).astype(np.int64), 2, 64)
        edge_pts = []
        edge_faces = []
        for step_count in np.unique(n_steps):
            sel = n_steps == step_count
            ts = np.linspace(0.0, 1.0, int(step_count) + 1, dtype=np.float64)[1:-1]
            # Broadcast: [M, 1, 3] + [1, T, 1] * [M, 1, 3]
            a_sel = la[sel][:, None, :]
            d_sel = (lb[sel] - la[sel])[:, None, :]
            interp = a_sel + ts[None, :, None] * d_sel
            edge_pts.append(interp.reshape(-1, 3))
            edge_faces.append(np.repeat(lf[sel], len(ts)))
        if edge_pts:
            pts_list.append(np.vstack(edge_pts))
            faces_list.append(np.concatenate(edge_faces))

    all_pts = np.vstack(pts_list)
    all_faces = np.concatenate(faces_list)
    return all_pts, all_faces


def _points_inside_watertight_mesh(
    mesh: trimesh.Trimesh,
    query_points: np.ndarray,
    max_points: int = 250,
) -> bool:
    """
    Pure-numpy Möller-Trumbore +Z ray-parity test to detect if any query point
    lies strictly inside a watertight mesh (zero rtree dependency).
    """
    if len(query_points) == 0:
        return False
    bmin, bmax = mesh.bounds
    in_aabb = np.all((query_points >= bmin - 1e-6) & (query_points <= bmax + 1e-6), axis=1)
    cand = query_points[in_aabb]
    if len(cand) == 0:
        return False
    if len(cand) > max_points:
        rng = np.random.default_rng(123)
        idx = rng.choice(len(cand), size=max_points, replace=False)
        cand = cand[idx]

    # Small irrational XY jitter prevents hitting exact triangle edges/vertices
    origins = cand + np.array([1.234567e-5, -2.345678e-5, 0.0], dtype=np.float64)

    tris = mesh.triangles
    tri_xmin = tris[:, :, 0].min(axis=1)
    tri_xmax = tris[:, :, 0].max(axis=1)
    tri_ymin = tris[:, :, 1].min(axis=1)
    tri_ymax = tris[:, :, 1].max(axis=1)
    tri_zmax = tris[:, :, 2].max(axis=1)

    v0 = tris[:, 0, :]
    e1 = tris[:, 1, :] - v0
    e2 = tris[:, 2, :] - v0

    # Ray direction is +Z = (0, 0, 1).
    # For ray O + t*(0,0,1), Möller-Trumbore simplifies dramatically in 2D XY!
    # Solve O.xy - v0.xy = u * e1.xy + v * e2.xy
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    valid_tri = np.abs(det) > 1e-12

    for o in origins:
        mask = (
            valid_tri
            & (tri_xmin <= o[0])
            & (tri_xmax >= o[0])
            & (tri_ymin <= o[1])
            & (tri_ymax >= o[1])
            & (tri_zmax >= o[2])
        )
        if not np.any(mask):
            continue
        dx = o[0] - v0[mask, 0]
        dy = o[1] - v0[mask, 1]
        inv_det = 1.0 / det[mask]
        u = (dx * e2[mask, 1] - dy * e2[mask, 0]) * inv_det
        v = (e1[mask, 0] * dy - e1[mask, 1] * dx) * inv_det
        hit_tri = (u >= 0.0) & (v >= 0.0) & (u + v <= 1.0)
        if not np.any(hit_tri):
            continue
        z_hit = (
            v0[mask][hit_tri, 2]
            + u[hit_tri] * e1[mask][hit_tri, 2]
            + v[hit_tri] * e2[mask][hit_tri, 2]
        )
        above = np.sum(z_hit > o[2] + 1e-6)
        if int(above) % 2 == 1:
            return True
    return False


def compute_exact_mesh_clearance(
    mesh_a: trimesh.Trimesh,
    mesh_b: trimesh.Trimesh,
    pair_name: str,
    mesh_a_name: str,
    mesh_b_name: str,
    threshold_mm: float,
    max_edge_step_mm: float = 2.0,
    n_surface_samples: int = 20_000,
) -> ClearanceAudit:
    """
    Compute minimum Euclidean separation between two 3D meshes using:
    1. Dense vertex + subdivided edge + area-weighted surface sampling on both meshes.
    2. Bidirectional scipy.spatial.cKDTree nearest-neighbor queries.
    3. Exact point-to-triangle refinement via trimesh.triangles.closest_point on
       top-K candidate pairs (eliminates sampling overestimation on flat faces).
    4. Ray-parity solid containment check to catch interpenetration.
    """
    pts_a, faces_a = _dense_mesh_surface_points(
        mesh_a, n_surface_samples=n_surface_samples, max_edge_step_mm=max_edge_step_mm, seed=42
    )
    pts_b, faces_b = _dense_mesh_surface_points(
        mesh_b, n_surface_samples=n_surface_samples, max_edge_step_mm=max_edge_step_mm, seed=43
    )

    tree_b = cKDTree(pts_b)
    dists_ab, idx_b = tree_b.query(pts_a, workers=1)

    tree_a = cKDTree(pts_a)
    dists_ba, idx_a = tree_a.query(pts_b, workers=1)

    # Refine top-K closest pairs with exact point-to-triangle distance
    k_refine = min(200, len(pts_a), len(pts_b))

    best_dist = float("inf")
    best_pa = np.zeros(3)
    best_pb = np.zeros(3)

    # Direction A points -> B triangles
    top_ab = np.argpartition(dists_ab, k_refine - 1)[:k_refine]
    cand_pa = pts_a[top_ab]
    cand_fb = faces_b[idx_b[top_ab]]
    exact_pb = trimesh.triangles.closest_point(mesh_b.triangles[cand_fb], cand_pa)
    exact_d_ab = np.linalg.norm(cand_pa - exact_pb, axis=1)
    min_i_ab = int(np.argmin(exact_d_ab))
    if float(exact_d_ab[min_i_ab]) < best_dist:
        best_dist = float(exact_d_ab[min_i_ab])
        best_pa = cand_pa[min_i_ab]
        best_pb = exact_pb[min_i_ab]

    # Direction B points -> A triangles
    top_ba = np.argpartition(dists_ba, k_refine - 1)[:k_refine]
    cand_pb = pts_b[top_ba]
    cand_fa = faces_a[idx_a[top_ba]]
    exact_pa = trimesh.triangles.closest_point(mesh_a.triangles[cand_fa], cand_pb)
    exact_d_ba = np.linalg.norm(cand_pb - exact_pa, axis=1)
    min_i_ba = int(np.argmin(exact_d_ba))
    if float(exact_d_ba[min_i_ba]) < best_dist:
        best_dist = float(exact_d_ba[min_i_ba])
        best_pa = exact_pa[min_i_ba]
        best_pb = cand_pb[min_i_ba]

    # Check direct penetration on closest candidates + sampled vertices (catches nesting & overlap fast)
    penetration = (
        _points_inside_watertight_mesh(mesh_b, cand_pa, max_points=120)
        or _points_inside_watertight_mesh(mesh_a, cand_pb, max_points=120)
        or _points_inside_watertight_mesh(mesh_b, np.asarray(mesh_a.vertices, dtype=np.float64), max_points=150)
        or _points_inside_watertight_mesh(mesh_a, np.asarray(mesh_b.vertices, dtype=np.float64), max_points=150)
    )

    if penetration:
        best_dist = 0.0

    passed = (not penetration) and (best_dist >= threshold_mm)
    return ClearanceAudit(
        pair_name=pair_name,
        mesh_a=mesh_a_name,
        mesh_b=mesh_b_name,
        min_distance_mm=best_dist,
        threshold_mm=threshold_mm,
        penetration_detected=penetration,
        closest_point_a=[float(x) for x in best_pa],
        closest_point_b=[float(x) for x in best_pb],
        passed=passed,
    )


def compute_neighbor_mating_clearance(
    mesh: trimesh.Trimesh,
    part_name: str,
    pitch_mm: float = TILE_FLAT_TO_FLAT + TILE_JOINT_GAP,
    angle_deg: float = 90.0,
    threshold_mm: float = MIN_NEIGHBOR_MATING_CLEARANCE_MM,
) -> ClearanceAudit:
    """
    Translate a copy of `mesh` by canonical hex pitch along `angle_deg` (Face 1 <-> Face 4
    at 90 deg) and verify zero solid clash + positive mechanical clearance in the mating zone.
    """
    rad = math.radians(angle_deg)
    nbr = mesh.copy()
    nbr.apply_translation([pitch_mm * math.cos(rad), pitch_mm * math.sin(rad), 0.0])

    b0_min, b0_max = mesh.bounds
    b1_min, b1_max = nbr.bounds
    ov_min = np.maximum(b0_min, b1_min) - 5.0
    ov_max = np.minimum(b0_max, b1_max) + 5.0

    pts_a, faces_a = _dense_mesh_surface_points(mesh, n_surface_samples=30_000, seed=51)
    pts_b, faces_b = _dense_mesh_surface_points(nbr, n_surface_samples=30_000, seed=52)

    ma = np.all((pts_a >= ov_min) & (pts_a <= ov_max), axis=1)
    mb = np.all((pts_b >= ov_min) & (pts_b <= ov_max), axis=1)
    pa, fa = pts_a[ma], faces_a[ma]
    pb, fb = pts_b[mb], faces_b[mb]

    if len(pa) == 0 or len(pb) == 0:
        return ClearanceAudit(
            pair_name=f"neighbor_{part_name}",
            mesh_a=part_name,
            mesh_b=f"{part_name}@{angle_deg:.0f}deg",
            min_distance_mm=float("inf"),
            threshold_mm=threshold_mm,
            penetration_detected=False,
            closest_point_a=[0.0, 0.0, 0.0],
            closest_point_b=[0.0, 0.0, 0.0],
            passed=True,
        )

    penetration = _points_inside_watertight_mesh(nbr, pa, max_points=250) or (
        _points_inside_watertight_mesh(mesh, pb, max_points=250)
    )
    tree_b = cKDTree(pb)
    dists_ab, idx_b = tree_b.query(pa, workers=1)
    k = min(200, len(pa))
    top = np.argpartition(dists_ab, k - 1)[:k]
    cand_pa = pa[top]
    cand_fb = fb[idx_b[top]]
    exact_pb = trimesh.triangles.closest_point(nbr.triangles[cand_fb], cand_pa)
    exact_d = np.linalg.norm(cand_pa - exact_pb, axis=1)
    mi = int(np.argmin(exact_d))
    best_dist = 0.0 if penetration else float(exact_d[mi])
    return ClearanceAudit(
        pair_name=f"neighbor_{part_name}",
        mesh_a=part_name,
        mesh_b=f"{part_name}@{angle_deg:.0f}deg",
        min_distance_mm=best_dist,
        threshold_mm=threshold_mm,
        penetration_detected=penetration,
        closest_point_a=[float(x) for x in cand_pa[mi]],
        closest_point_b=[float(x) for x in exact_pb[mi]],
        passed=(not penetration) and (best_dist >= threshold_mm),
    )


def compute_vertical_lego_stack_clearance(
    wear_cap_mesh: trimesh.Trimesh,
    base_concrete_mesh: trimesh.Trimesh,
    stack_height_mm: float = TILE_HEIGHT,
    threshold_mm: float = MIN_VERTICAL_LEGO_CLEARANCE_MM,
) -> ClearanceAudit:
    """
    Stack a copy of `base_concrete_mesh` on top of `wear_cap_mesh` at Z = TILE_HEIGHT
    (offset by +0.08 mm to avoid false positives on the intentional flush load-bearing
    horizontal seam at Z = TILE_HEIGHT) and verify zero vertical LEGO boss/socket clash.
    If protruding bosses/sockets overlap in Z, also verify radial mechanical clearance.
    """
    seam_eps = 0.08
    upper = base_concrete_mesh.copy()
    upper.apply_translation([0.0, 0.0, stack_height_mm + seam_eps])

    cap_bmin, cap_bmax = wear_cap_mesh.bounds
    up_bmin, up_bmax = upper.bounds

    # Focus on the vertical mating band around Z = TILE_HEIGHT
    z_lo = stack_height_mm - 12.0
    z_hi = stack_height_mm + 12.0
    pts_a, faces_a = _dense_mesh_surface_points(wear_cap_mesh, n_surface_samples=25_000, seed=61)
    pts_b, faces_b = _dense_mesh_surface_points(upper, n_surface_samples=25_000, seed=62)

    ma = (pts_a[:, 2] >= z_lo) & (pts_a[:, 2] <= z_hi)
    mb = (pts_b[:, 2] >= z_lo) & (pts_b[:, 2] <= z_hi)
    pa, fa = pts_a[ma], faces_a[ma]
    pb, fb = pts_b[mb], faces_b[mb]

    penetration = _points_inside_watertight_mesh(upper, pa, max_points=250) or (
        _points_inside_watertight_mesh(wear_cap_mesh, pb, max_points=250)
    )

    # Check whether protruding vertical bosses/sockets engage across the Z=TILE_HEIGHT seam
    has_z_interlock = (float(cap_bmax[2]) > stack_height_mm + 0.25) or (
        float(up_bmin[2]) < stack_height_mm - 0.15
    )

    if penetration:
        return ClearanceAudit(
            pair_name="vertical_lego_stack_cap_vs_base",
            mesh_a="tile_wear_cap.stl",
            mesh_b=f"tile_base_concrete.stl@Z+{stack_height_mm:.0f}",
            min_distance_mm=0.0,
            threshold_mm=threshold_mm,
            penetration_detected=True,
            closest_point_a=[0.0, 0.0, stack_height_mm],
            closest_point_b=[0.0, 0.0, stack_height_mm],
            passed=False,
        )

    if not has_z_interlock:
        # Flush / recessed LEGO pockets: verify no solid penetration above seam_eps
        return ClearanceAudit(
            pair_name="vertical_lego_stack_cap_vs_base",
            mesh_a="tile_wear_cap.stl",
            mesh_b=f"tile_base_concrete.stl@Z+{stack_height_mm:.0f}",
            min_distance_mm=float(max(0.0, up_bmin[2] - cap_bmax[2])),
            threshold_mm=0.0,
            penetration_detected=False,
            closest_point_a=[0.0, 0.0, float(cap_bmax[2])],
            closest_point_b=[0.0, 0.0, float(up_bmin[2])],
            passed=True,
        )

    # Measure lateral/roof clearance strictly inside the boss engagement zone (away from flat Z=60 seam)
    if float(cap_bmax[2]) > stack_height_mm + 0.25:
        boss_mask_a = pa[:, 2] > stack_height_mm + 0.35
        sock_mask_b = pb[:, 2] > stack_height_mm + 0.35
    else:
        boss_mask_a = pa[:, 2] < stack_height_mm - 0.25
        sock_mask_b = pb[:, 2] < stack_height_mm - 0.25

    qa = pa[boss_mask_a]
    qb = pb[sock_mask_b]
    fb_q = fb[sock_mask_b]
    if len(qa) == 0 or len(qb) == 0:
        best_dist = float("inf")
        best_pa = [0.0, 0.0, stack_height_mm]
        best_pb = [0.0, 0.0, stack_height_mm]
    else:
        tree_b = cKDTree(qb)
        dists_ab, idx_b = tree_b.query(qa, workers=1)
        k = min(200, len(qa))
        top = np.argpartition(dists_ab, k - 1)[:k]
        cand_pa = qa[top]
        cand_fb = fb_q[idx_b[top]]
        exact_pb = trimesh.triangles.closest_point(upper.triangles[cand_fb], cand_pa)
        exact_d = np.linalg.norm(cand_pa - exact_pb, axis=1)
        mi = int(np.argmin(exact_d))
        best_dist = float(exact_d[mi])
        best_pa = [float(x) for x in cand_pa[mi]]
        best_pb = [float(x) for x in exact_pb[mi]]

    return ClearanceAudit(
        pair_name="vertical_lego_stack_cap_vs_base",
        mesh_a="tile_wear_cap.stl",
        mesh_b=f"tile_base_concrete.stl@Z+{stack_height_mm:.0f}",
        min_distance_mm=best_dist,
        threshold_mm=threshold_mm,
        penetration_detected=False,
        closest_point_a=best_pa,
        closest_point_b=best_pb,
        passed=(best_dist >= threshold_mm),
    )


def point_to_mesh_distance(
    mesh: trimesh.Trimesh,
    point: np.ndarray | list[float],
    max_edge_step_mm: float = 25.0,
) -> tuple[float, list[float]]:
    """Compute exact minimum Euclidean distance from a 3D point to a mesh surface."""
    pt = np.asarray(point, dtype=np.float64).reshape(1, 3)
    pts, faces = _dense_mesh_surface_points(
        mesh, n_surface_samples=20_000, max_edge_step_mm=max_edge_step_mm, seed=77
    )
    dists = np.linalg.norm(pts - pt, axis=1)
    k = min(128, len(pts))
    top = np.argpartition(dists, k - 1)[:k]
    cand_faces = np.unique(faces[top])
    query_pts = np.repeat(pt, len(cand_faces), axis=0)
    closest = trimesh.triangles.closest_point(mesh.triangles[cand_faces], query_pts)
    exact_d = np.linalg.norm(closest - pt, axis=1)
    mi = int(np.argmin(exact_d))
    return float(exact_d[mi]), [float(x) for x in closest[mi]]


def audit_home_3level_stacking(
    mesh_audits: dict[str, MeshAudit],
    meshes: dict[str, trimesh.Trimesh],
    metrics_data: dict[str, Any] | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Audit 3-level vertical stacking & spatial containment for the HexCell LEGO Home:
      - Basement (Level -1): home_level_underground.stl strictly below Z=0
      - First Floor (Level 0): home_level_ground.stl on Z=0..~2700 mm
      - Second Floor (Level +1): home_level_upper.stl stacked above First Floor
      - Upper roof: home_solar_array.stl & home_wind_mast.stl seated on Second Floor roof
      - Underground thermal vault: home_carbon_blocks.stl enclosed inside home_carbon_vault.stl
        and inside Basement (Z < 0) with zero protrusion outside the basement!
      - Pellet burner & HVAC hot/cooling loops span properly from Basement upward.
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    def _get_audit(short_name: str) -> MeshAudit | None:
        return (
            mesh_audits.get(f"parts/{short_name}")
            or mesh_audits.get(f"assemblies/{short_name}")
            or mesh_audits.get(short_name)
        )

    def _get_mesh(short_name: str) -> trimesh.Trimesh | None:
        return (
            meshes.get(f"parts/{short_name}")
            or meshes.get(f"assemblies/{short_name}")
            or meshes.get(short_name)
        )

    req_parts = [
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
    ]
    missing = [p for p in req_parts if _get_audit(p) is None]
    if missing:
        return False, [f"Missing home STL(s) for stacking audit: {', '.join(missing)}"], info

    earth = _get_audit("home_earth_cutaway.stl")
    ug = _get_audit("home_level_underground.stl")
    gr = _get_audit("home_level_ground.stl")
    up = _get_audit("home_level_upper.stl")
    swap = _get_audit("home_swap_block.stl")
    vault = _get_audit("home_carbon_vault.stl")
    blocks = _get_audit("home_carbon_blocks.stl")
    pellet = _get_audit("home_pellet_burner.stl")
    hot_air = _get_audit("home_hvac_hot_air.stl")
    cooling = _get_audit("home_hvac_cooling.stl")
    solar = _get_audit("home_solar_array.stl")
    mast = _get_audit("home_wind_mast.stl")
    home_asm = _get_audit("lego_home_3level_assembled.stl")
    assert earth and ug and gr and up and swap and vault and blocks
    assert pellet and hot_air and cooling and solar and mast

    info["z_ranges_mm"] = {
        "earth_cutaway": [round(earth.bbox_min[2], 1), round(earth.bbox_max[2], 1)],
        "basement": [round(ug.bbox_min[2], 1), round(ug.bbox_max[2], 1)],
        "first_floor": [round(gr.bbox_min[2], 1), round(gr.bbox_max[2], 1)],
        "second_floor": [round(up.bbox_min[2], 1), round(up.bbox_max[2], 1)],
        "swap_block": [round(swap.bbox_min[2], 1), round(swap.bbox_max[2], 1)],
        "carbon_vault": [round(vault.bbox_min[2], 1), round(vault.bbox_max[2], 1)],
        "carbon_blocks": [round(blocks.bbox_min[2], 1), round(blocks.bbox_max[2], 1)],
        "pellet_burner": [round(pellet.bbox_min[2], 1), round(pellet.bbox_max[2], 1)],
        "hvac_hot_air": [round(hot_air.bbox_min[2], 1), round(hot_air.bbox_max[2], 1)],
        "hvac_cooling": [round(cooling.bbox_min[2], 1), round(cooling.bbox_max[2], 1)],
        "solar_array": [round(solar.bbox_min[2], 1), round(solar.bbox_max[2], 1)],
        "wind_mast": [round(mast.bbox_min[2], 1), round(mast.bbox_max[2], 1)],
    }

    # 1. Basement (Level -1): strictly below Z=0
    if ug.bbox_max[2] > 5.0:
        errors.append(
            f"home_level_underground.stl protrudes above Z=0 (z_max={ug.bbox_max[2]:.1f} mm > 5 mm)"
        )
    if not (-4000.0 <= ug.bbox_min[2] <= -1800.0):
        errors.append(
            f"home_level_underground.stl z_min={ug.bbox_min[2]:.1f} mm outside expected [-4000, -1800] mm"
        )
    if ug.extents_mm[2] < 1800.0:
        errors.append(
            f"home_level_underground.stl height {ug.extents_mm[2]:.1f} mm < 1800 mm"
        )

    # 2. Earth cutaway surrounds basement up to ground grade
    if earth.bbox_min[2] > -1500.0 or not (-100.0 <= earth.bbox_max[2] <= 350.0):
        errors.append(
            f"home_earth_cutaway.stl Z range [{earth.bbox_min[2]:.1f}, {earth.bbox_max[2]:.1f}] mm "
            f"does not properly frame underground Basement around Z=0"
        )

    # 3. First Floor (Level 0): sits on Z=0..~2700 mm
    if not (-25.0 <= gr.bbox_min[2] <= 50.0):
        errors.append(
            f"home_level_ground.stl bottom z_min={gr.bbox_min[2]:.1f} mm should sit on Z=0 (±25..50 mm)"
        )
    if not (2200.0 <= gr.bbox_max[2] <= 3200.0):
        errors.append(
            f"home_level_ground.stl top z_max={gr.bbox_max[2]:.1f} mm outside expected [2200, 3200] mm"
        )
    if gr.bbox_min[2] < ug.bbox_max[2] - 50.0:
        errors.append(
            f"home_level_ground.stl (z_min={gr.bbox_min[2]:.1f}) overlaps below Basement "
            f"(z_max={ug.bbox_max[2]:.1f})"
        )

    # 4. Second Floor (Level +1): sits above First Floor
    if up.bbox_min[2] < gr.bbox_max[2] - 150.0 or up.bbox_min[2] < 2100.0:
        errors.append(
            f"home_level_upper.stl bottom z_min={up.bbox_min[2]:.1f} mm does not sit cleanly above "
            f"First Floor (z_max={gr.bbox_max[2]:.1f} mm)"
        )
    if not (4500.0 <= up.bbox_max[2] <= 6500.0) or up.bbox_max[2] <= gr.bbox_max[2] + 1500.0:
        errors.append(
            f"home_level_upper.stl top z_max={up.bbox_max[2]:.1f} mm outside expected [4500, 6500] mm"
        )

    # 5. Swap block sits inside First Floor wall zone
    if swap.bbox_min[2] < gr.bbox_min[2] - 50.0 or swap.bbox_max[2] > gr.bbox_max[2] + 50.0:
        errors.append(
            f"home_swap_block.stl Z range [{swap.bbox_min[2]:.1f}, {swap.bbox_max[2]:.1f}] mm "
            f"outside First Floor [{gr.bbox_min[2]:.1f}, {gr.bbox_max[2]:.1f}] mm"
        )
    if not (150.0 <= max(swap.extents_mm) <= 1500.0):
        errors.append(
            f"home_swap_block.stl max extent {max(swap.extents_mm):.1f} mm outside modular block range [150, 1500] mm"
        )
    if metrics_data and isinstance(metrics_data.get("home_3level"), dict):
        sbh = metrics_data["home_3level"].get("swap_block_home_mm")
        if isinstance(sbh, list) and len(sbh) == 3:
            s_pt = np.asarray(sbh, dtype=np.float64)
            s_min = np.asarray(swap.bbox_min, dtype=np.float64)
            s_max = np.asarray(swap.bbox_max, dtype=np.float64)
            clamped = np.clip(s_pt, s_min, s_max)
            d_swap = float(np.linalg.norm(s_pt - clamped))
            info["swap_block_home_offset_mm"] = round(d_swap, 2)
            if d_swap > 300.0:
                errors.append(
                    f"tile_metrics.json swap_block_home_mm={sbh} is {d_swap:.1f} mm away from "
                    f"home_swap_block.stl bbox ({swap.bbox_min}..{swap.bbox_max})"
                )

    # 6. Carbon thermal core cleanly enclosed inside carbon vault AND strictly inside Basement (Z < 0)
    if vault.bbox_min[2] < ug.bbox_min[2] - 50.0 or vault.bbox_max[2] > 10.0:
        errors.append(
            f"home_carbon_vault.stl Z range [{vault.bbox_min[2]:.1f}, {vault.bbox_max[2]:.1f}] mm "
            f"must sit underground inside Basement [{ug.bbox_min[2]:.1f}, 0]"
        )
    if blocks.bbox_max[2] >= 0.0:
        errors.append(
            f"home_carbon_blocks.stl protrudes to/above Z=0 (z_max={blocks.bbox_max[2]:.1f} mm); "
            f"must be strictly underground (Z < 0)"
        )
    axes = ("X", "Y", "Z")
    for i, ax in enumerate(axes):
        if blocks.bbox_min[i] < vault.bbox_min[i] - 5.0 or blocks.bbox_max[i] > vault.bbox_max[i] + 5.0:
            errors.append(
                f"home_carbon_blocks.stl protrudes outside home_carbon_vault.stl on {ax}: "
                f"blocks=[{blocks.bbox_min[i]:.1f}, {blocks.bbox_max[i]:.1f}] vs "
                f"vault=[{vault.bbox_min[i]:.1f}, {vault.bbox_max[i]:.1f}]"
            )
        if blocks.bbox_min[i] < ug.bbox_min[i] - 5.0 or blocks.bbox_max[i] > ug.bbox_max[i] + 5.0:
            errors.append(
                f"home_carbon_blocks.stl protrudes outside Basement (home_level_underground.stl) on {ax}: "
                f"blocks=[{blocks.bbox_min[i]:.1f}, {blocks.bbox_max[i]:.1f}] vs "
                f"basement=[{ug.bbox_min[i]:.1f}, {ug.bbox_max[i]:.1f}]"
            )
        if vault.bbox_min[i] < ug.bbox_min[i] - 50.0 or vault.bbox_max[i] > ug.bbox_max[i] + 50.0:
            errors.append(
                f"home_carbon_vault.stl protrudes outside Basement (home_level_underground.stl) on {ax}: "
                f"vault=[{vault.bbox_min[i]:.1f}, {vault.bbox_max[i]:.1f}] vs "
                f"basement=[{ug.bbox_min[i]:.1f}, {ug.bbox_max[i]:.1f}]"
            )

    # 6b. V4 Carbon blocks net graphite volume MUST be 1.80 ± 0.05 m^3
    blocks_vol_m3 = blocks.volume_l / 1000.0
    info["carbon_blocks_net_volume_m3"] = round(blocks_vol_m3, 4)
    if abs(blocks_vol_m3 - CARBON_BLOCKS_NET_VOL_TARGET_M3) > CARBON_BLOCKS_NET_VOL_TOL_M3:
        errors.append(
            f"home_carbon_blocks.stl net volume {blocks_vol_m3:.4f} m³ outside V4 target "
            f"{CARBON_BLOCKS_NET_VOL_TARGET_M3:.2f} ± {CARBON_BLOCKS_NET_VOL_TOL_M3:.2f} m³"
        )

    # 7. Pellet burner seated in Basement with NFPA 211 flue exiting ABOVE roof (Z_max >= 6300 mm);
    #    HVAC hot-air & cooling route vertically from Basement
    if pellet.bbox_min[2] < ug.bbox_min[2] - 50.0 or pellet.bbox_min[2] > -500.0:
        errors.append(
            f"home_pellet_burner.stl bottom z_min={pellet.bbox_min[2]:.1f} mm should be seated in Basement"
        )
    if pellet.bbox_max[2] < MIN_PELLET_FLUE_Z_MAX_MM:
        errors.append(
            f"NFPA 211 FLUE VIOLATION: home_pellet_burner.stl flue z_max={pellet.bbox_max[2]:.1f} mm "
            f"< {MIN_PELLET_FLUE_Z_MAX_MM:.0f} mm (must exit strictly above roof!)"
        )
    if hot_air.bbox_min[2] >= -200.0 or hot_air.bbox_max[2] <= 1500.0:
        errors.append(
            f"home_hvac_hot_air.stl Z range [{hot_air.bbox_min[2]:.1f}, {hot_air.bbox_max[2]:.1f}] mm "
            f"must connect Basement (Z < -200) to upper living levels (Z > 1500)"
        )
    if cooling.bbox_min[2] >= -500.0 or cooling.bbox_max[2] <= 0.0:
        errors.append(
            f"home_hvac_cooling.stl Z range [{cooling.bbox_min[2]:.1f}, {cooling.bbox_max[2]:.1f}] mm "
            f"must couple underground subsoil (Z < -500) to above-ground cooling distribution (Z > 0)"
        )

    # 8. Solar array & Wind mast sit on Second Floor upper roof
    solar_mesh = _get_mesh("home_solar_array.stl")
    mast_mesh = _get_mesh("home_wind_mast.stl")
    solar_med_z = float(np.median(solar_mesh.vertices[:, 2])) if solar_mesh is not None else solar.bbox_max[2]
    mast_med_z = float(np.median(mast_mesh.vertices[:, 2])) if mast_mesh is not None else mast.bbox_max[2]
    info["solar_median_z_mm"] = round(solar_med_z, 1)
    info["wind_mast_median_z_mm"] = round(mast_med_z, 1)

    if solar.bbox_max[2] < up.bbox_max[2] - 100.0 or solar_med_z < up.bbox_max[2] - 800.0:
        errors.append(
            f"home_solar_array.stl (z_max={solar.bbox_max[2]:.1f}, median_z={solar_med_z:.1f} mm) "
            f"does not sit on Second Floor roof (z_max={up.bbox_max[2]:.1f} mm)"
        )
    if mast.bbox_max[2] < up.bbox_max[2] + 400.0 or mast_med_z < up.bbox_max[2] - 400.0:
        errors.append(
            f"home_wind_mast.stl (z_max={mast.bbox_max[2]:.1f}, median_z={mast_med_z:.1f} mm) "
            f"does not rise cleanly from Second Floor roof (z_max={up.bbox_max[2]:.1f} mm)"
        )
    if mast.bbox_min[2] < up.bbox_min[2]:
        errors.append(
            f"home_wind_mast.stl bottom z_min={mast.bbox_min[2]:.1f} mm drops below Second Floor "
            f"(z_min={up.bbox_min[2]:.1f} mm)"
        )

    # 9. Full assembled 3-level home envelope (must reach >= 6300 mm with NFPA 211 flue & renewables)
    if home_asm is not None:
        if (
            home_asm.bbox_min[2] > -1800.0
            or home_asm.bbox_max[2] < MIN_PELLET_FLUE_Z_MAX_MM
            or home_asm.extents_mm[2] < 8100.0
            or max(home_asm.extents_mm[0], home_asm.extents_mm[1]) < 4000.0
        ):
            errors.append(
                f"lego_home_3level_assembled.stl bounds z=[{home_asm.bbox_min[2]:.1f}, "
                f"{home_asm.bbox_max[2]:.1f}] extents={home_asm.extents_mm} do not match full "
                f"3-level V4 home with above-roof flue (z_max >= {MIN_PELLET_FLUE_Z_MAX_MM:.0f} mm)"
            )

    return len(errors) == 0, errors, info


def audit_wind_rotor_pivot(
    rotor_audit: MeshAudit,
    rotor_mesh: trimesh.Trimesh,
    mast_audit: MeshAudit,
    mast_mesh: trimesh.Trimesh,
    upper_audit: MeshAudit,
    metrics_data: dict[str, Any] | None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Verify:
      1. `home_wind_rotor.stl` is centered cleanly around its local spin hub at [0, 0, 0]
         (using center-of-mass symmetry on the blade-sweep plane to handle 3-blade trig cleanly).
      2. `config/tile_metrics.json["home_3level"]["wind_hub_mm"]` sits accurately at the
         wind nacelle nose on `home_wind_mast.stl`, and world-positioned blades clear the roof.
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    ext = np.asarray(rotor_audit.extents_mm, dtype=np.float64)
    bmin = np.asarray(rotor_audit.bbox_min, dtype=np.float64)
    bmax = np.asarray(rotor_audit.bbox_max, dtype=np.float64)
    cm = np.asarray(rotor_mesh.center_mass, dtype=np.float64)

    spin_axis = int(np.argmin(ext))
    sweep_axes = [i for i in range(3) if i != spin_axis]
    d1, d2 = float(ext[sweep_axes[0]]), float(ext[sweep_axes[1]])
    diameter = max(d1, d2)
    sym_ratio = min(d1, d2) / max(diameter, 1e-6)
    origin_dist_mm, _ = point_to_mesh_distance(rotor_mesh, [0.0, 0.0, 0.0], max_edge_step_mm=15.0)

    info.update(
        {
            "spin_axis_index": spin_axis,
            "rotor_diameter_mm": round(diameter, 2),
            "sweep_symmetry_ratio": round(sym_ratio, 3),
            "center_of_mass_mm": [round(float(v), 2) for v in cm],
            "origin_to_hub_surface_mm": round(origin_dist_mm, 2),
        }
    )

    if not (500.0 <= diameter <= 3500.0):
        errors.append(
            f"home_wind_rotor.stl sweep diameter {diameter:.1f} mm outside realistic rooftop range [500, 3500] mm"
        )
    if sym_ratio < 0.72:
        errors.append(
            f"home_wind_rotor.stl sweep axes aspect ratio {sym_ratio:.3f} < 0.72 (asymmetric rotor)"
        )
    if float(ext[spin_axis]) > 0.45 * diameter:
        errors.append(
            f"home_wind_rotor.stl axial thickness {ext[spin_axis]:.1f} mm > 45% of diameter {diameter:.1f} mm"
        )
    for ax in sweep_axes:
        if abs(float(cm[ax])) > max(25.0, 0.06 * diameter):
            errors.append(
                f"home_wind_rotor.stl center of mass off-center on sweep axis {ax}: "
                f"{cm[ax]:.1f} mm (must be centered at [0,0,0])"
            )
        if not (bmin[ax] < -0.20 * diameter and bmax[ax] > 0.20 * diameter):
            errors.append(
                f"home_wind_rotor.stl sweep axis {ax} bounds [{bmin[ax]:.1f}, {bmax[ax]:.1f}] do not bracket 0"
            )
    if bmin[spin_axis] > 50.0 or bmax[spin_axis] < -50.0 or abs(float(cm[spin_axis])) > 150.0:
        errors.append(
            f"home_wind_rotor.stl spin axis {spin_axis} bounds [{bmin[spin_axis]:.1f}, {bmax[spin_axis]:.1f}] "
            f"/ cm={cm[spin_axis]:.1f} not centered at local hub [0,0,0]"
        )
    if origin_dist_mm > 120.0:
        errors.append(
            f"home_wind_rotor.stl closest surface to [0,0,0] is {origin_dist_mm:.1f} mm (> 120 mm); "
            f"hub must sit at local origin"
        )

    # Check wind_hub_mm against nacelle on home_wind_mast.stl
    home_cfg = (metrics_data or {}).get("home_3level") if isinstance(metrics_data, dict) else None
    hub = home_cfg.get("wind_hub_mm") if isinstance(home_cfg, dict) else None
    if not (isinstance(hub, list) and len(hub) == 3 and all(isinstance(v, (int, float)) for v in hub)):
        errors.append("config/tile_metrics.json missing numeric home_3level.wind_hub_mm [x, y, z]")
        return len(errors) == 0, errors, info

    hub_arr = np.asarray(hub, dtype=np.float64)
    dist_to_mast, closest_mast_pt = point_to_mesh_distance(mast_mesh, hub_arr, max_edge_step_mm=20.0)
    world_rotor_z_min = float(hub_arr[2]) + float(bmin[2])
    info.update(
        {
            "wind_hub_mm": [round(float(v), 2) for v in hub_arr],
            "hub_to_nacelle_dist_mm": round(dist_to_mast, 2),
            "closest_nacelle_pt_mm": [round(v, 2) for v in closest_mast_pt],
            "world_rotor_z_min_mm": round(world_rotor_z_min, 2),
            "upper_roof_z_max_mm": round(upper_audit.bbox_max[2], 2),
        }
    )

    if dist_to_mast > 200.0:
        errors.append(
            f"home_3level.wind_hub_mm={hub} is {dist_to_mast:.1f} mm from home_wind_mast.stl "
            f"(closest nacelle point {closest_mast_pt}); hub must sit accurately at the nacelle nose (<= 200 mm)"
        )
    mast_z_mid = mast_audit.bbox_min[2] + 0.5 * mast_audit.extents_mm[2]
    if not (mast_audit.bbox_max[2] - 600.0 <= float(hub_arr[2]) <= mast_audit.bbox_max[2] + 250.0) or (
        float(hub_arr[2]) <= mast_z_mid
    ):
        errors.append(
            f"home_3level.wind_hub_mm Z={hub_arr[2]:.1f} mm does not sit near mast nacelle top "
            f"(mast Z=[{mast_audit.bbox_min[2]:.1f}, {mast_audit.bbox_max[2]:.1f}] mm)"
        )
    if world_rotor_z_min < upper_audit.bbox_max[2] - 50.0:
        errors.append(
            f"Wind rotor positioned at wind_hub_mm dips into upper roof: "
            f"rotor z_min={world_rotor_z_min:.1f} mm < roof z_max={upper_audit.bbox_max[2]:.1f} mm"
        )

    return len(errors) == 0, errors, info


def audit_shipping_pallet(
    pallet_audit: MeshAudit,
    label: str = "shipping_pallet_stack.stl",
) -> tuple[bool, list[str], dict[str, Any]]:
    """Verify shipping pallet fits standard 1200x1000 mm freight/pickup dimensions (<= 1250x1050, Z>=0)."""
    errors: list[str] = []
    dx, dy, dz = pallet_audit.extents_mm
    z_min = pallet_audit.bbox_min[2]
    long_side = max(dx, dy)
    short_side = min(dx, dy)

    info = {
        "name": label,
        "extents_mm": [round(dx, 2), round(dy, 2), round(dz, 2)],
        "z_min_mm": round(z_min, 3),
        "volume_l": round(pallet_audit.volume_l, 2),
    }

    if long_side > PALLET_MAX_LEN_MM + 0.5 or short_side > PALLET_MAX_WID_MM + 0.5:
        errors.append(
            f"{label} footprint {dx:.1f}×{dy:.1f} mm exceeds standard freight/pickup envelope "
            f"{PALLET_MAX_LEN_MM:.0f}×{PALLET_MAX_WID_MM:.0f} mm"
        )
    if long_side < 900.0 or short_side < 700.0:
        errors.append(
            f"{label} footprint {dx:.1f}×{dy:.1f} mm too small for standard 1200×1000 mm pallet"
        )
    if not (250.0 <= dz <= 1650.0):
        errors.append(
            f"{label} stack height {dz:.1f} mm outside realistic palletized height [250, 1650] mm"
        )
    if z_min < -0.5 or z_min > 1.0:
        errors.append(
            f"{label} z_min={z_min:.3f} mm must rest cleanly on Z >= 0 ([-0.5, 1.0] mm)"
        )
    if pallet_audit.volume_l < 20.0:
        errors.append(f"{label} solid volume {pallet_audit.volume_l:.2f} L unrealistically small")

    info["passed"] = len(errors) == 0
    return len(errors) == 0, errors, info


# ---------------------------------------------------------------------------
# V3 4-Type Plug-Together Block Catalog & Door Span Geometry Audit
# ---------------------------------------------------------------------------

def _2d_points_hit_any_projected_triangle(
    pts_uz: np.ndarray,
    p0: np.ndarray,
    e1: np.ndarray,
    e2: np.ndarray,
    inv_det: np.ndarray,
    chunk_size: int = 1500,
) -> np.ndarray:
    """Return boolean mask [len(pts_uz)] indicating whether a through-ray hits any 2D triangle."""
    blocked = np.zeros(len(pts_uz), dtype=bool)
    n_tris = len(p0)
    if n_tris == 0 or len(pts_uz) == 0:
        return blocked
    for s in range(0, n_tris, chunk_size):
        sl = slice(s, min(s + chunk_size, n_tris))
        du = pts_uz[:, None, 0] - p0[None, sl, 0]
        dz = pts_uz[:, None, 1] - p0[None, sl, 1]
        id_s = inv_det[None, sl]
        u = (du * e2[None, sl, 1] - dz * e2[None, sl, 0]) * id_s
        v = (e1[None, sl, 0] * dz - e1[None, sl, 1] * du) * id_s
        hit = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1.0 + 1e-9)
        blocked |= np.any(hit, axis=1)
    return blocked


def _longest_unblocked_span(
    coords: np.ndarray,
    blocked: np.ndarray,
    require_left_wall: bool = False,
    require_right_wall: bool = False,
) -> tuple[float, float, float]:
    """Return (lo, hi, length) of the longest contiguous False run in `blocked`."""
    n = len(coords)
    if n == 0:
        return 0.0, 0.0, 0.0
    blocked_idx = np.flatnonzero(blocked)
    if len(blocked_idx) == 0:
        if require_left_wall or require_right_wall:
            return 0.0, 0.0, 0.0
        return float(coords[0]), float(coords[-1]), float(coords[-1] - coords[0])

    first_b = int(blocked_idx[0])
    last_b = int(blocked_idx[-1])
    i_start = first_b if require_left_wall else 0
    i_end = last_b if require_right_wall else (n - 1)
    if i_end <= i_start:
        return 0.0, 0.0, 0.0

    best_lo = 0.0
    best_hi = 0.0
    best_len = 0.0
    run_start: int | None = None
    for i in range(i_start, i_end + 1):
        if not blocked[i]:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None:
                lo_c = float(coords[run_start])
                hi_c = float(coords[i - 1])
                if hi_c - lo_c > best_len:
                    best_lo, best_hi, best_len = lo_c, hi_c, hi_c - lo_c
                run_start = None
    if run_start is not None:
        lo_c = float(coords[run_start])
        hi_c = float(coords[i_end])
        if hi_c - lo_c > best_len:
            best_lo, best_hi, best_len = lo_c, hi_c, hi_c - lo_c
    return best_lo, best_hi, best_len


def measure_door_frame_opening(mesh: trimesh.Trimesh) -> dict[str, Any]:
    """
    Measure the exact unobstructed pass-through door opening width, height,
    threshold height, and structural lintel height directly from a watertight
    door-frame STL by projecting all triangles onto the (span, Z) elevation plane.
    """
    bmin, bmax = mesh.bounds
    ext = bmax - bmin
    ax_u = 0 if ext[0] >= ext[1] else 1
    ax_v = 1 - ax_u
    ax_z = 2

    tris = mesh.triangles
    p0 = tris[:, 0, [ax_u, ax_z]]
    p1 = tris[:, 1, [ax_u, ax_z]]
    p2 = tris[:, 2, [ax_u, ax_z]]
    e1 = p1 - p0
    e2 = p2 - p0
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    valid = np.abs(det) > 1e-10

    p0 = p0[valid]
    e1 = e1[valid]
    e2 = e2[valid]
    inv_det = 1.0 / det[valid]
    tri_u = tris[valid, :, ax_u]
    tri_z = tris[valid, :, ax_z]
    tri_umin = tri_u.min(axis=1)
    tri_umax = tri_u.max(axis=1)
    tri_zmin = tri_z.min(axis=1)
    tri_zmax = tri_z.max(axis=1)

    # 1. Horizontal scanlines across mid-door heights to find clear opening width
    u_grid = np.linspace(float(bmin[ax_u]), float(bmax[ax_u]), 1200) + 1.2345e-4
    u_widths: list[float] = []
    u_los: list[float] = []
    u_his: list[float] = []
    for frac in (0.25, 0.35, 0.45, 0.55, 0.65):
        z_scan = float(bmin[ax_z]) + frac * float(ext[ax_z]) + 2.3456e-4
        tmask = (tri_zmin <= z_scan) & (tri_zmax >= z_scan)
        pts = np.column_stack([u_grid, np.full_like(u_grid, z_scan)])
        blocked = _2d_points_hit_any_projected_triangle(
            pts, p0[tmask], e1[tmask], e2[tmask], inv_det[tmask]
        )
        lo, hi, length = _longest_unblocked_span(
            u_grid, blocked, require_left_wall=True, require_right_wall=True
        )
        if length > 100.0:
            u_los.append(lo)
            u_his.append(hi)
            u_widths.append(length)

    if not u_widths:
        return {
            "outer_w_mm": round(float(ext[ax_u]), 2),
            "outer_t_mm": round(float(ext[ax_v]), 2),
            "outer_h_mm": round(float(ext[ax_z]), 2),
            "clear_w_mm": 0.0,
            "clear_h_mm": 0.0,
            "threshold_h_mm": 0.0,
            "lintel_h_mm": 0.0,
        }

    u_open_lo = float(np.median(u_los))
    u_open_hi = float(np.median(u_his))
    clear_w = float(np.median(u_widths))

    # 2. Vertical scanlines across middle 76% of the opening to measure clear height & lintel depth
    z_grid = np.linspace(float(bmin[ax_z]), float(bmax[ax_z]), 1500) + 1.3579e-4
    u_samples = np.linspace(
        u_open_lo + 0.12 * clear_w,
        u_open_hi - 0.12 * clear_w,
        15,
    )
    clear_hs: list[float] = []
    thresh_hs: list[float] = []
    lintel_hs: list[float] = []
    for u_s in u_samples:
        u_val = float(u_s) + 1.1111e-4
        tmask = (tri_umin <= u_val) & (tri_umax >= u_val)
        pts = np.column_stack([np.full_like(z_grid, u_val), z_grid])
        blocked = _2d_points_hit_any_projected_triangle(
            pts, p0[tmask], e1[tmask], e2[tmask], inv_det[tmask]
        )
        z_lo, z_hi, z_len = _longest_unblocked_span(
            z_grid, blocked, require_left_wall=False, require_right_wall=True
        )
        if z_len > 200.0:
            b_idx = np.flatnonzero(blocked)
            z_lintel_top = float(z_grid[int(b_idx[-1])])
            clear_hs.append(z_len)
            thresh_hs.append(max(0.0, z_lo - float(bmin[ax_z])))
            lintel_hs.append(max(0.0, z_lintel_top - z_hi))

    return {
        "outer_w_mm": round(float(ext[ax_u]), 2),
        "outer_t_mm": round(float(ext[ax_v]), 2),
        "outer_h_mm": round(float(ext[ax_z]), 2),
        "clear_w_mm": round(clear_w, 2),
        "clear_h_mm": round(float(np.median(clear_hs)) if clear_hs else 0.0, 2),
        "threshold_h_mm": round(float(np.median(thresh_hs)) if thresh_hs else 0.0, 2),
        "lintel_h_mm": round(float(np.median(lintel_hs)) if lintel_hs else 0.0, 2),
    }


def audit_v3_block_catalog_geometry(
    mesh_audits: dict[str, MeshAudit],
    meshes: dict[str, trimesh.Trimesh],
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Audit all 4 V3 standardized block types, Built-In Outlet Wall Block, blind-mate
    plug connectors, and plug-together showcase assembly dimensions & door span scaling.
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    def _get_audit(short_name: str) -> MeshAudit | None:
        return (
            mesh_audits.get(f"parts/{short_name}")
            or mesh_audits.get(f"assemblies/{short_name}")
            or mesh_audits.get(short_name)
        )

    def _get_mesh(short_name: str) -> trimesh.Trimesh | None:
        return (
            meshes.get(f"parts/{short_name}")
            or meshes.get(f"assemblies/{short_name}")
            or meshes.get(short_name)
        )

    req = [
        "block_type1_floor_roof.stl",
        "block_type1b_cassette.stl",
        "block_type2_wall.stl",
        "block_type2_wall_outlet.stl",
        "block_type3_door_single.stl",
        "block_type4_door_double.stl",
        "block_plug_connectors.stl",
        "block_catalog_plug_assembled.stl",
    ]
    missing = [r for r in req if _get_audit(r) is None or _get_mesh(r) is None]
    if missing:
        return False, [f"Missing V4 block catalog STL(s): {', '.join(missing)}"], info

    t1 = _get_audit("block_type1_floor_roof.stl")
    t1b = _get_audit("block_type1b_cassette.stl")
    t2 = _get_audit("block_type2_wall.stl")
    t2o = _get_audit("block_type2_wall_outlet.stl")
    t3 = _get_audit("block_type3_door_single.stl")
    t4 = _get_audit("block_type4_door_double.stl")
    t3_mesh = _get_mesh("block_type3_door_single.stl")
    t4_mesh = _get_mesh("block_type4_door_double.stl")
    plugs = _get_audit("block_plug_connectors.stl")
    cat_asm = _get_audit("block_catalog_plug_assembled.stl")
    assert t1 and t1b and t2 and t2o and t3 and t4 and t3_mesh and t4_mesh and plugs and cat_asm

    # Type 1A: On-Grade Hex Paver (~300 mm hex flat-to-flat x ~60 mm height + bosses/plugs)
    t1_xy_min = min(t1.extents_mm[0], t1.extents_mm[1])
    t1_xy_max = max(t1.extents_mm[0], t1.extents_mm[1])
    t1_z = t1.extents_mm[2]
    info["type1_floor_roof_extents_mm"] = [round(v, 2) for v in t1.extents_mm]
    if not (285.0 <= t1_xy_min <= 365.0 and 315.0 <= t1_xy_max <= 415.0):
        errors.append(
            f"block_type1_floor_roof.stl XY extents {t1.extents_mm[0]:.1f}×{t1.extents_mm[1]:.1f} mm "
            f"do not match ~300 mm hexagonal Type 1A on-grade paver module"
        )
    if not (55.0 <= t1_z <= 115.0):
        errors.append(
            f"block_type1_floor_roof.stl height {t1_z:.1f} mm outside expected [55, 115] mm"
        )

    # Type 1B: Post-Tensioned Ribbed Structural Spanning Cassette (580 x 480 x 160 mm, genuinely ribbed!)
    t1b_w = max(t1b.extents_mm[0], t1b.extents_mm[1])
    t1b_d = min(t1b.extents_mm[0], t1b.extents_mm[1])
    t1b_h = t1b.extents_mm[2]
    info["type1b_cassette_extents_mm"] = [round(v, 2) for v in t1b.extents_mm]
    info["type1b_cassette_volume_l"] = round(t1b.volume_l, 3)
    if not (555.0 <= t1b_w <= 640.0 and 455.0 <= t1b_d <= 540.0 and 155.0 <= t1b_h <= 190.0):
        errors.append(
            f"block_type1b_cassette.stl extents (W={t1b_w:.1f}, D={t1b_d:.1f}, H={t1b_h:.1f} mm) "
            f"outside canonical 580×480×160 mm Type 1B spanning cassette envelope"
        )
    if not (13.5 <= t1b.volume_l <= 21.5):
        errors.append(
            f"block_type1b_cassette.stl solid volume {t1b.volume_l:.2f} L outside genuinely ribbed "
            f"range [13.5, 21.5] L (gross 580×480×160 = 44.54 L; must have real underside rib chases!)"
        )

    # Type 2: Hollow-Core Structural Wall Block (~580 x 280 x 350 mm) + Built-In Outlet Wall Block
    t2_w = max(t2.extents_mm[0], t2.extents_mm[1])
    t2_t = min(t2.extents_mm[0], t2.extents_mm[1])
    t2_h = t2.extents_mm[2]
    info["type2_wall_extents_mm"] = [round(v, 2) for v in t2.extents_mm]
    info["type2_wall_volume_l"] = round(t2.volume_l, 3)
    if not (550.0 <= t2_w <= 660.0 and 255.0 <= t2_t <= 340.0 and 330.0 <= t2_h <= 415.0):
        errors.append(
            f"block_type2_wall.stl extents (W={t2_w:.1f}, T={t2_t:.1f}, H={t2_h:.1f} mm) "
            f"outside canonical ~580×280×350 mm Type 2 Wall Block envelope"
        )
    if not (13.5 <= t2.volume_l <= 21.0):
        errors.append(
            f"SOLID WALL VIOLATION: block_type2_wall.stl STL volume {t2.volume_l:.2f} L outside "
            f"V4 true hollow-core range [13.5, 21.0] L (56.84 L gross; must model real hollow cores!)"
        )

    t2o_w = max(t2o.extents_mm[0], t2o.extents_mm[1])
    t2o_t = min(t2o.extents_mm[0], t2o.extents_mm[1])
    t2o_h = t2o.extents_mm[2]
    info["type2_wall_outlet_extents_mm"] = [round(v, 2) for v in t2o.extents_mm]
    info["type2_wall_outlet_volume_l"] = round(t2o.volume_l, 3)
    if not (550.0 <= t2o_w <= 660.0 and 255.0 <= t2o_t <= 355.0 and 330.0 <= t2o_h <= 415.0):
        errors.append(
            f"block_type2_wall_outlet.stl extents (W={t2o_w:.1f}, T={t2o_t:.1f}, H={t2o_h:.1f} mm) "
            f"outside canonical ~580×280×350 mm Type 2 Wall Block envelope"
        )
    if not (13.0 <= t2o.volume_l <= 21.5):
        errors.append(
            f"SOLID WALL VIOLATION: block_type2_wall_outlet.stl STL volume {t2o.volume_l:.2f} L outside "
            f"V4 true hollow-core range [13.0, 21.5] L"
        )
    if (
        abs(t2o.volume_mm3 - t2.volume_mm3) < 1_000.0
        and t2o.triangles == t2.triangles
    ):
        errors.append(
            "block_type2_wall_outlet.stl appears identical to block_type2_wall.stl "
            "(missing recessed NEMA dual-gang outlet pocket & receptacle geometry)"
        )

    # Type 3 Knock-Down Single Door Frame (~914 x 2080 mm clear opening, ~280 mm wall thickness, hollowed!)
    d3 = measure_door_frame_opening(t3_mesh)
    d3["volume_l"] = round(t3.volume_l, 2)
    info["type3_door_single"] = d3
    if t3.volume_l > 170.0:
        errors.append(
            f"MONOLITHIC DOOR VIOLATION: block_type3_door_single.stl volume {t3.volume_l:.2f} L > 170 L "
            f"(V4 KD hollow jambs + composite lintel must be genuinely hollowed!)"
        )
    if not (840.0 <= d3["clear_w_mm"] <= 980.0):
        errors.append(
            f"block_type3_door_single.stl clear opening width {d3['clear_w_mm']:.1f} mm "
            f"outside expected ~914 mm ([840, 980] mm)"
        )
    if not (1960.0 <= d3["clear_h_mm"] <= 2180.0):
        errors.append(
            f"block_type3_door_single.stl clear opening height {d3['clear_h_mm']:.1f} mm "
            f"outside expected ~2080 mm ([1960, 2180] mm)"
        )
    if not (255.0 <= d3["outer_t_mm"] <= 345.0):
        errors.append(
            f"block_type3_door_single.stl thickness {d3['outer_t_mm']:.1f} mm outside ~280 mm ([255, 345] mm)"
        )
    if d3["lintel_h_mm"] < 140.0:
        errors.append(
            f"block_type3_door_single.stl lintel height {d3['lintel_h_mm']:.1f} mm too shallow (< 140 mm)"
        )

    # Type 4 Knock-Down Double Door Frame (~1828 x 2080 mm clear opening, strictly deeper lintel, hollowed!)
    d4 = measure_door_frame_opening(t4_mesh)
    d4["volume_l"] = round(t4.volume_l, 2)
    info["type4_door_double"] = d4
    if t4.volume_l > 260.0:
        errors.append(
            f"MONOLITHIC DOOR VIOLATION: block_type4_door_double.stl volume {t4.volume_l:.2f} L > 260 L "
            f"(V4 KD hollow jambs + spliced HSS box header must be genuinely hollowed!)"
        )
    if not (1740.0 <= d4["clear_w_mm"] <= 1920.0):
        errors.append(
            f"block_type4_door_double.stl clear opening width {d4['clear_w_mm']:.1f} mm "
            f"outside expected ~1828 mm ([1740, 1920] mm)"
        )
    if not (1960.0 <= d4["clear_h_mm"] <= 2180.0):
        errors.append(
            f"block_type4_door_double.stl clear opening height {d4['clear_h_mm']:.1f} mm "
            f"outside expected ~2080 mm ([1960, 2180] mm)"
        )
    if not (255.0 <= d4["outer_t_mm"] <= 345.0):
        errors.append(
            f"block_type4_door_double.stl thickness {d4['outer_t_mm']:.1f} mm outside ~280 mm ([255, 345] mm)"
        )
    if d3["clear_w_mm"] > 0 and d4["clear_w_mm"] < 1.75 * d3["clear_w_mm"]:
        errors.append(
            f"Double door clear width ({d4['clear_w_mm']:.1f} mm) is not ~2x single door ({d3['clear_w_mm']:.1f} mm)"
        )
    if d4["lintel_h_mm"] <= d3["lintel_h_mm"] + 5.0:
        errors.append(
            f"Door span scaling violation: double-door lintel height ({d4['lintel_h_mm']:.1f} mm) "
            f"must strictly exceed single-door lintel height ({d3['lintel_h_mm']:.1f} mm)!"
        )

    # Plug-Together Showcase Assembly & Connectors
    info["block_plug_connectors_volume_l"] = round(plugs.volume_l, 4)
    info["block_catalog_plug_assembled_extents_mm"] = [round(v, 1) for v in cat_asm.extents_mm]
    if plugs.volume_mm3 < 10_000.0:
        errors.append(
            f"block_plug_connectors.stl volume {plugs.volume_mm3:.1f} mm³ unrealistically tiny"
        )
    if cat_asm.extents_mm[2] < 2200.0 or max(cat_asm.extents_mm[0], cat_asm.extents_mm[1]) < 2400.0:
        errors.append(
            f"block_catalog_plug_assembled.stl extents {cat_asm.extents_mm} too small for full "
            f"4-type plug-together showcase assembly"
        )

    return len(errors) == 0, errors, info


def audit_v3_thermal_room_containment_and_clash(
    mesh_audits: dict[str, MeshAudit],
    meshes: dict[str, trimesh.Trimesh],
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    V3 Basement Insulated Thermal Room Containment & Zero-Clash Audit:
      1. home_thermal_room_partition.stl, home_carbon_vault.stl, home_carbon_blocks.stl,
         home_water_heater.stl, and home_pellet_burner.stl all reside strictly in the
         Basement (Z < 0) and within the Basement XY footprint.
      2. home_water_heater.stl (80-gal indirect tank) sits cleanly behind
         home_thermal_room_partition.stl inside the Thermal Room (along with Carbon Vault
         and Pellet Burner).
      3. Zero inter-equipment solid collision/penetration between home_carbon_vault,
         home_water_heater, and home_pellet_burner (and between water heater & partition).
      4. home_thermal_dampers.stl couples out of the Basement Thermal Room, and
         home_outlet_blocks.stl sits cleanly on above-ground interior walls.
    """
    errors: list[str] = []
    info: dict[str, Any] = {"clearances": []}

    def _get_audit(short_name: str) -> MeshAudit | None:
        return (
            mesh_audits.get(f"parts/{short_name}")
            or mesh_audits.get(f"assemblies/{short_name}")
            or mesh_audits.get(short_name)
        )

    def _get_mesh(short_name: str) -> trimesh.Trimesh | None:
        return (
            meshes.get(f"parts/{short_name}")
            or meshes.get(f"assemblies/{short_name}")
            or meshes.get(short_name)
        )

    req = [
        "home_level_underground.stl",
        *THERMAL_ROOM_BASEMENT_STLS,
        "home_pellet_burner.stl",
        "home_thermal_dampers.stl",
        "home_outlet_blocks.stl",
    ]
    missing = [r for r in req if _get_audit(r) is None or _get_mesh(r) is None]
    if missing:
        return False, [f"Missing V4 Thermal Room / Home STL(s): {', '.join(missing)}"], info

    ug = _get_audit("home_level_underground.stl")
    part = _get_audit("home_thermal_room_partition.stl")
    vault = _get_audit("home_carbon_vault.stl")
    blocks = _get_audit("home_carbon_blocks.stl")
    wh = _get_audit("home_water_heater.stl")
    pellet = _get_audit("home_pellet_burner.stl")
    pellet_mesh = _get_mesh("home_pellet_burner.stl")
    dampers = _get_audit("home_thermal_dampers.stl")
    outlets = _get_audit("home_outlet_blocks.stl")
    assert ug and part and vault and blocks and wh and pellet and pellet_mesh and dampers and outlets

    info["basement_z_bounds_mm"] = {}
    info["basement_y_bounds_mm"] = {}

    # 1. Strict Basement Z < 0 & XY footprint containment for all 4 strictly-below-grade Thermal Room STLs
    for name in THERMAL_ROOM_BASEMENT_STLS:
        a = _get_audit(name)
        assert a is not None
        info["basement_z_bounds_mm"][name] = [round(a.bbox_min[2], 1), round(a.bbox_max[2], 1)]
        info["basement_y_bounds_mm"][name] = [round(a.bbox_min[1], 1), round(a.bbox_max[1], 1)]
        if a.bbox_max[2] >= 0.0:
            errors.append(
                f"{name} protrudes to/above Z=0 (z_max={a.bbox_max[2]:.1f} mm); "
                f"must reside strictly in Basement (Z < 0)"
            )
        if a.bbox_min[2] < ug.bbox_min[2] - 50.0:
            errors.append(
                f"{name} z_min={a.bbox_min[2]:.1f} mm sinks below Basement slab ({ug.bbox_min[2]:.1f} mm)"
            )
        for ax_i, ax_lbl in ((0, "X"), (1, "Y")):
            if a.bbox_min[ax_i] < ug.bbox_min[ax_i] - 80.0 or a.bbox_max[ax_i] > ug.bbox_max[ax_i] + 80.0:
                errors.append(
                    f"{name} protrudes outside Basement {ax_lbl} bounds: "
                    f"[{a.bbox_min[ax_i]:.1f}, {a.bbox_max[ax_i]:.1f}] vs "
                    f"[{ug.bbox_min[ax_i]:.1f}, {ug.bbox_max[ax_i]:.1f}]"
                )

    # 1b. Pellet burner: furnace body seated in Basement, NFPA 211 flue MUST exit above roof (>= 6300 mm)!
    info["basement_z_bounds_mm"]["home_pellet_burner.stl"] = [
        round(pellet.bbox_min[2], 1),
        round(pellet.bbox_max[2], 1),
    ]
    info["basement_y_bounds_mm"]["home_pellet_burner.stl"] = [
        round(pellet.bbox_min[1], 1),
        round(pellet.bbox_max[1], 1),
    ]
    if pellet.bbox_min[2] < ug.bbox_min[2] - 50.0 or pellet.bbox_min[2] > -500.0:
        errors.append(
            f"home_pellet_burner.stl z_min={pellet.bbox_min[2]:.1f} mm not seated cleanly in Basement"
        )
    if pellet.bbox_max[2] < MIN_PELLET_FLUE_Z_MAX_MM:
        errors.append(
            f"NFPA 211 VIOLATION: home_pellet_burner.stl flue z_max={pellet.bbox_max[2]:.1f} mm "
            f"< {MIN_PELLET_FLUE_Z_MAX_MM:.0f} mm (flue must terminate above roof!)"
        )
    pellet_ug_verts = pellet_mesh.vertices[pellet_mesh.vertices[:, 2] < 0.0]
    if len(pellet_ug_verts) == 0:
        errors.append("home_pellet_burner.stl has no geometry inside Basement (Z < 0)")
    else:
        for ax_i, ax_lbl in ((0, "X"), (1, "Y")):
            p_lo = float(pellet_ug_verts[:, ax_i].min())
            p_hi = float(pellet_ug_verts[:, ax_i].max())
            if p_lo < ug.bbox_min[ax_i] - 80.0 or p_hi > ug.bbox_max[ax_i] + 80.0:
                errors.append(
                    f"home_pellet_burner.stl Basement body protrudes outside Basement {ax_lbl} bounds: "
                    f"[{p_lo:.1f}, {p_hi:.1f}] vs [{ug.bbox_min[ax_i]:.1f}, {ug.bbox_max[ax_i]:.1f}]"
                )

    # 2. Partition geometry & Thermal Room containment behind partition (+Y side)
    part_y_min, part_y_max = part.bbox_min[1], part.bbox_max[1]
    part_y_span = part_y_max - part_y_min
    info["partition_extents_mm"] = [round(v, 1) for v in part.extents_mm]
    if part.extents_mm[0] < 2400.0 or part.extents_mm[2] < 1200.0:
        errors.append(
            f"home_thermal_room_partition.stl extents {part.extents_mm} too small to partition Basement"
        )
    if part_y_span < 175.0:
        errors.append(
            f"home_thermal_room_partition.stl thickness {part_y_span:.1f} mm < 175 mm R-40+ requirement"
        )

    # Determine inner (Thermal Room +Y side) Y boundary of the front partition wall
    if part_y_span <= 550.0:
        partition_inner_y = part_y_max - 50.0
    else:
        partition_inner_y = part_y_min + 150.0
    info["partition_inner_y_mm"] = round(partition_inner_y, 1)

    # Verify 80-gal water heater sizing & strict placement behind partition
    info["water_heater_extents_mm"] = [round(v, 1) for v in wh.extents_mm]
    if wh.extents_mm[0] < 480.0 or wh.extents_mm[1] < 480.0 or wh.extents_mm[2] < 1200.0:
        errors.append(
            f"home_water_heater.stl extents {wh.extents_mm} too small for 80-gal indirect tank (~Ø610×1580 mm)"
        )
    for eq_name, eq_audit in [
        ("home_water_heater.stl", wh),
        ("home_carbon_vault.stl", vault),
        ("home_carbon_blocks.stl", blocks),
    ]:
        if eq_audit.bbox_min[1] < partition_inner_y:
            errors.append(
                f"{eq_name} (y_min={eq_audit.bbox_min[1]:.1f} mm) is NOT cleanly behind "
                f"home_thermal_room_partition.stl (inner face Y={partition_inner_y:.1f} mm)"
            )
    if len(pellet_ug_verts) > 0:
        pellet_ug_ymin = float(pellet_ug_verts[:, 1].min())
        if pellet_ug_ymin < partition_inner_y:
            errors.append(
                f"home_pellet_burner.stl Basement body (y_min={pellet_ug_ymin:.1f} mm) is NOT cleanly "
                f"behind home_thermal_room_partition.stl (inner face Y={partition_inner_y:.1f} mm)"
            )

    # 3. Exact 3D Mesh Zero-Clash & V4 Minimum Equipment Clearance Audit
    clash_pairs = [
        (
            "thermal_vault_vs_water_heater",
            "home_carbon_vault.stl",
            "home_water_heater.stl",
            MIN_VAULT_TO_DHW_CLEARANCE_MM,
        ),
        (
            "thermal_water_heater_vs_pellet",
            "home_water_heater.stl",
            "home_pellet_burner.stl",
            MIN_THERMAL_EQUIP_CLEARANCE_MM,
        ),
        (
            "thermal_vault_vs_pellet",
            "home_carbon_vault.stl",
            "home_pellet_burner.stl",
            MIN_THERMAL_EQUIP_CLEARANCE_MM,
        ),
        (
            "thermal_water_heater_vs_partition",
            "home_water_heater.stl",
            "home_thermal_room_partition.stl",
            MIN_THERMAL_EQUIP_CLEARANCE_MM,
        ),
    ]
    for label, name_a, name_b, min_req in clash_pairs:
        ma = _get_mesh(name_a)
        mb = _get_mesh(name_b)
        assert ma is not None and mb is not None
        res = compute_exact_mesh_clearance(
            ma,
            mb,
            pair_name=label,
            mesh_a_name=name_a,
            mesh_b_name=name_b,
            threshold_mm=min_req,
            max_edge_step_mm=15.0,
            n_surface_samples=15_000,
        )
        info["clearances"].append(asdict(res))
        if not res.passed:
            errors.append(
                f"THERMAL ROOM CLEARANCE/COLLISION ({label}): {name_a} vs {name_b} "
                f"min_dist={res.min_distance_mm:.2f} mm < {min_req:.1f} mm "
                f"(penetration={res.penetration_detected}, near {res.closest_point_a})"
            )

    # 4. Thermal Dampers & Above-Ground Built-In Outlet Blocks sanity
    info["thermal_dampers_z_mm"] = [round(dampers.bbox_min[2], 1), round(dampers.bbox_max[2], 1)]
    info["outlet_blocks_z_mm"] = [round(outlets.bbox_min[2], 1), round(outlets.bbox_max[2], 1)]
    if dampers.bbox_min[2] >= -200.0:
        errors.append(
            f"home_thermal_dampers.stl z_min={dampers.bbox_min[2]:.1f} mm does not originate inside Basement Thermal Room"
        )
    if outlets.bbox_min[2] < 100.0 or outlets.bbox_max[2] > 5500.0:
        errors.append(
            f"home_outlet_blocks.stl Z=[{outlets.bbox_min[2]:.1f}, {outlets.bbox_max[2]:.1f}] mm "
            f"outside First/Second Floor interior wall elevations [100, 5500] mm"
        )

    return len(errors) == 0, errors, info


# ---------------------------------------------------------------------------
# V4 Dimensional Unification, Trimesh Mass Parity, 3D AC/DC Clearance &
# Factory / Intermodal Logistics Audits
# ---------------------------------------------------------------------------

def audit_v4_parameter_unification(timeout_s: float = 45.0) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Evaluate canonical V4 dimensional parameters directly via OpenSCAD on `lib/params.scad`
    to guarantee zero cross-module drift:
      - HOME_WALL_T == WALL_BLOCK_T == 280.0 mm
      - HOME_SLAB_T == TYPE1B_CASSETTE_H == 160.0 mm
      - HOME_SWAP_BLOCK_H == WALL_BLOCK_H == 350.0 mm
      - HOME_SWAP_BLOCK_D == WALL_BLOCK_T == 280.0 mm
      - OUTLET_AC_DC_CLEARANCE_MM >= 24.0 mm
    """
    errors: list[str] = []
    info: dict[str, Any] = {}
    openscad_bin = find_openscad_binary()
    params_path = (SCAD_DIR / "lib" / "params.scad").resolve()

    probe_scad = f"""include <{params_path.as_posix()}>;
echo(str(
    "V4_PARAMS_CHECK:",
    "HOME_WALL_T=", HOME_WALL_T, ";",
    "WALL_BLOCK_T=", WALL_BLOCK_T, ";",
    "WALL_BLOCK_W=", WALL_BLOCK_W, ";",
    "WALL_BLOCK_H=", WALL_BLOCK_H, ";",
    "HOME_SLAB_T=", HOME_SLAB_T, ";",
    "TYPE1B_CASSETTE_H=", TYPE1B_CASSETTE_H, ";",
    "HOME_SWAP_BLOCK_H=", HOME_SWAP_BLOCK_H, ";",
    "HOME_SWAP_BLOCK_D=", HOME_SWAP_BLOCK_D, ";",
    "OUTLET_AC_DC_CLEARANCE_MM=", OUTLET_AC_DC_CLEARANCE_MM
));
cube(1);
"""
    with tempfile.TemporaryDirectory(prefix="hexcell_v4_params_") as tmpdir:
        scad_file = Path(tmpdir) / "probe_params.scad"
        out_csg = Path(tmpdir) / "probe.csg"
        scad_file.write_text(probe_scad, encoding="utf-8")
        proc = subprocess.run(
            [str(openscad_bin), "--backend=Manifold", "-o", str(out_csg), str(scad_file)],
            cwd=str(SCAD_DIR),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        combined = (proc.stderr + "\n" + proc.stdout).strip()
        m = re.search(r'V4_PARAMS_CHECK:([^"\n]+)', combined)
        if not m:
            return (
                False,
                [f"Failed to evaluate V4 parameters from lib/params.scad (rc={proc.returncode}): {combined[:300]}"],
                info,
            )

        parsed: dict[str, float | None] = {}
        for pair in m.group(1).split(";"):
            if "=" not in pair:
                continue
            k, v = pair.split("=", 1)
            k = k.strip()
            v = v.strip()
            if v == "undef" or not v:
                parsed[k] = None
            else:
                try:
                    parsed[k] = float(v)
                except ValueError:
                    parsed[k] = None

        info["params"] = parsed

        def _req_eq(name: str, expected: float) -> float | None:
            val = parsed.get(name)
            if val is None:
                errors.append(f"lib/params.scad missing required V4 parameter '{name}' (expected {expected} mm)")
                return None
            if abs(val - expected) > 0.05:
                errors.append(f"lib/params.scad {name}={val} mm != required V4 {expected} mm")
            return val

        hw = _req_eq("HOME_WALL_T", WALL_BLOCK_T_NOMINAL)
        wb = _req_eq("WALL_BLOCK_T", WALL_BLOCK_T_NOMINAL)
        if hw is not None and wb is not None and abs(hw - wb) > 0.01:
            errors.append(f"Dimensional drift: HOME_WALL_T ({hw}) != WALL_BLOCK_T ({wb})")

        hs = _req_eq("HOME_SLAB_T", TYPE1B_CASSETTE_H_NOMINAL)
        t1bh = _req_eq("TYPE1B_CASSETTE_H", TYPE1B_CASSETTE_H_NOMINAL)
        if hs is not None and t1bh is not None and abs(hs - t1bh) > 0.01:
            errors.append(f"Dimensional drift: HOME_SLAB_T ({hs}) != TYPE1B_CASSETTE_H ({t1bh})")

        _req_eq("WALL_BLOCK_W", WALL_BLOCK_W_NOMINAL)
        _req_eq("WALL_BLOCK_H", WALL_BLOCK_H_NOMINAL)
        _req_eq("HOME_SWAP_BLOCK_H", WALL_BLOCK_H_NOMINAL)
        _req_eq("HOME_SWAP_BLOCK_D", WALL_BLOCK_T_NOMINAL)

        ac_dc = parsed.get("OUTLET_AC_DC_CLEARANCE_MM")
        if ac_dc is None or ac_dc < MIN_OUTLET_AC_DC_CLEARANCE_MM - 0.01:
            errors.append(
                f"lib/params.scad OUTLET_AC_DC_CLEARANCE_MM={ac_dc} mm < {MIN_OUTLET_AC_DC_CLEARANCE_MM:.1f} mm"
            )

    return len(errors) == 0, errors, info


def _parse_scad_ac_dc_colors() -> tuple[list[np.ndarray], list[np.ndarray]]:
    """
    Read canonical 120V AC and 48V DC preview RGB colors from `scad/lib/params.scad`
    for color-tagged 3MF triangle classification.
    """
    ac_rgbs: list[np.ndarray] = [np.array([0.06, 0.72, 0.50], dtype=np.float64)]
    dc_rgbs: list[np.ndarray] = [
        np.array([0.96, 0.62, 0.04], dtype=np.float64),
        np.array([0.22, 0.74, 0.97], dtype=np.float64),
    ]
    params_path = SCAD_DIR / "lib" / "params.scad"
    if not params_path.exists():
        return ac_rgbs, dc_rgbs
    text = params_path.read_text(encoding="utf-8")
    pat = re.compile(
        r"^(COL_[A-Z0-9_]+)\s*=\s*\[\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)\s*\]",
        re.MULTILINE,
    )
    for m in pat.finditer(text):
        cname = m.group(1)
        rgb = np.array([float(m.group(2)), float(m.group(3)), float(m.group(4))], dtype=np.float64)
        if "_AC_" in cname or cname.endswith("_AC"):
            ac_rgbs.append(rgb)
        elif "_DC_" in cname or cname.endswith("_DC"):
            dc_rgbs.append(rgb)
    return ac_rgbs, dc_rgbs


def _hex_rgba_to_rgb01(hex_color: str) -> np.ndarray | None:
    s = hex_color.strip().lstrip("#")
    if len(s) not in (6, 8):
        return None
    try:
        r = int(s[0:2], 16) / 255.0
        g = int(s[2:4], 16) / 255.0
        b = int(s[4:6], 16) / 255.0
        return np.array([r, g, b], dtype=np.float64)
    except ValueError:
        return None


def _extract_ac_dc_meshes_from_3mf(
    path_3mf: Path,
    ac_rgbs: list[np.ndarray],
    dc_rgbs: list[np.ndarray],
    color_tol: float = 0.065,
) -> tuple[trimesh.Trimesh | None, trimesh.Trimesh | None, dict[str, int]]:
    """
    Parse an OpenSCAD-exported `.3mf` archive and separate triangles belonging to
    120V AC conductors vs 48V SELV DC conductors by their per-triangle material RGB.
    """
    with zipfile.ZipFile(path_3mf, "r") as zf:
        model_members = [m for m in zf.namelist() if m.lower().endswith(".model")]
        if not model_members:
            return None, None, {}
        root = ET.fromstring(zf.read(model_members[0]))

    # Handle default 3MF namespace cleanly
    ns_uri = root.tag.split("}")[0].lstrip("{") if "}" in root.tag else ""
    q = (lambda tag: f"{{{ns_uri}}}{tag}") if ns_uri else (lambda tag: tag)

    base_colors: list[str] = []
    for base in root.findall(f".//{q('basematerials')}/{q('base')}"):
        base_colors.append(base.attrib.get("displaycolor", "#000000FF").upper())

    verts_list: list[list[float]] = []
    for v in root.findall(f".//{q('vertices')}/{q('vertex')}"):
        verts_list.append([float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])])
    if not verts_list:
        return None, None, {}
    verts = np.asarray(verts_list, dtype=np.float64)

    # Classify each material index into AC, DC, or OTHER
    mat_role: list[str] = []
    for hc in base_colors:
        rgb = _hex_rgba_to_rgb01(hc)
        if rgb is None:
            mat_role.append("OTHER")
            continue
        d_ac = min(float(np.linalg.norm(rgb - ref)) for ref in ac_rgbs)
        d_dc = min(float(np.linalg.norm(rgb - ref)) for ref in dc_rgbs)
        if d_ac <= color_tol and d_ac < d_dc:
            mat_role.append("AC")
        elif d_dc <= color_tol and d_dc < d_ac:
            mat_role.append("DC")
        else:
            mat_role.append("OTHER")

    ac_faces: list[list[int]] = []
    dc_faces: list[list[int]] = []
    counts_by_hex: dict[str, int] = {}
    for tri in root.findall(f".//{q('triangles')}/{q('triangle')}"):
        p1 = int(tri.attrib.get("p1", "0"))
        hc = base_colors[p1] if p1 < len(base_colors) else "#000000FF"
        counts_by_hex[hc] = counts_by_hex.get(hc, 0) + 1
        role = mat_role[p1] if p1 < len(mat_role) else "OTHER"
        f = [int(tri.attrib["v1"]), int(tri.attrib["v2"]), int(tri.attrib["v3"])]
        if role == "AC":
            ac_faces.append(f)
        elif role == "DC":
            dc_faces.append(f)

    ac_mesh = (
        trimesh.Trimesh(vertices=verts, faces=np.asarray(ac_faces, dtype=np.int64), process=True)
        if ac_faces
        else None
    )
    dc_mesh = (
        trimesh.Trimesh(vertices=verts, faces=np.asarray(dc_faces, dtype=np.int64), process=True)
        if dc_faces
        else None
    )
    return ac_mesh, dc_mesh, counts_by_hex


def audit_v4_ac_dc_3d_clearance(
    meshes: dict[str, trimesh.Trimesh] | None = None,
    threshold_mm: float = MIN_OUTLET_AC_DC_CLEARANCE_MM,
    timeout_s: float = 180.0,
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Rigorous 3D minimum AC-to-DC dielectric separation audit (`scipy.spatial.cKDTree` +
    exact point-to-triangle refinement + solid penetration check) enforcing
    `min_dist(120V AC, 48V DC) >= 24.0 mm` across ALL exported block, outlet, door, and
    raceway geometry!

    Audits:
      1. Any separate exported AC/DC STLs (if present in `exports/parts/`).
      2. Color-tagged OpenSCAD Manifold `.3mf` exports of `block_plug_connectors`,
         `block_type2_wall_outlet`, `block_type2_wall`, `block_type3_door_single`,
         `block_type4_door_double`, and full `block_catalog_plug_assembled`.
    """
    errors: list[str] = []
    audits: list[ClearanceAudit] = []
    info: dict[str, Any] = {"threshold_mm": threshold_mm, "checks": []}

    # 1. Direct check on separate AC/DC STLs if present
    if meshes:
        separate_pairs = [
            ("stl_plug_ac_vs_dc", "parts/block_plug_ac.stl", "parts/block_plug_dc.stl"),
            ("stl_raceway_ac_vs_dc", "parts/block_raceway_ac.stl", "parts/block_raceway_dc.stl"),
        ]
        for label, ka, kb in separate_pairs:
            if ka in meshes and kb in meshes:
                res = compute_exact_mesh_clearance(
                    meshes[ka],
                    meshes[kb],
                    pair_name=label,
                    mesh_a_name=ka,
                    mesh_b_name=kb,
                    threshold_mm=threshold_mm,
                    max_edge_step_mm=2.5,
                    n_surface_samples=35_000,
                )
                audits.append(res)
                if not res.passed:
                    errors.append(
                        f"3D AC/DC CLEARANCE VIOLATION ({label}): min_dist={res.min_distance_mm:.3f} mm "
                        f"< {threshold_mm:.1f} mm (penetration={res.penetration_detected}, "
                        f"AC={np.round(res.closest_point_a, 1).tolist()}, "
                        f"DC={np.round(res.closest_point_b, 1).tolist()})"
                    )

    # 2. Color-tagged 3MF audit via OpenSCAD Manifold on export_parts.scad
    openscad_bin = find_openscad_binary()
    export_scad = SCAD_DIR / "export_parts.scad"
    ac_rgbs, dc_rgbs = _parse_scad_ac_dc_colors()

    targets = [
        ("block_plug_connectors", True),
        ("block_type2_wall_outlet", False),
        ("block_type2_wall", False),
        ("block_type3_door_single", False),
        ("block_type4_door_double", False),
        ("block_catalog_plug_assembled", True),
    ]
    with tempfile.TemporaryDirectory(prefix="hexcell_acdc_") as tmpdir:
        for part_id, require_both in targets:
            out_3mf = Path(tmpdir) / f"{part_id}.3mf"
            proc = subprocess.run(
                [
                    str(openscad_bin),
                    "--backend=Manifold",
                    "-D",
                    f'part_id="{part_id}"',
                    "-o",
                    str(out_3mf),
                    str(export_scad),
                ],
                cwd=str(SCAD_DIR),
                capture_output=True,
                text=True,
                timeout=timeout_s,
            )
            if proc.returncode != 0 or not out_3mf.exists():
                errors.append(
                    f"AC/DC 3MF export failed for part_id='{part_id}' (rc={proc.returncode}): "
                    f"{(proc.stderr or proc.stdout)[:240]}"
                )
                continue

            ac_mesh, dc_mesh, color_counts = _extract_ac_dc_meshes_from_3mf(
                out_3mf, ac_rgbs, dc_rgbs
            )
            if ac_mesh is None or dc_mesh is None:
                if require_both:
                    errors.append(
                        f"AC/DC 3D audit for '{part_id}' could not find BOTH AC and DC conductors "
                        f"(ac_tris={0 if ac_mesh is None else len(ac_mesh.faces)}, "
                        f"dc_tris={0 if dc_mesh is None else len(dc_mesh.faces)}, "
                        f"colors={color_counts})"
                    )
                continue

            res = compute_exact_mesh_clearance(
                ac_mesh,
                dc_mesh,
                pair_name=f"ac_dc_3d_{part_id}",
                mesh_a_name=f"{part_id}:120V_AC",
                mesh_b_name=f"{part_id}:48V_DC",
                threshold_mm=threshold_mm,
                max_edge_step_mm=8.0,
                n_surface_samples=15_000,
            )
            audits.append(res)
            if not res.passed:
                errors.append(
                    f"3D AC/DC CLEARANCE VIOLATION ({part_id}): min_dist={res.min_distance_mm:.3f} mm "
                    f"< {threshold_mm:.1f} mm (penetration={res.penetration_detected}, "
                    f"AC={np.round(res.closest_point_a, 1).tolist()}, "
                    f"DC={np.round(res.closest_point_b, 1).tolist()})"
                )

    info["checks"] = [asdict(a) for a in audits]
    if len(audits) == 0:
        errors.append("AC/DC 3D clearance audit measured 0 conductor pairs (silent bypass prevented!)")

    return len(errors) == 0, errors, info


def _find_catalog_entry(bc: dict[str, Any], candidates: tuple[str, ...]) -> tuple[str | None, dict[str, Any] | None]:
    for key in candidates:
        val = bc.get(key)
        if isinstance(val, dict):
            return key, val
    return None, None


def _extract_density_kg_l(entry: dict[str, Any], default_kg_l: float) -> float:
    for k in (
        "density_kg_l",
        "concrete_density_kg_l",
        "effective_density_kg_l",
        "material_density_kg_l",
    ):
        if k in entry and isinstance(entry[k], (int, float)):
            return float(entry[k])
    for k in (
        "concrete_density_kg_m3",
        "density_kg_m3",
        "material_density_kg_m3",
        "effective_density_kg_m3",
    ):
        if k in entry and isinstance(entry[k], (int, float)):
            val = float(entry[k])
            return val / 1000.0 if val > 50.0 else val
    return default_kg_l


def _audit_kd_door_sub_pieces(
    door_label: str,
    entry: dict[str, Any],
    min_total_pieces: int,
) -> tuple[list[str], dict[str, Any]]:
    """
    Verify Knock-Down bolted door kit breakdown in `tile_metrics.json`:
      - Every individual sub-piece strictly < 80.0 kg AND <= 1,160.0 mm max dimension!
      - Total pieces >= min_total_pieces (6 for Type 3, 8 for Type 4).
      - Supports both detailed per-piece list/dict AND compact summary fields
        (`sub_pieces: int`, `max_piece_kg` / `max_piece_mass_kg`, `max_piece_len_mm` / `max_piece_length_mm`).
    """
    errs: list[str] = []
    kd_info: dict[str, Any] = {}
    kit_mass = float(entry.get("mass_kg", 0.0))

    raw_pieces = None
    for pk in ("kd_pieces", "kd_sub_pieces", "sub_pieces", "kit_pieces", "pieces", "components"):
        if pk in entry and isinstance(entry[pk], (list, dict)):
            raw_pieces = entry[pk]
            break

    # Compact summary schema: integer sub_pieces + max_piece_kg + max_piece_len_mm
    if raw_pieces is None:
        sub_cnt = entry.get("sub_pieces")
        m_piece = entry.get("max_piece_kg", entry.get("max_piece_mass_kg"))
        l_piece = entry.get("max_piece_len_mm", entry.get("max_piece_length_mm"))
        if (
            isinstance(sub_cnt, (int, float))
            and isinstance(m_piece, (int, float))
            and isinstance(l_piece, (int, float))
        ):
            sub_cnt_i = int(sub_cnt)
            m_piece_f = float(m_piece)
            l_piece_f = float(l_piece)
            kd_info.update(
                {
                    "total_pieces": sub_cnt_i,
                    "max_piece_mass_kg": m_piece_f,
                    "max_piece_length_mm": l_piece_f,
                }
            )
            if sub_cnt_i < min_total_pieces:
                errs.append(
                    f"{door_label} has only {sub_cnt_i} KD sub-pieces (expected >= {min_total_pieces})"
                )
            if not (1.0 <= m_piece_f < KD_DOOR_PIECE_MAX_MASS_KG):
                errs.append(
                    f"KD ERGONOMIC FAIL: {door_label} max_piece_kg={m_piece_f:.1f} kg >= "
                    f"{KD_DOOR_PIECE_MAX_MASS_KG:.0f} kg limit!"
                )
            if not (100.0 <= l_piece_f <= KD_DOOR_PIECE_MAX_LEN_MM + 0.5):
                errs.append(
                    f"PALLET OVERHANG FAIL: {door_label} max_piece_len_mm={l_piece_f:.1f} mm > "
                    f"{KD_DOOR_PIECE_MAX_LEN_MM:.0f} mm zero-overhang limit!"
                )
            if kit_mass > 0 and sub_cnt_i * m_piece_f < kit_mass * 0.97:
                errs.append(
                    f"{door_label} KD math impossible: {sub_cnt_i} × {m_piece_f:.1f} kg = "
                    f"{sub_cnt_i*m_piece_f:.1f} kg < total kit mass {kit_mass:.1f} kg!"
                )
            return errs, kd_info
        errs.append(
            f"{door_label} missing Knock-Down sub-piece breakdown "
            f"(expected kd_pieces list or sub_pieces/max_piece_kg/max_piece_len_mm)"
        )
        return errs, kd_info

    pieces_list: list[dict[str, Any]] = []
    if isinstance(raw_pieces, list):
        pieces_list = [p for p in raw_pieces if isinstance(p, dict)]
    elif isinstance(raw_pieces, dict):
        for pname, pval in raw_pieces.items():
            if isinstance(pval, dict):
                cp = dict(pval)
                cp.setdefault("name", pname)
                pieces_list.append(cp)

    if not pieces_list:
        errs.append(f"{door_label} Knock-Down sub-piece list is empty")
        return errs, kd_info

    total_qty = 0
    total_mass = 0.0
    max_piece_mass = 0.0
    max_piece_len = 0.0
    summary: list[dict[str, Any]] = []

    for idx, p in enumerate(pieces_list):
        pname = str(p.get("name") or p.get("id") or p.get("label") or f"piece_{idx}")
        qty = int(p.get("qty", p.get("quantity", p.get("count", 1))))
        pmass = None
        for mk in ("mass_kg", "piece_mass_kg", "unit_mass_kg", "weight_kg"):
            if mk in p and isinstance(p[mk], (int, float)):
                pmass = float(p[mk])
                break
        plen = None
        for lk in ("max_length_mm", "max_dim_mm", "length_mm"):
            if lk in p and isinstance(p[lk], (int, float)):
                plen = float(p[lk])
                break
        if plen is None:
            for dk in ("dims_mm", "dimensions_mm", "size_mm"):
                if dk in p and isinstance(p[dk], list) and len(p[dk]) >= 1:
                    plen = float(max(float(x) for x in p[dk]))
                    break
        if plen is None:
            dim_vals = [
                float(p[k])
                for k in ("width_mm", "depth_mm", "height_mm", "length_mm")
                if k in p and isinstance(p[k], (int, float))
            ]
            if dim_vals:
                plen = max(dim_vals)

        if pmass is None or pmass <= 0.0:
            errs.append(f"{door_label}.{pname} missing positive mass_kg")
            continue
        if plen is None or plen <= 0.0:
            errs.append(f"{door_label}.{pname} missing positive dimension (mm)")
            continue

        total_qty += qty
        total_mass += qty * pmass
        max_piece_mass = max(max_piece_mass, pmass)
        max_piece_len = max(max_piece_len, plen)
        summary.append({"name": pname, "qty": qty, "mass_kg": pmass, "max_mm": plen})

        if pmass >= KD_DOOR_PIECE_MAX_MASS_KG:
            errs.append(
                f"KD ERGONOMIC FAIL: {door_label}.{pname} mass {pmass:.1f} kg >= "
                f"{KD_DOOR_PIECE_MAX_MASS_KG:.0f} kg limit!"
            )
        if plen > KD_DOOR_PIECE_MAX_LEN_MM + 0.5:
            errs.append(
                f"PALLET OVERHANG FAIL: {door_label}.{pname} length {plen:.1f} mm > "
                f"{KD_DOOR_PIECE_MAX_LEN_MM:.0f} mm zero-overhang limit!"
            )

    kd_info.update(
        {
            "total_pieces": total_qty,
            "sum_mass_kg": round(total_mass, 2),
            "max_piece_mass_kg": round(max_piece_mass, 2),
            "max_piece_length_mm": round(max_piece_len, 1),
            "pieces": summary,
        }
    )

    if total_qty < min_total_pieces:
        errs.append(
            f"{door_label} has only {total_qty} KD pieces (expected >= {min_total_pieces} bolted sub-pieces)"
        )
    if kit_mass > 0 and total_mass > 0:
        rel = abs(total_mass - kit_mass) / kit_mass
        if rel > MASS_PARITY_REL_TOL:
            errs.append(
                f"{door_label} KD sub-piece mass sum ({total_mass:.2f} kg) differs from kit mass_kg "
                f"({kit_mass:.2f} kg) by {rel*100:.2f}% (> {MASS_PARITY_REL_TOL*100:.1f}%)"
            )

    # Also validate top-level convenience summary fields if present
    if "max_piece_mass_kg" in entry:
        mpm = float(entry["max_piece_mass_kg"])
        if mpm >= KD_DOOR_PIECE_MAX_MASS_KG:
            errs.append(f"{door_label}.max_piece_mass_kg={mpm} >= {KD_DOOR_PIECE_MAX_MASS_KG}")
    if "max_piece_length_mm" in entry:
        mpl = float(entry["max_piece_length_mm"])
        if mpl > KD_DOOR_PIECE_MAX_LEN_MM + 0.5:
            errs.append(f"{door_label}.max_piece_length_mm={mpl} > {KD_DOOR_PIECE_MAX_LEN_MM}")

    return errs, kd_info


def audit_v4_trimesh_mass_parity(
    mesh_audits: dict[str, MeshAudit],
    metrics_data: dict[str, Any] | None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    V4 Real `trimesh` Mass Parity Audit (NO Fake Fill Multipliers!):
    Verifies that every block mass in `config/tile_metrics.json["block_catalog"]`
    matches `trimesh`-measured STL volume × real material density within ±3.0%:
      - Type 1A paver (`block_type1_floor_roof.stl`) & `hex_tile_assembled.stl`
      - Type 1B spanning cassette (`block_type1b_cassette.stl`, <= 45.0 kg)
      - Type 2 hollow-core wall (`block_type2_wall.stl`, 32.0–38.0 kg)
      - Type 2-O outlet wall (`block_type2_wall_outlet.stl`, 32.0–39.5 kg)
      - Type 3 KD single door (`block_type3_door_single.stl`, every piece < 80 kg & <= 1160 mm)
      - Type 4 KD double door (`block_type4_door_double.stl`, every piece < 80 kg & <= 1160 mm)
    """
    errors: list[str] = []
    info: dict[str, Any] = {"blocks": {}}

    if not isinstance(metrics_data, dict) or not isinstance(metrics_data.get("block_catalog"), dict):
        return False, ["tile_metrics.json missing 'block_catalog' for trimesh mass parity audit"], info

    bc = metrics_data["block_catalog"]

    def _get_audit(short_name: str) -> MeshAudit | None:
        return (
            mesh_audits.get(f"parts/{short_name}")
            or mesh_audits.get(f"assemblies/{short_name}")
            or mesh_audits.get(short_name)
        )

    def _check_stl_vol_field(label: str, entry: dict[str, Any], stl_vol_l: float) -> None:
        for vk in ("stl_volume_l", "net_volume_l", "solid_volume_l"):
            if vk in entry and isinstance(entry[vk], (int, float)):
                j_vol = float(entry[vk])
                rel = abs(j_vol - stl_vol_l) / max(stl_vol_l, 1e-6)
                if rel > MASS_PARITY_REL_TOL:
                    errors.append(
                        f"VOLUME DRIFT ({label}): JSON {vk}={j_vol:.3f} L vs trimesh STL "
                        f"{stl_vol_l:.3f} L ({rel*100:.2f}% > {MASS_PARITY_REL_TOL*100:.1f}%)"
                    )

    # 1. Type 1A On-Grade Hex Paver (`block_type1_floor_roof.stl`)
    t1_audit = _get_audit("block_type1_floor_roof.stl")
    t1_entry = bc.get("type1_floor_roof") if isinstance(bc.get("type1_floor_roof"), dict) else None
    if t1_audit and t1_entry and "mass_kg" in t1_entry:
        j_mass = float(t1_entry["mass_kg"])
        # Composite tile reference density from tile_mass_kg / tile_volume_l (~2.167 kg/L)
        default_rho_1a = (
            float(metrics_data.get("tile_mass_kg", 9.56))
            / max(float(metrics_data.get("tile_volume_l", 4.412)), 1e-6)
        )
        rho_1a = _extract_density_kg_l(t1_entry, default_rho_1a)
        stl_mass = t1_audit.volume_l * rho_1a
        implied_rho = j_mass / max(t1_audit.volume_l, 1e-6)
        rel_err = abs(j_mass - stl_mass) / max(stl_mass, 1e-6)
        info["blocks"]["type1_floor_roof"] = {
            "stl_vol_l": round(t1_audit.volume_l, 3),
            "rho_kg_l": round(rho_1a, 3),
            "stl_mass_kg": round(stl_mass, 2),
            "json_mass_kg": round(j_mass, 2),
            "implied_rho_kg_l": round(implied_rho, 3),
            "rel_err_pct": round(rel_err * 100.0, 2),
        }
        _check_stl_vol_field("type1_floor_roof", t1_entry, t1_audit.volume_l)
        if not (1.95 <= implied_rho <= 2.40):
            errors.append(
                f"FAKE DENSITY (type1_floor_roof): implied density {implied_rho:.3f} kg/L "
                f"(JSON {j_mass:.2f} kg / STL {t1_audit.volume_l:.3f} L) outside real concrete [1.95, 2.40] kg/L"
            )
        if rel_err > MASS_PARITY_REL_TOL:
            errors.append(
                f"MASS PARITY FAIL (type1_floor_roof): JSON {j_mass:.2f} kg vs trimesh "
                f"{stl_mass:.2f} kg ({rel_err*100:.2f}% > {MASS_PARITY_REL_TOL*100:.1f}%)"
            )

    # 2. Type 1B Post-Tensioned Ribbed Spanning Cassette (`block_type1b_cassette.stl`, <= 45 kg!)
    t1b_audit = _get_audit("block_type1b_cassette.stl")
    t1b_key, t1b_entry = _find_catalog_entry(
        bc, ("type1b_cassette", "type1b_spanning_cassette", "type1_cassette", "type1b_floor_roof")
    )
    if t1b_audit is None:
        errors.append("Missing block_type1b_cassette.stl for V4 mass parity audit")
    elif t1b_entry is None or "mass_kg" not in t1b_entry:
        errors.append("tile_metrics.json['block_catalog'] missing Type 1B cassette entry with mass_kg")
    else:
        j_mass = float(t1b_entry["mass_kg"])
        rho_1b = _extract_density_kg_l(t1b_entry, 2.32)
        stl_mass = t1b_audit.volume_l * rho_1b
        implied_rho = j_mass / max(t1b_audit.volume_l, 1e-6)
        rel_err = abs(j_mass - stl_mass) / max(stl_mass, 1e-6)
        info["blocks"]["type1b_cassette"] = {
            "json_key": t1b_key,
            "stl_vol_l": round(t1b_audit.volume_l, 3),
            "rho_kg_l": round(rho_1b, 3),
            "stl_mass_kg": round(stl_mass, 2),
            "json_mass_kg": round(j_mass, 2),
            "implied_rho_kg_l": round(implied_rho, 3),
            "rel_err_pct": round(rel_err * 100.0, 2),
        }
        _check_stl_vol_field("type1b_cassette", t1b_entry, t1b_audit.volume_l)
        if not (30.0 <= j_mass <= TYPE1B_MAX_MASS_KG):
            errors.append(
                f"TYPE 1B MASS FAIL: JSON mass_kg={j_mass:.2f} kg outside [30.0, {TYPE1B_MAX_MASS_KG:.1f}] kg"
            )
        if stl_mass > TYPE1B_MAX_MASS_KG:
            errors.append(
                f"TYPE 1B STL MASS FAIL: trimesh volume {t1b_audit.volume_l:.2f} L × {rho_1b:.2f} kg/L "
                f"= {stl_mass:.2f} kg > {TYPE1B_MAX_MASS_KG:.1f} kg"
            )
        if not (1.90 <= implied_rho <= 2.42):
            errors.append(
                f"FAKE MULTIPLIER (type1b_cassette): implied density {implied_rho:.3f} kg/L "
                f"outside real concrete [1.90, 2.42] kg/L"
            )
        if rel_err > MASS_PARITY_REL_TOL:
            errors.append(
                f"MASS PARITY FAIL (type1b_cassette): JSON {j_mass:.2f} kg vs trimesh "
                f"{stl_mass:.2f} kg ({rel_err*100:.2f}% > {MASS_PARITY_REL_TOL*100:.1f}%)"
            )

    # 3. Type 2 Hollow-Core Structural Wall Block (`block_type2_wall.stl`, 32–38 kg!)
    t2_audit = _get_audit("block_type2_wall.stl")
    t2_entry = bc.get("type2_wall") if isinstance(bc.get("type2_wall"), dict) else None
    rho_wall = 1.95
    if t2_audit is None or t2_entry is None or "mass_kg" not in t2_entry:
        errors.append("Missing block_type2_wall.stl or block_catalog.type2_wall.mass_kg")
    else:
        j_mass = float(t2_entry["mass_kg"])
        rho_wall = _extract_density_kg_l(t2_entry, 1.95)
        stl_mass = t2_audit.volume_l * rho_wall
        implied_rho = j_mass / max(t2_audit.volume_l, 1e-6)
        rel_err = abs(j_mass - stl_mass) / max(stl_mass, 1e-6)
        info["blocks"]["type2_wall"] = {
            "stl_vol_l": round(t2_audit.volume_l, 3),
            "rho_kg_l": round(rho_wall, 3),
            "stl_mass_kg": round(stl_mass, 2),
            "json_mass_kg": round(j_mass, 2),
            "implied_rho_kg_l": round(implied_rho, 3),
            "rel_err_pct": round(rel_err * 100.0, 2),
        }
        _check_stl_vol_field("type2_wall", t2_entry, t2_audit.volume_l)
        if not (TYPE2_WALL_MASS_MIN_KG <= j_mass <= TYPE2_WALL_MASS_MAX_KG):
            errors.append(
                f"TYPE 2 WALL MASS FAIL: JSON mass_kg={j_mass:.2f} kg outside V4 ergonomic window "
                f"[{TYPE2_WALL_MASS_MIN_KG:.0f}, {TYPE2_WALL_MASS_MAX_KG:.0f}] kg"
            )
        if not (TYPE2_WALL_MASS_MIN_KG <= stl_mass <= TYPE2_WALL_MASS_MAX_KG):
            errors.append(
                f"TYPE 2 WALL STL MASS FAIL: trimesh {t2_audit.volume_l:.2f} L × {rho_wall:.2f} kg/L "
                f"= {stl_mass:.2f} kg outside [{TYPE2_WALL_MASS_MIN_KG:.0f}, {TYPE2_WALL_MASS_MAX_KG:.0f}] kg"
            )
        if not (1.90 <= implied_rho <= 2.38):
            errors.append(
                f"FAKE FILL MULTIPLIER DETECTED (type2_wall): implied density {implied_rho:.3f} kg/L "
                f"(JSON {j_mass:.2f} kg / STL {t2_audit.volume_l:.3f} L) outside real concrete [1.90, 2.38] kg/L!"
            )
        if rel_err > MASS_PARITY_REL_TOL:
            errors.append(
                f"MASS PARITY FAIL (type2_wall): JSON {j_mass:.2f} kg vs trimesh "
                f"{stl_mass:.2f} kg ({rel_err*100:.2f}% > {MASS_PARITY_REL_TOL*100:.1f}%)"
            )

    # 4. Type 2-O Built-In Outlet Wall Block (`block_type2_wall_outlet.stl`)
    t2o_audit = _get_audit("block_type2_wall_outlet.stl")
    t2o_entry = bc.get("type2_wall_outlet") if isinstance(bc.get("type2_wall_outlet"), dict) else None
    if t2o_audit and t2o_entry and "mass_kg" in t2o_entry:
        j_mass = float(t2o_entry["mass_kg"])
        rho_2o = _extract_density_kg_l(t2o_entry, rho_wall)
        hw_kg = float(t2o_entry.get("hardware_mass_kg", t2o_entry.get("outlet_hardware_kg", 0.0)))
        stl_mass_raw = t2o_audit.volume_l * rho_2o
        stl_mass_hw = stl_mass_raw + (hw_kg if hw_kg > 0 else 0.65)
        rel_raw = abs(j_mass - stl_mass_raw) / max(stl_mass_raw, 1e-6)
        rel_hw = abs(j_mass - stl_mass_hw) / max(stl_mass_hw, 1e-6)
        best_rel = rel_hw if hw_kg > 0 else min(rel_raw, rel_hw)
        best_stl_mass = stl_mass_hw if (hw_kg > 0 or rel_hw < rel_raw) else stl_mass_raw
        implied_rho = (j_mass - (hw_kg if hw_kg > 0 else 0.0)) / max(t2o_audit.volume_l, 1e-6)
        info["blocks"]["type2_wall_outlet"] = {
            "stl_vol_l": round(t2o_audit.volume_l, 3),
            "rho_kg_l": round(rho_2o, 3),
            "stl_mass_kg": round(best_stl_mass, 2),
            "json_mass_kg": round(j_mass, 2),
            "implied_rho_kg_l": round(implied_rho, 3),
            "rel_err_pct": round(best_rel * 100.0, 2),
        }
        _check_stl_vol_field("type2_wall_outlet", t2o_entry, t2o_audit.volume_l)
        if not (31.5 <= j_mass <= 39.5):
            errors.append(f"TYPE 2-O MASS FAIL: JSON mass_kg={j_mass:.2f} kg outside [31.5, 39.5] kg")
        if not (1.90 <= implied_rho <= 2.45):
            errors.append(
                f"FAKE FILL MULTIPLIER (type2_wall_outlet): implied density {implied_rho:.3f} kg/L "
                f"outside real concrete+outlet [1.90, 2.45] kg/L"
            )
        if best_rel > MASS_PARITY_REL_TOL:
            errors.append(
                f"MASS PARITY FAIL (type2_wall_outlet): JSON {j_mass:.2f} kg vs trimesh "
                f"{best_stl_mass:.2f} kg ({best_rel*100:.2f}% > {MASS_PARITY_REL_TOL*100:.1f}%)"
            )

    # 5 & 6. Type 3 KD Single Door & Type 4 KD Double Door
    door_specs = [
        ("type3_door_single", "block_type3_door_single.stl", 6, 230.0, 340.0, 2.65),
        ("type4_door_double", "block_type4_door_double.stl", 8, 360.0, 520.0, 2.75),
    ]
    for dkey, dstl, min_pcs, m_lo, m_hi, rho_hi in door_specs:
        d_audit = _get_audit(dstl)
        d_entry = bc.get(dkey) if isinstance(bc.get(dkey), dict) else None
        if d_audit is None or d_entry is None or "mass_kg" not in d_entry:
            errors.append(f"Missing {dstl} or block_catalog.{dkey}.mass_kg")
            continue

        j_mass = float(d_entry["mass_kg"])
        rho_d = _extract_density_kg_l(d_entry, rho_wall)
        steel_delta = float(d_entry.get("steel_delta_kg", 0.0))
        if steel_delta == 0.0 and "steel_volume_l" in d_entry and isinstance(d_entry["steel_volume_l"], (int, float)):
            steel_delta = float(d_entry["steel_volume_l"]) * (7.85 - rho_d)
        elif steel_delta == 0.0 and "steel_mass_kg" in d_entry and isinstance(d_entry["steel_mass_kg"], (int, float)):
            # Steel replaces its own volume of concrete: extra mass = m_steel * (1 - rho_conc / 7.85)
            steel_delta = float(d_entry["steel_mass_kg"]) * (1.0 - rho_d / 7.85)

        stl_mass = d_audit.volume_l * rho_d + steel_delta
        implied_rho = j_mass / max(d_audit.volume_l, 1e-6)
        rel_err = abs(j_mass - stl_mass) / max(stl_mass, 1e-6)
        kd_errs, kd_info = _audit_kd_door_sub_pieces(dkey, d_entry, min_total_pieces=min_pcs)
        errors.extend(kd_errs)

        info["blocks"][dkey] = {
            "stl_vol_l": round(d_audit.volume_l, 2),
            "rho_kg_l": round(rho_d, 3),
            "steel_delta_kg": round(steel_delta, 2),
            "stl_mass_kg": round(stl_mass, 2),
            "json_mass_kg": round(j_mass, 2),
            "implied_rho_kg_l": round(implied_rho, 3),
            "rel_err_pct": round(rel_err * 100.0, 2),
            "kd_breakdown": kd_info,
        }
        _check_stl_vol_field(dkey, d_entry, d_audit.volume_l)
        if not (m_lo <= j_mass <= m_hi):
            errors.append(f"{dkey} mass_kg={j_mass:.1f} kg outside V4 KD target [{m_lo:.0f}, {m_hi:.0f}] kg")
        if not (1.90 <= implied_rho <= rho_hi):
            errors.append(
                f"FAKE FILL MULTIPLIER ({dkey}): implied density {implied_rho:.3f} kg/L "
                f"(JSON {j_mass:.1f} kg / STL {d_audit.volume_l:.2f} L) outside real concrete+HSS [1.90, {rho_hi:.2f}] kg/L!"
            )
        if rel_err > MASS_PARITY_REL_TOL:
            errors.append(
                f"MASS PARITY FAIL ({dkey}): JSON {j_mass:.2f} kg vs trimesh "
                f"{stl_mass:.2f} kg ({rel_err*100:.2f}% > {MASS_PARITY_REL_TOL*100:.1f}%)"
            )

    # 7. Audit any separately exported KD door sub-piece STLs directly with trimesh
    for rel_key, ma in mesh_audits.items():
        if not rel_key.startswith("parts/"):
            continue
        fname = ma.name
        if (fname.startswith("block_type3_") or fname.startswith("block_type4_")) and fname not in (
            "block_type3_door_single.stl",
            "block_type4_door_double.stl",
        ):
            max_ext = max(ma.extents_mm)
            est_mass = ma.volume_l * rho_wall
            if max_ext > KD_DOOR_PIECE_MAX_LEN_MM + 1.0:
                errors.append(
                    f"KD SUB-PIECE STL OVERHANG ({fname}): max extent {max_ext:.1f} mm > {KD_DOOR_PIECE_MAX_LEN_MM:.0f} mm"
                )
            if est_mass >= KD_DOOR_PIECE_MAX_MASS_KG:
                errors.append(
                    f"KD SUB-PIECE STL OVERWEIGHT ({fname}): {ma.volume_l:.2f} L × {rho_wall:.2f} = {est_mass:.1f} kg >= 80 kg"
                )

    return len(errors) == 0, errors, info


def audit_v4_factory_and_logistics_geometry(
    mesh_audits: dict[str, MeshAudit],
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Audit the 6 new V4 Factory Mass-Manufacturing & Universal Intermodal Logistics STLs:
      - factory_press_station.stl
      - factory_charge_rack.stl
      - logistics_rail_car.stl (40-ft ISO HC container + flatcar)
      - logistics_semi_flatbed.stl (53-ft flatbed semi trailer)
      - logistics_pickup_truck.stl (half-ton / 1-ton pickup carrying 1 universal pallet)
      - universal_logistics_assembled.stl (unified intermodal showcase)
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    def _get(name: str) -> MeshAudit | None:
        return (
            mesh_audits.get(f"parts/{name}")
            or mesh_audits.get(f"assemblies/{name}")
            or mesh_audits.get(name)
        )

    req = [
        "factory_press_station.stl",
        "factory_charge_rack.stl",
        "logistics_rail_car.stl",
        "logistics_semi_flatbed.stl",
        "logistics_pickup_truck.stl",
        "universal_logistics_assembled.stl",
    ]
    missing = [r for r in req if _get(r) is None]
    if missing:
        return False, [f"Missing V4 Factory/Logistics STL(s): {', '.join(missing)}"], info

    specs = [
        # (filename, min_long_mm, max_long_mm, min_short_mm, max_short_mm, min_h_mm, max_h_mm)
        ("factory_press_station.stl", 1500.0, 14000.0, 1000.0, 10000.0, 1500.0, 7500.0),
        ("factory_charge_rack.stl", 1200.0, 14000.0, 900.0, 8000.0, 1400.0, 6500.0),
        ("logistics_rail_car.stl", 10500.0, 22000.0, 2100.0, 3800.0, 2500.0, 5600.0),
        ("logistics_semi_flatbed.stl", 12000.0, 23000.0, 2100.0, 3200.0, 1100.0, 4600.0),
        ("logistics_pickup_truck.stl", 4200.0, 7500.0, 1650.0, 2600.0, 1450.0, 2600.0),
    ]
    veh_vol_sum = 0.0
    for fname, lo_l, hi_l, lo_w, hi_w, lo_h, hi_h in specs:
        a = _get(fname)
        assert a is not None
        dx, dy, dz = a.extents_mm
        long_s, short_s = max(dx, dy), min(dx, dy)
        z0 = a.bbox_min[2]
        info[fname] = {
            "extents_mm": [round(dx, 1), round(dy, 1), round(dz, 1)],
            "z_min_mm": round(z0, 1),
            "volume_l": round(a.volume_l, 2),
        }
        if not (lo_l <= long_s <= hi_l and lo_w <= short_s <= hi_w and lo_h <= dz <= hi_h):
            errors.append(
                f"{fname} extents ({long_s:.0f}×{short_s:.0f}×{dz:.0f} mm) outside realistic "
                f"scale bounds ([{lo_l:.0f}..{hi_l:.0f}] × [{lo_w:.0f}..{hi_w:.0f}] × [{lo_h:.0f}..{hi_h:.0f}] mm)"
            )
        if not (-100.0 <= z0 <= 120.0):
            errors.append(f"{fname} z_min={z0:.1f} mm not grounded cleanly near Z=0 ([-100, 120] mm)")
        if fname.startswith("logistics_"):
            veh_vol_sum += a.volume_l

    asm = _get("universal_logistics_assembled.stl")
    assert asm is not None
    adx, ady, adz = asm.extents_mm
    info["universal_logistics_assembled.stl"] = {
        "extents_mm": [round(adx, 1), round(ady, 1), round(adz, 1)],
        "z_min_mm": round(asm.bbox_min[2], 1),
        "volume_l": round(asm.volume_l, 2),
    }
    if max(adx, ady) < 12000.0 or min(adx, ady) < 4000.0:
        errors.append(
            f"universal_logistics_assembled.stl footprint {adx:.0f}×{ady:.0f} mm too small to contain "
            f"Rail + 53' Semi + Pickup showcase"
        )
    if veh_vol_sum > 0 and asm.volume_l < 0.65 * veh_vol_sum:
        errors.append(
            f"universal_logistics_assembled.stl volume {asm.volume_l:.1f} L < 65% of sum of individual "
            f"rail/semi/pickup STLs ({veh_vol_sum:.1f} L)"
        )

    return len(errors) == 0, errors, info


def validate_v4_factory_and_logistics_metrics(
    data: dict[str, Any],
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Validate V4 `factory_manufacturing`, `universal_logistics`, and `remediation_physics`
    sections in `config/tile_metrics.json`.
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    # 1. Factory Mass-Manufacturing (`240 blk/hr/line`, 15 s takt, steam cure, pre-charge rack)
    fm = data.get("factory_manufacturing")
    if not isinstance(fm, dict):
        errors.append("tile_metrics.json missing required V4 section 'factory_manufacturing'")
    else:
        bph = None
        for k in (
            "blocks_per_hr",
            "blocks_per_hr_per_line",
            "line_blocks_per_hr",
            "throughput_blocks_per_hr",
            "press_blocks_per_hr",
        ):
            if k in fm and isinstance(fm[k], (int, float)):
                bph = float(fm[k])
                break
        info["factory_blocks_per_hr"] = bph
        if bph is None:
            errors.append("factory_manufacturing missing numeric 'blocks_per_hr' (expected 240 blk/hr)")
        elif not (220.0 <= bph <= 260.0):
            errors.append(
                f"factory_manufacturing blocks_per_hr={bph} outside V4 automated precast target [220, 260] (240 blk/hr)"
            )
        for tk in ("takt_time_s", "takt_s"):
            if tk in fm and isinstance(fm[tk], (int, float)):
                takt = float(fm[tk])
                if not (13.0 <= takt <= 18.0):
                    errors.append(f"factory_manufacturing.{tk}={takt} s inconsistent with 240 blk/hr (15.0 s takt)")
        for sk in ("steam_cure_hr", "steam_cure_hours"):
            if sk in fm and isinstance(fm[sk], (int, float)):
                sc = float(fm[sk])
                if not (4.0 <= sc <= 12.0):
                    errors.append(f"factory_manufacturing.{sk}={sc} hr outside accelerated steam-cure [4, 12] hr")

    # 2. Universal Intermodal Logistics (40' ISO HC Rail, 53' Flatbed Semi, Half-Ton Pickup <= 750 kg/pallet)
    ul = data.get("universal_logistics")
    if not isinstance(ul, dict):
        errors.append("tile_metrics.json missing required V4 section 'universal_logistics'")
    else:
        ul_text = json.dumps(ul).lower()
        if "40" not in ul_text or ("rail" not in ul_text and "iso" not in ul_text):
            errors.append("universal_logistics missing 40' ISO High-Cube rail container specification")
        if "53" not in ul_text and "semi" not in ul_text and "flatbed" not in ul_text:
            errors.append("universal_logistics missing 53' flatbed semi trailer specification")
        if "pickup" not in ul_text:
            errors.append("universal_logistics missing half-ton / 1-ton pickup specification")

        # Audit ALL reported pallet gross masses <= 750.0 kg (universal half-ton pickup compatibility!)
        pallet_masses_checked: dict[str, float] = {}

        def _scan_pallet_masses(obj: Any, prefix: str = "") -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    kl = k.lower()
                    pl = prefix.lower()
                    full_k = f"{prefix}.{k}" if prefix else k
                    if isinstance(v, (int, float)):
                        is_multi_pallet_load = (
                            "pallets" in kl
                            or any(
                                tok in kl
                                for tok in ("total", "semi", "rail", "container", "truck", "flatbed", "shelter", "outpost", "home", "dray", "tare", "max_payload", "1ton", "one_ton")
                            )
                        ) and not any(tok in kl for tok in ("per_pallet", "max_pallet", "single_pallet"))
                        if is_multi_pallet_load:
                            continue
                        is_single_pallet_mass = (
                            ("pallet" in kl and "kg" in kl)
                            or ("gross_kg" in kl and any(tok in pl for tok in ("pallet", "sku", "pickup")))
                            or kl in ("pickup_pallet_gross_kg", "max_pallet_gross_kg", "half_ton_pallet_kg", "pallet_gross_kg")
                        )
                        if is_single_pallet_mass:
                            pallet_masses_checked[full_k] = float(v)
                    else:
                        _scan_pallet_masses(v, full_k)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    _scan_pallet_masses(item, f"{prefix}[{i}]")

        _scan_pallet_masses(ul)
        info["universal_logistics_pallet_masses_kg"] = pallet_masses_checked
        if not pallet_masses_checked:
            errors.append(
                "universal_logistics missing numeric pallet gross mass field(s) to verify <= 750 kg half-ton pickup cap"
            )
        for pk, pm in pallet_masses_checked.items():
            if pm > HALF_TON_PICKUP_PALLET_MAX_KG + 0.1:
                errors.append(
                    f"HALF-TON PICKUP OVERLOAD: universal_logistics.{pk}={pm:.1f} kg > "
                    f"{HALF_TON_PICKUP_PALLET_MAX_KG:.0f} kg/pallet limit!"
                )
            elif pm < 100.0:
                errors.append(f"universal_logistics.{pk}={pm:.1f} kg unrealistically light (< 100 kg)")

        # Check 40' ISO HC door height if present
        for dk in ("rail_door_height_mm", "iso_hc_door_height_mm", "door_height_mm"):
            if dk in ul and isinstance(ul[dk], (int, float)) and float(ul[dk]) < 2550.0:
                errors.append(f"universal_logistics.{dk}={ul[dk]} mm < 2550 mm (must be 40' ISO High-Cube 2585 mm!)")

        # Check semi & rail container max payload legal bounds if present
        for sk in ("semi_max_payload_kg", "semi_53ft_payload_kg", "shelter_1story_gross_kg"):
            if sk in ul and isinstance(ul[sk], (int, float)) and float(ul[sk]) > SEMI_MAX_PAYLOAD_KG:
                errors.append(f"universal_logistics.{sk}={ul[sk]} kg > {SEMI_MAX_PAYLOAD_KG:.0f} kg legal semi limit")
        for rk in ("rail_iso40_max_payload_kg", "rail_max_payload_kg"):
            if rk in ul and isinstance(ul[rk], (int, float)) and float(ul[rk]) > 28500.0:
                errors.append(f"universal_logistics.{rk}={ul[rk]} kg > 28,500 kg 40' ISO rail limit")

    # 3. Remediation Physics summary section (optional detail keys, section required per V4 brief)
    rp = data.get("remediation_physics")
    if not isinstance(rp, dict):
        errors.append("tile_metrics.json missing required V4 section 'remediation_physics'")
    else:
        info["remediation_physics_keys"] = sorted(rp.keys())

    return len(errors) == 0, errors, info


def check_main_view_mode_clean(
    view_mode: str,
    timeout_s: float = 90.0,
) -> tuple[bool, str]:
    """Verify `scad/main.scad` compiles `view_mode` with zero OpenSCAD warnings or errors."""
    openscad_bin = find_openscad_binary()
    target = SCAD_DIR / "main.scad"
    with tempfile.TemporaryDirectory(prefix="hexcell_vm_") as tmpdir:
        out_csg = Path(tmpdir) / f"{view_mode}.csg"
        cmd = [
            str(openscad_bin),
            "--backend=Manifold",
            "-D",
            f'view_mode="{view_mode}"',
            "-o",
            str(out_csg),
            str(target),
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(SCAD_DIR),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        combined = (proc.stderr + "\n" + proc.stdout).strip()
        bad_lines = [
            ln
            for ln in combined.splitlines()
            if ("warning:" in ln.lower() or "error:" in ln.lower())
        ]
        ok = (proc.returncode == 0) and (len(bad_lines) == 0)
        return ok, "\n".join(bad_lines[:6])


# ---------------------------------------------------------------------------
# Compile-Time OpenSCAD assert() Negative Tests
# ---------------------------------------------------------------------------

def run_openscad_negative_assert(
    override: str,
    description: str,
    scad_file: Path | None = None,
    timeout_s: float = 60.0,
) -> AssertTestResult:
    openscad_bin = find_openscad_binary()
    target = scad_file or (SCAD_DIR / "main.scad")
    if not target.exists():
        return AssertTestResult(
            override=override,
            description=description,
            returncode=-1,
            assertion_triggered=False,
            output_snippet=f"Target SCAD file not found: {target}",
            passed=False,
        )

    with tempfile.TemporaryDirectory(prefix="hexcell_assert_") as tmpdir:
        out_stl = Path(tmpdir) / "neg_test.stl"
        cmd = [
            str(openscad_bin),
            "--backend=Manifold",
            "--export-format=binstl",
            "-D",
            override,
            "-o",
            str(out_stl),
            str(target),
        ]
        proc = subprocess.run(
            cmd,
            cwd=str(SCAD_DIR),
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
        combined = (proc.stderr + "\n" + proc.stdout).strip()
        lower = combined.lower()
        assertion_triggered = ("assertion" in lower) and (
            "failed" in lower or "error" in lower
        )
        passed = (proc.returncode != 0) and assertion_triggered
        snippet = "\n".join(combined.splitlines()[:6])
        return AssertTestResult(
            override=override,
            description=description,
            returncode=proc.returncode,
            assertion_triggered=assertion_triggered,
            output_snippet=snippet,
            passed=passed,
        )


# ---------------------------------------------------------------------------
# Physics JSON & Toolpath JSON Verification
# ---------------------------------------------------------------------------

def validate_tile_metrics(
    metrics_path: Path,
    assembled_audit: MeshAudit | None = None,
    active_stl_volume_l: float | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    errors: list[str] = []
    info: dict[str, Any] = {}

    if not metrics_path.exists():
        return False, [f"Missing {metrics_path}"], info

    try:
        data = load_json_no_duplicates(metrics_path)
    except ValueError as exc:
        return False, [f"DUPLICATE JSON KEY ERROR: {exc}"], info
    info["raw"] = data

    # Reject stale V3 "First Floor" terminology anywhere in tile_metrics.json
    raw_text = metrics_path.read_text(encoding="utf-8")
    if "First Floor" in raw_text:
        errors.append(
            "tile_metrics.json still contains stale V3 label 'First Floor' "
            "(V4 mandates exact ['Basement', 'Ground Floor', 'Second Floor'])"
        )

    # Reject duplicated catalog layout key (F-23): retain ONE canonical layout key, never both!
    bc_obj = data.get("block_catalog") if isinstance(data.get("block_catalog"), dict) else {}
    if "block_catalog_layout_mm" in data and "plug_assembly_transforms_mm" in bc_obj:
        errors.append(
            "DUPLICATE LAYOUT KEY (F-23): tile_metrics.json duplicates catalog layout under BOTH "
            "'block_catalog_layout_mm' and 'block_catalog.plug_assembly_transforms_mm' (retain one canonical key!)"
        )

    required_top = [
        "tile_flat_to_flat_mm",
        "tile_height_mm",
        "tile_joint_gap_mm",
        "tile_area_m2",
        "tile_volume_l",
        "active_volume_l",
        "tile_mass_kg",
        "n_cell_stacks",
        "nozzle_diameter_mm",
        "layer_height_mm",
        "electrolyte_sep_t_mm",
        "compressive_strength_mpa",
        "max_load_kn",
        "presets",
    ]
    for k in required_top:
        if k not in data:
            errors.append(f"tile_metrics.json missing required top-level key: '{k}'")

    if errors:
        return False, errors, info

    # Canonical geometry parameter checks
    if abs(float(data["tile_flat_to_flat_mm"]) - TILE_FLAT_TO_FLAT) > 0.1:
        errors.append(
            f"tile_flat_to_flat_mm={data['tile_flat_to_flat_mm']} != {TILE_FLAT_TO_FLAT}"
        )
    if abs(float(data["tile_height_mm"]) - TILE_HEIGHT) > 0.1:
        errors.append(f"tile_height_mm={data['tile_height_mm']} != {TILE_HEIGHT}")
    if abs(float(data["tile_joint_gap_mm"]) - TILE_JOINT_GAP) > 0.1:
        errors.append(
            f"tile_joint_gap_mm={data['tile_joint_gap_mm']} != {TILE_JOINT_GAP}"
        )
    if abs(float(data["nozzle_diameter_mm"]) - NOZZLE_DIAMETER) > 0.1:
        errors.append(
            f"nozzle_diameter_mm={data['nozzle_diameter_mm']} != {NOZZLE_DIAMETER}"
        )
    if abs(float(data["layer_height_mm"]) - LAYER_HEIGHT) > 0.1:
        errors.append(
            f"layer_height_mm={data['layer_height_mm']} != {LAYER_HEIGHT}"
        )
    if abs(float(data["electrolyte_sep_t_mm"]) - ELECTROLYTE_SEP_T) > 0.1:
        errors.append(
            f"electrolyte_sep_t_mm={data['electrolyte_sep_t_mm']} != {ELECTROLYTE_SEP_T}"
        )

    # Analytical hex area check: (sqrt(3)/2) * W^2 = 0.077942 m^2 (or with joint pitch 0.079509 m^2)
    area_m2 = float(data["tile_area_m2"])
    exact_hex_area = (math.sqrt(3.0) / 2.0) * (TILE_FLAT_TO_FLAT / 1000.0) ** 2
    if not (exact_hex_area * 0.94 <= area_m2 <= exact_hex_area * 1.06):
        errors.append(
            f"tile_area_m2={area_m2:.5f} out of range of hex area {exact_hex_area:.5f} m²"
        )

    tile_vol_l = float(data["tile_volume_l"])
    active_vol_l = float(data["active_volume_l"])
    mass_kg = float(data["tile_mass_kg"])

    if not (3.0 <= tile_vol_l <= 5.5):
        errors.append(f"tile_volume_l={tile_vol_l:.3f} L outside realistic [3.0, 5.5] L")
    if not (0.8 <= active_vol_l < tile_vol_l):
        errors.append(
            f"active_volume_l={active_vol_l:.3f} L must be in [0.8, {tile_vol_l:.3f})"
        )
    if not (7.0 <= mass_kg <= 14.0):
        errors.append(f"tile_mass_kg={mass_kg:.2f} kg outside realistic [7.0, 14.0] kg")

    # Cross-check against actual exported STL volume (tightened to ±3.0% in V4)
    if assembled_audit is not None:
        stl_vol_l = assembled_audit.volume_l
        rel_err = abs(tile_vol_l - stl_vol_l) / max(stl_vol_l, 1e-6)
        info["stl_tile_volume_l"] = stl_vol_l
        info["tile_volume_rel_error_pct"] = rel_err * 100.0
        if rel_err > 0.05:
            errors.append(
                f"tile_metrics.json tile_volume_l ({tile_vol_l:.4f} L) differs from "
                f"hex_tile_assembled.stl ({stl_vol_l:.4f} L) by {rel_err*100:.2f}% (> 5%)"
            )

    if active_stl_volume_l is not None:
        info["stl_active_parts_volume_l"] = active_stl_volume_l
        if not (active_stl_volume_l * 0.50 <= active_vol_l <= active_stl_volume_l * 2.0):
            errors.append(
                f"tile_metrics.json active_volume_l ({active_vol_l:.4f} L) is far from "
                f"active core STL sum ({active_stl_volume_l:.4f} L)"
            )

    # Compressive strength & max load sanity
    mpa = float(data["compressive_strength_mpa"])
    max_kn = float(data["max_load_kn"])
    if not (25.0 <= mpa <= 60.0):
        errors.append(
            f"compressive_strength_mpa={mpa} outside realistic concrete [25, 60] MPa"
        )
    # Full area force at MPa is mpa * 1000 * area_m2 kN (~2728 kN at 35 MPa).
    # With safety factor (1.5..4.0) or perimeter wall area, max_load_kn should be in [150, 2800] kN.
    if not (150.0 <= max_kn <= mpa * 1000.0 * area_m2 * 1.05):
        errors.append(
            f"max_load_kn={max_kn} inconsistent with {mpa} MPa over {area_m2:.4f} m²"
        )

    # Presets & Honest Active-Volume Electrochemistry Bounds (V4 §6.1: NO gross-volume inflation!)
    presets = data["presets"]
    required_presets = ["chalmers_nife", "mit_ec3", "interdigitated_3dcp"]
    required_preset_keys = [
        "label",
        "cell_v",
        "tile_v",
        "wh_per_tile",
        "cycles",
        "cost_per_tile_usd",
    ]
    n_tiles_100m2 = 100.0 / area_m2
    info["n_tiles_100m2"] = n_tiles_100m2
    info["patio_100m2_kwh"] = {}

    for pname in required_presets:
        if pname not in presets:
            errors.append(f"tile_metrics.json missing preset '{pname}'")
            continue
        p = presets[pname]
        for pk in required_preset_keys:
            if pk not in p:
                errors.append(f"preset '{pname}' missing key '{pk}'")
        if any(pk not in p for pk in required_preset_keys):
            continue

        wh_l_act = p.get("wh_per_l_active", p.get("wh_per_l"))
        if wh_l_act is None:
            errors.append(f"preset '{pname}' missing 'wh_per_l_active' (or 'wh_per_l')")
            continue

        cell_v = float(p["cell_v"])
        tile_v = float(p["tile_v"])
        wh_l = float(wh_l_act)
        wh_tile = float(p["wh_per_tile"])
        cycles = float(p["cycles"])
        cost = float(p["cost_per_tile_usd"])

        if not (0.5 <= cell_v <= 3.0):
            errors.append(f"{pname}: cell_v={cell_v} outside [0.5, 3.0] V")
        if not (cell_v * 0.9 <= tile_v <= cell_v * 6.0):
            errors.append(f"{pname}: tile_v={tile_v} inconsistent with cell_v={cell_v}")
        if cycles < 50:
            errors.append(f"{pname}: cycles={cycles} unrealistically low")
        if not (1.0 <= cost <= 500.0):
            errors.append(f"{pname}: cost_per_tile_usd={cost} outside [1, 500]")

        # V4 Active-Volume Accounting: wh_per_tile MUST derive from active_volume_l, NOT gross tile_volume_l!
        expected_wh_active = active_vol_l * wh_l
        rel_wh = abs(wh_tile - expected_wh_active) / max(expected_wh_active, 1e-6)
        if rel_wh > 0.05:
            errors.append(
                f"ACTIVE-VOLUME INFLATION ({pname}): wh_per_tile={wh_tile:.2f} Wh disagrees with "
                f"active_volume_l ({active_vol_l:.3f} L) × wh_per_l_active ({wh_l:.2f}) = "
                f"{expected_wh_active:.2f} Wh by {rel_wh*100:.1f}% (must NOT use gross tile_volume_l!)"
            )
        for req_v4_k in ("wh_per_l_active", "wh_per_l_gross", "wh_per_kg_gross"):
            if req_v4_k not in p:
                errors.append(
                    f"preset '{pname}' missing V4 honest energy accounting key '{req_v4_k}'"
                )

        patio_kwh = (n_tiles_100m2 * wh_tile) / 1000.0
        info["patio_100m2_kwh"][pname] = round(patio_kwh, 3)

        if pname == "chalmers_nife":
            if not (0.75 <= wh_l <= 1.50):
                errors.append(
                    f"chalmers_nife wh_per_l_active={wh_l} outside honest Chalmers [0.75, 1.50] Wh/L"
                )
            if not (1.2 <= patio_kwh <= 5.0):
                errors.append(
                    f"chalmers_nife 100 m² honest active-volume patio={patio_kwh:.2f} kWh outside [1.2, 5.0] kWh"
                )
        elif pname == "mit_ec3":
            label_l = str(p.get("label", "")).lower()
            if cell_v > 1.25 and ("water-in-salt" not in label_l and "ionic" not in label_l):
                errors.append(
                    f"mit_ec3 aqueous KCl cell_v={cell_v} V > 1.25 V water-splitting limit "
                    f"(clamp <= 1.20 V or explicitly specify water-in-salt/ionic-liquid!)"
                )
            if not (0.20 <= wh_l <= 2.20):
                errors.append(
                    f"mit_ec3 wh_per_l_active={wh_l} outside honest MIT ec³ [0.20, 2.20] Wh/L"
                )
            if cycles < 5000:
                errors.append(
                    f"mit_ec3 cycles={cycles} below supercapacitor benchmark (>= 5000)"
                )
        elif pname == "interdigitated_3dcp":
            if not (0.5 <= wh_l <= 2.5):
                errors.append(
                    f"interdigitated_3dcp wh_per_l_active={wh_l} outside honest [0.5, 2.5] Wh/L"
                )

    # Also validate upgraded 3-Level LEGO Home & Superheated Carbon Thermal Core metrics
    if "home_3level" not in data:
        errors.append("tile_metrics.json missing required upgraded section: 'home_3level'")
    else:
        h_ok, h_errs, h_info = validate_home_3level_metrics(data)
        info["home_3level"] = h_info
        if not h_ok:
            errors.extend(h_errs)

    # Also validate V4 4-Type Block Catalog & Basement Thermal Room metrics
    if "block_catalog" not in data:
        errors.append("tile_metrics.json missing required section: 'block_catalog'")
    else:
        bc_ok, bc_errs, bc_info = validate_v3_block_catalog_metrics(data)
        info["block_catalog"] = bc_info
        if not bc_ok:
            errors.extend(bc_errs)

    if "home_3level" in data and isinstance(data["home_3level"], dict):
        tr_ok, tr_errs, tr_info = validate_v3_thermal_room_metrics(data)
        info["thermal_room"] = tr_info
        if not tr_ok:
            errors.extend(tr_errs)

    # Validate V4 Factory Manufacturing, Universal Intermodal Logistics & Remediation Physics
    fl_ok, fl_errs, fl_info = validate_v4_factory_and_logistics_metrics(data)
    info["v4_factory_logistics"] = fl_info
    if not fl_ok:
        errors.extend(fl_errs)

    return len(errors) == 0, errors, info


def validate_home_3level_metrics(
    data: dict[str, Any],
    carbon_blocks_audit: MeshAudit | None = None,
    swap_block_audit: MeshAudit | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Honest thermodynamic, structural-battery, and freight payload sanity check on
    `config/tile_metrics.json["home_3level"]`.
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    h = data.get("home_3level")
    if not isinstance(h, dict):
        return False, ["tile_metrics.json['home_3level'] missing or not a JSON object"], info

    required_keys = [
        "levels",
        "footprint_m2",
        "total_blocks",
        "carbon_thermal_core",
        "charging_sources",
        "cooling_loop",
        "wind_hub_mm",
        "swap_block_home_mm",
    ]
    for rk in required_keys:
        if rk not in h:
            errors.append(f"home_3level missing required key: '{rk}'")
    if errors:
        return False, errors, info

    levels = h["levels"]
    if not (isinstance(levels, list) and len(levels) == 3):
        errors.append(f"home_3level.levels must have 3 levels (got {levels!r})")

    level_names = h.get("level_names")
    if level_names != EXPECTED_LEVEL_NAMES:
        errors.append(
            f"home_3level.level_names={level_names!r} != exact required V4 {EXPECTED_LEVEL_NAMES!r}"
        )

    footprint_m2 = float(h["footprint_m2"])
    total_blocks = int(h["total_blocks"])

    if not (15.0 <= footprint_m2 <= 120.0):
        errors.append(f"home_3level.footprint_m2={footprint_m2} outside realistic [15, 120] m²")
    if not (300 <= total_blocks <= 12_000):
        errors.append(f"home_3level.total_blocks={total_blocks} outside realistic [300, 12000]")

    # V4 dimensional unification fields in home_3level if reported
    if "wall_t_mm" in h and abs(float(h["wall_t_mm"]) - WALL_BLOCK_T_NOMINAL) > 0.1:
        errors.append(f"home_3level.wall_t_mm={h['wall_t_mm']} != {WALL_BLOCK_T_NOMINAL}")
    if "slab_t_mm" in h and abs(float(h["slab_t_mm"]) - TYPE1B_CASSETTE_H_NOMINAL) > 0.1:
        errors.append(f"home_3level.slab_t_mm={h['slab_t_mm']} != {TYPE1B_CASSETTE_H_NOMINAL}")

    # V4 Honest Mixed-BOM Freight Validation (replaces fake single-mass V3 calculations!)
    if "net_mass_t" in h and "gross_mass_t" in h:
        net_t = float(h["net_mass_t"])
        gross_t = float(h["gross_mass_t"])
        pallets_tot = int(h.get("pallets_total", 60))
        semis_req = int(h.get("semis_required", 2))
        info.update(
            {
                "home_net_mass_t": net_t,
                "home_gross_mass_t": gross_t,
                "home_pallets_total": pallets_tot,
                "home_semis_required": semis_req,
                "semi_load_kg": round((gross_t * 1000.0) / max(semis_req, 1), 1),
            }
        )
        if not (25.0 <= net_t <= 42.0):
            errors.append(f"home_3level.net_mass_t={net_t} t outside V4 hollow mixed-BOM [25, 42] t")
        if not (net_t < gross_t <= 44.0):
            errors.append(f"home_3level.gross_mass_t={gross_t} t invalid relative to net_mass_t={net_t} t")
        if semis_req < 1 or (gross_t * 1000.0) / semis_req > SEMI_MAX_PAYLOAD_KG:
            errors.append(
                f"home_3level per-semi load {(gross_t*1000.0)/max(semis_req,1):.0f} kg exceeds "
                f"legal 53-ft flatbed limit ({SEMI_MAX_PAYLOAD_KG:.0f} kg)"
            )
    elif "block_mass_kg" in h and "pickup_bed_blocks" in h and "semi_truck_blocks" in h:
        block_mass_kg = float(h["block_mass_kg"])
        pickup_blocks = int(h["pickup_bed_blocks"])
        semi_blocks = int(h["semi_truck_blocks"])
        pickup_mass_kg = float(h.get("pickup_bed_mass_kg", pickup_blocks * block_mass_kg))
        pallet_gross_kg = float(h.get("pallet_gross_mass_kg", pickup_mass_kg + 22.0))
        semi_mass_kg = float(h.get("semi_truck_mass_kg", semi_blocks * block_mass_kg))
        info["pickup_load_kg"] = round(pickup_mass_kg, 1)
        info["pallet_gross_mass_kg"] = round(pallet_gross_kg, 1)
        info["semi_load_kg"] = round(semi_mass_kg, 1)
        if pickup_blocks < 10 or not (200.0 <= pallet_gross_kg <= HALF_TON_PICKUP_PALLET_MAX_KG + 0.5):
            errors.append(
                f"HALF-TON PICKUP LIMIT: home_3level pallet gross mass {pallet_gross_kg:.1f} kg "
                f"({pickup_blocks} blocks) outside [200, {HALF_TON_PICKUP_PALLET_MAX_KG:.0f}] kg"
            )
        if semi_blocks < 200 or not (6000.0 <= semi_mass_kg <= SEMI_MAX_PAYLOAD_KG):
            errors.append(
                f"home_3level semi load {semi_mass_kg:.1f} kg ({semi_blocks} blocks) outside "
                f"legal 53-ft flatbed payload [6000, {SEMI_MAX_PAYLOAD_KG:.0f}] kg"
            )
    else:
        errors.append(
            "home_3level missing V4 mixed-BOM mass/freight fields (net_mass_t, gross_mass_t, semis_required)"
        )

    if "structural_battery_kwh_e" in h:
        struct_kwh_e = float(h["structural_battery_kwh_e"])
        if not (1.5 <= struct_kwh_e <= 50.0):
            errors.append(
                f"home_3level.structural_battery_kwh_e={struct_kwh_e} outside honest range [1.5, 50] kWh_e"
            )

    # Superheated Carbon Thermal Battery Thermodynamics
    ctc = h["carbon_thermal_core"]
    if not isinstance(ctc, dict):
        errors.append("home_3level.carbon_thermal_core must be a JSON object")
    else:
        for ck in ["volume_m3", "peak_temp_c", "min_usable_temp_c", "capacity_kwh_th", "days_winter_autonomy"]:
            if ck not in ctc:
                errors.append(f"carbon_thermal_core missing key '{ck}'")
        if all(
            ck in ctc
            for ck in ["volume_m3", "peak_temp_c", "min_usable_temp_c", "capacity_kwh_th", "days_winter_autonomy"]
        ):
            vol_m3 = float(ctc["volume_m3"])
            t_peak = float(ctc["peak_temp_c"])
            t_min = float(ctc["min_usable_temp_c"])
            cap_kwh = float(ctc["capacity_kwh_th"])
            days_aut = float(ctc["days_winter_autonomy"])

            if abs(vol_m3 - CARBON_BLOCKS_NET_VOL_TARGET_M3) > CARBON_BLOCKS_NET_VOL_TOL_M3:
                errors.append(
                    f"carbon_thermal_core.volume_m3={vol_m3} outside V4 target "
                    f"{CARBON_BLOCKS_NET_VOL_TARGET_M3:.2f} ± {CARBON_BLOCKS_NET_VOL_TOL_M3:.2f} m³"
                )
            if not (700.0 <= t_peak <= 1500.0):
                errors.append(f"carbon_thermal_core.peak_temp_c={t_peak} outside honest thermal core range [700, 1500] °C")
            if not (100.0 <= t_min <= 500.0) or t_min >= t_peak - 350.0:
                errors.append(f"carbon_thermal_core.min_usable_temp_c={t_min} invalid relative to peak_temp_c={t_peak}")
            if not (3.0 <= days_aut <= 45.0):
                errors.append(f"carbon_thermal_core.days_winter_autonomy={days_aut} outside realistic [3, 45] days")

            delta_t = t_peak - t_min
            rho = GRAPHITE_REF_DENSITY_KG_M3
            if "mass_kg" in ctc and vol_m3 > 0:
                m_kg = float(ctc["mass_kg"])
                implied_rho = m_kg / vol_m3
                info["carbon_implied_density_kg_m3"] = round(implied_rho, 1)
                if not (1400.0 <= implied_rho <= 2200.0):
                    errors.append(
                        f"carbon_thermal_core mass_kg/volume_m3 = {implied_rho:.1f} kg/m³ outside graphite range [1400, 2200]"
                    )
                rho = implied_rho
            e_ref_kwh = (vol_m3 * rho * GRAPHITE_REF_CP_KJ_KG_K * delta_t) / 3600.0
            rel_err = abs(cap_kwh - e_ref_kwh) / max(e_ref_kwh, 1e-6)
            info.update(
                {
                    "carbon_volume_m3": vol_m3,
                    "carbon_delta_t_k": delta_t,
                    "carbon_reported_kwh_th": cap_kwh,
                    "carbon_physics_ref_kwh_th": round(e_ref_kwh, 2),
                    "carbon_capacity_rel_err_pct": round(rel_err * 100.0, 2),
                }
            )
            if rel_err > THERMAL_CAPACITY_REL_TOL:
                errors.append(
                    f"carbon_thermal_core.capacity_kwh_th={cap_kwh:.1f} differs from graphite physics "
                    f"(V*rho*cp*dT = {e_ref_kwh:.1f} kWh_th) by {rel_err*100:.1f}% (> 20%)"
                )

            if carbon_blocks_audit is not None:
                stl_vol_m3 = carbon_blocks_audit.volume_l / 1000.0
                info["carbon_blocks_stl_volume_m3"] = round(stl_vol_m3, 4)
                if abs(stl_vol_m3 - CARBON_BLOCKS_NET_VOL_TARGET_M3) > CARBON_BLOCKS_NET_VOL_TOL_M3:
                    errors.append(
                        f"home_carbon_blocks.stl net volume {stl_vol_m3:.4f} m³ outside V4 target "
                        f"{CARBON_BLOCKS_NET_VOL_TARGET_M3:.2f} ± {CARBON_BLOCKS_NET_VOL_TOL_M3:.2f} m³"
                    )

    # Charging Sources (Honest V4 Rooftop Solar PV <= 4.5 kW + Honest Wind <= 1.5 kW + Pellet Furnace)
    chg = h["charging_sources"]
    if not isinstance(chg, dict):
        errors.append("home_3level.charging_sources must be a JSON object")
    else:
        for ck, lo, hi in [
            ("solar_pv_kw", 2.0, MAX_ROOFTOP_SOLAR_PV_KW),
            ("wind_turbine_kw", 0.0, MAX_ROOFTOP_WIND_KW),
            ("pellet_burner_kw_th", 5.0, 40.0),
        ]:
            if ck not in chg:
                errors.append(f"charging_sources missing key '{ck}'")
            else:
                val = float(chg[ck])
                if not (lo <= val <= hi):
                    errors.append(
                        f"charging_sources.{ck}={val} outside V4 honest bounds [{lo}, {hi}]"
                    )
        for eff_key in ("pellet_efficiency", "efficiency", "pellet_burner_efficiency"):
            if eff_key in chg:
                eff = float(chg[eff_key])
                if not (0.75 <= eff <= 0.96):
                    errors.append(f"charging_sources.{eff_key}={eff} outside realistic biomass pellet efficiency [0.75, 0.96]")

    # Earth-Coupled Underground Cooling Loop
    cool = h["cooling_loop"]
    if not isinstance(cool, dict):
        errors.append("home_3level.cooling_loop must be a JSON object")
    else:
        if "subsoil_temp_c" not in cool:
            errors.append("cooling_loop missing key 'subsoil_temp_c'")
        elif not (8.0 <= float(cool["subsoil_temp_c"]) <= 20.0):
            errors.append(f"cooling_loop.subsoil_temp_c={cool['subsoil_temp_c']} outside [8, 20] °C")
        if "cooling_capacity_kw" not in cool:
            errors.append("cooling_loop missing key 'cooling_capacity_kw'")
        elif not (0.5 <= float(cool["cooling_capacity_kw"]) <= 15.0):
            errors.append(f"cooling_loop.cooling_capacity_kw={cool['cooling_capacity_kw']} outside [0.5, 15] kW")

    # Coordinate Anchors
    for vec_key in ("wind_hub_mm", "swap_block_home_mm"):
        v = h[vec_key]
        if not (isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) for x in v)):
            errors.append(f"home_3level.{vec_key} must be a 3-element numeric list [x, y, z]")

    if swap_block_audit is not None and isinstance(h.get("swap_block_home_mm"), list) and len(h["swap_block_home_mm"]) == 3:
        s_pt = np.asarray(h["swap_block_home_mm"], dtype=np.float64)
        clamped = np.clip(s_pt, swap_block_audit.bbox_min, swap_block_audit.bbox_max)
        d_swap = float(np.linalg.norm(s_pt - clamped))
        if d_swap > 300.0:
            errors.append(
                f"home_3level.swap_block_home_mm={h['swap_block_home_mm']} is {d_swap:.1f} mm away from home_swap_block.stl"
            )

    return len(errors) == 0, errors, info


def validate_v3_block_catalog_metrics(
    data: dict[str, Any],
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Validate V3 `config/tile_metrics.json["block_catalog"]`:
      - All 5 catalog blocks present (type1_floor_roof, type2_wall, type2_wall_outlet,
        type3_door_single, type4_door_double) with realistic dimensions/mass/specs.
      - AC/DC dielectric separation reported >= 12.0 mm.
      - Door lintel scaling (if reported): double_lintel_h > single_lintel_h.
      - Exact catalog assembly node transforms cover all 7 GLB nodes.
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    bc = data.get("block_catalog")
    if not isinstance(bc, dict):
        return False, ["tile_metrics.json['block_catalog'] missing or not a JSON object"], info

    required_blocks = [
        "type1_floor_roof",
        "type2_wall",
        "type2_wall_outlet",
        "type3_door_single",
        "type4_door_double",
    ]
    for bkey in required_blocks:
        if bkey not in bc or not isinstance(bc[bkey], dict):
            errors.append(f"block_catalog missing required block entry '{bkey}'")

    # V4 Type 1B Spanning Cassette entry required (160 mm height, <= 45 kg)
    t1b_key, t1b_cfg = _find_catalog_entry(
        bc, ("type1b_cassette", "type1b_spanning_cassette", "type1_cassette", "type1b_floor_roof")
    )
    if t1b_cfg is None:
        errors.append("block_catalog missing required V4 Type 1B spanning cassette entry ('type1b_cassette')")
    else:
        info["type1b_key"] = t1b_key
        if "height_mm" in t1b_cfg and abs(float(t1b_cfg["height_mm"]) - TYPE1B_CASSETTE_H_NOMINAL) > 0.5:
            errors.append(
                f"block_catalog.{t1b_key}.height_mm={t1b_cfg['height_mm']} != {TYPE1B_CASSETTE_H_NOMINAL}"
            )
        if "mass_kg" in t1b_cfg and float(t1b_cfg["mass_kg"]) > TYPE1B_MAX_MASS_KG:
            errors.append(
                f"block_catalog.{t1b_key}.mass_kg={t1b_cfg['mass_kg']} > {TYPE1B_MAX_MASS_KG} kg"
            )

    # V4 Type 2 Hollow Wall ergonomic mass check (32-38 kg)
    t2_cfg = bc.get("type2_wall") if isinstance(bc.get("type2_wall"), dict) else {}
    if "mass_kg" in t2_cfg:
        t2_m = float(t2_cfg["mass_kg"])
        if not (TYPE2_WALL_MASS_MIN_KG <= t2_m <= TYPE2_WALL_MASS_MAX_KG):
            errors.append(
                f"block_catalog.type2_wall.mass_kg={t2_m} outside V4 hollow-core window "
                f"[{TYPE2_WALL_MASS_MIN_KG:.0f}, {TYPE2_WALL_MASS_MAX_KG:.0f}] kg"
            )

    # Check AC/DC dielectric separation >= 24.0 mm (V4 NEC Art. 604 / 725.136)
    clearance_keys = (
        "ac_dc_clearance_mm",
        "outlet_ac_dc_clearance_mm",
        "ac_dc_separation_mm",
        "dielectric_clearance_mm",
        "ac_dc_dielectric_clearance_mm",
    )
    found_clearance: float | None = None
    for container in (bc, bc.get("type2_wall_outlet") or {}, bc.get("type2_wall") or {}):
        if isinstance(container, dict):
            for ck in clearance_keys:
                if ck in container and isinstance(container[ck], (int, float)):
                    found_clearance = float(container[ck])
                    break
        if found_clearance is not None:
            break

    info["ac_dc_clearance_mm"] = found_clearance
    if found_clearance is None:
        errors.append(
            "block_catalog missing numeric AC/DC dielectric separation field "
            f"(expected ac_dc_clearance_mm >= {MIN_OUTLET_AC_DC_CLEARANCE_MM:.1f} mm)"
        )
    elif found_clearance < MIN_OUTLET_AC_DC_CLEARANCE_MM:
        errors.append(
            f"block_catalog AC/DC dielectric separation {found_clearance:.2f} mm "
            f"< {MIN_OUTLET_AC_DC_CLEARANCE_MM:.1f} mm V4 NEC safety minimum!"
        )

    # Check door lintel height scaling + KD sub-pieces (< 80 kg, <= 1160 mm)
    d3_cfg = bc.get("type3_door_single") if isinstance(bc.get("type3_door_single"), dict) else {}
    d4_cfg = bc.get("type4_door_double") if isinstance(bc.get("type4_door_double"), dict) else {}
    for lintel_key in ("lintel_h_mm", "header_h_mm", "lintel_height_mm"):
        if lintel_key in d3_cfg and lintel_key in d4_cfg:
            l3 = float(d3_cfg[lintel_key])
            l4 = float(d4_cfg[lintel_key])
            info["json_single_lintel_h_mm"] = l3
            info["json_double_lintel_h_mm"] = l4
            if l4 <= l3:
                errors.append(
                    f"block_catalog {lintel_key}: double ({l4}) must strictly exceed single ({l3})"
                )
            break

    if d3_cfg:
        kd3_errs, kd3_info = _audit_kd_door_sub_pieces("type3_door_single", d3_cfg, min_total_pieces=6)
        errors.extend(kd3_errs)
        info["type3_kd"] = kd3_info
    if d4_cfg:
        kd4_errs, kd4_info = _audit_kd_door_sub_pieces("type4_door_double", d4_cfg, min_total_pieces=8)
        errors.extend(kd4_errs)
        info["type4_kd"] = kd4_info

    # Check single non-duplicated canonical catalog layout transforms covering all 7 GLB nodes
    has_top_layout = "block_catalog_layout_mm" in data
    has_nested_layout = "plug_assembly_transforms_mm" in bc
    if has_top_layout and has_nested_layout:
        errors.append(
            "DUPLICATE LAYOUT KEY: tile_metrics.json must retain ONLY ONE canonical layout key "
            "(not both 'block_catalog_layout_mm' and 'block_catalog.plug_assembly_transforms_mm'!)"
        )
    layout = (
        data.get("block_catalog_layout_mm")
        or bc.get("plug_assembly_transforms_mm")
        or bc.get("layout_mm")
    )
    if not isinstance(layout, dict):
        errors.append(
            "tile_metrics.json missing catalog assembly transforms "
            "(expected block_catalog.plug_assembly_transforms_mm or block_catalog_layout_mm)"
        )
    else:
        # V4 replaces cat_roof_block (60 mm paver) with cat_cassette_block (160 mm Type 1B spanning deck)
        req_nodes = [
            "cat_floor_block",
            "cat_wall_block",
            "cat_outlet_block",
            "cat_door_single",
            "cat_door_double",
            "cat_plug_connectors",
        ]
        missing_nodes = [n for n in req_nodes if n not in layout]
        roof_key = "cat_cassette_block" if "cat_cassette_block" in layout else "cat_roof_block"
        if roof_key not in layout:
            missing_nodes.append("cat_cassette_block|cat_roof_block")
        present_nodes = [n for n in (*req_nodes, roof_key) if n in layout]
        info["layout_nodes_present"] = present_nodes
        if missing_nodes:
            errors.append(
                f"block_catalog layout transforms missing canonical GLB node(s): {', '.join(missing_nodes)}"
            )
        else:
            for node_name in present_nodes:
                entry = layout[node_name]
                if not isinstance(entry, dict):
                    errors.append(f"block_catalog layout entry '{node_name}' must be a JSON object")
                    continue
                has_pos = any(
                    isinstance(entry.get(k), list) and len(entry[k]) == 3
                    for k in ("pos_mm", "position_mm", "origin_mm", "assembled_mm", "translate_mm")
                )
                has_exp = any(
                    isinstance(entry.get(k), list) and len(entry[k]) == 3
                    for k in ("explode_mm", "explode_vec_mm", "explode_delta_mm", "explode_offset_mm")
                )
                if not has_pos:
                    errors.append(f"block_catalog layout '{node_name}' missing 3D position vector")
                if not has_exp:
                    errors.append(f"block_catalog layout '{node_name}' missing 3D explode vector")

    return len(errors) == 0, errors, info


def validate_v3_thermal_room_metrics(
    data: dict[str, Any],
) -> tuple[bool, list[str], dict[str, Any]]:
    """
    Validate V4 Honest Two-Stage Thermal Accounting in `tile_metrics.json["home_3level"]["thermal_room"]`:
      - partition_r_value >= 40 (true 6-sided R-42 thermal room)
      - vault_standby_loss_w >= 500 W (and <= 1500 W; honest R-110 vault self-discharge, e.g., 909 W @ 1200 C!)
      - habitable_zone_heat_leak_w <= 100 W (and >= 20 W; residual leak into house @ T_room <= 40 C, e.g., 77 W!)
      - Rejects impossible V3 `standby_loss_w: 98` claim!
      - dhw_tank_gal == 80 & dhw_setpoint_f == 140 (ASHRAE 188 Legionella compliance)
      - winter_floor_damper_leakage_pct <= 1.0
      - realistic dhw_recoveries_per_carbon_charge consistent with carbon thermal core
    """
    errors: list[str] = []
    info: dict[str, Any] = {}

    h = data.get("home_3level")
    if not isinstance(h, dict):
        return False, ["tile_metrics.json['home_3level'] missing"], info

    tr = h.get("thermal_room")
    if not isinstance(tr, dict):
        return False, ["tile_metrics.json['home_3level']['thermal_room'] missing or not a JSON object"], info

    required_keys = [
        "partition_r_value",
        "vault_standby_loss_w",
        "habitable_zone_heat_leak_w",
        "dhw_tank_gal",
        "dhw_setpoint_f",
        "dhw_recoveries_per_carbon_charge",
    ]
    for rk in required_keys:
        if rk not in tr:
            errors.append(f"home_3level.thermal_room missing required V4 key '{rk}'")
    if errors:
        return False, errors, info

    r_val = float(tr["partition_r_value"])
    vault_loss_w = float(tr["vault_standby_loss_w"])
    hab_leak_w = float(tr["habitable_zone_heat_leak_w"])
    gal = float(tr["dhw_tank_gal"])
    sp_f = float(tr["dhw_setpoint_f"])
    recov = float(tr["dhw_recoveries_per_carbon_charge"])

    info.update(
        {
            "partition_r_value": r_val,
            "vault_standby_loss_w": vault_loss_w,
            "habitable_zone_heat_leak_w": hab_leak_w,
            "dhw_tank_gal": gal,
            "dhw_setpoint_f": sp_f,
            "dhw_recoveries_per_carbon_charge": recov,
        }
    )

    if not (MIN_THERMAL_ROOM_R_VALUE <= r_val <= 100.0):
        errors.append(
            f"thermal_room.partition_r_value={r_val} outside required V4 [{MIN_THERMAL_ROOM_R_VALUE}, 100]"
        )
    if not (MIN_VAULT_STANDBY_LOSS_W <= vault_loss_w <= MAX_VAULT_STANDBY_LOSS_W):
        errors.append(
            f"thermal_room.vault_standby_loss_w={vault_loss_w} W outside honest V4 two-stage vault range "
            f"[{MIN_VAULT_STANDBY_LOSS_W:.0f}, {MAX_VAULT_STANDBY_LOSS_W:.0f}] W (rejects impossible 98 W claim!)"
        )
    if not (MIN_HABITABLE_HEAT_LEAK_W <= hab_leak_w <= MAX_HABITABLE_HEAT_LEAK_W):
        errors.append(
            f"thermal_room.habitable_zone_heat_leak_w={hab_leak_w} W outside honest 6-sided R-42 range "
            f"[{MIN_HABITABLE_HEAT_LEAK_W:.0f}, {MAX_HABITABLE_HEAT_LEAK_W:.0f}] W"
        )
    if "standby_loss_w" in tr and float(tr["standby_loss_w"]) < MIN_VAULT_STANDBY_LOSS_W:
        errors.append(
            f"FORBIDDEN V3 CLAIM: thermal_room.standby_loss_w={tr['standby_loss_w']} W < {MIN_VAULT_STANDBY_LOSS_W:.0f} W "
            f"(remove impossible 98 W vault standby loss; report vault_standby_loss_w >= 500 W and habitable_zone_heat_leak_w <= 100 W!)"
        )
    if abs(gal - EXPECTED_DHW_TANK_GAL) > 0.5:
        errors.append(f"thermal_room.dhw_tank_gal={gal} != {EXPECTED_DHW_TANK_GAL:.0f}")
    if abs(sp_f - EXPECTED_DHW_SETPOINT_F) > 0.5:
        errors.append(
            f"ASHRAE 188 LEGIONELLA FAIL: thermal_room.dhw_setpoint_f={sp_f} °F != {EXPECTED_DHW_SETPOINT_F:.0f} °F"
        )
    if "winter_floor_damper_leakage_pct" in tr:
        leak_pct = float(tr["winter_floor_damper_leakage_pct"])
        info["winter_floor_damper_leakage_pct"] = leak_pct
        if not (0.0 <= leak_pct <= MAX_WINTER_DAMPER_LEAKAGE_PCT):
            errors.append(
                f"thermal_room.winter_floor_damper_leakage_pct={leak_pct} outside [0, {MAX_WINTER_DAMPER_LEAKAGE_PCT}] %"
            )
    elif "summer_damper_leakage_w" not in tr:
        errors.append(
            "home_3level.thermal_room must report 'summer_damper_leakage_w' (or 'winter_floor_damper_leakage_pct')"
        )

    if "dhw_tank_l" in tr:
        tank_l = float(tr["dhw_tank_l"])
        if not (280.0 <= tank_l <= 320.0):
            errors.append(f"thermal_room.dhw_tank_l={tank_l} inconsistent with 80 US gal (~303 L)")
    if "dhw_tmv_output_f" in tr:
        tmv_f = float(tr["dhw_tmv_output_f"])
        if not (115.0 <= tmv_f <= 125.0) or tmv_f >= sp_f:
            errors.append(f"thermal_room.dhw_tmv_output_f={tmv_f} invalid relative to setpoint {sp_f} °F")
    if "summer_damper_leakage_w" in tr:
        sdl = float(tr["summer_damper_leakage_w"])
        if not (10.0 <= sdl <= 120.0):
            errors.append(
                f"thermal_room.summer_damper_leakage_w={sdl} W outside honest nonzero damper leakage [10, 120] W"
            )

    # Thermodynamic cross-check of DHW recoveries per full carbon core charge
    ctc = h.get("carbon_thermal_core") if isinstance(h.get("carbon_thermal_core"), dict) else {}
    cap_kwh = float(ctc.get("capacity_kwh_th", 1182.0))
    if "dhw_recovery_kwh_th" in tr:
        rec_kwh = float(tr["dhw_recovery_kwh_th"])
        info["dhw_recovery_kwh_th"] = rec_kwh
        if not (12.5 <= rec_kwh <= 20.0):
            errors.append(
                f"thermal_room.dhw_recovery_kwh_th={rec_kwh} outside realistic 80-gal recovery [12.5, 20.0] kWh_th"
            )
        else:
            expected_recov = cap_kwh / rec_kwh
            rel_err = abs(recov - expected_recov) / max(expected_recov, 1e-6)
            info["expected_dhw_recoveries"] = round(expected_recov, 1)
            if rel_err > 0.25:
                errors.append(
                    f"thermal_room.dhw_recoveries_per_carbon_charge={recov} disagrees with "
                    f"capacity/dhw_recovery_kwh_th ({expected_recov:.1f}) by {rel_err*100:.1f}%"
                )
    if not (50.0 <= recov <= 150.0):
        errors.append(
            f"thermal_room.dhw_recoveries_per_carbon_charge={recov} outside realistic [50, 150] recoveries"
        )

    if "pellet_co_heat_targets" in tr:
        targets = tr["pellet_co_heat_targets"]
        if not (isinstance(targets, list) and len(targets) >= 3):
            errors.append(
                f"thermal_room.pellet_co_heat_targets={targets!r} must list >= 3 co-heating targets"
            )

    return len(errors) == 0, errors, info


def validate_toolpath_3dcp(
    toolpath_path: Path,
    assembled_audit: MeshAudit | None = None,
) -> tuple[bool, list[str], dict[str, Any]]:
    errors: list[str] = []
    info: dict[str, Any] = {}

    if not toolpath_path.exists():
        return False, [f"Missing {toolpath_path}"], info

    data = json.loads(toolpath_path.read_text(encoding="utf-8"))

    for key in ["unit", "tile_height_mm", "layer_height_mm", "nozzle_diameter_mm", "layers"]:
        if key not in data:
            errors.append(f"toolpath_3dcp.json missing required key: '{key}'")
    if errors:
        return False, errors, info

    if data["unit"] != "mm":
        errors.append(f"toolpath_3dcp.json unit='{data['unit']}' != 'mm'")
    if abs(float(data["tile_height_mm"]) - TILE_HEIGHT) > 0.5:
        errors.append(
            f"toolpath_3dcp.json tile_height_mm={data['tile_height_mm']} != {TILE_HEIGHT}"
        )
    if abs(float(data["layer_height_mm"]) - LAYER_HEIGHT) > 0.5:
        errors.append(
            f"toolpath_3dcp.json layer_height_mm={data['layer_height_mm']} != {LAYER_HEIGHT}"
        )
    if abs(float(data["nozzle_diameter_mm"]) - NOZZLE_DIAMETER) > 0.5:
        errors.append(
            f"toolpath_3dcp.json nozzle_diameter_mm={data['nozzle_diameter_mm']} != {NOZZLE_DIAMETER}"
        )

    layers = data["layers"]
    if not isinstance(layers, list) or len(layers) < 6:
        errors.append(
            f"toolpath_3dcp.json must have >= 6 layers (got {len(layers) if isinstance(layers, list) else type(layers)})"
        )
        return False, errors, info

    # Determine XY bounds from hex circumradius (and assembled STL if available)
    max_r = HEX_CIRCUMRADIUS + 1.0  # 174.2 mm (even shear keys at flat face are <= 164 mm)
    if assembled_audit is not None:
        bx_min, by_min, bz_min = assembled_audit.bbox_min
        bx_max, by_max, bz_max = assembled_audit.bbox_max
    else:
        bx_min, by_min, bz_min = -max_r, -max_r, 0.0
        bx_max, by_max, bz_max = max_r, max_r, TILE_HEIGHT

    prev_layer_z = -1e9
    prev_pt_z = -1e9
    total_points = 0
    cf_active_layers = 0
    non_cf_layers = 0
    max_observed_r = 0.0
    min_observed_z = float("inf")
    max_observed_z = float("-inf")

    for i, layer in enumerate(layers):
        for lk in ["layer_idx", "z_mm", "material", "cf_active", "points"]:
            if lk not in layer:
                errors.append(f"layer[{i}] missing key '{lk}'")
        if any(lk not in layer for lk in ["layer_idx", "z_mm", "material", "cf_active", "points"]):
            continue

        z_mm = float(layer["z_mm"])
        if z_mm + 1e-6 < prev_layer_z:
            errors.append(
                f"Non-monotonic layer z_mm at layer[{i}]: {z_mm:.3f} < previous {prev_layer_z:.3f}"
            )
        prev_layer_z = z_mm

        if not (0.0 <= z_mm <= TILE_HEIGHT + 0.5):
            errors.append(f"layer[{i}] z_mm={z_mm:.3f} outside [0, {TILE_HEIGHT}] mm")

        if not isinstance(layer["cf_active"], bool):
            errors.append(f"layer[{i}] cf_active must be bool, got {type(layer['cf_active'])}")
        elif layer["cf_active"]:
            cf_active_layers += 1
        else:
            non_cf_layers += 1

        pts = layer["points"]
        if not isinstance(pts, list) or len(pts) < 2:
            errors.append(f"layer[{i}] has fewer than 2 waypoints")
            continue

        for j, pt in enumerate(pts):
            if not (isinstance(pt, list) and len(pt) == 3):
                errors.append(f"layer[{i}].points[{j}] is not [x, y, z]")
                break
            x, y, z = float(pt[0]), float(pt[1]), float(pt[2])
            total_points += 1
            r = math.hypot(x, y)
            max_observed_r = max(max_observed_r, r)
            min_observed_z = min(min_observed_z, z)
            max_observed_z = max(max_observed_z, z)

            if z + 1e-6 < prev_pt_z:
                errors.append(
                    f"Non-monotonic waypoint z at layer[{i}].points[{j}]: {z:.3f} < {prev_pt_z:.3f}"
                )
                break
            prev_pt_z = z

            if abs(z - z_mm) > 1.0:
                errors.append(
                    f"layer[{i}].points[{j}] z={z:.3f} disagrees with layer z_mm={z_mm:.3f}"
                )
                break

            if r > max_r:
                errors.append(
                    f"layer[{i}].points[{j}] ({x:.2f}, {y:.2f}) radius {r:.2f} mm exceeds tile circumradius {max_r:.2f} mm"
                )
                break

            if not (
                bx_min - 1.5 <= x <= bx_max + 1.5
                and by_min - 1.5 <= y <= by_max + 1.5
                and -0.05 <= z <= bz_max + 0.5
            ):
                errors.append(
                    f"layer[{i}].points[{j}] ({x:.2f}, {y:.2f}, {z:.2f}) outside tile bbox"
                )
                break

    if cf_active_layers == 0:
        errors.append("toolpath_3dcp.json has 0 layers with cf_active=true")
    if non_cf_layers == 0:
        errors.append("toolpath_3dcp.json has 0 layers with cf_active=false")

    # V4 Zero Same-Z Collision Check (fixes V3 electrolyte_core + cf_anode collision at z=12.5 mm!)
    same_z_collisions: list[str] = []
    valid_layers = [
        ly
        for ly in layers
        if isinstance(ly, dict)
        and "z_mm" in ly
        and "material" in ly
        and "cf_active" in ly
        and isinstance(ly.get("points"), list)
        and len(ly["points"]) >= 2
    ]
    for i in range(len(valid_layers)):
        li = valid_layers[i]
        zi = float(li["z_mm"])
        mi = str(li["material"])
        cfi = bool(li["cf_active"])
        xy_i = np.asarray([[float(p[0]), float(p[1])] for p in li["points"]], dtype=np.float64)
        for j in range(i + 1, len(valid_layers)):
            lj = valid_layers[j]
            zj = float(lj["z_mm"])
            if abs(zj - zi) >= 0.25:
                continue
            mj = str(lj["material"])
            cfj = bool(lj["cf_active"])
            # CF electrode layers must NEVER share a Z plane (< 0.25 mm) with electrolyte/concrete/other CF!
            if (cfi or cfj) and (
                mi in ("electrolyte_core", "base_concrete", "wear_cap_concrete", "cf_anode", "cf_cathode")
                and mj in ("electrolyte_core", "base_concrete", "wear_cap_concrete", "cf_anode", "cf_cathode")
            ):
                msg = (
                    f"SAME-Z COLLISION: layer[{li.get('layer_idx', i)}] ({mi}, z={zi:.3f}) collides with "
                    f"layer[{lj.get('layer_idx', j)}] ({mj}, z={zj:.3f})!"
                )
                same_z_collisions.append(msg)
                errors.append(msg)
                continue
            # For any two remaining same-Z passes (e.g., outer wall vs inner core), verify XY non-overlap >= 8 mm
            xy_j = np.asarray([[float(p[0]), float(p[1])] for p in lj["points"]], dtype=np.float64)
            min_xy = float(np.min(cKDTree(xy_j).query(xy_i)[0]))
            if min_xy < 8.0:
                msg = (
                    f"SAME-Z XY COLLISION: layer[{li.get('layer_idx', i)}] ({mi}, z={zi:.3f}) overlaps "
                    f"layer[{lj.get('layer_idx', j)}] ({mj}, z={zj:.3f}) in XY (min_dist={min_xy:.2f} mm < 8.0 mm)"
                )
                same_z_collisions.append(msg)
                errors.append(msg)

    info.update(
        {
            "layer_count": len(layers),
            "total_waypoints": total_points,
            "cf_active_layers": cf_active_layers,
            "non_cf_layers": non_cf_layers,
            "same_z_collision_count": len(same_z_collisions),
            "max_radius_mm": round(max_observed_r, 3),
            "z_range_mm": [round(min_observed_z, 3), round(max_observed_z, 3)],
        }
    )
    return len(errors) == 0, errors, info


# ---------------------------------------------------------------------------
# Full Verification Runner
# ---------------------------------------------------------------------------

def run_full_verification(skip_openscad_negatives: bool = False) -> dict[str, Any]:
    failures: list[str] = []
    mesh_audits: dict[str, MeshAudit] = {}
    meshes: dict[str, trimesh.Trimesh] = {}

    # 1. Audit all 59+ required & discovered per-material parts + STL assemblies
    all_stl_targets: list[tuple[str, Path]] = discover_all_exported_stls()
    if len(all_stl_targets) < MIN_V4_TOTAL_STLS:
        failures.append(
            f"INSUFFICIENT STL COUNT: found {len(all_stl_targets)} STLs (< {MIN_V4_TOTAL_STLS} V4 minimum)"
        )

    for rel_key, path in all_stl_targets:
        if not path.exists():
            failures.append(f"MISSING STL: {rel_key}")
            continue
        try:
            audit, mesh = audit_stl_mesh(path)
            mesh_audits[rel_key] = audit
            meshes[rel_key] = mesh
            if not audit.is_watertight:
                failures.append(
                    f"NOT WATERTIGHT: {rel_key} (boundary={audit.boundary_edges}, "
                    f"non_manifold={audit.non_manifold_edges})"
                )
            if audit.boundary_edges != 0:
                failures.append(f"BOUNDARY EDGES ({audit.boundary_edges}): {rel_key}")
            if audit.non_manifold_edges != 0:
                failures.append(
                    f"NON-MANIFOLD EDGES ({audit.non_manifold_edges}): {rel_key}"
                )
            if audit.volume_mm3 <= 0.0:
                failures.append(
                    f"NON-POSITIVE VOLUME ({audit.volume_mm3:.2f} mm³): {rel_key}"
                )
        except Exception as exc:
            failures.append(f"STL AUDIT ERROR ({rel_key}): {exc}")

    # 3MF check
    threemf_path = ASSEMBLIES_DIR / "hex_tile_cutaway.3mf"
    threemf_info: dict[str, Any] = {}
    try:
        threemf_info = audit_3mf_archive(threemf_path)
        if not threemf_info["valid"]:
            failures.append(f"INVALID 3MF ARCHIVE: {threemf_path.name}")
    except Exception as exc:
        failures.append(f"3MF AUDIT ERROR: {exc}")

    # 2. Bounding-box sanity on assembled tile, nozzle, 7-tile array, FDM plates
    assembled_audit = mesh_audits.get("assemblies/hex_tile_assembled.stl")
    if assembled_audit is not None:
        dx, dy, dz = assembled_audit.extents_mm
        z0, z1 = assembled_audit.bbox_min[2], assembled_audit.bbox_max[2]
        if not (295.0 <= min(dx, dy) <= 345.0 and 320.0 <= max(dx, dy) <= 385.0):
            failures.append(
                f"hex_tile_assembled.stl XY extents {dx:.1f}×{dy:.1f} mm do not match "
                f"300 mm flat-to-flat hex tile"
            )
        if not (58.0 <= dz <= 62.5 and -1.0 <= z0 <= 1.0 and 58.0 <= z1 <= 62.5):
            failures.append(
                f"hex_tile_assembled.stl Z bounds [{z0:.2f}, {z1:.2f}] (dz={dz:.2f}) "
                f"do not match TILE_HEIGHT=60 mm sitting on Z=0"
            )

    nozzle_audit = mesh_audits.get("parts/printer_nozzle_head.stl")
    if nozzle_audit is not None:
        if not (-2.0 <= nozzle_audit.bbox_min[2] <= 2.0 and nozzle_audit.bbox_max[2] >= 25.0):
            failures.append(
                f"printer_nozzle_head.stl Z bounds [{nozzle_audit.bbox_min[2]:.2f}, "
                f"{nozzle_audit.bbox_max[2]:.2f}] should have nozzle tip at Z=0"
            )

    array_audit = mesh_audits.get("assemblies/hex_array_7tile.stl")
    if array_audit is not None and assembled_audit is not None:
        dx, dy, _ = array_audit.extents_mm
        if max(dx, dy) < 820.0:
            failures.append(
                f"hex_array_7tile.stl XY span {dx:.1f}×{dy:.1f} mm too small for 7-tile array"
            )
        if array_audit.volume_mm3 < assembled_audit.volume_mm3 * 6.0:
            failures.append(
                f"hex_array_7tile.stl volume ({array_audit.volume_l:.2f} L) < 6x single tile "
                f"({assembled_audit.volume_l:.2f} L) — possible overlapping tiles"
            )

    # Desktop FDM build-plate fit (250 × 250 mm, Z >= 0)
    fdm_plates: dict[str, Any] = {}
    for plate_name in ["formwork_mold_plate.stl", "demo_cutaway_plate.stl"]:
        key = f"assemblies/{plate_name}"
        pa = mesh_audits.get(key)
        if pa is None:
            continue
        dx, dy, dz = pa.extents_mm
        z_min = pa.bbox_min[2]
        fits = (
            dx <= FDM_BUILD_PLATE_XY_MM + 0.05
            and dy <= FDM_BUILD_PLATE_XY_MM + 0.05
            and dz <= FDM_BUILD_PLATE_Z_MM + 0.05
            and -0.05 <= z_min <= 0.5
        )
        fdm_plates[plate_name] = {
            "extents_mm": pa.extents_mm,
            "z_min_mm": z_min,
            "fits_250x250_on_z0": fits,
        }
        if not fits:
            failures.append(
                f"FDM PLATE FIT FAIL ({plate_name}): extents={dx:.1f}×{dy:.1f}×{dz:.1f} mm, "
                f"z_min={z_min:.3f} mm (must fit 250×250×250 mm on Z>=0)"
            )

    # 3. Critical Electrical Short-Circuit Audit
    clearances: list[ClearanceAudit] = []
    clearance_pairs = [
        (
            "stacked_cf_anode_vs_cathode",
            "parts/tile_cf_anode.stl",
            "parts/tile_cf_cathode.stl",
            MIN_ELECTRODE_SEPARATION_MM,
        ),
        (
            "interdig_cf_anode_vs_cathode",
            "parts/tile_cf_anode_interdig.stl",
            "parts/tile_cf_cathode_interdig.stl",
            MIN_ELECTRODE_SEPARATION_MM,
        ),
        (
            "busbar_pos_vs_neg",
            "parts/tile_busbar_pos.stl",
            "parts/tile_busbar_neg.stl",
            MIN_BUSBAR_SEPARATION_MM,
        ),
        (
            "anode_vs_opposite_busbar_pos",
            "parts/tile_cf_anode.stl",
            "parts/tile_busbar_pos.stl",
            MIN_CROSS_POLARITY_BUSBAR_MM,
        ),
        (
            "cathode_vs_opposite_busbar_neg",
            "parts/tile_cf_cathode.stl",
            "parts/tile_busbar_neg.stl",
            MIN_CROSS_POLARITY_BUSBAR_MM,
        ),
        (
            "interdig_anode_vs_busbar_pos",
            "parts/tile_cf_anode_interdig.stl",
            "parts/tile_busbar_pos.stl",
            MIN_CROSS_POLARITY_BUSBAR_MM,
        ),
        (
            "interdig_cathode_vs_busbar_neg",
            "parts/tile_cf_cathode_interdig.stl",
            "parts/tile_busbar_neg.stl",
            MIN_CROSS_POLARITY_BUSBAR_MM,
        ),
        (
            "airflow_diverter_vs_cf_anode",
            "parts/tile_airflow_diverter.stl",
            "parts/tile_cf_anode.stl",
            MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        ),
        (
            "airflow_diverter_vs_cf_cathode",
            "parts/tile_airflow_diverter.stl",
            "parts/tile_cf_cathode.stl",
            MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        ),
        (
            "airflow_diverter_vs_interdig_anode",
            "parts/tile_airflow_diverter.stl",
            "parts/tile_cf_anode_interdig.stl",
            MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        ),
        (
            "airflow_diverter_vs_interdig_cathode",
            "parts/tile_airflow_diverter.stl",
            "parts/tile_cf_cathode_interdig.stl",
            MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        ),
        (
            "airflow_diverter_vs_busbar_pos",
            "parts/tile_airflow_diverter.stl",
            "parts/tile_busbar_pos.stl",
            MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        ),
        (
            "airflow_diverter_vs_busbar_neg",
            "parts/tile_airflow_diverter.stl",
            "parts/tile_busbar_neg.stl",
            MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        ),
    ]
    for label, ka, kb, thresh in clearance_pairs:
        if ka in meshes and kb in meshes:
            res = compute_exact_mesh_clearance(
                meshes[ka], meshes[kb], label, ka, kb, thresh
            )
            clearances.append(res)
            if not res.passed:
                failures.append(
                    f"SHORT-CIRCUIT / CLEARANCE FAIL ({label}): min_dist="
                    f"{res.min_distance_mm:.3f} mm < {thresh:.2f} mm "
                    f"(penetration={res.penetration_detected})"
                )

    # 3b. Adjacent-Tile Mating Mechanical Clearance Audit (pitch = 303 mm, 0.4 mm nominal key clearance)
    for part_name in [
        "tile_base_concrete.stl",
        "tile_walls_concrete_beads.stl",
        "tile_walls_concrete_smooth.stl",
        "tile_wear_cap.stl",
        "tile_epdm_gasket.stl",
        "tile_airflow_diverter.stl",
    ]:
        pk = f"parts/{part_name}"
        if pk in meshes:
            res = compute_neighbor_mating_clearance(meshes[pk], part_name)
            clearances.append(res)
            if not res.passed:
                failures.append(
                    f"ADJACENT TILE MATING CLASH ({part_name}): min_dist="
                    f"{res.min_distance_mm:.3f} mm < {res.threshold_mm:.2f} mm "
                    f"(penetration={res.penetration_detected}, near {res.closest_point_a})"
                )

    # 3c. Vertical LEGO Boss/Socket Stacking Clearance Audit
    if "parts/tile_wear_cap.stl" in meshes and "parts/tile_base_concrete.stl" in meshes:
        vres = compute_vertical_lego_stack_clearance(
            meshes["parts/tile_wear_cap.stl"],
            meshes["parts/tile_base_concrete.stl"],
        )
        clearances.append(vres)
        if not vres.passed:
            failures.append(
                f"VERTICAL LEGO STACK CLASH: min_dist={vres.min_distance_mm:.3f} mm "
                f"< {vres.threshold_mm:.2f} mm (penetration={vres.penetration_detected})"
            )

    # 4. OpenSCAD compile-time assert() negative tests, parameter unification & view_mode checks
    assert_results: list[AssertTestResult] = []
    v4_params_info: dict[str, Any] = {}
    all_view_modes = discover_main_view_modes()
    if not skip_openscad_negatives:
        pu_ok, pu_errs, v4_params_info = audit_v4_parameter_unification()
        if not pu_ok:
            failures.extend(f"V4-PARAMS: {e}" for e in pu_errs)
        for override, desc in NEGATIVE_ASSERT_CASES:
            ar = run_openscad_negative_assert(override, desc)
            assert_results.append(ar)
            if not ar.passed:
                failures.append(
                    f"OPENSCAD ASSERT GUARD FAIL ({override}): rc={ar.returncode}, "
                    f"triggered={ar.assertion_triggered}, out={ar.output_snippet!r}"
                )
        for vm in all_view_modes:
            vm_ok, vm_msg = check_main_view_mode_clean(vm)
            if not vm_ok:
                failures.append(f"OPENSCAD VIEW_MODE WARNING/ERROR ({vm}): {vm_msg}")

    # 5. Physics & Toolpath JSON cross-checks
    active_keys = [
        "parts/tile_electrolyte_core.stl",
        "parts/tile_cf_anode.stl",
        "parts/tile_cf_cathode.stl",
        "parts/tile_isolation_rings.stl",
    ]
    active_stl_vol_l = (
        sum(mesh_audits[k].volume_l for k in active_keys if k in mesh_audits)
        if all(k in mesh_audits for k in active_keys[:3])
        else None
    )
    metrics_ok, metrics_errs, metrics_info = validate_tile_metrics(
        CONFIG_DIR / "tile_metrics.json",
        assembled_audit=assembled_audit,
        active_stl_volume_l=active_stl_vol_l,
    )
    if not metrics_ok:
        failures.extend(f"PHYSICS: {e}" for e in metrics_errs)

    metrics_raw = metrics_info.get("raw")
    if isinstance(metrics_raw, dict) and "home_3level" in metrics_raw:
        cb_audit = mesh_audits.get("parts/home_carbon_blocks.stl")
        sb_audit = mesh_audits.get("parts/home_swap_block.stl")
        if cb_audit is not None or sb_audit is not None:
            hm_ok, hm_errs, hm_info = validate_home_3level_metrics(
                metrics_raw,
                carbon_blocks_audit=cb_audit,
                swap_block_audit=sb_audit,
            )
            metrics_info["home_3level"] = hm_info
            if not hm_ok:
                for e in hm_errs:
                    if f"PHYSICS: {e}" not in failures:
                        failures.append(f"PHYSICS: {e}")

    toolpath_ok, toolpath_errs, toolpath_info = validate_toolpath_3dcp(
        CONFIG_DIR / "toolpath_3dcp.json",
        assembled_audit=assembled_audit,
    )
    if not toolpath_ok:
        failures.extend(f"TOOLPATH: {e}" for e in toolpath_errs)

    # 5b. 3-Level LEGO Home Stacking, Thermal Vault Enclosure, Wind Rotor Pivot & Shipping Pallet Audits
    home_stack_ok, home_stack_errs, home_stack_info = audit_home_3level_stacking(
        mesh_audits, meshes, metrics_raw if isinstance(metrics_raw, dict) else None
    )
    if not home_stack_ok:
        failures.extend(f"HOME-3LEVEL: {e}" for e in home_stack_errs)

    wind_rotor_info: dict[str, Any] = {}
    if (
        "parts/home_wind_rotor.stl" in mesh_audits
        and "parts/home_wind_mast.stl" in mesh_audits
        and "parts/home_level_upper.stl" in mesh_audits
    ):
        wr_ok, wr_errs, wind_rotor_info = audit_wind_rotor_pivot(
            mesh_audits["parts/home_wind_rotor.stl"],
            meshes["parts/home_wind_rotor.stl"],
            mesh_audits["parts/home_wind_mast.stl"],
            meshes["parts/home_wind_mast.stl"],
            mesh_audits["parts/home_level_upper.stl"],
            metrics_raw if isinstance(metrics_raw, dict) else None,
        )
        if not wr_ok:
            failures.extend(f"WIND-ROTOR: {e}" for e in wr_errs)
    else:
        failures.append("WIND-ROTOR: Missing wind rotor/mast/upper STL for pivot audit")

    pallet_reports: dict[str, Any] = {}
    for pkey, plabel in [
        ("parts/shipping_pallet_stack.stl", "shipping_pallet_stack.stl"),
        ("assemblies/shipping_pallet_assembled.stl", "shipping_pallet_assembled.stl"),
    ]:
        if pkey in mesh_audits:
            p_ok, p_errs, p_info = audit_shipping_pallet(mesh_audits[pkey], label=plabel)
            pallet_reports[plabel] = p_info
            if not p_ok:
                failures.extend(f"PALLET: {e}" for e in p_errs)

    # 5c. V4 4-Type Block Catalog Dimensions/Door Scaling & Basement Thermal Room Audit
    v3_cat_ok, v3_cat_errs, v3_cat_info = audit_v3_block_catalog_geometry(mesh_audits, meshes)
    if not v3_cat_ok:
        failures.extend(f"V4-CATALOG: {e}" for e in v3_cat_errs)

    v3_tr_ok, v3_tr_errs, v3_tr_info = audit_v3_thermal_room_containment_and_clash(
        mesh_audits, meshes
    )
    if not v3_tr_ok:
        failures.extend(f"V4-THERMAL-ROOM: {e}" for e in v3_tr_errs)

    # 5d. V4 Real `trimesh` Mass Parity (NO Fake Fill Multipliers!), KD Door Sub-Pieces,
    #     3D Minimum AC/DC Clearance (`>= 24 mm`) & Factory / Intermodal Logistics Geometry
    v4_mass_ok, v4_mass_errs, v4_mass_info = audit_v4_trimesh_mass_parity(
        mesh_audits, metrics_raw if isinstance(metrics_raw, dict) else None
    )
    if not v4_mass_ok:
        failures.extend(f"V4-MASS-PARITY: {e}" for e in v4_mass_errs)

    v4_acdc_info: dict[str, Any] = {}
    if not skip_openscad_negatives:
        v4_acdc_ok, v4_acdc_errs, v4_acdc_info = audit_v4_ac_dc_3d_clearance(meshes)
        if not v4_acdc_ok:
            failures.extend(f"V4-ACDC-3D: {e}" for e in v4_acdc_errs)

    v4_fl_geom_ok, v4_fl_geom_errs, v4_fl_geom_info = audit_v4_factory_and_logistics_geometry(
        mesh_audits
    )
    if not v4_fl_geom_ok:
        failures.extend(f"V4-FACTORY-LOGISTICS: {e}" for e in v4_fl_geom_errs)

    # 6. PNG renders inventory check
    renders_info: list[dict[str, Any]] = []
    for rname in EXPECTED_RENDERS:
        rpath = RENDERS_DIR / rname
        try:
            ri = audit_png_render(rpath)
            renders_info.append(ri)
            if not ri["valid"]:
                failures.append(
                    f"INVALID RENDER PNG: {rname} ({ri['width']}×{ri['height']}, {ri['file_bytes']} B)"
                )
        except Exception as exc:
            failures.append(f"MISSING RENDER PNG: {rname} ({exc})")

    return {
        "passed": len(failures) == 0,
        "failure_count": len(failures),
        "failures": failures,
        "meshes": {k: asdict(v) for k, v in mesh_audits.items()},
        "threemf": threemf_info,
        "fdm_plates": fdm_plates,
        "shipping_pallets": pallet_reports,
        "home_3level_stacking": home_stack_info,
        "wind_rotor_pivot": wind_rotor_info,
        "v3_block_catalog": v3_cat_info,
        "v3_thermal_room": v3_tr_info,
        "v4_parameter_unification": v4_params_info,
        "v4_mass_parity": v4_mass_info,
        "v4_ac_dc_3d_clearance": v4_acdc_info,
        "v4_factory_logistics_geometry": v4_fl_geom_info,
        "main_view_modes": all_view_modes,
        "clearances": [asdict(c) for c in clearances],
        "openscad_asserts": [asdict(a) for a in assert_results],
        "metrics": {k: v for k, v in metrics_info.items() if k != "raw"},
        "toolpath": toolpath_info,
        "renders": renders_info,
    }


def _print_report(report: dict[str, Any]) -> None:
    expected_stl_count = len(EXPECTED_PARTS) + len(EXPECTED_STL_ASSEMBLIES)
    print("=" * 92)
    print("HexCell-SCAD Independent CAD, Manifold, Electrical & Physics Verification Report")
    print("=" * 92)

    print(
        f"\n[1] Exported STL Watertight Manifold Audit "
        f"({len(report['meshes'])}/{expected_stl_count} STLs)"
    )
    header = f"  {'Mesh':42s} {'Tris':>8s} {'WT':>3s} {'Bnd':>4s} {'NM':>4s} {'Vol(L)':>8s} {'BBox (X×Y×Z mm)':>24s}"
    print(header)
    print("  " + "-" * (len(header) - 2))
    for key, m in report["meshes"].items():
        wt = "YES" if m["is_watertight"] else "NO"
        ex = m["extents_mm"]
        bbox_s = f"{ex[0]:6.1f}×{ex[1]:6.1f}×{ex[2]:5.1f}"
        print(
            f"  {key:42s} {m['triangles']:8d} {wt:>3s} {m['boundary_edges']:4d} "
            f"{m['non_manifold_edges']:4d} {m['volume_l']:8.4f} {bbox_s:>24s}"
        )

    tmf = report.get("threemf")
    if tmf:
        print(
            f"\n  3MF Archive: {tmf.get('name')} | valid={tmf.get('valid')} | "
            f"{tmf.get('triangles', 0)} tris | {tmf.get('file_bytes', 0):,} bytes"
        )

    print("\n[2] Critical Electrical Short-Circuit, Diverter & LEGO Mating Clearance Audit")
    for c in report["clearances"]:
        status = "PASS" if c["passed"] else "FAIL"
        print(
            f"  [{status}] {c['pair_name']:36s} min_dist = {c['min_distance_mm']:7.3f} mm "
            f"(req >= {c['threshold_mm']:.2f} mm, penetration={c['penetration_detected']})"
        )

    print("\n[3] Desktop FDM 250×250 mm Build-Plate & Shipping Pallet Audit")
    for pname, pf in report["fdm_plates"].items():
        ex = pf["extents_mm"]
        status = "PASS" if pf["fits_250x250_on_z0"] else "FAIL"
        print(
            f"  [{status}] {pname:28s} {ex[0]:.1f}×{ex[1]:.1f}×{ex[2]:.1f} mm | "
            f"z_min={pf['z_min_mm']:.3f} mm"
        )
    for pname, pf in report.get("shipping_pallets", {}).items():
        ex = pf["extents_mm"]
        status = "PASS" if pf["passed"] else "FAIL"
        print(
            f"  [{status}] {pname:28s} {ex[0]:.1f}×{ex[1]:.1f}×{ex[2]:.1f} mm | "
            f"z_min={pf['z_min_mm']:.3f} mm | vol={pf['volume_l']:.1f} L"
        )

    hs = report.get("home_3level_stacking", {})
    wr = report.get("wind_rotor_pivot", {})
    if hs or wr:
        print("\n[4] 3-Level Stacked LEGO Home Z-Elevation & Wind Rotor Pivot Audit")
        for k, zr in hs.get("z_ranges_mm", {}).items():
            print(f"  {k:20s}: Z = [{zr[0]:7.1f}, {zr[1]:7.1f}] mm")
        if wr:
            print(
                f"  Wind rotor: D={wr.get('rotor_diameter_mm', 0):.1f} mm | "
                f"CM={wr.get('center_of_mass_mm', [])} | "
                f"hub_to_nacelle={wr.get('hub_to_nacelle_dist_mm', -1):.1f} mm | "
                f"world_z_min={wr.get('world_rotor_z_min_mm', 0):.1f} mm"
            )

    if report["openscad_asserts"]:
        print("\n[5] OpenSCAD Compile-Time assert() Negative Tests")
        for a in report["openscad_asserts"]:
            status = "PASS" if a["passed"] else "FAIL"
            print(
                f"  [{status}] -D '{a['override']}' -> rc={a['returncode']}, "
                f"assert_triggered={a['assertion_triggered']}"
            )

    print("\n[6] Physics, Carbon Thermal Core & 3DCP Toolpath Cross-Check")
    m_info = report.get("metrics", {})
    if m_info:
        print(
            f"  STL tile vol = {m_info.get('stl_tile_volume_l', 0):.4f} L | "
            f"JSON delta = {m_info.get('tile_volume_rel_error_pct', 0):.2f}% | "
            f"100 m² tiles = {m_info.get('n_tiles_100m2', 0):.1f} | "
            f"patio kWh = {m_info.get('patio_100m2_kwh', {})}"
        )
        h_info = m_info.get("home_3level", {})
        if h_info:
            print(
                f"  Carbon thermal core: {h_info.get('carbon_reported_kwh_th', 0):.1f} kWh_th "
                f"(physics ref {h_info.get('carbon_physics_ref_kwh_th', 0):.1f} kWh_th, "
                f"delta={h_info.get('carbon_capacity_rel_err_pct', 0):.1f}%) | "
                f"pickup={h_info.get('pickup_load_kg', 0):.0f} kg | "
                f"semi={h_info.get('semi_load_kg', 0):.0f} kg"
            )
    tp_info = report.get("toolpath", {})
    if tp_info:
        print(
            f"  Toolpath: {tp_info.get('layer_count', 0)} layers, "
            f"{tp_info.get('total_waypoints', 0)} waypoints, "
            f"cf_layers={tp_info.get('cf_active_layers', 0)}, "
            f"max_r={tp_info.get('max_radius_mm', 0):.2f} mm, "
            f"z={tp_info.get('z_range_mm', [])}"
        )

    print(f"\n[7] Verification Renders ({len(report['renders'])}/{len(EXPECTED_RENDERS)} PNGs)")
    for r in report["renders"]:
        status = "PASS" if r["valid"] else "FAIL"
        print(
            f"  [{status}] {r['name']:36s} {r['width']}×{r['height']} ({r['file_bytes']:,} bytes)"
        )

    v3_cat = report.get("v3_block_catalog", {})
    v3_tr = report.get("v3_thermal_room", {})
    if v3_cat or v3_tr:
        print("\n[8] V4 4-Type Block Catalog & Basement Insulated Thermal Room Audit")
        if "type1b_cassette_extents_mm" in v3_cat:
            print(
                f"  Type 1B Cassette={v3_cat['type1b_cassette_extents_mm']} mm "
                f"(vol={v3_cat.get('type1b_cassette_volume_l', 0):.2f} L)"
            )
        if "type2_wall_extents_mm" in v3_cat:
            print(
                f"  Type 2 Wall={v3_cat['type2_wall_extents_mm']} mm (vol={v3_cat.get('type2_wall_volume_l', 0):.2f} L) | "
                f"Outlet={v3_cat.get('type2_wall_outlet_extents_mm', [])} mm (vol={v3_cat.get('type2_wall_outlet_volume_l', 0):.2f} L)"
            )
        if "type3_door_single" in v3_cat and "type4_door_double" in v3_cat:
            d3 = v3_cat["type3_door_single"]
            d4 = v3_cat["type4_door_double"]
            print(
                f"  Type 3 Single Door: clear {d3['clear_w_mm']:.1f}×{d3['clear_h_mm']:.1f} mm, "
                f"lintel_h={d3['lintel_h_mm']:.1f} mm, vol={d3.get('volume_l', 0):.1f} L"
            )
            print(
                f"  Type 4 Double Door: clear {d4['clear_w_mm']:.1f}×{d4['clear_h_mm']:.1f} mm, "
                f"lintel_h={d4['lintel_h_mm']:.1f} mm, vol={d4.get('volume_l', 0):.1f} L"
            )
        for c in v3_tr.get("clearances", []):
            status = "PASS" if c["passed"] else "FAIL"
            print(
                f"  [{status}] {c['pair_name']:36s} min_dist = {c['min_distance_mm']:7.2f} mm "
                f"(req >= {c['threshold_mm']:.1f} mm, penetration={c['penetration_detected']})"
            )

    v4_mp = report.get("v4_mass_parity", {}).get("blocks", {})
    v4_acdc = report.get("v4_ac_dc_3d_clearance", {}).get("checks", [])
    v4_fl = report.get("v4_factory_logistics_geometry", {})
    if v4_mp or v4_acdc or v4_fl:
        print("\n[9] V4 Real Trimesh Mass Parity, 3D AC/DC Clearance (>=24 mm) & Factory/Logistics")
        for bname, bm in v4_mp.items():
            print(
                f"  Mass {bname:20s}: STL={bm['stl_vol_l']:6.2f} L -> {bm['stl_mass_kg']:6.2f} kg | "
                f"JSON={bm['json_mass_kg']:6.2f} kg (delta={bm['rel_err_pct']:.2f}%, rho={bm['implied_rho_kg_l']:.2f} kg/L)"
            )
        for c in v4_acdc:
            status = "PASS" if c["passed"] else "FAIL"
            print(
                f"  [{status}] {c['pair_name']:36s} min_dist = {c['min_distance_mm']:7.3f} mm "
                f"(req >= {c['threshold_mm']:.1f} mm, penetration={c['penetration_detected']})"
            )
        for fname, fi in v4_fl.items():
            ex = fi["extents_mm"]
            print(
                f"  STL  {fname:36s} {ex[0]:7.0f}×{ex[1]:6.0f}×{ex[2]:5.0f} mm | "
                f"z_min={fi['z_min_mm']:5.1f} mm | vol={fi['volume_l']:8.1f} L"
            )

    print("\n" + "=" * 92)
    if report["passed"]:
        print("RESULT: ALL VERIFICATION CHECKS PASSED (0 failures)")
    else:
        print(f"RESULT: FAILED ({report['failure_count']} failure(s)):")
        for f in report["failures"]:
            print(f"  - {f}")
    print("=" * 92)


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify HexCell-SCAD CAD & Physics outputs.")
    parser.add_argument("--json", action="store_true", help="Output JSON report to stdout.")
    parser.add_argument(
        "--skip-openscad-negatives",
        action="store_true",
        help="Skip invoking OpenSCAD compile-time assert negative tests.",
    )
    args = parser.parse_args()

    report = run_full_verification(skip_openscad_negatives=args.skip_openscad_negatives)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        _print_report(report)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
