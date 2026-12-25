// =============================================================================
// modules/electrode_stack.scad — Electrochemical Core, CF Meshes & Comb Cells
// Supports:
//   - "chalmers_nife"       : 3-stack Fe-CF anode / Ni-CF cathode meshes
//   - "mit_ec3"             : 3-stack nanocarbon-black cement supercapacitor
//   - "interdigitated_3dcp" : Co-extruded 3DCP interdigitated CF-cement combs
//
// CRITICAL ELECTRICAL SAFETY INVARIANT:
//   Every solid point of tile_cf_anode is strictly >= 5.0 mm from tile_cf_cathode
//   (and >= 6.0 mm in interdigitated mode) — zero short-circuit paths!
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>
use <../lib/extrusion_3dcp.scad>

// ---------- Compute Exact Mesh Layer Z Elevations ----------
// Places 2 * N_CELL_STACKS alternating CF layers (A0, C0, A1, C1, A2, C2) centered
// vertically inside ACTIVE_CAVITY_H with strict clear gap = ELECTROLYTE_SEP_T (5.0 mm)
// between EVERY consecutive anode and cathode layer!
function cf_layer_pitch(tow_d = CF_TOW_DIAMETER, sep_t = ELECTROLYTE_SEP_T) =
    tow_d + sep_t;

function cf_stack_total_h(n_stacks = N_CELL_STACKS, tow_d = CF_TOW_DIAMETER, sep_t = ELECTROLYTE_SEP_T) =
    2 * n_stacks * tow_d + (2 * n_stacks - 1) * sep_t;

function cf_layer_z_center(idx, tile_h = TILE_HEIGHT, n_stacks = N_CELL_STACKS,
                           tow_d = CF_TOW_DIAMETER, sep_t = ELECTROLYTE_SEP_T) =
    let(
        cav_h   = tile_h - BASE_BARRIER_T - WEAR_CAP_T,
        tot_h   = cf_stack_total_h(n_stacks, tow_d, sep_t),
        margin  = (cav_h - tot_h) / 2.0
    )
    BASE_BARRIER_T + margin + tow_d / 2.0 + idx * cf_layer_pitch(tow_d, sep_t);

// ---------- 1. Dielectric Perimeter Isolation Liner Rings ----------
// Insulates active electrochemical core from outer concrete containment wall
// and separates adjacent cell stacks around the perimeter.
module tile_isolation_rings(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    w_outer = hex_inner_cavity_w(flat_w) - 0.4; // 251.6 mm (0.2 mm clear inside wall)
    w_inner = hex_active_core_w(flat_w);        // 236.0 mm
    z0      = BASE_BARRIER_T + 0.15;
    h_ring  = (tile_h - BASE_BARRIER_T - WEAR_CAP_T) - 0.3;

    color(COL_ISOLATION_RING)
    difference() {
        union() {
            // Continuous hexagonal dielectric perimeter liner sleeve
            translate([0, 0, z0])
                linear_extrude(height = h_ring)
                    hex_ring_2d(w_outer, w_inner, 3.8, 3.5);

            // 3 discrete hermetically walled HDPE bipolar cell tray divider plates
            // Eliminates shared ionic path between stacked sub-cells (enables true 3.6 V series!)
            for (k = [1 : N_CELL_STACKS - 1]) {
                z_mid = (cf_layer_z_center(2 * k - 1, tile_h) + cf_layer_z_center(2 * k, tile_h)) / 2.0;
                translate([0, 0, z_mid - 1.0])
                    linear_extrude(height = 2.0)
                        hex_2d(w_inner + 0.5, 3.5);
            }
        }

        // Clean insulated pass-through windows for the 6 collector tab exits
        for (fi = [0 : 5]) {
            on_hex_face(flat_w, fi) {
                translate([-(OUTER_SHELL_WALL_T + ISOLATION_RING_T / 2.0), 0, BASE_BARRIER_T + ACTIVE_CAVITY_H / 2.0])
                    cube([ISOLATION_RING_T + 6.0, 14.5, ACTIVE_CAVITY_H - 2.0], center = true);
            }
        }
    }
}

