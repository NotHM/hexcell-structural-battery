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
    part_names = list(vs.EXPECTED_PARTS)
    if vs.PARTS_DIR.exists():
        for p in sorted(vs.PARTS_DIR.glob("*.stl")):
            if p.name not in part_names:
                part_names.append(p.name)
    for name in part_names:
        path = vs.PARTS_DIR / name
        if path.exists() and path.stat().st_size > 0:
            out[name] = vs.audit_stl_mesh(path)
    return out


@pytest.fixture(scope="session")
def loaded_assemblies() -> dict[str, tuple[vs.MeshAudit, object]]:
    out = {}
    asm_names = list(vs.EXPECTED_STL_ASSEMBLIES)
    if vs.ASSEMBLIES_DIR.exists():
        for p in sorted(vs.ASSEMBLIES_DIR.glob("*.stl")):
            if p.name not in asm_names:
                asm_names.append(p.name)
    for name in asm_names:
        path = vs.ASSEMBLIES_DIR / name
        if path.exists() and path.stat().st_size > 0:
            out[name] = vs.audit_stl_mesh(path)
    return out


@pytest.fixture(scope="session")
def all_mesh_audits(loaded_parts: dict, loaded_assemblies: dict) -> dict[str, vs.MeshAudit]:
    audits: dict[str, vs.MeshAudit] = {}
    for k, (audit, _) in loaded_parts.items():
        audits[f"parts/{k}"] = audit
    for k, (audit, _) in loaded_assemblies.items():
        audits[f"assemblies/{k}"] = audit
    return audits


@pytest.fixture(scope="session")
def all_meshes(loaded_parts: dict, loaded_assemblies: dict) -> dict[str, object]:
    meshes: dict[str, object] = {}
    for k, (_, mesh) in loaded_parts.items():
        meshes[f"parts/{k}"] = mesh
    for k, (_, mesh) in loaded_assemblies.items():
        meshes[f"assemblies/{k}"] = mesh
    return meshes


