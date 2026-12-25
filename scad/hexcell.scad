// =============================================================================
// hexcell.scad — HexCell-SCAD Public Reusable Library API
// Usage: `use <hexcell.scad>` (zero external SCAD dependencies; OpenSCAD Manifold)
// =============================================================================

include <lib/params.scad>
use <lib/hex_math.scad>
use <lib/extrusion_3dcp.scad>
use <lib/physics.scad>
use <modules/tile_shell.scad>
use <modules/electrode_stack.scad>
use <modules/interlock_busbar.scad>
use <modules/curb_bms_tile.scad>
use <modules/formwork_mold.scad>
use <modules/printer_gantry_prop.scad>
use <modules/lego_home_3level.scad>
use <modules/shipping_pallet.scad>
use <modules/block_catalog.scad>
use <modules/factory_line.scad>
use <modules/universal_logistics.scad>

// ---------- Internal Per-Part Cutaway & Print-Clip Mask Helper ----------
// Supports per-layer z_offset during progressive 3DCP print reveal so concrete walls,
// amber isolation liner, wet electrolyte bed, and exposed CF mesh read in full 3D relief!
module _part_masked(col, cutaway = "none", print_z_frac = 1.0, height = TILE_HEIGHT, z_clip_delta = 0.0, bound_r = 260.0, bound_h = 340.0) {
    color(col)
    if (cutaway == "none" && print_z_frac >= 0.999) {
        children();
    } else if (print_z_frac < 0.999 && cutaway == "none") {
        z_cut = max(0.5, height * max(0.01, print_z_frac) + z_clip_delta);
        intersection() {
            children();
            translate([0, 0, z_cut / 2.0 - 1.0])
                cube([600, 600, z_cut + 2.0], center = true);
        }
    } else if (cutaway == "half") {
        difference() {
            children();
            translate([0, -bound_r / 2.0 - 0.01, bound_h / 2.0 - 20.0])
                cube([bound_r * 2.0, bound_r, bound_h], center = true);
        }
    } else if (cutaway == "wedge_120") {
        difference() {
            children();
            translate([0, 0, -20.0])
                linear_extrude(height = bound_h, convexity = 10)
                    polygon(points = [
                        [0, 0],
                        [bound_r * cos(-115), bound_r * sin(-115)],
                        [bound_r * cos(-55) * 1.4, bound_r * sin(-55) * 1.4],
                        [bound_r * cos(5),    bound_r * sin(5)]
                    ]);
        }
    } else if (cutaway == "wedge_120_only") {
        intersection() {
            children();
            translate([0, 0, -20.0])
                linear_extrude(height = bound_h, convexity = 10)
                    polygon(points = [
                        [0, 0],
                        [bound_r * cos(-115), bound_r * sin(-115)],
                        [bound_r * cos(-55) * 1.4, bound_r * sin(-55) * 1.4],
                        [bound_r * cos(5),    bound_r * sin(5)]
                    ]);
        }
    } else {
        children();
    }
}

