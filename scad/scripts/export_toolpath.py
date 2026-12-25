#!/usr/bin/env python3
"""
export_toolpath.py — Deterministic 3D Concrete Printing (3DCP) + Continuous
Carbon-Fiber (CCF) Toolpath Generator for HexCell Structural Battery Tiles.

Matches lib/hex_math.scad and lib/extrusion_3dcp.scad geometry to < 0.01 mm
so Blender EEVEE and Three.js animations trace the exact CAD bead centerlines.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

# Canonical parameters (exact match to scad/lib/params.scad)
TILE_FLAT_TO_FLAT = 300.0
TILE_HEIGHT = 60.0
TILE_CORNER_CHAMFER = 6.0
BASE_BARRIER_T = 10.0
WEAR_CAP_T = 12.0
OUTER_SHELL_WALL_T = 24.0
ISOLATION_RING_T = 8.0
NOZZLE_DIAMETER = 12.0
LAYER_HEIGHT = 5.0
BEAD_WIDTH = 12.0
CF_TOW_DIAMETER = 1.6
ELECTROLYTE_SEP_T = 5.0
N_CELL_STACKS = 3


def hex_vertices_2d(w: float, chamfer: float = 0.0) -> list[tuple[float, float]]:
    """Exact Python mirror of lib/hex_math.scad:hex_vertices_2d(w, chamfer)."""
    R = w / math.sqrt(3.0)
    s = w / math.sqrt(3.0)
    c = min(max(0.0, chamfer), s * 0.35)
    raw = [
        (R * math.cos(math.radians(k * 60.0)), R * math.sin(math.radians(k * 60.0)))
        for k in range(6)
    ]
    if c <= 1e-4:
        return raw

    out: list[tuple[float, float]] = []
    for k in range(6):
        p_prev = raw[(k + 5) % 6]
        p_curr = raw[k]
        p_next = raw[(k + 1) % 6]

        d_in = (p_prev[0] - p_curr[0], p_prev[1] - p_curr[1])
        d_out = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        n_in = math.hypot(*d_in)
        n_out = math.hypot(*d_out)
        u_in = (d_in[0] / n_in, d_in[1] / n_in)
        u_out = (d_out[0] / n_out, d_out[1] / n_out)

        out.append((p_curr[0] + u_in[0] * c, p_curr[1] + u_in[1] * c))
        out.append((p_curr[0] + u_out[0] * c, p_curr[1] + u_out[1] * c))
    return out


def densify_closed_loop(
    pts2: list[tuple[float, float]], z: float, step_mm: float = 24.0
) -> list[list[float]]:
    """Return closed polyline [x, y, z] waypoints with smooth uniform segment spacing."""
    out: list[list[float]] = []
    n = len(pts2)
    for i in range(n):
        x0, y0 = pts2[i]
        x1, y1 = pts2[(i + 1) % n]
        seg_len = math.hypot(x1 - x0, y1 - y0)
        n_sub = max(1, int(round(seg_len / step_mm)))
        for k in range(n_sub):
            t = k / n_sub
            out.append(
                [
                    round(x0 + (x1 - x0) * t, 3),
                    round(y0 + (y1 - y0) * t, 3),
                    round(z, 3),
                ]
            )
    # Close loop exactly onto start vertex
    out.append([round(pts2[0][0], 3), round(pts2[0][1], 3), round(z, 3)])
    return out


def concentric_hex_infill(
    w_outer: float, w_min: float, step_w: float, z: float
) -> list[list[float]]:
    """Generate continuous concentric hexagonal spiral infill from w_outer down to w_min."""
    pts: list[list[float]] = []
    w = w_outer
    while w >= w_min:
        chamfer = max(1.0, TILE_CORNER_CHAMFER * (w / TILE_FLAT_TO_FLAT))
        loop = densify_closed_loop(hex_vertices_2d(w, chamfer), z, step_mm=30.0)
        pts.extend(loop)
        w -= 2.0 * step_w
    return pts


def cf_zigzag_hex_lattice(flat_w: float, z: float, pitch: float = 22.0) -> list[list[float]]:
    """Continuous CCF tow deposition path inside active hex core (outer ring + clipped boustrophedon)."""
    chamfer = 3.5
    pts = densify_closed_loop(hex_vertices_2d(flat_w, chamfer), z, step_mm=28.0)

    # Clipped boustrophedon serpentine across active flat-top hex interior
    half_y = flat_w / 2.0 - 10.0
    n_lines = int(math.floor((2.0 * half_y) / pitch))
    y_start = -0.5 * n_lines * pitch
    for idx in range(n_lines + 1):
        y = y_start + idx * pitch
        # For a flat-top hex of flat-to-flat w, max |x| at height y is:
        # |x| <= (w / sqrt(3)) - |y| / sqrt(3)
        x_lim = max(8.0, (flat_w - abs(y)) / math.sqrt(3.0) - 8.0)
        x_left, x_right = -x_lim, x_lim
        if idx % 2 == 0:
            pts.append([round(x_left, 3), round(y, 3), round(z, 3)])
            pts.append([round(x_right, 3), round(y, 3), round(z, 3)])
        else:
            pts.append([round(x_right, 3), round(y, 3), round(z, 3)])
            pts.append([round(x_left, 3), round(y, 3), round(z, 3)])
    return pts


def cf_layer_z_centers() -> list[tuple[float, str]]:
    """Exact Z elevations of the 6 alternating CF layers matching electrode_stack.scad."""
    cav_h = TILE_HEIGHT - BASE_BARRIER_T - WEAR_CAP_T
    tot_h = 2 * N_CELL_STACKS * CF_TOW_DIAMETER + (2 * N_CELL_STACKS - 1) * ELECTROLYTE_SEP_T
    margin = (cav_h - tot_h) / 2.0
    pitch = CF_TOW_DIAMETER + ELECTROLYTE_SEP_T
    out: list[tuple[float, str]] = []
    for idx in range(2 * N_CELL_STACKS):
        zc = BASE_BARRIER_T + margin + CF_TOW_DIAMETER / 2.0 + idx * pitch
        mat = "cf_anode" if idx % 2 == 0 else "cf_cathode"
        out.append((round(zc, 3), mat))
    return out


def build_toolpath() -> dict:
    w_outer_bead = TILE_FLAT_TO_FLAT - BEAD_WIDTH          # 288.0 mm
    w_inner_bead = TILE_FLAT_TO_FLAT - 3.0 * BEAD_WIDTH    # 264.0 mm
    w_active = TILE_FLAT_TO_FLAT - 2 * OUTER_SHELL_WALL_T - 2 * ISOLATION_RING_T - 8.0  # 228.0 mm

    raw_passes: list[tuple[float, str, bool, list[list[float]]]] = []

    # 1. Base barrier courses (2 concrete layers: z = 2.5, 7.5 mm)
    for z in (2.5, 7.5):
        pts = concentric_hex_infill(w_outer_bead, 48.0, BEAD_WIDTH * 1.4, z)
        raw_passes.append((z, "base_concrete", False, pts))

    # 2. Containment walls (z = 12.5 .. 47.5 mm, 8 courses)
    for k in range(8):
        z = BASE_BARRIER_T + (k + 0.5) * LAYER_HEIGHT
        # Double-bead structural concrete perimeter wall (matches hex_3dcp_wall_stack exactly)
        wall_pts = (
            densify_closed_loop(
                hex_vertices_2d(
                    w_outer_bead,
                    TILE_CORNER_CHAMFER * (w_outer_bead / TILE_FLAT_TO_FLAT),
                ),
                z,
                step_mm=24.0,
            )
            + densify_closed_loop(
                hex_vertices_2d(
                    w_inner_bead,
                    TILE_CORNER_CHAMFER * (w_inner_bead / TILE_FLAT_TO_FLAT),
                ),
                z,
                step_mm=24.0,
            )
        )
        raw_passes.append((z, "wall_concrete", False, wall_pts))

    # 3. Continuous Carbon-Fiber (CCF) co-extrusion electrode layers (A0, C0, A1, C1, A2, C2)
    cf_layers = cf_layer_z_centers()
    cf_zs = [zc for zc, _ in cf_layers]
    for zc, cf_mat in cf_layers:
        cf_pts = cf_zigzag_hex_lattice(w_active - 4.0, zc, pitch=24.0)
        raw_passes.append((zc, cf_mat, True, cf_pts))

    # 2b. Alkaline cementitious electrolyte separator passes strictly MIDWAY between CF layers
    #     Eliminates V3 same-Z collision (z=12.5 mm electrolyte vs cf_anode)!
    elec_zs = [round(BASE_BARRIER_T + 0.8, 3)]
    for i in range(len(cf_zs) - 1):
        elec_zs.append(round((cf_zs[i] + cf_zs[i + 1]) / 2.0, 3))
    elec_zs.append(round(TILE_HEIGHT - WEAR_CAP_T - 0.8, 3))
    for z_e in elec_zs:
        assert all(abs(z_e - zc) >= 1.2 for zc in cf_zs), (
            f"Electrolyte Z={z_e} collides with CF electrode layer Zs={cf_zs}"
        )
        elec_pts = concentric_hex_infill(w_active, 44.0, BEAD_WIDTH * 1.6, z_e)
        raw_passes.append((z_e, "electrolyte_core", False, elec_pts))

    # 4. Top traffic wear cap courses (z = 52.5, 57.5 mm)
    for z in (52.5, 57.5):
        cap_w = w_outer_bead if z < 55.0 else (w_outer_bead - 4.0)
        pts = concentric_hex_infill(cap_w, 48.0, BEAD_WIDTH * 1.4, z)
        raw_passes.append((z, "wear_cap_concrete", False, pts))

    # Sort strictly by monotonically non-decreasing z_mm (preserving wall -> electrolyte -> cf order at equal Z)
    mat_order = {
        "base_concrete": 0,
        "wall_concrete": 1,
        "electrolyte_core": 2,
        "cf_anode": 3,
        "cf_cathode": 4,
        "wear_cap_concrete": 5,
    }
    raw_passes.sort(key=lambda item: (item[0], mat_order.get(item[1], 9)))

    layers = []
    for idx, (z, mat, cf_active, pts) in enumerate(raw_passes):
        layers.append(
            {
                "layer_idx": idx,
                "z_mm": round(z, 3),
                "material": mat,
                "cf_active": cf_active,
                "points": pts,
            }
        )

    return {
        "unit": "mm",
        "tile_height_mm": TILE_HEIGHT,
        "layer_height_mm": LAYER_HEIGHT,
        "nozzle_diameter_mm": NOZZLE_DIAMETER,
        "layers": layers,
    }


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    out_path = repo_root / "config" / "toolpath_3dcp.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    payload = build_toolpath()
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    total_pts = sum(len(layer["points"]) for layer in payload["layers"])
    cf_layers = sum(1 for layer in payload["layers"] if layer["cf_active"])
    print(
        f"Wrote {out_path} ({len(payload['layers'])} passes, {cf_layers} CF layers, {total_pts} waypoints)"
    )


if __name__ == "__main__":
    main()