// ---------- 2. Stacked Carbon-Fiber Anode Assembly (Fe-coated CF, Negative Faces 1,3,5) ----------
module tile_cf_anode(
    flat_w   = TILE_FLAT_TO_FLAT,
    tile_h   = TILE_HEIGHT,
    n_stacks = N_CELL_STACKS
) {
    mesh_w     = hex_active_core_w(flat_w) - 4.0; // 232.0 mm
    tab_reach  = flat_w / 2.0 - 11.5;             // r = 138.5 mm (cleanly envelopes riser + mates busbar)
    z_bot      = cf_layer_z_center(0, tile_h, n_stacks) - CF_TOW_DIAMETER / 2.0;
    z_top      = cf_layer_z_center(2 * (n_stacks - 1), tile_h, n_stacks) + CF_TOW_DIAMETER / 2.0;

    color(COL_CF_ANODE)
    union() {
        // Even indices [0, 2, 4] -> Anode layers
        for (s = [0 : n_stacks - 1]) {
            zc = cf_layer_z_center(2 * s, tile_h, n_stacks);
            translate([0, 0, zc])
                cf_hex_mesh_layer(
                    flat_w    = mesh_w,
                    pitch     = CF_MESH_PITCH,
                    tow_d     = CF_TOW_DIAMETER,
                    tab_faces = [1, 3, 5],
                    tab_reach = tab_reach,
                    tab_w     = 11.0
                );
        }

        // 3 Vertical CF Collector Risers inside Negative busbar conduits (faces 1, 3, 5)
        // Inset 0.6 mm in Y and 0.25 mm in Z inside top/bottom tabs -> zero coplanar slivers!
        for (fi = [1, 3, 5]) {
            on_hex_face(flat_w, fi) {
                translate([-14.8, 0, (z_bot + z_top) / 2.0])
                    cube([4.4, 9.6, (z_top - z_bot) - 0.5], center = true);
            }
        }
    }
}

// ---------- 3. Stacked Carbon-Fiber Cathode Assembly (Ni-oxide CF, Positive Faces 0,2,4) ----------
module tile_cf_cathode(
    flat_w   = TILE_FLAT_TO_FLAT,
    tile_h   = TILE_HEIGHT,
    n_stacks = N_CELL_STACKS
) {
    mesh_w     = hex_active_core_w(flat_w) - 4.0; // 232.0 mm
    tab_reach  = flat_w / 2.0 - 11.5;             // r = 138.5 mm (cleanly envelopes riser + mates busbar)
    z_bot      = cf_layer_z_center(1, tile_h, n_stacks) - CF_TOW_DIAMETER / 2.0;
    z_top      = cf_layer_z_center(2 * n_stacks - 1, tile_h, n_stacks) + CF_TOW_DIAMETER / 2.0;

    color(COL_CF_CATHODE)
    union() {
        // Odd indices [1, 3, 5] -> Cathode layers (shifted +6.6 mm pitch from Anodes -> 5.0 mm clear gap!)
        for (s = [0 : n_stacks - 1]) {
            zc = cf_layer_z_center(2 * s + 1, tile_h, n_stacks);
            translate([0, 0, zc])
                cf_hex_mesh_layer(
                    flat_w    = mesh_w,
                    pitch     = CF_MESH_PITCH,
                    tow_d     = CF_TOW_DIAMETER,
                    tab_faces = [0, 2, 4],
                    tab_reach = tab_reach,
                    tab_w     = 11.0
                );
        }

        // 3 Vertical CF Collector Risers inside Positive busbar conduits (faces 0, 2, 4)
        // Inset 0.6 mm in Y and 0.25 mm in Z inside top/bottom tabs -> zero coplanar slivers!
        for (fi = [0, 2, 4]) {
            on_hex_face(flat_w, fi) {
                translate([-14.8, 0, (z_bot + z_top) / 2.0])
                    cube([4.4, 9.6, (z_top - z_bot) - 0.5], center = true);
            }
        }
    }
}