// ---------- Public API 1: Single Structural Battery Tile ----------
module hexcell_tile(
    flat_to_flat   = TILE_FLAT_TO_FLAT,
    height         = TILE_HEIGHT,
    chemistry      = "chalmers_nife",   // "chalmers_nife" | "mit_ec3" | "interdigitated_3dcp"
    render_beads   = true,
    cutaway        = "none",            // "none" | "half" | "wedge_120" | "wedge_120_only"
    explode        = 0.0,               // 0.0 (assembled) .. 1.0 (full vertical stack explosion)
    print_z_frac   = 1.0,               // 0.0 .. 1.0 progressive 3DCP layer reveal
    show_nozzle    = false,
    show_bridge    = false,
    show_wear_cap  = true
) {
    e = max(0.0, min(1.0, explode));
    z_base  = 0.0;
    z_wall  = 22.0 * e;
    z_gask  = 38.0 * e;
    z_iso   = 56.0 * e;
    z_anode = 78.0 * e;
    z_elec  = 102.0 * e;
    z_cath  = 126.0 * e;
    z_cap   = 156.0 * e;
    r_bus   = 22.0 * e;

    // Tiny non-coplanar separation (0.04 mm) ONLY when assembled for single-STL export
    // so base/walls/cap never produce float32 coincident-edge artifacts in STL meshes
    // while keeping total Z strictly [0.00, 60.00] mm!
    z_base_eps = 0.0;
    z_cap_eps  = 0.0;

    // 1. Hydrophobic structural concrete base
    _part_masked(COL_CONCRETE_BASE, cutaway, print_z_frac, height)
        translate([0, 0, z_base + z_base_eps])
            tile_base_concrete(flat_w = flat_to_flat, tile_h = height);

    // 2. Perimeter 3DCP concrete containment walls
    _part_masked(COL_CONCRETE_WALL, cutaway, print_z_frac, height)
        translate([0, 0, z_wall])
            tile_walls_concrete(
                flat_w       = flat_to_flat,
                tile_h       = height,
                render_beads = render_beads,
                clip_z_frac  = 1.0
            );

    // 3. IP67 EPDM dual-ring + busbar-frame weather gasket
    _part_masked(COL_EPDM_GASKET, cutaway, print_z_frac, height)
        translate([0, 0, z_gask])
            tile_epdm_gasket(flat_w = flat_to_flat);

    // 4. Recessed 316L stainless edge busbars (radially exploded when explode > 0)
    _part_masked(COL_BUSBAR_POS, cutaway, print_z_frac, height)
        for (fi = [0, 2, 4]) {
            ang = hex_face_normal_deg(fi);
            translate([r_bus * cos(ang), r_bus * sin(ang), z_wall])
                on_hex_face(flat_to_flat, fi)
                    _single_busbar_3d(is_pos = true);
        }
    _part_masked(COL_BUSBAR_NEG, cutaway, print_z_frac, height)
        for (fi = [1, 3, 5]) {
            ang = hex_face_normal_deg(fi);
            translate([r_bus * cos(ang), r_bus * sin(ang), z_wall])
                on_hex_face(flat_to_flat, fi)
                    _single_busbar_3d(is_pos = false);
        }
    if (show_bridge) {
        _part_masked(COL_BRIDGE_CLIP, cutaway, print_z_frac, height) {
            ang0 = hex_face_normal_deg(0);
            translate([(r_bus * 1.5) * cos(ang0), (r_bus * 1.5) * sin(ang0), z_wall])
                tile_bridge_clip(flat_w = flat_to_flat, face_idx = 0);
        }
    }

    // 5. Amber dielectric perimeter isolation liner rings
    _part_masked(COL_ISOLATION_RING, cutaway, print_z_frac, height, z_clip_delta = -0.6)
        translate([0, 0, z_iso])
            tile_isolation_rings(flat_w = flat_to_flat, tile_h = height);

    // 6. Alkaline cementitious electrolyte separator core (recessed -1.4 mm during live 3DCP print so active CF mesh shows!)
    _part_masked(COL_ELECTROLYTE, cutaway, print_z_frac, height, z_clip_delta = -1.4)
        translate([0, 0, z_elec])
            tile_electrolyte_core(flat_w = flat_to_flat, tile_h = height, chemistry = chemistry);

    // 7. Carbon-fiber electrodes (stacked Ni-Fe/ec3 meshes OR interdigitated 3DCP combs)
    if (chemistry == "interdigitated_3dcp") {
        _part_masked(COL_CF_ANODE, cutaway, print_z_frac, height, z_clip_delta = -0.2)
            translate([0, 0, z_anode])
                tile_cf_anode_interdig(flat_w = flat_to_flat, tile_h = height);
        _part_masked(COL_CF_CATHODE, cutaway, print_z_frac, height, z_clip_delta = -0.2)
            translate([0, 0, z_cath])
                tile_cf_cathode_interdig(flat_w = flat_to_flat, tile_h = height);
    } else {
        _part_masked(COL_CF_ANODE, cutaway, print_z_frac, height, z_clip_delta = -0.1)
            translate([0, 0, z_anode])
                tile_cf_anode(flat_w = flat_to_flat, tile_h = height);
        _part_masked(COL_CF_CATHODE, cutaway, print_z_frac, height, z_clip_delta = -0.1)
            translate([0, 0, z_cath])
                tile_cf_cathode(flat_w = flat_to_flat, tile_h = height);
    }

    // 8. High-strength textured traffic wear cap & plumber-accessible rotary airflow diverter
    if (show_wear_cap) {
        _part_masked(COL_CONCRETE_CAP, cutaway, print_z_frac, height)
            translate([0, 0, z_cap + z_cap_eps])
                tile_wear_cap(flat_w = flat_to_flat, tile_h = height);
        _part_masked(COL_DIVERTER_BRASS, cutaway, print_z_frac, height)
            translate([0, 0, z_cap + 22.0 * e])
                tile_airflow_diverter(flat_w = flat_to_flat, tile_h = height);
    }

    // Optional live 3DCP + CCF co-extrusion printhead positioned directly on active bead!
    if (show_nozzle) {
        z_now    = max(LAYER_HEIGHT * 0.5, height * min(1.0, print_z_frac));
        w_bead   = flat_to_flat - BEAD_WIDTH; // Outer bead centerline (288 mm)
        pts_loop = hex_vertices_2d(w_bead, TILE_CORNER_CHAMFER * (w_bead / flat_to_flat));
        n_pts    = len(pts_loop);
        t_loop   = (print_z_frac * 12.0) - floor(print_z_frac * 12.0);
        seg_f    = t_loop * n_pts;
        i0       = floor(seg_f) % n_pts;
        i1       = (i0 + 1) % n_pts;
        frac     = seg_f - floor(seg_f);
        p_noz    = pts_loop[i0] * (1.0 - frac) + pts_loop[i1] * frac;
        translate([p_noz[0], p_noz[1], z_now])
            printer_nozzle_head(nozzle_d = NOZZLE_DIAMETER);
    }
}

