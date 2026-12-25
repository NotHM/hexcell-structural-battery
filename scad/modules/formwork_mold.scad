// =============================================================================
// modules/formwork_mold.scad — Desktop-FDM Reusable Split Mold & CF Indexing Jig
// Enables immediate physical prototype casting on any 250 x 250 mm PETG/PLA printer!
//   - 6 modular bolted 60-deg wall staves (each 208 mm long -> fits 250x250 plate!)
//   - Integral M6 bolt flange ears, external stiffness ribs, 2-deg draft, core inserts
//   - Removable 3-arm CF-Mesh Height-Indexing Spacer Comb holding all 6 CF meshes
//     at exact ELECTROLYTE_SEP_T vertical spacing during mortar pouring/vibration!
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>
use <interlock_busbar.scad>
use <electrode_stack.scad>

// ---------- Single 60-Degree Modular Mold Wall Stave (Face-Local Frame) ----------
// Centered along Y (tangent) from -s/2 to +s/2, sitting on Z = 0 .. MOLD_HEIGHT.
// Inner casting face at X = +0.3 mm (0.3 mm concrete shrinkage/release clearance).
// is_positive_face = true  -> molds Positive shear TONGUE cavities (recessed outward)
// is_positive_face = false -> molds Negative shear SOCKET cores (protruding inward)
module _mold_wall_stave_local(flat_w = TILE_FLAT_TO_FLAT, is_positive_face = true) {
    s_len  = hex_side_len(flat_w);     // 173.2 mm
    wall_t = MOLD_WALL_T;              // 12.0 mm
    h_mold = MOLD_HEIGHT;              // 68.0 mm
    x_in   = 0.3;                      // Inner mold face (just outside tile apothem)
    flange = 17.0;                     // M6 bolted ear projection past each hex corner

    difference() {
        union() {
            // Main stave wall body (mitered cleanly at +/- 30 deg at the two hex corners)
            linear_extrude(height = h_mold)
                polygon(points = [
                    [x_in,              -s_len / 2.0 + 0.5],
                    [x_in + wall_t + 5, -s_len / 2.0 - 9.8],
                    [x_in + wall_t + 5,  s_len / 2.0 + 9.8],
                    [x_in,               s_len / 2.0 - 0.5]
                ]);

            // External horizontal stiffening ribs (top rim + mid rib + base seating foot)
            for (zr = [0.0, h_mold * 0.48, h_mold - 7.0]) {
                translate([x_in + wall_t + 7.0, 0, zr + 3.5])
                    cube([12.0, s_len + 8.0, 7.0], center = true);
            }

            // Twin M6 bolted end-flange ears (angled at 30 deg so adjacent staves bolt flush!)
            for (sy = [-1, 1]) {
                translate([x_in + wall_t + 4.0, sy * (s_len / 2.0 + 5.0), h_mold / 2.0])
                    rotate([0, 0, sy * 30.0])
                        translate([flange / 2.0, -sy * 4.5, 0])
                            cube([flange, 9.0, h_mold], center = true);
            }

            // Central busbar pocket core boss (protruding inward into poured concrete)
            translate([x_in - BUSBAR_RECESS_D / 2.0 + 0.5, 0, BUSBAR_CENTER_Z])
                cube([BUSBAR_RECESS_D + 1.0, BUSBAR_RECESS_W - 0.6, BUSBAR_RECESS_H - 0.6], center = true);

            // Negative-face mold stave: inward-protruding cores that cast the shear SOCKETS!
            if (!is_positive_face) {
                translate([x_in, 0, 0])
                    linear_extrude(height = TILE_HEIGHT + 0.5)
                        face_twin_sockets_2d(extra_clear = -0.2);
            }
        }

        // Positive-face mold stave: outward pocket cavities that cast the protruding shear TONGUES!
        if (is_positive_face) {
            translate([x_in - 0.3, 0, 2.0])
                linear_extrude(height = TILE_HEIGHT - TILE_TOP_BEVEL - 1.5)
                    offset(delta = 0.25)
                        face_twin_tongues_2d();
        }

        // M6 Bolt holes through both end-flange ears (2 bolts per corner)
        for (sy = [-1, 1]) {
            for (zb = [16.0, h_mold - 16.0]) {
                translate([x_in + wall_t + 4.0, sy * (s_len / 2.0 + 5.0), zb])
                    rotate([0, 0, sy * 30.0])
                        translate([flange * 0.58, 0, 0])
                            rotate([90, 0, 0])
                                cylinder(h = 26.0, d = 6.6, center = true, $fn = 16);
            }
        }
    }
}

// ---------- 1. Assembled 6-Stave Bolted Hex Formwork Mold Shell ----------
module formwork_mold_shell(
    flat_w   = TILE_FLAT_TO_FLAT,
    exploded = false
) {
    exp_r = exploded ? 28.0 : 0.0;
    color(COL_MOLD_PETG)
    union() {
        for (fi = [0 : 5]) {
            on_hex_face(flat_w, fi)
                translate([exp_r, 0, 0])
                    _mold_wall_stave_local(flat_w, is_positive_face = (fi % 2 == 0));
        }
    }
}