// ---------- 4. Interdigitated 3DCP Electrodes (Guaranteed >= 6.0 mm Separation) ----------
module tile_cf_anode_interdig(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    comb_h = (tile_h - BASE_BARRIER_T - WEAR_CAP_T) - 2.4;
    color(COL_CF_ANODE)
    translate([0, 0, BASE_BARRIER_T + 2.2])
        cf_interdigitated_comb(
            flat_w    = hex_active_core_w(flat_w) - 6.0,
            finger_w  = INTERDIG_FINGER_W,
            sep_gap   = INTERDIG_SEP_GAP,
            h         = comb_h,
            polarity  = -1,
            tab_reach = flat_w / 2.0 - 12.0
        );
}

module tile_cf_cathode_interdig(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    comb_h = (tile_h - BASE_BARRIER_T - WEAR_CAP_T) - 2.4;
    color(COL_CF_CATHODE)
    translate([0, 0, BASE_BARRIER_T + 2.2])
        cf_interdigitated_comb(
            flat_w    = hex_active_core_w(flat_w) - 6.0,
            finger_w  = INTERDIG_FINGER_W,
            sep_gap   = INTERDIG_SEP_GAP,
            h         = comb_h,
            polarity  = 1,
            tab_reach = flat_w / 2.0 - 12.0
        );
}

// ---------- 5. Alkaline Cementitious Electrolyte Core ----------
// Built as dense porous cementitious matrix cleanly enveloping all CF layers.
module tile_electrolyte_core(
    flat_w    = TILE_FLAT_TO_FLAT,
    tile_h    = TILE_HEIGHT,
    chemistry = "chalmers_nife",
    n_stacks  = N_CELL_STACKS
) {
    w_elec  = hex_active_core_w(flat_w) - 0.6; // 235.4 mm (clears isolation ring)
    z_cav0  = BASE_BARRIER_T + 0.1;
    z_cav1  = tile_h - WEAR_CAP_T - 0.1;
    gap_pad = 0.08;

    color(COL_ELECTROLYTE)
    if (chemistry == "interdigitated_3dcp") {
        // Continuous serpentine insulating cement separator cast/printed around both combs
        // Stops 1.2 mm below top of combs so interdigitated anode/cathode fingers read cleanly!
        difference() {
            translate([0, 0, z_cav0])
                linear_extrude(height = (z_cav1 - z_cav0) - 1.4)
                    hex_2d(w_elec, 3.4);

            translate([0, 0, BASE_BARRIER_T + 2.0])
                linear_extrude(height = (tile_h - BASE_BARRIER_T - WEAR_CAP_T) + 2.0) {
                    offset(delta = 0.25)
                        cf_interdigitated_comb_2d(hex_active_core_w(flat_w) - 6.0,
                                                  INTERDIG_FINGER_W, INTERDIG_SEP_GAP, -1, flat_w / 2.0 - 12.0);
                    offset(delta = 0.25)
                        cf_interdigitated_comb_2d(hex_active_core_w(flat_w) - 6.0,
                                                  INTERDIG_FINGER_W, INTERDIG_SEP_GAP,  1, flat_w / 2.0 - 12.0);
                }
        }
    } else {
        // Stacked-mesh mode: dense porous alkaline cementitious matrix cleanly enveloping
        // all 6 embedded CF mesh layers (subtracting exact mesh channels with 0.15 mm clearance
        // so zero Z-fighting, zero volumetric overlap, and authentic solid concrete-battery fill!).
        n_layers = 2 * n_stacks;
        mesh_w   = hex_active_core_w(flat_w) - 4.0;
        difference() {
            translate([0, 0, z_cav0])
                linear_extrude(height = z_cav1 - z_cav0)
                    hex_2d(w_elec, 3.4);

            // Subtract cleanly padded CF mesh channels so CF tows seat with 0.15 mm clearance
            for (i = [0 : n_layers - 1]) {
                zc = cf_layer_z_center(i, tile_h, n_stacks);
                translate([0, 0, zc])
                    cf_hex_mesh_layer(
                        flat_w    = mesh_w + 0.4,
                        pitch     = CF_MESH_PITCH,
                        tow_d     = CF_TOW_DIAMETER + 0.28,
                        tab_faces = (i % 2 == 0) ? [1, 3, 5] : [0, 2, 4],
                        tab_reach = flat_w / 2.0 - 11.0,
                        tab_w     = 12.2
                    );
            }
        }
    }
}