// ---------- Helper: Check Whether Axial Coord Exists in Array List ----------
function _coord_in_list(c, lst) =
    len([for (p = lst) if (p[0] == c[0] && p[1] == c[1]) 1]) > 0;

// ---------- Public API 2: Modular Tessellated Hex Array + Hot-Swap + Curb BMS ----------
module hexcell_array(
    layout         = "flower_7",        // "flower_7" | "ring_19" | "patio_grid"
    cols           = 4,
    rows           = 3,
    highlight_swap = -1,                // Tile index lifted vertically (+52 mm) to show hot-swap
    show_curb_bms  = true,
    show_bridges   = true,
    render_beads   = false,
    chemistry      = "chalmers_nife"
) {
    pitch  = hex_tile_pitch(TILE_FLAT_TO_FLAT, TILE_JOINT_GAP);
    coords =
        layout == "ring_19"    ? hex_ring_coords(2) :
        layout == "patio_grid" ? hex_rect_patio_coords(cols, rows) :
        hex_ring_coords(1);

    nbrs = hex_neighbor_offsets();

    for (idx = [0 : len(coords) - 1]) {
        c      = coords[idx];
        xy     = hex_axial_to_xy(c[0], c[1], pitch);
        z_lift = (idx == highlight_swap) ? 52.0 : 0.0;

        translate([xy[0], xy[1], z_lift]) {
            hexcell_tile(
                flat_to_flat = TILE_FLAT_TO_FLAT,
                height       = TILE_HEIGHT,
                chemistry    = chemistry,
                render_beads = render_beads,
                cutaway      = "none",
                explode      = 0.0,
                print_z_frac = 1.0,
                show_nozzle  = false,
                show_bridge  = false
            );

            // Snap-in series/parallel busbar bridge clips on shared Positive edges (0, 2, 4)
            if (show_bridges && idx != highlight_swap) {
                for (fi = [0, 2, 4]) {
                    nc = [c[0] + nbrs[fi][0], c[1] + nbrs[fi][1]];
                    if (_coord_in_list(nc, coords)) {
                        n_idx = [for (k = [0 : len(coords) - 1]) if (coords[k] == nc) k][0];
                        if (n_idx != highlight_swap) {
                            tile_bridge_clip(flat_w = TILE_FLAT_TO_FLAT, face_idx = fi);
                        }
                    }
                }
            }
        }
    }

    // Dock Architectural 48V Curbside BMS Junction Tile cleanly at top (+Y, Face 1) of grid
    if (show_curb_bms) {
        q0_rs  = [for (c = coords) if (c[0] == 0) c[1]];
        r_top  = len(q0_rs) > 0 ? max(q0_rs) : 0;
        top_xy = hex_axial_to_xy(0, r_top, pitch);
        curb_y = top_xy[1] + hex_apothem(TILE_FLAT_TO_FLAT) + TILE_JOINT_GAP + CURB_DEPTH / 2.0;

        translate([top_xy[0], curb_y, 0])
            curb_bms_tile_assembly();

        if (show_bridges) {
            translate([top_xy[0], top_xy[1], 0])
                tile_bridge_clip(flat_w = TILE_FLAT_TO_FLAT, face_idx = 1);
        }
    }
}

// ---------- Public API 3: Desktop-FDM Reusable Formwork Mold & CF Indexing Jig ----------
module hexcell_formwork_kit(
    flat_to_flat = TILE_FLAT_TO_FLAT,
    height       = TILE_HEIGHT,
    exploded     = false,
    plate_layout = false
) {
    if (plate_layout) {
        formwork_mold_plate(flat_w = flat_to_flat);
    } else {
        formwork_mold_shell(flat_w = flat_to_flat, exploded = exploded);
        formwork_mold_jig(flat_w = flat_to_flat, exploded = exploded);
    }
}

