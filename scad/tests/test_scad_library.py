"""
Pytest verification suite for Plan 1 (HexCell-SCAD).

Owned by scad-verifier. Run via:
    uv run --python 3.12 --with numpy --with trimesh --with pytest --with scipy \
        pytest scad/tests/test_scad_library.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

# Ensure scad/scripts is importable
SCAD_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SCAD_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import verify_scad as vs  # noqa: E402


# ---------------------------------------------------------------------------
# Session-Scoped Fixtures (load each STL once for fast test execution)
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def loaded_parts() -> dict[str, tuple[vs.MeshAudit, object]]:
    out = {}
    for name in vs.EXPECTED_PARTS:
        path = vs.PARTS_DIR / name
        if path.exists() and path.stat().st_size > 0:
            out[name] = vs.audit_stl_mesh(path)
    return out


@pytest.fixture(scope="session")
def loaded_assemblies() -> dict[str, tuple[vs.MeshAudit, object]]:
    out = {}
    for name in vs.EXPECTED_STL_ASSEMBLIES:
        path = vs.ASSEMBLIES_DIR / name
        if path.exists() and path.stat().st_size > 0:
            out[name] = vs.audit_stl_mesh(path)
    return out


@pytest.fixture(scope="session")
def tile_metrics_data() -> dict:
    path = vs.CONFIG_DIR / "tile_metrics.json"
    assert path.exists(), f"Missing {path}"
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1. Export Inventory Checks (34 Parts + 8 Assemblies + 11 Renders + 2 JSONs)
# ---------------------------------------------------------------------------

class TestExportInventory:
    @pytest.mark.parametrize("filename", vs.EXPECTED_PARTS)
    def test_part_stl_exists_and_nonempty(self, filename: str) -> None:
        path = vs.PARTS_DIR / filename
        assert path.exists(), f"Missing expected per-material part STL: {path}"
        assert path.stat().st_size > 84, f"Part STL appears empty/header-only: {path}"

    @pytest.mark.parametrize("filename", vs.EXPECTED_ASSEMBLIES)
    def test_assembly_export_exists_and_nonempty(self, filename: str) -> None:
        path = vs.ASSEMBLIES_DIR / filename
        assert path.exists(), f"Missing expected assembly export: {path}"
        assert path.stat().st_size > 100, f"Assembly export appears empty: {path}"

    def test_cutaway_3mf_archive_valid(self) -> None:
        info = vs.audit_3mf_archive(vs.ASSEMBLIES_DIR / "hex_tile_cutaway.3mf")
        assert info["valid"], f"Invalid 3MF archive: {info}"
        assert info["triangles"] > 100, f"Too few triangles in 3MF: {info}"

    @pytest.mark.parametrize("filename", vs.EXPECTED_RENDERS)
    def test_render_png_exists_and_valid(self, filename: str) -> None:
        info = vs.audit_png_render(vs.RENDERS_DIR / filename)
        assert info["valid"], f"Invalid/corrupted PNG render: {info}"

    def test_config_jsons_exist(self) -> None:
        for name in ["tile_metrics.json", "toolpath_3dcp.json"]:
            path = vs.CONFIG_DIR / name
            assert path.exists(), f"Missing config JSON: {path}"
            assert path.stat().st_size > 50, f"Config JSON too small/empty: {path}"


# ---------------------------------------------------------------------------
# 2. Watertight Manifold, Signed Volume & Bounding Box Checks
# ---------------------------------------------------------------------------

class TestWatertightManifoldAndBounds:
    @pytest.mark.parametrize("filename", vs.EXPECTED_PARTS)
    def test_part_watertight_manifold_and_positive_volume(
        self, filename: str, loaded_parts: dict
    ) -> None:
        assert filename in loaded_parts, f"Part STL missing or unloadable: {filename}"
        audit, _ = loaded_parts[filename]
        assert audit.is_watertight, (
            f"{filename} is NOT watertight (boundary={audit.boundary_edges}, "
            f"non_manifold={audit.non_manifold_edges})"
        )
        assert audit.boundary_edges == 0, f"{filename} has {audit.boundary_edges} boundary edges"
        assert audit.non_manifold_edges == 0, (
            f"{filename} has {audit.non_manifold_edges} non-manifold edges"
        )
        assert audit.is_winding_consistent, f"{filename} has inconsistent face winding"
        assert audit.volume_mm3 > 0.0, (
            f"{filename} has non-positive signed volume: {audit.volume_mm3:.3f} mm³"
        )

    @pytest.mark.parametrize("filename", vs.EXPECTED_STL_ASSEMBLIES)
    def test_assembly_watertight_manifold_and_positive_volume(
        self, filename: str, loaded_assemblies: dict
    ) -> None:
        assert filename in loaded_assemblies, f"Assembly STL missing or unloadable: {filename}"
        audit, _ = loaded_assemblies[filename]
        assert audit.is_watertight, (
            f"{filename} is NOT watertight (boundary={audit.boundary_edges}, "
            f"non_manifold={audit.non_manifold_edges})"
        )
        assert audit.boundary_edges == 0, f"{filename} has {audit.boundary_edges} boundary edges"
        assert audit.non_manifold_edges == 0, (
            f"{filename} has {audit.non_manifold_edges} non-manifold edges"
        )
        assert audit.is_winding_consistent, f"{filename} has inconsistent face winding"
        assert audit.volume_mm3 > 0.0, (
            f"{filename} has non-positive signed volume: {audit.volume_mm3:.3f} mm³"
        )

    def test_assembled_tile_dimensions_and_origin(self, loaded_assemblies: dict) -> None:
        audit, _ = loaded_assemblies["hex_tile_assembled.stl"]
        dx, dy, dz = audit.extents_mm
        x0, y0, z0 = audit.bbox_min
        x1, y1, z1 = audit.bbox_max
        cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)

        assert 295.0 <= min(dx, dy) <= 345.0, (
            f"Unexpected hex flat-to-flat span: {dx:.2f} × {dy:.2f} mm (expected ~300 mm)"
        )
        assert 320.0 <= max(dx, dy) <= 385.0, (
            f"Unexpected hex corner-to-corner span: {dx:.2f} × {dy:.2f} mm (expected ~346 mm)"
        )
        assert 58.0 <= dz <= 62.5, f"Unexpected tile height: {dz:.2f} mm (expected 60.0 mm)"
        assert -1.0 <= z0 <= 1.0, f"Tile bottom Z={z0:.3f} mm should sit at Z=0"
        assert 58.0 <= z1 <= 62.5, f"Tile top Z={z1:.3f} mm should be at Z=60 mm"
        assert abs(cx) <= 15.0 and abs(cy) <= 15.0, (
            f"Tile center ({cx:.2f}, {cy:.2f}) deviates from origin (0, 0)"
        )

    @pytest.mark.parametrize(
        "filename",
        [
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
            "tile_airflow_diverter.stl",
        ],
    )
    def test_tile_subparts_within_canonical_envelope(
        self, filename: str, loaded_parts: dict
    ) -> None:
        assert filename in loaded_parts, f"Tile subpart STL missing: {filename}"
        audit, _ = loaded_parts[filename]
        x0, y0, z0 = audit.bbox_min
        x1, y1, z1 = audit.bbox_max
        assert x0 >= -205.0 and x1 <= 205.0, f"{filename} X bounds [{x0:.1f}, {x1:.1f}] outside tile"
        assert y0 >= -205.0 and y1 <= 205.0, f"{filename} Y bounds [{y0:.1f}, {y1:.1f}] outside tile"
        assert z0 >= -1.5 and z1 <= 63.0, f"{filename} Z bounds [{z0:.1f}, {z1:.1f}] outside [0, 60]"

    def test_printer_nozzle_tip_at_origin(self, loaded_parts: dict) -> None:
        audit, _ = loaded_parts["printer_nozzle_head.stl"]
        x0, y0, z0 = audit.bbox_min
        x1, y1, z1 = audit.bbox_max
        assert -2.0 <= z0 <= 2.0, f"Nozzle tip should be at Z=0, got z_min={z0:.3f} mm"
        assert z1 >= 25.0, f"Nozzle assembly too short: z_max={z1:.2f} mm"
        assert x0 <= 0.0 <= x1 and y0 <= 0.0 <= y1, (
            f"Nozzle XY bbox [{x0:.1f},{x1:.1f}]×[{y0:.1f},{y1:.1f}] should bracket origin (0,0)"
        )

    def test_7tile_array_footprint_and_non_overlap(self, loaded_assemblies: dict) -> None:
        arr_audit, _ = loaded_assemblies["hex_array_7tile.stl"]
        tile_audit, _ = loaded_assemblies["hex_tile_assembled.stl"]
        dx, dy, dz = arr_audit.extents_mm
        assert max(dx, dy) >= 820.0, f"7-tile array XY span {dx:.1f}×{dy:.1f} mm too small"
        assert dz >= 58.0, f"7-tile array height {dz:.1f} mm < 58 mm"
        assert arr_audit.volume_mm3 >= tile_audit.volume_mm3 * 6.2, (
            f"7-tile array volume {arr_audit.volume_l:.2f} L < 6.2x single tile "
            f"({tile_audit.volume_l:.2f} L) — indicates unintended tile overlap"
        )


# ---------------------------------------------------------------------------
# 3. Critical Electrical Short-Circuit Clearance Audit
# ---------------------------------------------------------------------------

class TestElectricalShortCircuitAudit:
    def test_stacked_cf_anode_cathode_no_short(self, loaded_parts: dict) -> None:
        _, anode = loaded_parts["tile_cf_anode.stl"]
        _, cathode = loaded_parts["tile_cf_cathode.stl"]
        res = vs.compute_exact_mesh_clearance(
            anode,
            cathode,
            pair_name="stacked_cf_anode_vs_cathode",
            mesh_a_name="tile_cf_anode.stl",
            mesh_b_name="tile_cf_cathode.stl",
            threshold_mm=vs.MIN_ELECTRODE_SEPARATION_MM,
        )
        assert not res.penetration_detected, (
            "ELECTRICAL SHORT: tile_cf_anode.stl penetrates tile_cf_cathode.stl!"
        )
        assert res.min_distance_mm >= vs.MIN_ELECTRODE_SEPARATION_MM, (
            f"ELECTRICAL SHORT RISK: stacked CF anode-cathode separation is "
            f"{res.min_distance_mm:.3f} mm (< {vs.MIN_ELECTRODE_SEPARATION_MM} mm) "
            f"between {res.closest_point_a} and {res.closest_point_b}"
        )

    def test_interdigitated_cf_anode_cathode_no_short(self, loaded_parts: dict) -> None:
        _, anode = loaded_parts["tile_cf_anode_interdig.stl"]
        _, cathode = loaded_parts["tile_cf_cathode_interdig.stl"]
        res = vs.compute_exact_mesh_clearance(
            anode,
            cathode,
            pair_name="interdig_cf_anode_vs_cathode",
            mesh_a_name="tile_cf_anode_interdig.stl",
            mesh_b_name="tile_cf_cathode_interdig.stl",
            threshold_mm=vs.MIN_ELECTRODE_SEPARATION_MM,
        )
        assert not res.penetration_detected, (
            "ELECTRICAL SHORT: tile_cf_anode_interdig.stl penetrates tile_cf_cathode_interdig.stl!"
        )
        assert res.min_distance_mm >= vs.MIN_ELECTRODE_SEPARATION_MM, (
            f"ELECTRICAL SHORT RISK: interdigitated CF anode-cathode separation is "
            f"{res.min_distance_mm:.3f} mm (< {vs.MIN_ELECTRODE_SEPARATION_MM} mm) "
            f"between {res.closest_point_a} and {res.closest_point_b}"
        )

    def test_positive_negative_busbars_isolated(self, loaded_parts: dict) -> None:
        _, pos = loaded_parts["tile_busbar_pos.stl"]
        _, neg = loaded_parts["tile_busbar_neg.stl"]
        res = vs.compute_exact_mesh_clearance(
            pos,
            neg,
            pair_name="busbar_pos_vs_neg",
            mesh_a_name="tile_busbar_pos.stl",
            mesh_b_name="tile_busbar_neg.stl",
            threshold_mm=vs.MIN_BUSBAR_SEPARATION_MM,
        )
        assert not res.penetration_detected, "ELECTRICAL SHORT: busbar_pos penetrates busbar_neg!"
        assert res.min_distance_mm >= vs.MIN_BUSBAR_SEPARATION_MM, (
            f"Busbar + / - separation {res.min_distance_mm:.2f} mm < {vs.MIN_BUSBAR_SEPARATION_MM} mm"
        )

    @pytest.mark.parametrize(
        "label,elec_name,opp_bus_name",
        [
            ("stacked_anode_vs_pos_busbar", "tile_cf_anode.stl", "tile_busbar_pos.stl"),
            ("stacked_cathode_vs_neg_busbar", "tile_cf_cathode.stl", "tile_busbar_neg.stl"),
            ("interdig_anode_vs_pos_busbar", "tile_cf_anode_interdig.stl", "tile_busbar_pos.stl"),
            ("interdig_cathode_vs_neg_busbar", "tile_cf_cathode_interdig.stl", "tile_busbar_neg.stl"),
        ],
    )
    def test_electrode_isolated_from_opposite_polarity_busbar(
        self, label: str, elec_name: str, opp_bus_name: str, loaded_parts: dict
    ) -> None:
        _, elec = loaded_parts[elec_name]
        _, opp_bus = loaded_parts[opp_bus_name]
        res = vs.compute_exact_mesh_clearance(
            elec,
            opp_bus,
            pair_name=label,
            mesh_a_name=elec_name,
            mesh_b_name=opp_bus_name,
            threshold_mm=vs.MIN_CROSS_POLARITY_BUSBAR_MM,
        )
        assert not res.penetration_detected, f"CROSS-POLARITY SHORT: {elec_name} touches {opp_bus_name}!"
        assert res.min_distance_mm >= vs.MIN_CROSS_POLARITY_BUSBAR_MM, (
            f"{label}: separation {res.min_distance_mm:.3f} mm < {vs.MIN_CROSS_POLARITY_BUSBAR_MM} mm"
        )

    @pytest.mark.parametrize(
        "label,target_name",
        [
            ("diverter_vs_stacked_anode", "tile_cf_anode.stl"),
            ("diverter_vs_stacked_cathode", "tile_cf_cathode.stl"),
            ("diverter_vs_interdig_anode", "tile_cf_anode_interdig.stl"),
            ("diverter_vs_interdig_cathode", "tile_cf_cathode_interdig.stl"),
            ("diverter_vs_busbar_pos", "tile_busbar_pos.stl"),
            ("diverter_vs_busbar_neg", "tile_busbar_neg.stl"),
        ],
    )
    def test_airflow_diverter_isolated_from_electrodes_and_busbars(
        self, label: str, target_name: str, loaded_parts: dict
    ) -> None:
        assert "tile_airflow_diverter.stl" in loaded_parts, (
            "Missing tile_airflow_diverter.stl for electrical isolation audit"
        )
        _, diverter = loaded_parts["tile_airflow_diverter.stl"]
        _, target = loaded_parts[target_name]
        res = vs.compute_exact_mesh_clearance(
            diverter,
            target,
            pair_name=label,
            mesh_a_name="tile_airflow_diverter.stl",
            mesh_b_name=target_name,
            threshold_mm=vs.MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM,
        )
        assert not res.penetration_detected, (
            f"ELECTRICAL SHORT: tile_airflow_diverter.stl penetrates {target_name}!"
        )
        assert res.min_distance_mm >= vs.MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM, (
            f"{label}: separation {res.min_distance_mm:.3f} mm < "
            f"{vs.MIN_DIVERTER_ELECTRICAL_CLEARANCE_MM} mm"
        )


class TestAdjacentTileMatingClearance:
    @pytest.mark.parametrize(
        "part_name",
        [
            "tile_base_concrete.stl",
            "tile_walls_concrete_beads.stl",
            "tile_walls_concrete_smooth.stl",
            "tile_wear_cap.stl",
            "tile_epdm_gasket.stl",
            "tile_airflow_diverter.stl",
        ],
    )
    def test_adjacent_tile_zero_clash_at_canonical_pitch(
        self, part_name: str, loaded_parts: dict
    ) -> None:
        assert part_name in loaded_parts, f"Missing {part_name} for neighbor mating check"
        _, mesh = loaded_parts[part_name]
        res = vs.compute_neighbor_mating_clearance(mesh, part_name)
        assert not res.penetration_detected, (
            f"MECHANICAL CLASH: adjacent {part_name} tiles penetrate at pitch 303 mm "
            f"(near {res.closest_point_a})!"
        )
        assert res.min_distance_mm >= vs.MIN_NEIGHBOR_MATING_CLEARANCE_MM, (
            f"Insufficient mating clearance for {part_name}: {res.min_distance_mm:.3f} mm "
            f"(< {vs.MIN_NEIGHBOR_MATING_CLEARANCE_MM} mm)"
        )

    def test_vertical_lego_stack_zero_clash(self, loaded_parts: dict) -> None:
        _, wear_cap = loaded_parts["tile_wear_cap.stl"]
        _, base_conc = loaded_parts["tile_base_concrete.stl"]
        res = vs.compute_vertical_lego_stack_clearance(wear_cap, base_conc)
        assert not res.penetration_detected, (
            "VERTICAL LEGO STACK CLASH: tile_wear_cap.stl penetrates stacked tile_base_concrete.stl!"
        )
        assert res.passed, (
            f"Vertical LEGO boss/socket clearance failed: {res.min_distance_mm:.3f} mm "
            f"(< {res.threshold_mm:.2f} mm)"
        )


# ---------------------------------------------------------------------------
# 4. OpenSCAD Compile-Time assert() Negative Tests
# ---------------------------------------------------------------------------

class TestOpenScadCompileTimeAsserts:
    @pytest.mark.parametrize("override,desc", vs.NEGATIVE_ASSERT_CASES)
    def test_invalid_parameter_fails_compile_assert(self, override: str, desc: str) -> None:
        res = vs.run_openscad_negative_assert(override, desc)
        assert res.returncode != 0, (
            f"OpenSCAD unexpectedly succeeded with invalid -D '{override}' ({desc})!"
        )
        assert res.assertion_triggered, (
            f"OpenSCAD exited {res.returncode} for -D '{override}', but did not emit a clear "
            f"assertion error message. Output:\n{res.output_snippet}"
        )

    @pytest.mark.parametrize("view_mode", vs.MAIN_VIEW_MODES)
    def test_main_scad_view_mode_compiles_without_warnings(self, view_mode: str) -> None:
        ok, msg = vs.check_main_view_mode_clean(view_mode)
        assert ok, f"scad/main.scad view_mode='{view_mode}' emitted warnings/errors:\n{msg}"


# ---------------------------------------------------------------------------
# 5. Physics & 3DCP Toolpath Cross-Checks
# ---------------------------------------------------------------------------

class TestPhysicsAndToolpathCrossCheck:
    def test_tile_metrics_json_physics_and_stl_volume_consistency(
        self, loaded_assemblies: dict, loaded_parts: dict
    ) -> None:
        assembled_audit = loaded_assemblies["hex_tile_assembled.stl"][0]
        active_vol_l = sum(
            loaded_parts[k][0].volume_l
            for k in [
                "tile_electrolyte_core.stl",
                "tile_cf_anode.stl",
                "tile_cf_cathode.stl",
                "tile_isolation_rings.stl",
            ]
            if k in loaded_parts
        )
        ok, errors, info = vs.validate_tile_metrics(
            vs.CONFIG_DIR / "tile_metrics.json",
            assembled_audit=assembled_audit,
            active_stl_volume_l=active_vol_l,
        )
        assert ok, "tile_metrics.json validation failed:\n  - " + "\n  - ".join(errors)

    def test_toolpath_3dcp_json_bounds_and_monotonic_z(
        self, loaded_assemblies: dict
    ) -> None:
        assembled_audit = loaded_assemblies["hex_tile_assembled.stl"][0]
        ok, errors, info = vs.validate_toolpath_3dcp(
            vs.CONFIG_DIR / "toolpath_3dcp.json",
            assembled_audit=assembled_audit,
        )
        assert ok, "toolpath_3dcp.json validation failed:\n  - " + "\n  - ".join(errors)


# ---------------------------------------------------------------------------
# 6. Desktop FDM Build-Plate Fit Checks (250 × 250 mm, Z >= 0)
# ---------------------------------------------------------------------------

class TestDesktopFdmPrintPlates:
    @pytest.mark.parametrize(
        "filename",
        ["formwork_mold_plate.stl", "demo_cutaway_plate.stl"],
    )
    def test_fdm_plate_fits_250mm_bed_and_sits_on_z0(
        self, filename: str, loaded_assemblies: dict
    ) -> None:
        audit, _ = loaded_assemblies[filename]
        dx, dy, dz = audit.extents_mm
        z_min = audit.bbox_min[2]
        assert dx <= vs.FDM_BUILD_PLATE_XY_MM + 0.05, (
            f"{filename} X extent {dx:.2f} mm exceeds 250 mm FDM build plate"
        )
        assert dy <= vs.FDM_BUILD_PLATE_XY_MM + 0.05, (
            f"{filename} Y extent {dy:.2f} mm exceeds 250 mm FDM build plate"
        )
        assert dz <= vs.FDM_BUILD_PLATE_Z_MM + 0.05, (
            f"{filename} Z height {dz:.2f} mm exceeds 250 mm FDM build height"
        )
        assert z_min >= -0.05, f"{filename} sinks below build plate (z_min={z_min:.3f} mm)"
        assert z_min <= 0.5, f"{filename} floats above build plate (z_min={z_min:.3f} mm)"

    def test_formwork_mold_plate_all_components_grounded_on_z0(
        self, loaded_assemblies: dict
    ) -> None:
        _, mesh = loaded_assemblies["formwork_mold_plate.stl"]
        comps = mesh.split(only_watertight=False)
        assert len(comps) >= 2, "Expected multiple discrete mold parts on formwork_mold_plate.stl"
        for i, comp in enumerate(comps):
            z0 = float(comp.bounds[0][2])
            assert -0.05 <= z0 <= 0.5, (
                f"formwork_mold_plate.stl component[{i}] floats/sinks at z_min={z0:.3f} mm"
            )


# ---------------------------------------------------------------------------
# 7. 3-Level Stacked LEGO Home Z-Elevation & Underground Thermal Vault Audit
# ---------------------------------------------------------------------------

class TestHome3LevelStackingAndThermalVault:
    def test_basement_level_strictly_below_z0(self, loaded_parts: dict) -> None:
        assert "home_level_underground.stl" in loaded_parts, "Missing home_level_underground.stl"
        ug, _ = loaded_parts["home_level_underground.stl"]
        assert ug.bbox_max[2] <= 5.0, (
            f"Basement (home_level_underground.stl) protrudes above Z=0: z_max={ug.bbox_max[2]:.1f} mm"
        )
        assert -4000.0 <= ug.bbox_min[2] <= -1800.0, (
            f"Basement z_min={ug.bbox_min[2]:.1f} mm outside expected [-4000, -1800] mm"
        )
        assert ug.extents_mm[2] >= 1800.0, (
            f"Basement height {ug.extents_mm[2]:.1f} mm < 1800 mm"
        )

    def test_earth_cutaway_surrounds_basement(self, loaded_parts: dict) -> None:
        assert "home_earth_cutaway.stl" in loaded_parts, "Missing home_earth_cutaway.stl"
        earth, _ = loaded_parts["home_earth_cutaway.stl"]
        assert earth.bbox_min[2] <= -1500.0, (
            f"home_earth_cutaway.stl z_min={earth.bbox_min[2]:.1f} mm too shallow for basement"
        )
        assert -100.0 <= earth.bbox_max[2] <= 350.0, (
            f"home_earth_cutaway.stl z_max={earth.bbox_max[2]:.1f} mm should align near Z=0 grade"
        )

    def test_first_floor_sits_on_z0_to_2700mm(self, loaded_parts: dict) -> None:
        assert "home_level_ground.stl" in loaded_parts, "Missing home_level_ground.stl"
        assert "home_level_underground.stl" in loaded_parts, "Missing home_level_underground.stl"
        gr, _ = loaded_parts["home_level_ground.stl"]
        ug, _ = loaded_parts["home_level_underground.stl"]
        assert -25.0 <= gr.bbox_min[2] <= 50.0, (
            f"First Floor bottom z_min={gr.bbox_min[2]:.1f} mm should sit on Z=0"
        )
        assert 2200.0 <= gr.bbox_max[2] <= 3200.0, (
            f"First Floor top z_max={gr.bbox_max[2]:.1f} mm outside [2200, 3200] mm (~2700 mm)"
        )
        assert gr.bbox_min[2] >= ug.bbox_max[2] - 50.0, (
            f"First Floor (z_min={gr.bbox_min[2]:.1f}) overlaps below Basement (z_max={ug.bbox_max[2]:.1f})"
        )

    def test_second_floor_sits_above_first_floor(self, loaded_parts: dict) -> None:
        assert "home_level_upper.stl" in loaded_parts, "Missing home_level_upper.stl"
        assert "home_level_ground.stl" in loaded_parts, "Missing home_level_ground.stl"
        up, _ = loaded_parts["home_level_upper.stl"]
        gr, _ = loaded_parts["home_level_ground.stl"]
        assert up.bbox_min[2] >= gr.bbox_max[2] - 150.0 and up.bbox_min[2] >= 2100.0, (
            f"Second Floor bottom z_min={up.bbox_min[2]:.1f} mm does not sit cleanly above "
            f"First Floor (z_max={gr.bbox_max[2]:.1f} mm)"
        )
        assert 4500.0 <= up.bbox_max[2] <= 6500.0, (
            f"Second Floor top z_max={up.bbox_max[2]:.1f} mm outside [4500, 6500] mm (~5400 mm)"
        )

    def test_swap_block_sits_in_first_floor_and_matches_metrics(
        self, loaded_parts: dict, tile_metrics_data: dict
    ) -> None:
        assert "home_swap_block.stl" in loaded_parts, "Missing home_swap_block.stl"
        assert "home_level_ground.stl" in loaded_parts, "Missing home_level_ground.stl"
        swap, _ = loaded_parts["home_swap_block.stl"]
        gr, _ = loaded_parts["home_level_ground.stl"]
        assert swap.bbox_min[2] >= gr.bbox_min[2] - 50.0 and swap.bbox_max[2] <= gr.bbox_max[2] + 50.0, (
            f"home_swap_block.stl Z=[{swap.bbox_min[2]:.1f}, {swap.bbox_max[2]:.1f}] outside First Floor"
        )
        assert 150.0 <= max(swap.extents_mm) <= 1500.0, (
            f"home_swap_block.stl max extent {max(swap.extents_mm):.1f} mm outside modular range"
        )
        home_cfg = tile_metrics_data.get("home_3level", {})
        assert "swap_block_home_mm" in home_cfg, "tile_metrics.json missing home_3level.swap_block_home_mm"
        s_pt = np.asarray(home_cfg["swap_block_home_mm"], dtype=np.float64)
        clamped = np.clip(s_pt, swap.bbox_min, swap.bbox_max)
        d_swap = float(np.linalg.norm(s_pt - clamped))
        assert d_swap <= 300.0, (
            f"swap_block_home_mm={home_cfg['swap_block_home_mm']} is {d_swap:.1f} mm from home_swap_block.stl"
        )

    def test_carbon_blocks_enclosed_inside_vault_and_basement(self, loaded_parts: dict) -> None:
        for req in ("home_carbon_blocks.stl", "home_carbon_vault.stl", "home_level_underground.stl"):
            assert req in loaded_parts, f"Missing {req}"
        blocks, _ = loaded_parts["home_carbon_blocks.stl"]
        vault, _ = loaded_parts["home_carbon_vault.stl"]
        ug, _ = loaded_parts["home_level_underground.stl"]

        assert blocks.bbox_max[2] < 0.0, (
            f"home_carbon_blocks.stl z_max={blocks.bbox_max[2]:.1f} mm must be strictly underground (Z < 0)"
        )
        assert vault.bbox_max[2] <= 10.0 and vault.bbox_min[2] >= ug.bbox_min[2] - 50.0, (
            f"home_carbon_vault.stl Z=[{vault.bbox_min[2]:.1f}, {vault.bbox_max[2]:.1f}] outside Basement"
        )
        for i, ax in enumerate(("X", "Y", "Z")):
            assert blocks.bbox_min[i] >= vault.bbox_min[i] - 5.0 and blocks.bbox_max[i] <= vault.bbox_max[i] + 5.0, (
                f"home_carbon_blocks.stl protrudes outside home_carbon_vault.stl on {ax}: "
                f"[{blocks.bbox_min[i]:.1f}, {blocks.bbox_max[i]:.1f}] vs "
                f"[{vault.bbox_min[i]:.1f}, {vault.bbox_max[i]:.1f}]"
            )
            assert blocks.bbox_min[i] >= ug.bbox_min[i] - 5.0 and blocks.bbox_max[i] <= ug.bbox_max[i] + 5.0, (
                f"home_carbon_blocks.stl protrudes outside Basement on {ax}: "
                f"[{blocks.bbox_min[i]:.1f}, {blocks.bbox_max[i]:.1f}] vs "
                f"[{ug.bbox_min[i]:.1f}, {ug.bbox_max[i]:.1f}]"
            )
            assert vault.bbox_min[i] >= ug.bbox_min[i] - 50.0 and vault.bbox_max[i] <= ug.bbox_max[i] + 50.0, (
                f"home_carbon_vault.stl protrudes outside Basement on {ax}: "
                f"[{vault.bbox_min[i]:.1f}, {vault.bbox_max[i]:.1f}] vs "
                f"[{ug.bbox_min[i]:.1f}, {ug.bbox_max[i]:.1f}]"
            )

    def test_pellet_burner_and_hvac_vertical_routing(self, loaded_parts: dict) -> None:
        for req in (
            "home_pellet_burner.stl",
            "home_hvac_hot_air.stl",
            "home_hvac_cooling.stl",
            "home_level_underground.stl",
        ):
            assert req in loaded_parts, f"Missing {req}"
        pellet, _ = loaded_parts["home_pellet_burner.stl"]
        hot_air, _ = loaded_parts["home_hvac_hot_air.stl"]
        cooling, _ = loaded_parts["home_hvac_cooling.stl"]
        ug, _ = loaded_parts["home_level_underground.stl"]

        assert ug.bbox_min[2] - 50.0 <= pellet.bbox_min[2] <= -500.0, (
            f"home_pellet_burner.stl bottom z_min={pellet.bbox_min[2]:.1f} mm not seated in Basement"
        )
        assert hot_air.bbox_min[2] < -200.0 and hot_air.bbox_max[2] > 1500.0, (
            f"home_hvac_hot_air.stl Z=[{hot_air.bbox_min[2]:.1f}, {hot_air.bbox_max[2]:.1f}] "
            f"must connect Basement thermal core to upper floors"
        )
        assert cooling.bbox_min[2] < -500.0 and cooling.bbox_max[2] > 0.0, (
            f"home_hvac_cooling.stl Z=[{cooling.bbox_min[2]:.1f}, {cooling.bbox_max[2]:.1f}] "
            f"must couple subsoil intake to above-ground cooling distribution"
        )

    def test_solar_array_and_wind_mast_on_upper_roof(self, loaded_parts: dict) -> None:
        for req in ("home_solar_array.stl", "home_wind_mast.stl", "home_level_upper.stl"):
            assert req in loaded_parts, f"Missing {req}"
        solar, solar_mesh = loaded_parts["home_solar_array.stl"]
        mast, mast_mesh = loaded_parts["home_wind_mast.stl"]
        up, _ = loaded_parts["home_level_upper.stl"]

        solar_med_z = float(np.median(solar_mesh.vertices[:, 2]))
        mast_med_z = float(np.median(mast_mesh.vertices[:, 2]))
        assert solar.bbox_max[2] >= up.bbox_max[2] - 100.0 and solar_med_z >= up.bbox_max[2] - 800.0, (
            f"home_solar_array.stl (z_max={solar.bbox_max[2]:.1f}, median_z={solar_med_z:.1f}) "
            f"does not sit on upper roof (z_max={up.bbox_max[2]:.1f})"
        )
        assert mast.bbox_max[2] >= up.bbox_max[2] + 400.0 and mast_med_z >= up.bbox_max[2] - 400.0, (
            f"home_wind_mast.stl (z_max={mast.bbox_max[2]:.1f}, median_z={mast_med_z:.1f}) "
            f"does not sit on/rise above upper roof (z_max={up.bbox_max[2]:.1f})"
        )
        assert mast.bbox_min[2] >= up.bbox_min[2], (
            f"home_wind_mast.stl bottom z_min={mast.bbox_min[2]:.1f} drops below Second Floor"
        )

    def test_lego_home_3level_assembled_full_height(self, loaded_assemblies: dict) -> None:
        assert "lego_home_3level_assembled.stl" in loaded_assemblies, (
            "Missing lego_home_3level_assembled.stl"
        )
        home_asm, _ = loaded_assemblies["lego_home_3level_assembled.stl"]
        assert home_asm.bbox_min[2] <= -1800.0, (
            f"lego_home_3level_assembled.stl z_min={home_asm.bbox_min[2]:.1f} mm missing underground Basement"
        )
        assert home_asm.bbox_max[2] >= 5500.0, (
            f"lego_home_3level_assembled.stl z_max={home_asm.bbox_max[2]:.1f} mm missing roof/renewables"
        )
        assert home_asm.extents_mm[2] >= 7500.0, (
            f"lego_home_3level_assembled.stl total height {home_asm.extents_mm[2]:.1f} mm < 7500 mm"
        )
        assert max(home_asm.extents_mm[0], home_asm.extents_mm[1]) >= 4000.0, (
            f"lego_home_3level_assembled.stl XY footprint {home_asm.extents_mm[:2]} too small"
        )


# ---------------------------------------------------------------------------
# 8. Wind Rotor Local Pivot & World Nacelle Alignment Audit
# ---------------------------------------------------------------------------

class TestWindRotorPivotAudit:
    def test_wind_rotor_centered_around_local_origin(
        self, loaded_parts: dict, tile_metrics_data: dict
    ) -> None:
        for req in ("home_wind_rotor.stl", "home_wind_mast.stl", "home_level_upper.stl"):
            assert req in loaded_parts, f"Missing {req}"
        rotor_audit, rotor_mesh = loaded_parts["home_wind_rotor.stl"]
        mast_audit, mast_mesh = loaded_parts["home_wind_mast.stl"]
        upper_audit, _ = loaded_parts["home_level_upper.stl"]

        ok, errors, info = vs.audit_wind_rotor_pivot(
            rotor_audit, rotor_mesh, mast_audit, mast_mesh, upper_audit, tile_metrics_data
        )
        local_errs = [e for e in errors if "home_wind_rotor.stl" in e]
        assert not local_errs, (
            "Wind rotor local [0,0,0] hub centering audit failed:\n  - "
            + "\n  - ".join(local_errs)
            + f"\nInfo: {info}"
        )

    def test_wind_hub_mm_sits_at_nacelle_nose_and_clears_roof(
        self, loaded_parts: dict, tile_metrics_data: dict
    ) -> None:
        for req in ("home_wind_rotor.stl", "home_wind_mast.stl", "home_level_upper.stl"):
            assert req in loaded_parts, f"Missing {req}"
        rotor_audit, rotor_mesh = loaded_parts["home_wind_rotor.stl"]
        mast_audit, mast_mesh = loaded_parts["home_wind_mast.stl"]
        upper_audit, _ = loaded_parts["home_level_upper.stl"]

        ok, errors, info = vs.audit_wind_rotor_pivot(
            rotor_audit, rotor_mesh, mast_audit, mast_mesh, upper_audit, tile_metrics_data
        )
        assert ok, (
            "Wind rotor / nacelle hub alignment failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )


# ---------------------------------------------------------------------------
# 9. Shipping Pallet Freight & Pickup-Bed Logistics Audit
# ---------------------------------------------------------------------------

class TestShippingPalletLogistics:
    @pytest.mark.parametrize(
        "source,filename",
        [
            ("parts", "shipping_pallet_stack.stl"),
            ("assemblies", "shipping_pallet_assembled.stl"),
        ],
    )
    def test_shipping_pallet_fits_standard_freight_envelope(
        self, source: str, filename: str, loaded_parts: dict, loaded_assemblies: dict
    ) -> None:
        store = loaded_parts if source == "parts" else loaded_assemblies
        assert filename in store, f"Missing {source}/{filename}"
        audit, _ = store[filename]
        ok, errors, info = vs.audit_shipping_pallet(audit, label=filename)
        assert ok, (
            f"Shipping pallet audit failed for {filename}:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )


# ---------------------------------------------------------------------------
# 10. Thermodynamic & Payload Sanity Audit on tile_metrics.json["home_3level"]
# ---------------------------------------------------------------------------

class TestHome3LevelThermodynamicsAndLogistics:
    def test_carbon_thermal_core_thermodynamic_consistency(
        self, tile_metrics_data: dict, loaded_parts: dict
    ) -> None:
        cb_audit = loaded_parts["home_carbon_blocks.stl"][0] if "home_carbon_blocks.stl" in loaded_parts else None
        sb_audit = loaded_parts["home_swap_block.stl"][0] if "home_swap_block.stl" in loaded_parts else None
        ok, errors, info = vs.validate_home_3level_metrics(
            tile_metrics_data, carbon_blocks_audit=cb_audit, swap_block_audit=sb_audit
        )
        thermal_errs = [e for e in errors if "carbon" in e.lower() or "home_3level" in e]
        assert not thermal_errs, (
            "Carbon thermal battery thermodynamic check failed:\n  - "
            + "\n  - ".join(thermal_errs)
            + f"\nInfo: {info}"
        )

    def test_pickup_and_semi_truck_payload_limits(self, tile_metrics_data: dict) -> None:
        h = tile_metrics_data.get("home_3level")
        assert isinstance(h, dict), "tile_metrics.json missing 'home_3level' section"
        mass = float(h["block_mass_kg"])
        pickup_kg = int(h["pickup_bed_blocks"]) * mass
        semi_kg = int(h["semi_truck_blocks"]) * mass
        assert 300.0 <= pickup_kg <= vs.PICKUP_MAX_PAYLOAD_KG, (
            f"Pickup truck payload {pickup_kg:.1f} kg exceeds realistic limit ({vs.PICKUP_MAX_PAYLOAD_KG:.0f} kg)"
        )
        assert 8000.0 <= semi_kg <= vs.SEMI_MAX_PAYLOAD_KG, (
            f"Semi truck flatbed payload {semi_kg:.1f} kg exceeds legal limit ({vs.SEMI_MAX_PAYLOAD_KG:.0f} kg)"
        )

    def test_home_3level_full_metrics_and_charging_cooling_bounds(
        self, tile_metrics_data: dict, loaded_parts: dict
    ) -> None:
        cb_audit = loaded_parts["home_carbon_blocks.stl"][0] if "home_carbon_blocks.stl" in loaded_parts else None
        sb_audit = loaded_parts["home_swap_block.stl"][0] if "home_swap_block.stl" in loaded_parts else None
        ok, errors, info = vs.validate_home_3level_metrics(
            tile_metrics_data, carbon_blocks_audit=cb_audit, swap_block_audit=sb_audit
        )
        assert ok, (
            "tile_metrics.json['home_3level'] audit failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )
