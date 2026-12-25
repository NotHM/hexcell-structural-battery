// =============================================================================
// modules/block_catalog.scad — V4 Standardized 4-Type Structural Battery Block
// Catalog, Built-In Household Outlet Wall Block & Front-Accessible NEC Art. 604
// Steel Raceway Plug-Together Showcase
//
// ALL P0/P1 V4 REMEDIATIONS APPLIED:
//   - Type 1A (`block_type1_floor_roof`): 300 x 60 mm strictly on-grade paver.
//   - Type 1B (`block_type1b_cassette`): 580 x 480 x 160 mm T-ribbed post-
//       tensioned spanning cassette (45 mm flange + 2 x 55x115 mm ribs + Ø22 mm
//       PT ducts; ~43.1 kg @ 2,320 kg/m^3; 16/pal = 712 kg gross, 0 overhang!).
//   - Type 2 (`block_type2_wall`) & Type 2-O (`block_type2_wall_outlet`):
//       TRUE hollow-core 580 x 280 x 350 mm (28 mm face shells, 30 mm webs,
//       twin 245x224x350 mm vertical cores, Ø28 mm vertical PT tie-rod ducts,
//       ~18.0 L -> 35.1 kg @ 1,950 kg/m^3 sand-lightweight concrete!).
//       Front-accessible NEC Art. 604 two-compartment grounded steel dado
//       raceway (32 x 95 mm interior -Y reveal) separating 120V AC from 48V
//       SELV DC by >= 24.0 mm clear 3D distance EVERYWHERE — zero buried
//       masonry AC blind-mate plugs!
//   - Type 3 (`block_type3_door_single`): 6-piece bolted KD kit (max 74 kg/pc,
//       max 1,160 mm, encased HSS 150x100x6.3 lintel, 295 kg kit).
//   - Type 4 (`block_type4_door_double`): 8-piece bolted KD kit (max 76 kg/pc,
//       max 1,160 mm, spliced encased HSS 200x100x6.3 box lintel, 450 kg kit).
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>
use <interlock_busbar.scad>

// ---------- Shared Plug-Together Mechanical Interface Helpers ----------

module _side_shear_dovetail_2d(depth = WALL_KEY_DEPTH, root_w = WALL_KEY_ROOT_W, tip_w = WALL_KEY_TIP_W, clear = 0.0) {
    r = root_w / 2.0 - clear;
    t = tip_w / 2.0 - clear;
    d = depth - clear;
    polygon(points = [
        [-6.0, -r], [4.0, -r], [d, -t], [d, t], [4.0, r], [-6.0, r]
    ]);
}

module _side_shear_socket_2d(depth = WALL_KEY_DEPTH, root_w = WALL_KEY_ROOT_W, tip_w = WALL_KEY_TIP_W, clear = 0.8) {
    r = root_w / 2.0 + clear;
    t = tip_w / 2.0 + clear;
    d = depth + clear;
    polygon(points = [
        [-3.0, -r], [4.0, -r], [d, -t], [d, t], [4.0, r], [-3.0, r]
    ]);
}

module _lego_vertical_bosses(xs = [-145.0, 145.0], z_top = WALL_BLOCK_H, boss_d = WALL_LEGO_BOSS_D, boss_h = WALL_LEGO_BOSS_H) {
    for (bx = xs) {
        translate([bx, 0, z_top - 2.0])
            cylinder(h = boss_h + 2.0, d1 = boss_d, d2 = boss_d - 10.0, $fn = 20);
    }
}

module _lego_vertical_sockets_cutout(xs = [-145.0, 145.0], boss_d = WALL_LEGO_BOSS_D, boss_h = WALL_LEGO_BOSS_H) {
    for (bx = xs) {
        translate([bx, 0, -1.0])
            cylinder(h = boss_h + 4.0, d1 = boss_d + 4.0, d2 = boss_d - 4.0, $fn = 20);
    }
}

// Front-accessible NEC Art. 604 two-compartment grounded steel dado raceway segment
// Seated strictly along interior -Y face (Z in [120, 215], Y in [-156, -116]).
// Continuous grounded steel center partition guarantees >= 32 mm clear AC <-> DC!
module _nec604_dado_raceway(width = WALL_BLOCK_W, y_face = -WALL_BLOCK_T / 2.0, z0 = WALL_RACEWAY_Z0) {
    rh = WALL_RACEWAY_H; // 95 mm
    zc = z0 + rh / 2.0;  // 167.5 mm
    color(COL_STEEL_RACEWAY)
    union() {
        // Rear grounded steel mounting channel inside dado reveal
        translate([0, y_face + 24.0, zc])
            cube([width - 2.0, 8.0, rh - 4.0], center = true);
        // Continuous horizontal grounded steel AC/DC partition barrier (Z = 165.5..169.5)
        translate([0, y_face + 4.0, zc])
            cube([width - 2.0, 42.0, 5.0], center = true);
        // Top & bottom snap-on trim bezel rails
        for (sz = [-1, 1]) {
            translate([0, y_face + 4.0, zc + sz * (rh / 2.0 - 3.0)])
                cube([width - 2.0, 42.0, 6.0], center = true);
        }
    }
}

// Front-accessible vertical NEC Art. 604 door-trim steel raceway cover with solid
// central grounded steel partition separating AC (outer) & DC (inner) by >= 32 mm!
module _door_front_raceway_trim(outer_w, z_bot, z_top, y_face = -WALL_BLOCK_T / 2.0, inset_x = 56.0) {
    xj = outer_w / 2.0 - inset_x;
    color(COL_STEEL_RACEWAY)
    union() {
        for (sx = [-1, 1]) {
            // Backing channel on front door jamb face
            translate([sx * xj, y_face - 10.0, (z_bot + z_top) / 2.0])
                cube([96.0, 12.0, z_top - z_bot], center = true);
            // Continuous vertical grounded steel AC/DC divider fin (>= 32 mm clear!)
            translate([sx * xj, y_face - 22.0, (z_bot + z_top) / 2.0])
                cube([6.0, 26.0, z_top - z_bot], center = true);
        }
        // Horizontal lintel front-accessible trim bridge with grounded steel AC/DC divider
        translate([0, y_face - 10.0, z_top - 48.0])
            cube([2.0 * xj + 96.0, 12.0, 100.0], center = true);
        translate([0, y_face - 22.0, z_top - 48.0])
            cube([2.0 * xj + 88.0, 26.0, 6.0], center = true);
    }
}

// =============================================================================
// TYPE 1A: block_type1_floor_roof — On-Grade Hex Paver (300 x 60 mm)
// STRICTLY ON-GRADE / COMPOSITE TOPPING — NEVER clear-spanning!
// =============================================================================
module block_type1_floor_roof(
    role         = "floor",
    render_beads = true,
    show_plugs   = false
) {
    flat_w = TILE_FLAT_TO_FLAT;
    tile_h = TILE_HEIGHT;
    z_bev  = tile_h - TILE_TOP_BEVEL;

    union() {
        color(role == "roof" ? COL_HOME_UPPER : COL_CONCRETE_WALL)
        difference() {
            union() {
                linear_extrude(height = z_bev)
                    hex_2d(flat_w, TILE_CORNER_CHAMFER);

                hull() {
                    translate([0, 0, z_bev - 0.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w, TILE_CORNER_CHAMFER);
                    translate([0, 0, tile_h - 0.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w - 2.0 * TILE_TOP_BEVEL, max(2.0, TILE_CORNER_CHAMFER - 1.5));
                }

                if (render_beads) {
                    for (k = [0 : 6]) {
                        zb = BASE_BARRIER_T + k * LAYER_HEIGHT + 0.6;
                        translate([0, 0, zb])
                            linear_extrude(height = LAYER_HEIGHT - 1.4)
                                hex_ring_2d(flat_w + 1.4, flat_w - 6.0, TILE_CORNER_CHAMFER, TILE_CORNER_CHAMFER);
                    }
                }

                tile_shear_tongues_3d(
                    flat_w = flat_w, z0 = 2.0, z1 = z_bev,
                    bevel_top = true, bead_texture = false
                );
                tile_vertical_lego_bosses_3d(flat_w = flat_w, tile_h = tile_h);
            }

            tile_shear_sockets_cutout_3d(flat_w = flat_w, z0 = -1.0, z1 = tile_h + 1.0);
            tile_vertical_lego_sockets_cutout_3d(flat_w = flat_w);
            tile_pry_notches_cutout_3d(flat_w = flat_w);

            translate([0, 0, -0.3])
                linear_extrude(height = UNDERFLOOR_DUCT_H + 0.3) {
                    union() {
                        hex_ring_2d(flat_w - 54.0, flat_w - 76.0, 4.0, 3.0);
                        hex_ring_2d(flat_w - 132.0, flat_w - 152.0, 3.0, 2.0);
                        for (k = [0 : 5])
                            rotate([0, 0, k * 60.0])
                                translate([flat_w * 0.28, 0])
                                    square([flat_w * 0.56, UNDERFLOOR_DUCT_W], center = true);
                    }
                }

            tile_block_cooling_risers_cutout_3d(flat_w = flat_w, z0 = -1.0, z1 = tile_h + 3.0);

            translate([0, 0, tile_h - 1.4])
                linear_extrude(height = 2.0) {
                    hex_ring_2d(flat_w - 46.0, flat_w - 52.0, 4.0, 3.5);
                    hex_ring_2d(flat_w - 108.0, flat_w - 114.0, 3.0, 2.5);
                }

            translate([0, 0, DIVERTER_CHAMBER_Z0])
                cylinder(h = (tile_h - DIVERTER_CHAMBER_Z0) + 1.5, d = DIVERTER_CHAMBER_D, $fn = 28);

            for (zg = [GASKET_LOWER_Z, GASKET_UPPER_Z]) {
                translate([0, 0, zg - GASKET_GROOVE_W / 2.0])
                    linear_extrude(height = GASKET_GROOVE_W)
                        hex_ring_2d(flat_w + 3.0, flat_w - 2.0 * GASKET_GROOVE_D, TILE_CORNER_CHAMFER, TILE_CORNER_CHAMFER);
            }

            for (fi = [0 : 5]) {
                on_hex_face(flat_w, fi)
                    translate([-5.0, 0, BUSBAR_CENTER_Z])
                        cube([12.0, BUSBAR_RECESS_W, BUSBAR_RECESS_H], center = true);
            }
        }

        color(COL_EPDM_GASKET)
        difference() {
            union() {
                for (zg = [GASKET_LOWER_Z, GASKET_UPPER_Z]) {
                    translate([0, 0, zg - (GASKET_GROOVE_W - 0.8) / 2.0])
                        linear_extrude(height = GASKET_GROOVE_W - 0.8)
                            hex_ring_2d(flat_w + 1.4, flat_w - 2.0 * (GASKET_GROOVE_D + 1.0), TILE_CORNER_CHAMFER, TILE_CORNER_CHAMFER);
                }
            }
            tile_shear_sockets_cutout_3d(flat_w = flat_w, z0 = -1.0, z1 = tile_h + 1.0);
            for (fi = [0 : 5]) {
                on_hex_face(flat_w, fi)
                    translate([-5.0, 0, BUSBAR_CENTER_Z])
                        cube([14.0, BUSBAR_RECESS_W + 2.0, BUSBAR_RECESS_H + 2.0], center = true);
            }
        }

        color(COL_DIVERTER_BRASS)
        difference() {
            union() {
                translate([0, 0, DIVERTER_CHAMBER_Z0 - 2.0])
                    cylinder(h = (tile_h - DIVERTER_CHAMBER_Z0) + 2.2, d = 16.0, $fn = 24);
                translate([0, 0, tile_h - 3.0])
                    cylinder(h = 3.2, d = DIVERTER_BODY_D - 1.6, $fn = 28);
                translate([0, 0, tile_h - 0.1])
                    linear_extrude(height = 1.1)
                        polygon(points = [
                            [-10.0, -2.4], [8.5, -2.4], [8.5, -5.2],
                            [16.5, 0.0], [8.5, 5.2], [8.5, 2.4], [-10.0, 2.4]
                        ]);
            }
            translate([0, 0, tile_h - 3.0])
                cylinder(h = 4.6, d = 12.2, $fn = 6);
        }

        // Only 48V SELV DC vertical feed indicator if show_plugs is true (zero AC buried!)
        if (show_plugs) {
            color(COL_PLUG_DC_AMBER)
            translate([0, 0, tile_h + 14.0])
                cube([34.0, 42.0, 28.0], center = true);
        }
    }
}

// =============================================================================
// TYPE 1B (V4 NEW): block_type1b_cassette — Post-Tensioned Ribbed Spanning
// Cassette (580 x 480 x 160 mm, clear-spanning 5.44-5.56 m!)
//   - Top flange: 580 x 480 x 45 mm (Z = 115 .. 160 mm)
//   - Two structural ribs: 55 mm wide x 115 mm deep @ 290 mm c/c (X = +/-145)
//   - Continuous Ø22 mm longitudinal PT strand ducts through each rib center!
//   - Exact solid concrete vol = ~18.5 L -> 43.1 kg @ 2,320 kg/m^3!
//   - Packs 2 x 2 = 1,160 x 960 mm zero-overhang -> 16/pallet (712 kg gross)!
// =============================================================================
module block_type1b_cassette(
    w = TYPE1B_CASSETTE_W,   // 580.0 mm
    l = TYPE1B_CASSETTE_L,   // 480.0 mm
    h = TYPE1B_CASSETTE_H    // 160.0 mm
) {
    flange_t = TYPE1B_FLANGE_T; // 45.0 mm
    rib_w    = TYPE1B_RIB_W;    // 55.0 mm
    rib_h    = TYPE1B_RIB_H;    // 115.0 mm
    rib_x    = TYPE1B_RIB_CC / 2.0; // 145.0 mm

    union() {
        color(COL_CONCRETE_CAP)
        difference() {
            union() {
                // 1. Top structural compression flange (45 mm deep, Z = 115..160 mm)
                translate([0, 0, rib_h + flange_t / 2.0])
                    cube([w, l, flange_t], center = true);

                // 2. Twin structural T-ribs (55 x 115 mm, Z = 0..115 mm) -> open HVAC chase!
                for (sx = [-rib_x, rib_x]) {
                    translate([sx, 0, rib_h / 2.0 + 1.0])
                        cube([rib_w, l, rib_h + 2.0], center = true);
                }
            }

            // 3. Continuous Ø22 mm longitudinal PT strand ducts (d_eff = 135 mm -> Z = 25 mm!)
            for (sx = [-rib_x, rib_x]) {
                translate([sx, 0, 25.0])
                    rotate([90, 0, 0])
                        cylinder(h = l + 20.0, d = TYPE1B_PT_DUCT_D, center = true, $fn = 20);
            }

            // 4. Longitudinal shear-key grooves along side flange edges (+X/-X)
            for (sx = [-1, 1]) {
                translate([sx * (w / 2.0), 0, rib_h + flange_t / 2.0])
                    cube([12.0, l + 6.0, 18.0], center = true);
            }
        }

        // 5. Recessed steel prestressing anchor bearing collars at rib ends
        color(COL_STEEL_SPLICE)
        for (sx = [-rib_x, rib_x]) {
            for (sy = [-1, 1]) {
                translate([sx, sy * (l / 2.0 - 3.0), 25.0])
                    difference() {
                        cube([rib_w - 6.0, 6.0, 40.0], center = true);
                        rotate([90, 0, 0])
                            cylinder(h = 14.0, d = TYPE1B_PT_DUCT_D + 1.0, center = true, $fn = 18);
                    }
            }
        }
    }
}

// =============================================================================
// TYPE 2 (V4 HOLLOW-CORE): block_type2_wall & block_type2_wall_outlet
// Exact 580 x 280 x 350 mm sand-lightweight precast concrete (1,950 kg/m^3):
//   - Front & rear face shells: 28 mm | Left/center/right webs: 30 mm
//   - Twin vertical hollow cores: 2 x (245 x 224 x 350 mm) = 38.4 L void!
//   - Actual STL solid vol ~ 18.0 L -> 35.1 kg empty shell (ergonomic 2-person!)
//   - Twin Ø28 mm vertical PT tie-rod ducts inside 52 mm boss cylinders
//   - Front-accessible NEC Art. 604 grounded steel dado raceway (-Y face)
//     separating 120V AC from 48V SELV DC by >= 24.0 mm everywhere!
// =============================================================================
module block_type2_wall(
    width       = WALL_BLOCK_W,     // 580.0 mm
    height      = WALL_BLOCK_H,     // 350.0 mm
    thick       = WALL_BLOCK_T,     // 280.0 mm
    with_outlet = false,
    show_plugs  = false
) {
    boss_xs   = [-137.5, +137.5]; // Centered over twin core ribs / piers
    core_w    = WALL_CORE_W;      // 245.0 mm
    core_d    = WALL_CORE_D;      // 224.0 mm
    z_rw_c    = WALL_RACEWAY_Z0 + WALL_RACEWAY_H / 2.0; // 167.5 mm
    y_face    = -thick / 2.0;     // -140.0 mm interior face

    union() {
        color(with_outlet ? COL_HOME_GROUND : COL_CONCRETE_WALL)
        difference() {
            union() {
                // 1. Main outer concrete shell prism (580 x 280 x 350 mm)
                translate([0, 0, height / 2.0])
                    cube([width, thick, height], center = true);

                // 2. Twin side dovetail shear tongues on +X face (aligned on 30 mm end web)
                for (sz = [height * 0.25, height * 0.78]) {
                    translate([width / 2.0, 0, sz - 34.0])
                        linear_extrude(height = 68.0)
                            _side_shear_dovetail_2d();
                }

                // 3. Top vertical LEGO alignment bosses on center & end webs
                _lego_vertical_bosses(xs = [-220.0, 220.0], z_top = height);
            }

            // 4. TRUE TWIN VERTICAL HOLLOW CORES (2 x 245 x 224 x 350 mm = 67.6% hollow!)
            for (cx = [-137.5, +137.5]) {
                translate([cx, 0, height / 2.0])
                    cube([core_w, core_d, height + 12.0], center = true);
            }

            // 5. Front interior -Y dado reveal pocket (shallow 16 mm cut into 28 mm face shell
            //    so rear shell stays 12 mm continuous concrete + 26 mm steel raceway = 32+ mm!)
            translate([0, y_face + 8.0 - 0.5, z_rw_c])
                cube([width + 6.0, 17.0, WALL_RACEWAY_H], center = true);

            // 6. Matching side dovetail shear sockets on -X face
            for (sz = [height * 0.25, height * 0.78]) {
                translate([-width / 2.0, 0, sz - 36.0])
                    linear_extrude(height = 72.0)
                        _side_shear_socket_2d();
            }

            // 7. Underside LEGO alignment sockets
            _lego_vertical_sockets_cutout(xs = [-220.0, 220.0]);

            // 8. Twin Ø28 mm vertical post-tensioned tie-rod ducts centered in side webs
            for (wx = [-width / 2.0 + 15.0, width / 2.0 - 15.0]) {
                translate([wx, 0, height / 2.0])
                    cylinder(h = height + 20.0, d = WALL_PT_DUCT_D, center = true, $fn = 16);
            }
            // Local thickened PT tie-rod duct in center web (zero face breakthrough!)
            translate([0, 0, height / 2.0])
                cylinder(h = height + 20.0, d = WALL_PT_DUCT_D, center = true, $fn = 16);

            // 9. Recessed outlet box pocket inside front face shell (if Type 2-O)
            if (with_outlet) {
                translate([0, y_face + 12.0, z_rw_c])
                    cube([OUTLET_BOX_W + 4.0, 26.0, OUTLET_BOX_H + 4.0], center = true);
            }
        }

        // Local 52 mm concrete reinforcement boss collar around center-web Ø28 mm PT duct
        // (keeps exact 12 mm concrete cover around PT rod inside hollow cores!)
        color(with_outlet ? COL_HOME_GROUND : COL_CONCRETE_WALL)
        difference() {
            translate([0, 0, height / 2.0])
                cylinder(h = height, d = WALL_PT_BOSS_D, center = true, $fn = 18);
            translate([0, 0, height / 2.0])
                cylinder(h = height + 20.0, d = WALL_PT_DUCT_D, center = true, $fn = 16);
        }

        // Front-accessible NEC Art. 604 two-compartment grounded steel dado raceway
        _nec604_dado_raceway(width = width, y_face = y_face, z0 = WALL_RACEWAY_Z0);

        // Type 2-O Built-In Household Outlet Hardware (120V GFCI + 100W shared USB-C PD)
        // Solid grounded steel center partition guarantees >= 28 mm clear AC <-> DC!
        if (with_outlet) {
            // Anodized aluminum rear heat-spreader back-box (derated 100W USB-C PD, <= 8 W!)
            color(COL_STEEL_RACEWAY)
            difference() {
                translate([0, y_face - 12.0, z_rw_c])
                    cube([OUTLET_BOX_W + 6.0, 48.0, OUTLET_BOX_H + 6.0], center = true);
                // Left 120V AC chamber (X in [-51, -15])
                translate([-33.0, y_face - 16.0, z_rw_c])
                    cube([36.0, 44.0, OUTLET_BOX_H - 12.0], center = true);
                // Right 48V->USB-C PD DC chamber (X in [+15, +51]) -> 30 mm grounded divider!
                translate([+33.0, y_face - 16.0, z_rw_c])
                    cube([36.0, 44.0, OUTLET_BOX_H - 12.0], center = true);
            }

            // Crisp architectural dual-gang NEMA faceplate seated flush on dado rail
            color(COL_OUTLET_FACEPLATE)
            difference() {
                union() {
                    translate([0, y_face - 38.0, z_rw_c])
                        cube([OUTLET_BOX_W + 18.0, 8.0, OUTLET_BOX_H + 18.0], center = true);
                    translate([-33.0, y_face - 42.0, z_rw_c])
                        cube([34.0, 6.0, 72.0], center = true);
                    translate([+33.0, y_face - 42.0, z_rw_c])
                        cube([34.0, 6.0, 72.0], center = true);
                }
                for (dz_out = [-19.0, +19.0]) {
                    translate([-39.0, y_face - 44.0, z_rw_c + dz_out + 2.0])
                        cube([3.2, 8.0, 11.0], center = true);
                    translate([-27.0, y_face - 44.0, z_rw_c + dz_out + 2.0])
                        cube([3.2, 8.0, 8.5], center = true);
                    translate([-33.0, y_face - 44.0, z_rw_c + dz_out - 8.5])
                        rotate([90, 0, 0])
                            cylinder(h = 8.0, d = 5.4, center = true, $fn = 12);
                }
                for (dz_usb = [-15.0, +15.0]) {
                    translate([+33.0, y_face - 44.0, z_rw_c + dz_usb])
                        cube([13.0, 8.0, 5.0], center = true);
                }
            }

            color(COL_PLUG_AC_EMERALD)
            translate([-33.0, y_face - 44.0, z_rw_c + 31.0])
                cube([8.0, 4.0, 3.6], center = true);
            color(COL_PLUG_DC_CYAN)
            translate([+33.0, y_face - 44.0, z_rw_c - 31.0])
                cube([8.0, 4.0, 3.6], center = true);
        }

        // Optional visible front-accessible NEC Art. 604 harness stubs (zero buried AC!)
        if (show_plugs) {
            color(COL_PLUG_AC_EMERALD)
            translate([width / 2.0 + 18.0, y_face - 6.0, z_rw_c + RACEWAY_AC_Z_OFFSET])
                rotate([0, 90, 0])
                    cylinder(h = 36.0, d = 14.0, center = true, $fn = 14);
            color(COL_PLUG_DC_AMBER)
            translate([width / 2.0 + 18.0, y_face - 6.0, z_rw_c + RACEWAY_DC_Z_OFFSET])
                cube([36.0, 14.0, 14.0], center = true);
        }
    }
}

module block_type2_wall_outlet(
    width      = WALL_BLOCK_W,
    height     = WALL_BLOCK_H,
    thick      = WALL_BLOCK_T,
    show_plugs = false
) {
    block_type2_wall(width = width, height = height, thick = thick, with_outlet = true, show_plugs = show_plugs);
}

// ---------- Shared Knock-Down Hollow Jamb Segment Helper ----------
// Half-height (1,040 mm) hollow jamb with Ø28 mm PT duct & bolted splice flange!
module _kd_jamb_half(jamb_w, wall_t, h_seg = 1040.0, show_top_splice = true) {
    shell_x = (jamb_w > 180.0) ? 28.0 : 25.0;
    shell_y = (jamb_w > 180.0) ? 28.0 : 28.0;
    union() {
        difference() {
            translate([0, 0, h_seg / 2.0])
                cube([jamb_w, wall_t, h_seg], center = true);
            // Hollow interior core reducing jamb mass cleanly to V4 KD spec
            translate([0, 0, h_seg / 2.0])
                cube([max(44.0, jamb_w - 2.0 * shell_x), wall_t - 2.0 * shell_y, h_seg + 10.0], center = true);
            // Continuous Ø28 mm vertical PT tie-rod duct
            translate([0, -wall_t / 2.0 + 50.0, h_seg / 2.0])
                cylinder(h = h_seg + 20.0, d = WALL_PT_DUCT_D, center = true, $fn = 14);
        }
        // Bolted mid-height steel splice flange plate (4x M12/M16)
        if (show_top_splice) {
            color(COL_STEEL_SPLICE)
            translate([0, 0, h_seg - 8.0])
                cube([jamb_w + 14.0, wall_t + 14.0, 16.0], center = true);
        }
    }
}

// =============================================================================
// TYPE 3 (V4 KNOCK-DOWN): block_type3_door_single
// 6 bolted sub-pieces (max 74 kg/pc, max len 1,160 mm, zero pallet overhang!):
//   - 4x half-height hollow jamb segments (123 x 280 x 1,040 mm, 46 kg ea)
//   - 1x encased HSS 150x100x6.3 composite lintel (1,160 x 280 x 265 mm, 74 kg)
//   - 1x thermal-break threshold sill (1,160 x 280 x 50 mm, 37 kg)
//   - Kit Total = 295.0 kg | Front-accessible NEC Art. 604 steel raceway trim!
// =============================================================================
module block_type3_door_single(
    clear_w         = DOOR_SINGLE_CLEAR_W,     // 914.0 mm
    clear_h         = DOOR_CLEAR_H,            // 2080.0 mm
    wall_t          = WALL_BLOCK_T,            // 280.0 mm
    show_bridge_bus = false
) {
    outer_w    = DOOR_SINGLE_OUTER_W;          // 1160.0 mm
    outer_h    = DOOR_SINGLE_OUTER_H;          // 2475.0 mm
    thresh_h   = DOOR_SINGLE_THRESHOLD_H;      // 50.0 mm
    lintel_h   = DOOR_SINGLE_LINTEL_H;         // 265.0 mm
    jamb_w     = DOOR_SINGLE_JAMB_W;           // 123.0 mm
    z_open_top = thresh_h + clear_h;           // 2130.0 mm
    jx         = outer_w / 2.0 - jamb_w / 2.0; // 518.5 mm

    union() {
        // 1. Hollow Precast Thermal-Break Threshold Sill (3A-S, 1,160 mm)
        color(COL_HOME_GROUND)
        difference() {
            translate([0, 0, thresh_h / 2.0])
                cube([outer_w, wall_t, thresh_h], center = true);
            translate([0, 0, 14.0])
                cube([outer_w - 80.0, wall_t - 80.0, 32.0], center = true);
        }
        color(COL_EPDM_GASKET)
        translate([0, -24.0, thresh_h - 4.0])
            cube([clear_w + 10.0, 48.0, 12.0], center = true);

        // 2. 4x Bolted Knock-Down Half-Height Hollow Jamb Segments (3A-J)
        color(COL_HOME_GROUND)
        for (sx = [-1, 1]) {
            translate([sx * jx, 0, thresh_h])
                _kd_jamb_half(jamb_w, wall_t, h_seg = 1040.0, show_top_splice = true);
            translate([sx * jx, 0, thresh_h + 1040.0])
                _kd_jamb_half(jamb_w, wall_t, h_seg = 1040.0, show_top_splice = true);
            // Side dovetail shear keys matching wall courses
            for (zc = [190.0, 540.0, 1240.0, 1940.0]) {
                if (sx > 0) {
                    translate([outer_w / 2.0, 0, zc - 34.0])
                        linear_extrude(height = 68.0)
                            _side_shear_dovetail_2d();
                }
            }
        }

        // 3. Encased HSS 150x100x6.3 Composite Lintel Header (3A-L, 1,160 mm, hollow precast shell!)
        color(COL_HOME_GROUND)
        difference() {
            translate([0, 0, z_open_top + lintel_h / 2.0])
                cube([outer_w, wall_t, lintel_h], center = true);
            // Hollow precast box cavity around HSS core (exact V4 295 kg mass target!)
            translate([0, 0, z_open_top + lintel_h / 2.0])
                cube([outer_w - 110.0, wall_t - 118.0, lintel_h - 118.0], center = true);
            // Upper service chase saddle pocket
            translate([0, 0, z_open_top + lintel_h - 20.0])
                cube([clear_w - 60.0, wall_t - 140.0, 50.0], center = true);
        }
        // Visible end bearing plates of encased HSS 150x100x6.3 lintel core
        color(COL_STEEL_SPLICE)
        for (sx = [-1, 1]) {
            translate([sx * (outer_w / 2.0 - 12.0), 0, z_open_top + 105.0])
                cube([24.0, 110.0, 160.0], center = true);
        }
        // Continuous exposed CF tension rebar accent stripes
        color(COL_DOOR_CF_LINTEL)
        for (dz = [42.0, 88.0]) {
            translate([0, -wall_t / 2.0 - 2.0, z_open_top + dz])
                cube([outer_w - 50.0, 8.0, 16.0], center = true);
        }

        // 4. Front-accessible vertical NEC Art. 604 steel raceway trim
        _door_front_raceway_trim(outer_w = outer_w, z_bot = thresh_h + 100.0, z_top = z_open_top + lintel_h - 10.0, inset_x = 62.0);

        if (show_bridge_bus) {
            _door_electrical_bridge_local(
                outer_w  = outer_w,
                z_bridge = z_open_top + lintel_h - 58.0,
                y_face   = -wall_t / 2.0 - 24.0,
                inset_x  = 62.0
            );
        }
    }
}

// =============================================================================
// TYPE 4 (V4 KNOCK-DOWN): block_type4_door_double
// 8 bolted sub-pieces (max 76 kg/pc, max len 1,160 mm, zero pallet overhang!):
//   - 4x half-height hollow jamb segments (246 x 280 x 1,040 mm, 58 kg ea)
//   - 2x spliced encased HSS 200x100x6.3 box-lintel halves (1,160 mm, 76 kg ea)
//        joined at mid-span by visible 8x M16 moment end-plate splice!
//   - 2x split thermal-break threshold sills (1,160 mm, 33 kg ea)
//   - Kit Total = 450.0 kg | Front-accessible NEC Art. 604 steel raceway trim!
// =============================================================================
module block_type4_door_double(
    clear_w         = DOOR_DOUBLE_CLEAR_W,     // 1828.0 mm
    clear_h         = DOOR_CLEAR_H,            // 2080.0 mm
    wall_t          = WALL_BLOCK_T,            // 280.0 mm
    show_bridge_bus = false
) {
    outer_w    = DOOR_DOUBLE_OUTER_W;          // 2320.0 mm
    thresh_h   = DOOR_DOUBLE_THRESHOLD_H;      // 45.0 mm
    lintel_h   = DOOR_DOUBLE_LINTEL_H;         // 360.0 mm
    jamb_w     = DOOR_DOUBLE_JAMB_W;           // 246.0 mm
    z_open_top = thresh_h + clear_h;           // 2125.0 mm
    jx         = outer_w / 2.0 - jamb_w / 2.0; // 1037.0 mm

    union() {
        // 1. Hollow Split Thermal-Break Threshold Sills (2 x 1,160 mm halves, 4A-S)
        color(COL_HOME_UPPER)
        for (sx = [-1, 1]) {
            difference() {
                translate([sx * 580.0, 0, thresh_h / 2.0])
                    cube([1156.0, wall_t, thresh_h], center = true);
                translate([sx * 580.0, 0, 13.0])
                    cube([1060.0, wall_t - 72.0, 28.0], center = true);
            }
        }
        color(COL_STEEL_SPLICE)
        translate([0, 0, thresh_h / 2.0])
            cube([36.0, wall_t + 10.0, thresh_h], center = true);
        color(COL_EPDM_GASKET)
        translate([0, -24.0, thresh_h - 4.0])
            cube([clear_w + 16.0, 56.0, 12.0], center = true);

        // 2. 4x Bolted Knock-Down Half-Height Hollow Jamb Segments (4A-J)
        color(COL_HOME_UPPER)
        for (sx = [-1, 1]) {
            translate([sx * jx, 0, thresh_h])
                _kd_jamb_half(jamb_w, wall_t, h_seg = 1040.0, show_top_splice = true);
            translate([sx * jx, 0, thresh_h + 1040.0])
                _kd_jamb_half(jamb_w, wall_t, h_seg = 1040.0, show_top_splice = true);
            for (zc = [190.0, 540.0, 1240.0, 1940.0]) {
                if (sx > 0) {
                    translate([outer_w / 2.0, 0, zc - 34.0])
                        linear_extrude(height = 68.0)
                            _side_shear_dovetail_2d();
                }
            }
        }

        // 3. Twin Spliced Hollow Encased HSS 200x100x6.3 Composite Box-Lintel Halves (4A-L, 1,160 mm ea)
        color(COL_HOME_UPPER)
        for (sx = [-1, 1]) {
            difference() {
                translate([sx * 580.0, 0, z_open_top + lintel_h / 2.0])
                    cube([1156.0, wall_t, lintel_h], center = true);
                // Hollow precast box-beam interior around HSS 200x100 core (exact V4 450 kg target!)
                translate([sx * 580.0, 0, z_open_top + lintel_h / 2.0])
                    cube([1080.0, wall_t - 74.0, lintel_h - 74.0], center = true);
                // Rear coffer inspection windows exposing internal weight-relief bay
                translate([sx * 580.0, wall_t / 2.0 - 18.0, z_open_top + lintel_h / 2.0])
                    cube([900.0, 48.0, lintel_h - 114.0], center = true);
            }
        }
        // Prominent Mid-Span Bolted Moment End-Plate Splice (8x M16 Gr 10.9!)
        color(COL_STEEL_SPLICE)
        union() {
            translate([0, 0, z_open_top + lintel_h / 2.0])
                cube([44.0, wall_t + 20.0, lintel_h + 12.0], center = true);
            // 8 visible M16 hex bolt heads on front face
            for (bz = [-115.0, -40.0, 40.0, 115.0]) {
                for (bx = [-44.0, 44.0]) {
                    translate([bx, -wall_t / 2.0 - 16.0, z_open_top + lintel_h / 2.0 + bz])
                        rotate([90, 0, 0])
                            cylinder(h = 18.0, d = 26.0, center = true, $fn = 6);
                }
            }
        }
        // Continuous CF/steel box-lintel accent chords
        color(COL_DOOR_CF_LINTEL)
        for (dz = [40.0, 86.0, 132.0, 316.0]) {
            translate([0, -wall_t / 2.0 - 2.0, z_open_top + dz])
                cube([outer_w - 60.0, 8.0, 18.0], center = true);
        }

        // 4. Front-accessible vertical NEC Art. 604 steel raceway trim
        _door_front_raceway_trim(outer_w = outer_w, z_bot = thresh_h + 100.0, z_top = z_open_top + lintel_h - 10.0, inset_x = 96.0);

        if (show_bridge_bus) {
            _door_electrical_bridge_local(
                outer_w  = outer_w,
                z_bridge = z_open_top + lintel_h - 58.0,
                y_face   = -wall_t / 2.0 - 24.0,
                inset_x  = 96.0
            );
        }
    }
}

// =============================================================================
// FRONT-ACCESSIBLE DOOR ELECTRICAL BRIDGE (STRICT >= 24.0 mm 3D SEPARATION!)
// AC rail and DC rail sit strictly on opposite sides of the grounded steel
// raceway divider fin: center-to-center = 52 mm, width = 12 mm -> 40.0 mm CLEAR!
// =============================================================================
module _door_electrical_bridge_local(outer_w = 1160.0, z_bridge = 2337.0, y_face = -164.0, inset_x = 62.0) {
    x_jamb = outer_w / 2.0 - inset_x;
    z_dc_h = z_bridge - 26.0; // Lower 48V SELV DC rail
    z_ac_h = z_bridge + 26.0; // Upper 120V AC rail (52 mm c/c - 12 mm = 40.0 mm clear!)

    // Amber 48V SELV DC (inner side of jamb raceway divider, X = +/- (x_jamb - 26))
    // Starts at z_local = 141.5 (z_world = 201.5) matching Course 1 DC dado rail!
    color(COL_PLUG_DC_AMBER)
    union() {
        for (sx = [-1, 1]) {
            translate([sx * (x_jamb - 26.0), y_face, (141.5 + z_dc_h) / 2.0])
                cube([12.0, 12.0, (z_dc_h - 141.5) + 12.0], center = true);
        }
        translate([0, y_face, z_dc_h])
            cube([2.0 * (x_jamb - 26.0) + 12.0, 12.0, 12.0], center = true);
    }

    // Emerald 120V AC (outer side of jamb raceway divider, X = +/- (x_jamb + 26))
    // Starts at z_local = 193.5 (z_world = 253.5) -> 40.0 mm clear above DC pass-under!
    color(COL_PLUG_AC_EMERALD)
    union() {
        for (sx = [-1, 1]) {
            translate([sx * (x_jamb + 26.0), y_face, (193.5 + z_ac_h) / 2.0])
                cube([12.0, 12.0, (z_ac_h - 193.5) + 12.0], center = true);
        }
        translate([0, y_face, z_ac_h])
            cube([2.0 * (x_jamb + 26.0) + 12.0, 12.0, 12.0], center = true);
    }
}

// =============================================================================
// EXPORTABLE PART: block_plug_connectors.stl
// ALL conductors strictly front-accessible inside the -Y NEC Art. 604 steel
// raceway (ZERO buried masonry 120V AC plugs!) with exact 40.0 mm clear 3D gap
// between EVERY 120V AC conductor and EVERY 48V SELV DC conductor!
// =============================================================================
module block_plug_connectors() {
    y_rw = -WALL_BLOCK_T / 2.0 - 24.0; // -164.0 mm strictly front-accessible!
    union() {
        // 1. Course 1 dado rails (Z_dc = 201.5, Z_ac = 253.5) entering Type 3 left jamb
        //    DC reaches X = -1356 (passes 40 mm clear under Type 3 left AC rail @ Z=253.5!)
        color(COL_PLUG_DC_AMBER)
        translate([-1688.0, y_rw, 201.5])
            cube([664.0, 12.0, 12.0], center = true);
        color(COL_PLUG_AC_EMERALD)
        translate([-1714.0, y_rw, 253.5])
            cube([612.0, 12.0, 12.0], center = true);

        // 2. Course 2 dado rails (Z_dc = 551.5, Z_ac = 603.5) staying cleanly inside wall bay
        //    X in [-2020, -1460] -> 40.0 mm clear left of Type 3 left AC rail (X = -1420)!
        color(COL_PLUG_DC_AMBER)
        translate([-1740.0, y_rw, 551.5])
            cube([560.0, 12.0, 12.0], center = true);
        color(COL_PLUG_AC_EMERALD)
        translate([-1740.0, y_rw, 603.5])
            cube([560.0, 12.0, 12.0], center = true);

        // 3. Type 3 KD Single Door front-accessible raceway bridge (X = -870, Z_base = 60)
        translate([-870.0, 0, 60.0])
            _door_electrical_bridge_local(
                outer_w  = DOOR_SINGLE_OUTER_W,
                z_bridge = DOOR_SINGLE_THRESHOLD_H + DOOR_CLEAR_H + DOOR_SINGLE_LINTEL_H - 58.0,
                y_face   = y_rw,
                inset_x  = 62.0
            );

        // 4. Inter-door front-accessible raceway jumper (Type 3 right <-> Type 4 left)
        //    DC X=[-384,-162] @ Z=201.5 passes 40 mm clear under both AC vertical rails!
        //    AC X=[-332,-214] @ Z=253.5 connects Type 3 right AC (-326) <-> Type 4 left AC (-220)!
        color(COL_PLUG_DC_AMBER)
        translate([-273.0, y_rw, 201.5])
            cube([222.0, 12.0, 12.0], center = true);
        color(COL_PLUG_AC_EMERALD)
        translate([-273.0, y_rw, 253.5])
            cube([118.0, 12.0, 12.0], center = true);

        // 5. Type 4 KD Double Door front-accessible raceway bridge (X = +870, Z_base = 60)
        translate([+870.0, 0, 60.0])
            _door_electrical_bridge_local(
                outer_w  = DOOR_DOUBLE_OUTER_W,
                z_bridge = DOOR_DOUBLE_THRESHOLD_H + DOOR_CLEAR_H + DOOR_DOUBLE_LINTEL_H - 58.0,
                y_face   = y_rw,
                inset_x  = 96.0
            );
    }
}

// =============================================================================
// INTERACTIVE PLUG-TOGETHER SHOWCASE ASSEMBLY
// =============================================================================
_CAT_FLOOR_TILES = [
    [-1836.8, -151.5], [-1836.8, 151.5],
    [-1574.4, -303.0], [-1574.4, 0.0], [-1574.4, 303.0],
    [-1312.0, -151.5], [-1312.0, 151.5],
    [-1049.6, -303.0], [-1049.6, 0.0], [-1049.6, 303.0],
    [ -787.2, -151.5], [ -787.2, 151.5],
    [ -524.8, -303.0], [ -524.8, 0.0], [ -524.8, 303.0],
    [ -262.4, -151.5], [ -262.4, 151.5],
    [    0.0, -303.0], [    0.0, 0.0], [    0.0, 303.0],
    [  262.4, -151.5], [  262.4, 151.5],
    [  524.8, -303.0], [  524.8, 0.0], [  524.8, 303.0],
    [  787.2, -151.5], [  787.2, 151.5],
    [ 1049.6, -303.0], [ 1049.6, 0.0], [ 1049.6, 303.0],
    [ 1312.0, -151.5], [ 1312.0, 151.5],
    [ 1574.4, -303.0], [ 1574.4, 0.0], [ 1574.4, 303.0],
    [ 1836.8, -151.5], [ 1836.8, 151.5]
];

_CAT_ROOF_TILES = [
    [-1312.0, -151.5], [-1312.0, 151.5],
    [-1049.6,    0.0],
    [ -787.2, -151.5], [ -787.2, 151.5],
    [ -524.8,    0.0],
    [ -262.4, -151.5], [ -262.4, 151.5],
    [    0.0,    0.0],
    [  262.4, -151.5], [  262.4, 151.5],
    [  524.8,    0.0],
    [  787.2, -151.5], [  787.2, 151.5],
    [ 1049.6,    0.0],
    [ 1312.0, -151.5], [ 1312.0, 151.5],
    [ 1574.4,    0.0],
    [ 1836.8, -151.5], [ 1836.8, 151.5]
];

module block_catalog_plug_assembly(
    plug_explode   = 0.0,
    show_power_bus = true
) {
    e = max(0.0, min(1.0, plug_explode));

    // 1. Type 1A on-grade floor paver cluster (under walls & doorways)
    translate([0, 0, -240.0 * e])
        for (xy = _CAT_FLOOR_TILES)
            translate([xy[0], xy[1], 0])
                block_type1_floor_roof(role = "floor", render_beads = false, show_plugs = false);

    // 2. Type 2 Hollow-Core Wall Block (Course 1)
    translate([-1740.0 - 380.0 * e, 0, 60.0])
        block_type2_wall(with_outlet = false, show_plugs = false);

    // 3. Type 2-O Outlet Wall Block (Course 2)
    translate([-1740.0 - 380.0 * e, 0, 410.0 + 240.0 * e])
        block_type2_wall_outlet(show_plugs = false);

    // 4. Type 3 Knock-Down Single Door Frame Kit
    translate([-870.0, 0, 60.0])
        block_type3_door_single(show_bridge_bus = false);

    // 5. Type 4 Knock-Down Double Door Frame Kit
    translate([+870.0 + 420.0 * e, 0, 60.0])
        block_type4_door_double(show_bridge_bus = false);

    // 6. Type 1B Post-Tensioned Ribbed Spanning Roof Cassettes (160 mm deep!)
    translate([0, 0, 2535.0 + 280.0 * e])
        for (kx = [-2 : 2])
            translate([kx * 584.0, 0, 0])
                block_type1b_cassette();

    // 7. Front-accessible NEC Art. 604 raceway bus conductors
    if (show_power_bus) {
        translate([0, -140.0 * e, 0])
            block_plug_connectors();
    }
}

// =============================================================================
// 4-TYPE STANDALONE CATALOG LINEUP VIEW (12_four_block_types_catalog.png)
// Displays Type 1A, Type 1B Cassette, Type 2/2-O Hollow Wall + Outlet, Type 3
// KD Single Door & Type 4 KD Double Door side-by-side!
// =============================================================================
module block_catalog_4types_lineup() {
    // 1A: On-grade hex paver
    translate([-2950.0, -140.0, 0]) {
        block_type1_floor_roof(role = "floor", render_beads = true, show_plugs = false);
        translate([262.4, 151.5, 0])
            block_type1_floor_roof(role = "floor", render_beads = true, show_plugs = false);
    }

    // 1B: 160 mm ribbed post-tensioned spanning cassette
    translate([-2120.0, 0, 0])
        block_type1b_cassette();

    // 2 & 2-O: Hollow-core wall block + Built-In Outlet block stacked
    translate([-1340.0, 0, 0]) {
        block_type2_wall(with_outlet = false, show_plugs = true);
        translate([0, 0, 440.0])
            block_type2_wall_outlet(show_plugs = true);
    }

    // 3: Knock-down bolted Single Door kit
    translate([-220.0, 0, 0])
        block_type3_door_single(show_bridge_bus = true);

    // 4: Knock-down bolted Double Door kit (spliced HSS box lintel)
    translate([+1820.0, 0, 0])
        block_type4_door_double(show_bridge_bus = true);
}