// ---------- 2. Removable CF-Mesh Height-Indexing Spacer Comb & Spider Jig ----------
// Rests cleanly on top rim of the formwork mold (Z = MOLD_HEIGHT = 68 mm) and suspends
// 3 vertical slotted indexing combs down into the cavity, holding all 6 CF meshes at
// exact ELECTROLYTE_SEP_T (5.0 mm) spacing during mortar pouring & vibration!
module _single_jig_arm_local(flat_w = TILE_FLAT_TO_FLAT) {
    r_rim     = hex_apothem(flat_w) + MOLD_WALL_T + 8.0; // Rests on outer mold rim (~170 mm)
    r_comb    = hex_apothem(hex_active_core_w(flat_w)) - 6.0; // Sits inside active core (~112 mm)
    z_rim     = MOLD_HEIGHT;
    comb_top  = z_rim + 6.0;
    comb_bot  = BASE_BARRIER_T + 0.5;

    difference() {
        union() {
            // Horizontal spider beam resting on top of the mold rim
            translate([r_rim / 2.0, 0, z_rim + 4.0])
                cube([r_rim, 14.0, 8.0], center = true);

            // Outer indexing lip hooking neatly over the mold wall rim
            translate([r_rim - 4.0, 0, z_rim - 4.0])
                cube([8.0, 14.0, 10.0], center = true);

            // Vertical comb pillar dropping into active cavity
            translate([r_comb, 0, (comb_top + comb_bot) / 2.0])
                cube([10.0, 12.0, comb_top - comb_bot], center = true);
        }

        // 6 precision horizontal indexing slots at the EXACT Z elevations of A0..C2!
        for (i = [0 : 2 * N_CELL_STACKS - 1]) {
            zc = cf_layer_z_center(i);
            translate([r_comb - 2.0, 0, zc])
                cube([9.0, 16.0, CF_TOW_DIAMETER + 0.6], center = true);
        }
    }
}

module formwork_mold_jig(
    flat_w   = TILE_FLAT_TO_FLAT,
    exploded = false
) {
    z_lift = exploded ? 42.0 : 0.0;
    color(COL_MOLD_JIG)
    translate([0, 0, z_lift])
    union() {
        // Center alignment hub with ergonomic top lifting knob
        translate([0, 0, MOLD_HEIGHT + 4.0])
            cylinder(h = 8.0, d = 44.0, center = true, $fn = 6);
        translate([0, 0, MOLD_HEIGHT + 16.0])
            cylinder(h = 18.0, d1 = 22.0, d2 = 16.0, center = true, $fn = 24);

        // 3 radial spider indexing arms spaced 120 deg apart (aligned with faces 0, 2, 4)
        for (fi = [0, 2, 4]) {
            rotate([0, 0, hex_face_normal_deg(fi)])
                _single_jig_arm_local(flat_w);
        }
    }
}

// ---------- 3. Desktop-FDM Build Plate Layout (Strictly <= 250 x 250 mm, Z >= 0!) ----------
// Print 3 identical plates on any Bambu/Prusa 250x250 mm printer to build the complete
// full-scale 300 mm hex tile mold + CF indexing jig!
module formwork_mold_plate(flat_w = TILE_FLAT_TO_FLAT) {
    // 1. Positive wall stave laid flat on Z = 0, oriented along X (length ~212 mm <= 250 mm)
    color(COL_MOLD_PETG)
    translate([0, -72.0, 0])
        rotate([0, 0, -90])
            _mold_wall_stave_local(flat_w, is_positive_face = true);

    // 2. Negative wall stave laid flat on Z = 0, parallel to Positive stave
    color(COL_MOLD_PETG)
    translate([0, 4.0, 0])
        rotate([0, 0, -90])
            _mold_wall_stave_local(flat_w, is_positive_face = false);

    // 3. Modular snap-in CF-Mesh Indexing Arm laid flat on its side (Z = 0, zero supports!)
    // Local x trimmed to [22..170] -> shifted X in [-83, +65], Y in [36, 102], Z in [0, 14]
    color(COL_MOLD_JIG)
    translate([-105.0, 68.0, 7.0])
        rotate([90, 0, 0])
            translate([0, 0, -MOLD_HEIGHT + 24.0])
                difference() {
                    _single_jig_arm_local(flat_w);
                    translate([-10.0, 0, 40.0])
                        cube([64.0, 30.0, 120.0], center = true);
                }

    // 4. Center spider indexing hub (X in [70, 114], Y in [46, 90], Z in [0, 24])
    color(COL_MOLD_JIG)
    translate([92.0, 68.0, 0])
        union() {
            cylinder(h = 8.0, d = 44.0, $fn = 6);
            translate([0, 0, 8.0])
                cylinder(h = 16.0, d1 = 22.0, d2 = 16.0, $fn = 24);
        }
}