// ---------- Public API 4: 1:2 Scale Desktop Tabletop Cutaway Demonstrator Plate ----------
// Fits comfortably inside a 250 x 250 mm FDM print bed, flat on Z = 0, with magnetic pockets!
module hexcell_demo_cutaway_plate(scale_f = 0.5) {
    // 1. Main 240-deg cutaway demonstrator body (sits flat on Z = 0)
    translate([0, -24.0, 0])
        difference() {
            scale([scale_f, scale_f, scale_f])
                hexcell_tile(
                    flat_to_flat = TILE_FLAT_TO_FLAT,
                    height       = TILE_HEIGHT,
                    chemistry    = "chalmers_nife",
                    render_beads = true,
                    cutaway      = "wedge_120",
                    explode      = 0.0,
                    print_z_frac = 1.0,
                    show_nozzle  = false,
                    show_bridge  = false
                );
            // Recessed Ø6 x 2.2 mm neodymium snap-magnet pockets on both cut faces
            for (ang = [5.0, -115.0]) {
                rotate([0, 0, ang])
                    translate([52.0, 0, 15.0])
                        rotate([90, 0, 0])
                            cylinder(h = 4.4, d = 6.2, center = true, $fn = 20);
            }
        }

    // 2. Removable 120-deg mating cutaway wedge slice nested neatly on the same 250x250 plate
    translate([46.0, -56.0, 0])
        difference() {
            scale([scale_f, scale_f, scale_f])
                hexcell_tile(
                    flat_to_flat = TILE_FLAT_TO_FLAT,
                    height       = TILE_HEIGHT,
                    chemistry    = "chalmers_nife",
                    render_beads = true,
                    cutaway      = "wedge_120_only",
                    explode      = 0.0,
                    print_z_frac = 1.0,
                    show_nozzle  = false,
                    show_bridge  = false
                );
            for (ang = [5.0, -115.0]) {
                rotate([0, 0, ang])
                    translate([52.0, 0, 15.0])
                        rotate([90, 0, 0])
                            cylinder(h = 4.4, d = 6.2, center = true, $fn = 20);
            }
        }
}

// ---------- Public API 5: Full 3-Level Stacked HexCell LEGO Home & Utility Core ----------
module hexcell_lego_home_3level(
    swap_offset = 0.0,
    rotor_angle = 18.0,
    show_earth  = true,
    show_upper  = true,
    show_ground = true,
    show_roof   = true
) {
    lego_home_3level_assembled(
        swap_offset = swap_offset,
        rotor_angle = rotor_angle,
        show_earth  = show_earth,
        show_upper  = show_upper,
        show_ground = show_ground,
        show_roof   = show_roof
    );
}

// ---------- Public API 6: Underground Basement Carbon Thermal & HVAC Cutaway ----------
module hexcell_basement_thermal_hvac() {
    basement_thermal_hvac_assembly();
}

// ---------- Public API 7: Pickup / Semi Standardized Freight Shipping Pallet ----------
module hexcell_shipping_pallet(n_layers = PALLET_STACK_LAYERS) {
    shipping_pallet_assembled(n_layers = n_layers);
}

// ---------- Public API 8 (V3): 4-Type Standardized Structural Battery Block Catalog ----------
module hexcell_block_catalog_4types() {
    block_catalog_4types_lineup();
}

// ---------- Public API 9 (V3): Interactive Plug-Together Block Assembly Showcase ----------
module hexcell_block_plug_together(plug_explode = 0.0, show_power_bus = true) {
    block_catalog_plug_assembly(
        plug_explode   = plug_explode,
        show_power_bus = show_power_bus
    );
}

// ---------- Public API 10 (V3): Built-In Household Outlet Wall Block Closeup ----------
module hexcell_wall_outlet_closeup(show_plugs = true) {
    block_type2_wall_outlet(show_plugs = show_plugs);
}

// ---------- Public API 11 (V3): Partitioned Insulated Basement Thermal Room Closeup ----------
module hexcell_basement_thermal_room() {
    basement_thermal_room_assembly();
}

// ---------- Public API 12 (V4): Automated Precast Factory & Pre-Charge Rack ----------
module hexcell_factory_line() {
    factory_line_assembled();
}

// ---------- Public API 13 (V4): Universal Intermodal Logistics (Rail / Semi / Pickup) ----------
module hexcell_universal_logistics() {
    universal_logistics_assembled();
}

// ---------- Public API 14 (V4): Modular Rooms Exploded (Basement / Ground / Second) ----------
module hexcell_modular_rooms_exploded(gap_mm = 1100.0) {
    modular_rooms_exploded(gap_mm = gap_mm);
}