@pytest.fixture(scope="session")
def tile_metrics_data() -> dict:
    path = vs.CONFIG_DIR / "tile_metrics.json"
    assert path.exists(), f"Missing {path}"
    return vs.load_json_no_duplicates(path)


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

    @pytest.mark.parametrize("view_mode", vs.discover_main_view_modes())
    def test_main_scad_view_mode_compiles_without_warnings(self, view_mode: str) -> None:
        ok, msg = vs.check_main_view_mode_clean(view_mode)
        assert ok, f"scad/main.scad view_mode='{view_mode}' emitted warnings/errors:\n{msg}"

    def test_main_scad_exposes_v4_view_modes(self) -> None:
        modes = vs.discover_main_view_modes()
        assert len(modes) >= 18, (
            f"Expected >= 18 view_modes in scad/main.scad (16 legacy + V4 factory/logistics/rooms), got {modes}"
        )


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
        assert pellet.bbox_max[2] >= vs.MIN_PELLET_FLUE_Z_MAX_MM, (
            f"NFPA 211 FLUE FAIL: home_pellet_burner.stl z_max={pellet.bbox_max[2]:.1f} mm "
            f"< {vs.MIN_PELLET_FLUE_Z_MAX_MM:.0f} mm (must vent strictly above roof!)"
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
        assert home_asm.bbox_max[2] >= vs.MIN_PELLET_FLUE_Z_MAX_MM, (
            f"lego_home_3level_assembled.stl z_max={home_asm.bbox_max[2]:.1f} mm "
            f"< {vs.MIN_PELLET_FLUE_Z_MAX_MM:.0f} mm (missing above-roof flue / renewables)"
        )
        assert home_asm.extents_mm[2] >= 8100.0, (
            f"lego_home_3level_assembled.stl total height {home_asm.extents_mm[2]:.1f} mm < 8100 mm"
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
        ul = tile_metrics_data.get("universal_logistics")
        assert isinstance(h, dict), "tile_metrics.json missing 'home_3level' section"
        assert isinstance(ul, dict), "tile_metrics.json missing 'universal_logistics' section"
        max_pallet_kg = float(ul.get("max_pallet_gross_kg", 9999.0))
        assert 200.0 <= max_pallet_kg <= vs.HALF_TON_PICKUP_PALLET_MAX_KG + 0.5, (
            f"Half-ton pickup max pallet gross {max_pallet_kg:.1f} kg exceeds V4 limit "
            f"({vs.HALF_TON_PICKUP_PALLET_MAX_KG:.0f} kg/pallet)"
        )
        gross_t = float(h.get("gross_mass_t", 0.0))
        semis_req = int(h.get("semis_required", 0))
        assert semis_req >= 1 and gross_t > 0.0, (
            f"home_3level missing honest V4 mixed-BOM gross_mass_t ({gross_t}) / semis_required ({semis_req})"
        )
        per_semi_kg = (gross_t * 1000.0) / semis_req
        assert 6000.0 <= per_semi_kg <= vs.SEMI_MAX_PAYLOAD_KG, (
            f"Per-semi flatbed payload {per_semi_kg:.1f} kg exceeds legal limit ({vs.SEMI_MAX_PAYLOAD_KG:.0f} kg)"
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


# ---------------------------------------------------------------------------
# 11. V3 4-Type Plug-Together Block Catalog, Door Span Scaling & Outlet Safety
# ---------------------------------------------------------------------------

class TestV3BlockCatalogAndDoorScaling:
    def test_type1_floor_roof_block_dimensions(self, loaded_parts: dict) -> None:
        assert "block_type1_floor_roof.stl" in loaded_parts, "Missing block_type1_floor_roof.stl"
        t1, _ = loaded_parts["block_type1_floor_roof.stl"]
        xy_min = min(t1.extents_mm[0], t1.extents_mm[1])
        xy_max = max(t1.extents_mm[0], t1.extents_mm[1])
        dz = t1.extents_mm[2]
        assert 285.0 <= xy_min <= 365.0 and 315.0 <= xy_max <= 415.0, (
            f"block_type1_floor_roof.stl XY={t1.extents_mm[:2]} outside ~300 mm hex module"
        )
        assert 55.0 <= dz <= 115.0, (
            f"block_type1_floor_roof.stl height {dz:.1f} mm outside expected [55, 115] mm"
        )

    def test_type2_wall_and_outlet_block_dimensions_and_distinctness(
        self, loaded_parts: dict
    ) -> None:
        for req in ("block_type2_wall.stl", "block_type2_wall_outlet.stl"):
            assert req in loaded_parts, f"Missing {req}"
        t2, _ = loaded_parts["block_type2_wall.stl"]
        t2o, _ = loaded_parts["block_type2_wall_outlet.stl"]

        t2_w = max(t2.extents_mm[0], t2.extents_mm[1])
        t2_t = min(t2.extents_mm[0], t2.extents_mm[1])
        t2_h = t2.extents_mm[2]
        assert 550.0 <= t2_w <= 660.0 and 255.0 <= t2_t <= 340.0 and 330.0 <= t2_h <= 415.0, (
            f"block_type2_wall.stl (W={t2_w:.1f}, T={t2_t:.1f}, H={t2_h:.1f} mm) "
            f"does not match canonical ~580×280×350 mm wall module"
        )

        t2o_w = max(t2o.extents_mm[0], t2o.extents_mm[1])
        t2o_t = min(t2o.extents_mm[0], t2o.extents_mm[1])
        t2o_h = t2o.extents_mm[2]
        assert 550.0 <= t2o_w <= 660.0 and 255.0 <= t2o_t <= 355.0 and 330.0 <= t2o_h <= 415.0, (
            f"block_type2_wall_outlet.stl (W={t2o_w:.1f}, T={t2o_t:.1f}, H={t2o_h:.1f} mm) "
            f"does not match canonical ~580×280×350 mm wall module"
        )
        assert not (
            abs(t2o.volume_mm3 - t2.volume_mm3) < 1_000.0 and t2o.triangles == t2.triangles
        ), "block_type2_wall_outlet.stl must contain distinct recessed outlet receptacle geometry"

    def test_type3_single_door_frame_opening_914x2080(self, loaded_parts: dict) -> None:
        assert "block_type3_door_single.stl" in loaded_parts, "Missing block_type3_door_single.stl"
        _, mesh = loaded_parts["block_type3_door_single.stl"]
        d3 = vs.measure_door_frame_opening(mesh)
        assert 840.0 <= d3["clear_w_mm"] <= 980.0, (
            f"Type 3 single door clear width {d3['clear_w_mm']:.1f} mm != ~914 mm (details={d3})"
        )
        assert 1960.0 <= d3["clear_h_mm"] <= 2180.0, (
            f"Type 3 single door clear height {d3['clear_h_mm']:.1f} mm != ~2080 mm (details={d3})"
        )
        assert 255.0 <= d3["outer_t_mm"] <= 345.0, (
            f"Type 3 single door thickness {d3['outer_t_mm']:.1f} mm != ~280 mm"
        )
        assert d3["lintel_h_mm"] >= 140.0, (
            f"Type 3 single door lintel height {d3['lintel_h_mm']:.1f} mm too shallow"
        )

    def test_type4_double_door_frame_opening_1828x2080(self, loaded_parts: dict) -> None:
        assert "block_type4_door_double.stl" in loaded_parts, "Missing block_type4_door_double.stl"
        _, mesh = loaded_parts["block_type4_door_double.stl"]
        d4 = vs.measure_door_frame_opening(mesh)
        assert 1740.0 <= d4["clear_w_mm"] <= 1920.0, (
            f"Type 4 double door clear width {d4['clear_w_mm']:.1f} mm != ~1828 mm (details={d4})"
        )
        assert 1960.0 <= d4["clear_h_mm"] <= 2180.0, (
            f"Type 4 double door clear height {d4['clear_h_mm']:.1f} mm != ~2080 mm (details={d4})"
        )
        assert 255.0 <= d4["outer_t_mm"] <= 345.0, (
            f"Type 4 double door thickness {d4['outer_t_mm']:.1f} mm != ~280 mm"
        )

    def test_double_door_lintel_strictly_exceeds_single_door_lintel(
        self, loaded_parts: dict
    ) -> None:
        for req in ("block_type3_door_single.stl", "block_type4_door_double.stl"):
            assert req in loaded_parts, f"Missing {req}"
        d3 = vs.measure_door_frame_opening(loaded_parts["block_type3_door_single.stl"][1])
        d4 = vs.measure_door_frame_opening(loaded_parts["block_type4_door_double.stl"][1])
        assert d4["clear_w_mm"] >= 1.75 * d3["clear_w_mm"], (
            f"Double door clear span {d4['clear_w_mm']:.1f} mm < 1.75x single {d3['clear_w_mm']:.1f} mm"
        )
        assert d4["lintel_h_mm"] > d3["lintel_h_mm"] + 5.0, (
            f"DOOR SPAN SCALING FAIL: double_lintel_h ({d4['lintel_h_mm']:.1f} mm) must strictly "
            f"exceed single_lintel_h ({d3['lintel_h_mm']:.1f} mm)!"
        )

    def test_block_catalog_plug_assembled_and_connectors_envelope(
        self, loaded_parts: dict, loaded_assemblies: dict
    ) -> None:
        assert "block_plug_connectors.stl" in loaded_parts, "Missing block_plug_connectors.stl"
        assert "block_catalog_plug_assembled.stl" in loaded_assemblies, (
            "Missing block_catalog_plug_assembled.stl"
        )
        plugs, _ = loaded_parts["block_plug_connectors.stl"]
        cat_asm, _ = loaded_assemblies["block_catalog_plug_assembled.stl"]
        assert plugs.volume_mm3 >= 10_000.0, (
            f"block_plug_connectors.stl volume {plugs.volume_mm3:.1f} mm³ unrealistically small"
        )
        assert cat_asm.extents_mm[2] >= 2200.0, (
            f"block_catalog_plug_assembled.stl height {cat_asm.extents_mm[2]:.1f} mm < 2200 mm"
        )
        assert max(cat_asm.extents_mm[0], cat_asm.extents_mm[1]) >= 2400.0, (
            f"block_catalog_plug_assembled.stl XY span {cat_asm.extents_mm[:2]} too small"
        )

    def test_block_catalog_metrics_and_ac_dc_separation(self, tile_metrics_data: dict) -> None:
        ok, errors, info = vs.validate_v3_block_catalog_metrics(tile_metrics_data)
        assert ok, (
            "tile_metrics.json['block_catalog'] audit failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )
        assert (info.get("ac_dc_clearance_mm") or 0.0) >= vs.MIN_OUTLET_AC_DC_CLEARANCE_MM, (
            f"AC/DC dielectric clearance {info.get('ac_dc_clearance_mm')} mm < "
            f"{vs.MIN_OUTLET_AC_DC_CLEARANCE_MM:.1f} mm!"
        )


# ---------------------------------------------------------------------------
# 12. V3 Basement Insulated Thermal Room Containment, Zero-Clash & Metrics
# ---------------------------------------------------------------------------

class TestV3BasementThermalRoomAudit:
    @pytest.mark.parametrize("filename", vs.THERMAL_ROOM_BASEMENT_STLS)
    def test_thermal_room_stl_strictly_in_basement_z_lt_0(
        self, filename: str, loaded_parts: dict
    ) -> None:
        assert filename in loaded_parts, f"Missing {filename}"
        assert "home_level_underground.stl" in loaded_parts, "Missing home_level_underground.stl"
        audit, _ = loaded_parts[filename]
        ug, _ = loaded_parts["home_level_underground.stl"]
        assert audit.bbox_max[2] < 0.0, (
            f"{filename} protrudes to/above Z=0 (z_max={audit.bbox_max[2]:.1f} mm); "
            f"must reside strictly in Basement (Z < 0)"
        )
        assert audit.bbox_min[2] >= ug.bbox_min[2] - 50.0, (
            f"{filename} z_min={audit.bbox_min[2]:.1f} mm drops below Basement slab ({ug.bbox_min[2]:.1f} mm)"
        )
        for ax_i, ax_lbl in ((0, "X"), (1, "Y")):
            assert (
                audit.bbox_min[ax_i] >= ug.bbox_min[ax_i] - 80.0
                and audit.bbox_max[ax_i] <= ug.bbox_max[ax_i] + 80.0
            ), (
                f"{filename} protrudes outside Basement {ax_lbl} bounds: "
                f"[{audit.bbox_min[ax_i]:.1f}, {audit.bbox_max[ax_i]:.1f}] vs "
                f"[{ug.bbox_min[ax_i]:.1f}, {ug.bbox_max[ax_i]:.1f}]"
            )

    def test_water_heater_and_thermal_equipment_behind_partition(
        self, loaded_parts: dict
    ) -> None:
        for req in (
            "home_thermal_room_partition.stl",
            "home_water_heater.stl",
            "home_carbon_vault.stl",
            "home_carbon_blocks.stl",
            "home_pellet_burner.stl",
        ):
            assert req in loaded_parts, f"Missing {req}"
        part, _ = loaded_parts["home_thermal_room_partition.stl"]
        wh, _ = loaded_parts["home_water_heater.stl"]
        vault, _ = loaded_parts["home_carbon_vault.stl"]
        blocks, _ = loaded_parts["home_carbon_blocks.stl"]
        pellet, _ = loaded_parts["home_pellet_burner.stl"]

        part_y_span = part.bbox_max[1] - part.bbox_min[1]
        assert part.extents_mm[0] >= 2400.0 and part.extents_mm[2] >= 1200.0, (
            f"home_thermal_room_partition.stl extents {part.extents_mm} too small to divide Basement"
        )
        assert part_y_span >= 175.0, (
            f"home_thermal_room_partition.stl thickness {part_y_span:.1f} mm < 175 mm"
        )
        assert wh.extents_mm[0] >= 480.0 and wh.extents_mm[1] >= 480.0 and wh.extents_mm[2] >= 1200.0, (
            f"home_water_heater.stl extents {wh.extents_mm} too small for 80-gal indirect tank"
        )

        partition_inner_y = (part.bbox_max[1] - 50.0) if part_y_span <= 550.0 else (part.bbox_min[1] + 150.0)
        for eq_name, eq in [
            ("home_water_heater.stl", wh),
            ("home_carbon_vault.stl", vault),
            ("home_carbon_blocks.stl", blocks),
        ]:
            assert eq.bbox_min[1] >= partition_inner_y, (
                f"{eq_name} (y_min={eq.bbox_min[1]:.1f} mm) is NOT cleanly behind "
                f"home_thermal_room_partition.stl (inner face Y={partition_inner_y:.1f} mm)"
            )
        _, pellet_mesh = loaded_parts["home_pellet_burner.stl"]
        pellet_ug_verts = pellet_mesh.vertices[pellet_mesh.vertices[:, 2] < 0.0]
        assert len(pellet_ug_verts) > 0, "home_pellet_burner.stl has no Basement geometry (Z < 0)"
        assert float(pellet_ug_verts[:, 1].min()) >= partition_inner_y, (
            f"home_pellet_burner.stl Basement body (y_min={float(pellet_ug_verts[:, 1].min()):.1f} mm) "
            f"is NOT cleanly behind home_thermal_room_partition.stl (inner face Y={partition_inner_y:.1f} mm)"
        )

    @pytest.mark.parametrize(
        "label,mesh_a_name,mesh_b_name,min_req",
        [
            (
                "thermal_vault_vs_water_heater",
                "home_carbon_vault.stl",
                "home_water_heater.stl",
                vs.MIN_VAULT_TO_DHW_CLEARANCE_MM,
            ),
            (
                "thermal_water_heater_vs_pellet",
                "home_water_heater.stl",
                "home_pellet_burner.stl",
                vs.MIN_THERMAL_EQUIP_CLEARANCE_MM,
            ),
            (
                "thermal_vault_vs_pellet",
                "home_carbon_vault.stl",
                "home_pellet_burner.stl",
                vs.MIN_THERMAL_EQUIP_CLEARANCE_MM,
            ),
            (
                "thermal_water_heater_vs_partition",
                "home_water_heater.stl",
                "home_thermal_room_partition.stl",
                vs.MIN_THERMAL_EQUIP_CLEARANCE_MM,
            ),
        ],
    )
    def test_thermal_room_equipment_zero_solid_collision(
        self, label: str, mesh_a_name: str, mesh_b_name: str, min_req: float, loaded_parts: dict
    ) -> None:
        assert mesh_a_name in loaded_parts, f"Missing {mesh_a_name}"
        assert mesh_b_name in loaded_parts, f"Missing {mesh_b_name}"
        _, mesh_a = loaded_parts[mesh_a_name]
        _, mesh_b = loaded_parts[mesh_b_name]
        res = vs.compute_exact_mesh_clearance(
            mesh_a,
            mesh_b,
            pair_name=label,
            mesh_a_name=mesh_a_name,
            mesh_b_name=mesh_b_name,
            threshold_mm=min_req,
            max_edge_step_mm=15.0,
            n_surface_samples=15_000,
        )
        assert not res.penetration_detected, (
            f"THERMAL ROOM COLLISION: {mesh_a_name} penetrates {mesh_b_name} "
            f"(near {res.closest_point_a})!"
        )
        assert res.min_distance_mm >= min_req, (
            f"THERMAL ROOM CLEARANCE FAIL ({label}): min_dist={res.min_distance_mm:.2f} mm "
            f"< {min_req:.1f} mm between {res.closest_point_a} and {res.closest_point_b}"
        )

    def test_thermal_dampers_and_interior_outlet_blocks_elevation(
        self, loaded_parts: dict
    ) -> None:
        for req in ("home_thermal_dampers.stl", "home_outlet_blocks.stl"):
            assert req in loaded_parts, f"Missing {req}"
        dampers, _ = loaded_parts["home_thermal_dampers.stl"]
        outlets, _ = loaded_parts["home_outlet_blocks.stl"]
        assert dampers.bbox_min[2] < -200.0, (
            f"home_thermal_dampers.stl z_min={dampers.bbox_min[2]:.1f} mm must originate inside Basement Thermal Room"
        )
        assert outlets.bbox_min[2] >= 100.0 and outlets.bbox_max[2] <= 5500.0, (
            f"home_outlet_blocks.stl Z=[{outlets.bbox_min[2]:.1f}, {outlets.bbox_max[2]:.1f}] mm "
            f"outside Ground/Second Floor wall elevations [100, 5500] mm"
        )

    def test_thermal_room_metrics_insulation_dhw_and_damper_sanity(
        self, tile_metrics_data: dict
    ) -> None:
        ok, errors, info = vs.validate_v3_thermal_room_metrics(tile_metrics_data)
        assert ok, (
            "tile_metrics.json['home_3level']['thermal_room'] audit failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )


# ---------------------------------------------------------------------------
# 13. V4 Export Inventory Catch-All (57+ Watertight STLs, Zero Duplicates)
# ---------------------------------------------------------------------------

class TestV4AllExportedStlsWatertight:
    def test_total_exported_stl_count_at_least_57(self, all_mesh_audits: dict) -> None:
        assert len(all_mesh_audits) >= vs.MIN_V4_TOTAL_STLS, (
            f"Expected >= {vs.MIN_V4_TOTAL_STLS} exported V4 STLs, found {len(all_mesh_audits)}"
        )

    def test_every_discovered_stl_is_watertight_manifold(self, all_mesh_audits: dict) -> None:
        bad: list[str] = []
        for rel_key, audit in sorted(all_mesh_audits.items()):
            if (
                not audit.is_watertight
                or audit.boundary_edges != 0
                or audit.non_manifold_edges != 0
                or not audit.is_winding_consistent
                or audit.volume_mm3 <= 0.0
            ):
                bad.append(
                    f"{rel_key}: wt={audit.is_watertight}, bnd={audit.boundary_edges}, "
                    f"nm={audit.non_manifold_edges}, wind={audit.is_winding_consistent}, "
                    f"vol={audit.volume_mm3:.2f}"
                )
        assert not bad, "Non-manifold / non-watertight exported STL(s):\n  - " + "\n  - ".join(bad)


# ---------------------------------------------------------------------------
# 14. V4 Dimensional Unification, Flue Height, Carbon Vol & JSON Hygiene
# ---------------------------------------------------------------------------

class TestV4DimensionalUnificationAndCodeHygiene:
    def test_openscad_params_dimensional_unification(self) -> None:
        ok, errors, info = vs.audit_v4_parameter_unification()
        assert ok, (
            "V4 dimensional unification failed in scad/lib/params.scad:\n  - "
            + "\n  - ".join(errors)
            + f"\nEvaluated params: {info}"
        )

    def test_pellet_flue_exits_above_roof_6300mm(self, loaded_parts: dict) -> None:
        assert "home_pellet_burner.stl" in loaded_parts, "Missing home_pellet_burner.stl"
        pellet, _ = loaded_parts["home_pellet_burner.stl"]
        assert pellet.bbox_max[2] >= vs.MIN_PELLET_FLUE_Z_MAX_MM, (
            f"NFPA 211 VIOLATION: home_pellet_burner.stl flue Z_max={pellet.bbox_max[2]:.1f} mm "
            f"< {vs.MIN_PELLET_FLUE_Z_MAX_MM:.0f} mm!"
        )

    def test_carbon_blocks_net_volume_1p80_m3(self, loaded_parts: dict) -> None:
        assert "home_carbon_blocks.stl" in loaded_parts, "Missing home_carbon_blocks.stl"
        blocks, _ = loaded_parts["home_carbon_blocks.stl"]
        vol_m3 = blocks.volume_l / 1000.0
        assert (
            abs(vol_m3 - vs.CARBON_BLOCKS_NET_VOL_TARGET_M3)
            <= vs.CARBON_BLOCKS_NET_VOL_TOL_M3
        ), (
            f"home_carbon_blocks.stl net volume {vol_m3:.4f} m³ outside V4 target "
            f"{vs.CARBON_BLOCKS_NET_VOL_TARGET_M3:.2f} ± {vs.CARBON_BLOCKS_NET_VOL_TOL_M3:.2f} m³"
        )

    def test_tile_metrics_zero_duplicate_keys_and_exact_level_names(self) -> None:
        path = vs.CONFIG_DIR / "tile_metrics.json"
        data = vs.load_json_no_duplicates(path)
        bc = data.get("block_catalog") if isinstance(data.get("block_catalog"), dict) else {}
        assert not ("block_catalog_layout_mm" in data and "plug_assembly_transforms_mm" in bc), (
            "DUPLICATE LAYOUT KEY: retain ONLY ONE canonical catalog layout key in tile_metrics.json!"
        )
        raw_text = path.read_text(encoding="utf-8")
        assert "First Floor" not in raw_text, (
            "Stale V3 'First Floor' string found in config/tile_metrics.json!"
        )
        assert data.get("home_3level", {}).get("level_names") == vs.EXPECTED_LEVEL_NAMES, (
            f"home_3level.level_names={data.get('home_3level', {}).get('level_names')!r} "
            f"!= {vs.EXPECTED_LEVEL_NAMES!r}"
        )

    def test_toolpath_3dcp_zero_same_z_collision(self, loaded_assemblies: dict) -> None:
        assembled_audit = loaded_assemblies["hex_tile_assembled.stl"][0]
        ok, errors, info = vs.validate_toolpath_3dcp(
            vs.CONFIG_DIR / "toolpath_3dcp.json",
            assembled_audit=assembled_audit,
        )
        assert info.get("same_z_collision_count", 0) == 0, (
            "SAME-Z TOOLPATH COLLISION in config/toolpath_3dcp.json:\n  - "
            + "\n  - ".join(errors)
        )
        assert ok, "toolpath_3dcp.json validation failed:\n  - " + "\n  - ".join(errors)


# ---------------------------------------------------------------------------
# 15. V4 Real Trimesh Mass Parity (NO Fake Fill Multipliers!) & KD Door Kits
# ---------------------------------------------------------------------------

class TestV4TrimeshMassParityAndKdDoors:
    def test_type1b_cassette_dimensions_and_ribbed_volume(self, loaded_parts: dict) -> None:
        assert "block_type1b_cassette.stl" in loaded_parts, "Missing block_type1b_cassette.stl"
        t1b, _ = loaded_parts["block_type1b_cassette.stl"]
        w = max(t1b.extents_mm[0], t1b.extents_mm[1])
        d = min(t1b.extents_mm[0], t1b.extents_mm[1])
        h = t1b.extents_mm[2]
        assert 555.0 <= w <= 640.0 and 455.0 <= d <= 540.0 and 155.0 <= h <= 190.0, (
            f"block_type1b_cassette.stl extents ({w:.1f}×{d:.1f}×{h:.1f} mm) != 580×480×160 mm"
        )
        assert 13.5 <= t1b.volume_l <= 21.5, (
            f"block_type1b_cassette.stl volume {t1b.volume_l:.2f} L outside genuinely ribbed [13.5, 21.5] L"
        )

    def test_type2_walls_genuinely_hollow_core_stl(self, loaded_parts: dict) -> None:
        t2, _ = loaded_parts["block_type2_wall.stl"]
        t2o, _ = loaded_parts["block_type2_wall_outlet.stl"]
        assert 13.5 <= t2.volume_l <= 21.0, (
            f"block_type2_wall.stl volume {t2.volume_l:.2f} L is NOT genuinely hollow (expected 13.5–21.0 L!)"
        )
        assert 13.0 <= t2o.volume_l <= 21.5, (
            f"block_type2_wall_outlet.stl volume {t2o.volume_l:.2f} L is NOT genuinely hollow!"
        )

    def test_trimesh_mass_parity_all_catalog_blocks_within_3pct(
        self, all_mesh_audits: dict, tile_metrics_data: dict
    ) -> None:
        ok, errors, info = vs.audit_v4_trimesh_mass_parity(all_mesh_audits, tile_metrics_data)
        assert ok, (
            "V4 trimesh mass parity / KD door sub-piece audit failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )


# ---------------------------------------------------------------------------
# 16. V4 3D Minimum AC/DC Dielectric Clearance (>= 24.0 mm via cKDTree)
# ---------------------------------------------------------------------------

class TestV4AcDc3dClearanceAudit:
    def test_3d_min_dist_ac_dc_at_least_24mm(self, all_meshes: dict) -> None:
        ok, errors, info = vs.audit_v4_ac_dc_3d_clearance(
            all_meshes, threshold_mm=vs.MIN_OUTLET_AC_DC_CLEARANCE_MM
        )
        assert ok, (
            "V4 3D AC/DC dielectric clearance audit (min_dist >= 24.0 mm) failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nChecks: {info}"
        )
        assert len(info.get("checks", [])) >= 2, (
            f"Expected >= 2 audited 3D AC/DC conductor meshes, got {info}"
        )


# ---------------------------------------------------------------------------
# 17. V4 Two-Stage Thermal, Factory Mass-Mfg & Universal Intermodal Logistics
# ---------------------------------------------------------------------------

class TestV4ThermalFactoryAndUniversalLogistics:
    def test_honest_two_stage_thermal_and_solar_wind_bounds(
        self, tile_metrics_data: dict
    ) -> None:
        h = tile_metrics_data.get("home_3level", {})
        tr = h.get("thermal_room", {})
        chg = h.get("charging_sources", {})

        assert float(tr.get("vault_standby_loss_w", 0.0)) >= vs.MIN_VAULT_STANDBY_LOSS_W, (
            f"vault_standby_loss_w={tr.get('vault_standby_loss_w')} < 500 W (honest R-110 vault loss!)"
        )
        assert 20.0 <= float(tr.get("habitable_zone_heat_leak_w", 999.0)) <= vs.MAX_HABITABLE_HEAT_LEAK_W, (
            f"habitable_zone_heat_leak_w={tr.get('habitable_zone_heat_leak_w')} outside [20, 100] W"
        )
        assert abs(float(tr.get("dhw_setpoint_f", 0.0)) - vs.EXPECTED_DHW_SETPOINT_F) <= 0.5, (
            f"dhw_setpoint_f={tr.get('dhw_setpoint_f')} != 140 °F (ASHRAE 188 Legionella control!)"
        )
        assert float(chg.get("solar_pv_kw", 99.0)) <= vs.MAX_ROOFTOP_SOLAR_PV_KW, (
            f"solar_pv_kw={chg.get('solar_pv_kw')} > 4.5 kW (exceeds 33.3 m² hex roof area!)"
        )
        assert float(chg.get("wind_turbine_kw", 99.0)) <= vs.MAX_ROOFTOP_WIND_KW, (
            f"wind_turbine_kw={chg.get('wind_turbine_kw')} > 1.5 kW (exceeds D=1.84 m rooftop rotor!)"
        )

    def test_factory_and_universal_logistics_metrics(self, tile_metrics_data: dict) -> None:
        ok, errors, info = vs.validate_v4_factory_and_logistics_metrics(tile_metrics_data)
        assert ok, (
            "V4 factory_manufacturing / universal_logistics / remediation_physics audit failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )

    def test_factory_and_universal_logistics_stl_geometry(self, all_mesh_audits: dict) -> None:
        ok, errors, info = vs.audit_v4_factory_and_logistics_geometry(all_mesh_audits)
        assert ok, (
            "V4 factory & universal logistics STL geometry audit failed:\n  - "
            + "\n  - ".join(errors)
            + f"\nInfo: {info}"
        )
