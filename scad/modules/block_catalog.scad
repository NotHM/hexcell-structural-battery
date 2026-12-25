// =============================================================================
// modules/block_catalog.scad — V3 Standardized 4-Type Structural Battery Block
// Catalog, Built-In Household Outlet Wall Block & Plug-Together Showcase
//
// All 4 standardized factory-printed structural battery building block types:
//   - Type 1 (`block_type1_floor_roof`): Horizontal hexagonal Floor & Roof Deck
//       block (300 x 60 mm), underside 4.5 mm heating/cooling plenums, flush
//       quarter-turn plumber diverter, EPDM perimeter seal, top vertical LEGO
//       alignment bosses, blind-mate 48V DC + 120V AC feed plugs.
//   - Type 2 (`block_type2_wall`) & Built-In Outlet Wall Block
//       (`block_type2_wall_outlet`): 580 x 280 x 350 mm vertical-stacking wall
//       module with top/bottom LEGO alignment bosses/sockets, side dovetail
//       shear keys, internal cooling riser, and dual isolated blind-mate plugs
//       (48V SELV DC + double-insulated 120V AC separated by >= 12 mm!).
//       Outlet block embeds recessed NEMA dual-gang box (114 x 114 x 72 mm)
//       with 120V 15A duplex receptacle + dual 100W USB-C PD DC ports!
//   - Type 3 (`block_type3_door_single`): 914 x 2,080 mm clear (1,160 x 2,475
//       outer, 280 mm thick) single door frame with continuous-CF tension
//       lintel (265 mm), weather/thermal door-stop rebate, side dovetail keys,
//       and jamb-lintel-jamb 48V DC + 120V AC jumper bridge!
//   - Type 4 (`block_type4_door_double`): 1,828 x 2,080 mm clear (2,320 x 2,475
//       outer, 280 mm thick) wide-span double door frame with deepened CF box-
//       beam lintel (360 mm > 265 mm), twin jamb electrical bridges, and sealed
//       low-profile threshold!
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>
use <interlock_busbar.scad>

// ---------- Shared Plug-Together Mechanical & Electrical Interface Helpers ----------

// Side dovetail shear tongue (protrudes along +X from x = 0 to x = WALL_KEY_DEPTH)
module _side_shear_dovetail_2d(depth = WALL_KEY_DEPTH, root_w = WALL_KEY_ROOT_W, tip_w = WALL_KEY_TIP_W, clear = 0.0) {
    r = root_w / 2.0 - clear;
    t = tip_w / 2.0 - clear;
    d = depth - clear;
    polygon(points = [
        [-6.0, -r],
        [ 4.0, -r],
        [ d,   -t],
        [ d,    t],
        [ 4.0,  r],
        [-6.0,  r]
    ]);
}

// Matching side dovetail socket cutout (enters inward along +X from x = -2 into x = +depth)
module _side_shear_socket_2d(depth = WALL_KEY_DEPTH, root_w = WALL_KEY_ROOT_W, tip_w = WALL_KEY_TIP_W, clear = 0.8) {
    r = root_w / 2.0 + clear;
    t = tip_w / 2.0 + clear;
    d = depth + clear;
    polygon(points = [
        [-3.0, -r],
        [ 4.0, -r],
        [ d,   -t],
        [ d,    t],
        [ 4.0,  r],
        [-3.0,  r]
    ]);
}

// Vertical LEGO alignment bosses on top of wall/door blocks (centered in Y = 0)
module _lego_vertical_bosses(xs = [-150.0, 150.0], z_top = WALL_BLOCK_H, boss_d = WALL_LEGO_BOSS_D, boss_h = WALL_LEGO_BOSS_H) {
    for (bx = xs) {
        translate([bx, 0, z_top - 2.0])
            cylinder(h = boss_h + 2.0, d1 = boss_d, d2 = boss_d - 10.0, $fn = 20);
    }
}

// Matching underside vertical LEGO alignment sockets (cut upward from Z = 0)
module _lego_vertical_sockets_cutout(xs = [-150.0, 150.0], boss_d = WALL_LEGO_BOSS_D, boss_h = WALL_LEGO_BOSS_H) {
    for (bx = xs) {
        translate([bx, 0, -1.0])
            cylinder(h = boss_h + 4.0, d1 = boss_d + 4.0, d2 = boss_d - 4.0, $fn = 20);
    }
}

// Color-coded Blind-Mate Dual Electrical Plug Hardware (48V SELV DC + Isolated 120V AC)
// Local origin at mating joint center; +X = plug insertion axis, +Z = vertical separation.
module _blind_mate_power_plug(z_mid = 175.0, is_vertical = false, length = 64.0) {
    if (is_vertical) {
        // Vertical floor-to-wall or course-to-course blind-mate stab plug pair
        // Separated along X by 108 mm (>> 12 mm minimum dielectric clearance!)
        // Left: Amber 48V SELV DC dual blade stab
        color(COL_PLUG_DC_AMBER)
        translate([-54.0, 0, 0])
            union() {
                cube([34.0, 42.0, length], center = true);
                for (sy = [-9.0, 9.0])
                    translate([0, sy, 0])
                        cube([16.0, 6.0, length + 20.0], center = true);
            }
        // Right: Emerald double-insulated 120V AC Wieland-style 3-pin quick-connect
        color(COL_PLUG_AC_EMERALD)
        translate([+54.0, 0, 0])
            union() {
                cylinder(h = length, d = 36.0, center = true, $fn = 18);
                for (sy = [-8.0, 0.0, 8.0])
                    translate([0, sy, 0])
                        cylinder(h = length + 20.0, d = 5.2, center = true, $fn = 12);
            }
    } else {
        // Horizontal block-to-block / wall-to-door blind-mate dual bus plugs
        // Lower: 48V SELV DC structural battery dual blades (z_mid + PLUG_DC_Z_OFFSET)
        color(COL_PLUG_DC_AMBER)
        translate([0, 0, z_mid + PLUG_DC_Z_OFFSET])
            union() {
                cube([length, 46.0, 34.0], center = true);
                for (sy = [-11.0, 11.0])
                    translate([0, sy, 0])
                        cube([length + 22.0, 6.0, 18.0], center = true);
            }
        // Upper: Double-insulated 120V AC quick-connect sleeve + 3 pins (z_mid + PLUG_AC_Z_OFFSET)
        // Center-to-center vertical distance = 144 mm (> 100 mm clear dielectric concrete/polymer!)
        color(COL_PLUG_AC_EMERALD)
        translate([0, 0, z_mid + PLUG_AC_Z_OFFSET])
            union() {
                rotate([0, 90, 0])
                    cylinder(h = length, d = 38.0, center = true, $fn = 18);
                for (sy = [-9.0, 0.0, 9.0])
                    translate([0, sy, 0])
                        rotate([0, 90, 0])
                            cylinder(h = length + 22.0, d = 5.4, center = true, $fn = 12);
            }
    }
}

// =============================================================================
// TYPE 1: block_type1_floor_roof — Horizontal Hexagonal Floor & Roof Deck Block
// Canonical 300 x 60 mm flat-top hex slab sitting flat on Z = 0, top bosses
// Z = 61.8 mm, 4.5 mm underside heating/cooling plenums, flush quarter-turn
// brass plumber diverter, EPDM seal groove/ring, blind-mate DC/AC feed ports.
// =============================================================================
module block_type1_floor_roof(
    role         = "floor",   // "floor" | "roof"
    render_beads = true,
    show_plugs   = false
) {
    flat_w = TILE_FLAT_TO_FLAT; // 300.0 mm
    tile_h = TILE_HEIGHT;       // 60.0 mm
    z_bev  = tile_h - TILE_TOP_BEVEL;
    r_boss = LEGO_BOSS_RADIUS;

    union() {
        // 1. Monolithic watertight 3DCP concrete + CF Floor/Roof Deck Hex Block
        color(role == "roof" ? COL_HOME_UPPER : COL_CONCRETE_WALL)
        difference() {
            union() {
                // Lower straight chamfered hex deck body (Z = 0 .. 57 mm)
                linear_extrude(height = z_bev)
                    hex_2d(flat_w, TILE_CORNER_CHAMFER);

                // Top 45-deg drainage rim bevel (Z = 57 .. 60 mm)
                hull() {
                    translate([0, 0, z_bev - 0.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w, TILE_CORNER_CHAMFER);
                    translate([0, 0, tile_h - 0.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w - 2.0 * TILE_TOP_BEVEL, max(2.0, TILE_CORNER_CHAMFER - 1.5));
                }

                // Subtle 3DCP horizontal layer bead ribs on outer perimeter (Z = 10 .. 48 mm)
                if (render_beads) {
                    for (k = [0 : 6]) {
                        zb = BASE_BARRIER_T + k * LAYER_HEIGHT + 0.6;
                        translate([0, 0, zb])
                            linear_extrude(height = LAYER_HEIGHT - 1.4)
                                hex_ring_2d(flat_w + 1.4, flat_w - 6.0, TILE_CORNER_CHAMFER, TILE_CORNER_CHAMFER);
                    }
                }

                // Positive faces [0, 2, 4] poka-yoke twin dovetail shear tongues
                tile_shear_tongues_3d(
                    flat_w       = flat_w,
                    z0           = 2.0,
                    z1           = z_bev,
                    bevel_top    = true,
                    bead_texture = false
                );

                // 6 proud top vertical LEGO alignment bosses for landing walls (Z_max = 61.8 mm)
                tile_vertical_lego_bosses_3d(flat_w = flat_w, tile_h = tile_h);
            }

            // Negative faces [1, 3, 5] mating dovetail shear sockets
            tile_shear_sockets_cutout_3d(flat_w = flat_w, z0 = -1.0, z1 = tile_h + 1.0);

            // 6 underside chamfered vertical LEGO sockets
            tile_vertical_lego_sockets_cutout_3d(flat_w = flat_w);

            // 6 corner pry-bar swap notches
            tile_pry_notches_cutout_3d(flat_w = flat_w);

            // Underside 4.5 mm heating/cooling plenum channels
            translate([0, 0, -0.3])
                linear_extrude(height = UNDERFLOOR_DUCT_H + 0.3) {
                    union() {
                        hex_ring_2d(flat_w - 54.0, flat_w - 76.0, 4.0, 3.0);
                        hex_ring_2d(flat_w - 132.0, flat_w - 152.0, 3.0, 2.0);
                        for (k = [0 : 5]) {
                            rotate([0, 0, k * 60.0])
                                translate([flat_w * 0.28, 0])
                                    square([flat_w * 0.56, UNDERFLOOR_DUCT_W], center = true);
                        }
                    }
                }

            // 3 vertical through-block cooling risers [0, 120, 240 deg]
            tile_block_cooling_risers_cutout_3d(flat_w = flat_w, z0 = -1.0, z1 = tile_h + 3.0);

            // Top architectural traction & rainwater drainage grooves + diverter pocket
            translate([0, 0, tile_h - 1.4])
                linear_extrude(height = 2.0) {
                    hex_ring_2d(flat_w - 46.0, flat_w - 52.0, 4.0, 3.5);
                    hex_ring_2d(flat_w - 108.0, flat_w - 114.0, 3.0, 2.5);
                }

            // Central plumber diverter chamber recess (seated flush inside wear cap)
            translate([0, 0, DIVERTER_CHAMBER_Z0])
                cylinder(h = (tile_h - DIVERTER_CHAMBER_Z0) + 1.5, d = DIVERTER_CHAMBER_D, $fn = 28);

            // Perimeter EPDM seal groove (upper & lower bands)
            for (zg = [GASKET_LOWER_Z, GASKET_UPPER_Z]) {
                translate([0, 0, zg - GASKET_GROOVE_W / 2.0])
                    linear_extrude(height = GASKET_GROOVE_W)
                        hex_ring_2d(flat_w + 3.0, flat_w - 2.0 * GASKET_GROOVE_D, TILE_CORNER_CHAMFER, TILE_CORNER_CHAMFER);
            }

            // Dual recessed blind-mate 48V DC & 120V AC vertical/edge feed plug sockets
            for (fi = [0 : 5]) {
                on_hex_face(flat_w, fi) {
                    translate([-5.0, 0, BUSBAR_CENTER_Z])
                        cube([12.0, BUSBAR_RECESS_W, BUSBAR_RECESS_H], center = true);
                }
            }
        }

        // 2. Seated EPDM perimeter compression seal rings (trimmed cleanly at sockets & busbar pockets!)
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
                on_hex_face(flat_w, fi) {
                    translate([-5.0, 0, BUSBAR_CENTER_Z])
                        cube([14.0, BUSBAR_RECESS_W + 2.0, BUSBAR_RECESS_H + 2.0], center = true);
                }
            }
        }

        // 3. Flush Quarter-Turn Brass Plumber Airflow Diverter anchored solidly into chamber floor!
        color(COL_DIVERTER_BRASS)
        difference() {
            union() {
                // Anchored shaft extending 2 mm into concrete chamber floor -> watertight union!
                translate([0, 0, DIVERTER_CHAMBER_Z0 - 2.0])
                    cylinder(h = (tile_h - DIVERTER_CHAMBER_Z0) + 2.2, d = 16.0, $fn = 24);
                // Flush top plumber cap plate + directional flow arrow
                translate([0, 0, tile_h - 3.0])
                    cylinder(h = 3.2, d = DIVERTER_BODY_D - 1.6, $fn = 28);
                translate([0, 0, tile_h - 0.1])
                    linear_extrude(height = 1.1)
                        polygon(points = [
                            [-10.0, -2.4], [8.5, -2.4], [8.5, -5.2],
                            [16.5, 0.0], [8.5, 5.2], [8.5, 2.4], [-10.0, 2.4]
                        ]);
            }
            // Standard 12 mm hex plumber wrench recess
            translate([0, 0, tile_h - 3.0])
                cylinder(h = 4.6, d = 12.2, $fn = 6);
        }

        // Optional visible blind-mate vertical power feed plugs for catalog showcase preview
        if (show_plugs) {
            translate([0, 0, tile_h + 12.0])
                _blind_mate_power_plug(is_vertical = true, length = 26.0);
        }
    }
}

// =============================================================================
// TYPE 2: block_type2_wall & Specialized Built-In Outlet Wall Block
// Exact 580 x 280 x 350 mm vertical-stacking structural battery wall block:
//   - Top/bottom vertical LEGO alignment bosses & sockets
//   - +X side dovetail shear keys, -X side matching dovetail shear sockets
//   - Internal through-block vertical cooling risers
//   - Dual isolated blind-mate electrical chases:
//       * Lower: 48V SELV DC structural battery bus (Z = 103 mm)
//       * Upper: Double-insulated 120V AC quick-connect chase (Z = 247 mm)
//       * Separated by 144 mm center-to-center (>> OUTLET_AC_DC_CLEARANCE_MM = 24 mm!)
// =============================================================================
module block_type2_wall(
    width       = WALL_BLOCK_W,
    height      = WALL_BLOCK_H,
    thick       = WALL_BLOCK_T,
    with_outlet = false,
    show_plugs  = false
) {
    z_mid     = height / 2.0;                   // 175.0 mm
    z_dc      = z_mid + PLUG_DC_Z_OFFSET;       // 103.0 mm (48V SELV DC)
    z_ac      = z_mid + PLUG_AC_Z_OFFSET;       // 247.0 mm (Isolated 120V AC)
    boss_xs   = [-width * 0.28, width * 0.28];  // [-162.4, +162.4] mm

    union() {
        color(with_outlet ? COL_HOME_GROUND : COL_CONCRETE_WALL)
        difference() {
            union() {
                // 1. Main 580 x 280 x 350 mm structural battery wall concrete block
                translate([0, 0, height / 2.0])
                    cube([width, thick, height], center = true);

                // 2. Twin side dovetail shear tongues on +X mating face
                for (sz = [height * 0.28, height * 0.72]) {
                    translate([width / 2.0, 0, sz - 42.0])
                        linear_extrude(height = 84.0)
                            _side_shear_dovetail_2d();
                }

                // 3. Top vertical LEGO alignment bosses (Z = 350 .. 366 mm)
                _lego_vertical_bosses(xs = boss_xs, z_top = height);
            }

            // 4. Matching side dovetail shear sockets on -X mating face
            for (sz = [height * 0.28, height * 0.72]) {
                translate([-width / 2.0, 0, sz - 44.0])
                    linear_extrude(height = 88.0)
                        _side_shear_socket_2d();
            }

            // 5. Underside vertical LEGO alignment sockets (mating to lower course / floor bosses)
            _lego_vertical_sockets_cutout(xs = boss_xs);

            // 6. Authentic 3DCP horizontal course reveal shadow grooves on front & rear faces
            for (zc = [height * 0.25, height * 0.50, height * 0.75]) {
                for (sy = [-1, 1]) {
                    translate([0, sy * (thick / 2.0), zc])
                        cube([width + 4.0, 8.0, 6.0], center = true);
                }
            }

            // 7. Twin vertical through-block cooling air risers (Ø34 mm inside solid piers)
            for (bx = boss_xs) {
                translate([bx, 48.0, height / 2.0])
                    cylinder(h = height + 40.0, d = 34.0, center = true, $fn = 16);
            }

            // 8. Recessed Dual Isolated Blind-Mate Electrical Bus Chases & End Pockets
            //    Lower 48V SELV DC channel (Z = 103 mm) & Upper 120V AC channel (Z = 247 mm)
            //    Physical dielectric concrete wall separating them = 144 - 44 = 100 mm (>> 12 mm!)
            translate([0, 12.0, z_dc])
                cube([width + 6.0, 44.0, 36.0], center = true);
            translate([0, 12.0, z_ac])
                rotate([0, 90, 0])
                    cylinder(h = width + 6.0, d = 40.0, center = true, $fn = 18);

            // Vertical floor-to-course blind-mate feed bores on underside/top (isolated by 108 mm X!)
            translate([-54.0, 12.0, z_dc / 2.0])
                cube([30.0, 36.0, z_dc + 6.0], center = true);
            translate([+54.0, 12.0, (height + z_ac) / 2.0])
                cylinder(h = (height - z_ac) + 8.0, d = 34.0, center = true, $fn = 16);

            // 9. Specialized Built-In Household Outlet Dual-Gang Recessed Pocket on interior face (-Y)
            if (with_outlet) {
                // Recessed 114 x 114 x 72 mm NEMA dual-gang electrical box pocket
                translate([0, -thick / 2.0 + OUTLET_BOX_D / 2.0 - 1.0, z_mid])
                    cube([OUTLET_BOX_W + 4.0, OUTLET_BOX_D + 2.0, OUTLET_BOX_H + 4.0], center = true);

                // Isolated vertical tap channels linking rear chases into left (AC) & right (DC) gangs
                // Strictly separated horizontally by 52 mm >> OUTLET_AC_DC_CLEARANCE_MM (24 mm)!
                translate([-28.0, -thick / 2.0 + OUTLET_BOX_D + 26.0, (z_mid + z_ac) / 2.0])
                    cylinder(h = (z_ac - z_mid) + 18.0, d = 24.0, center = true, $fn = 14);
                translate([+28.0, -thick / 2.0 + OUTLET_BOX_D + 26.0, (z_mid + z_dc) / 2.0])
                    cube([22.0, 22.0, (z_mid - z_dc) + 18.0], center = true);
            }
        }

        // 10. Built-In Household Outlet Hardware Assembly (120V Duplex AC + Dual 100W USB-C PD DC!)
        if (with_outlet) {
            y_face = -thick / 2.0; // Interior face (-140 mm)

            // (a) Molded FR-polycarbonate dual-gang recessed box + internal dielectric AC/DC divider wall!
            color(COL_ISOLATION_RING)
            difference() {
                translate([0, y_face + OUTLET_BOX_D / 2.0 + 1.0, z_mid])
                    cube([OUTLET_BOX_W + 6.0, OUTLET_BOX_D + 2.0, OUTLET_BOX_H + 6.0], center = true);
                // Left 120V AC chamber
                translate([-28.0, y_face + OUTLET_BOX_D / 2.0 - 4.0, z_mid])
                    cube([42.0, OUTLET_BOX_D - 4.0, OUTLET_BOX_H - 12.0], center = true);
                // Right 48V->USB-C PD DC chamber (separated by >= 14 mm center dielectric barrier!)
                translate([+28.0, y_face + OUTLET_BOX_D / 2.0 - 4.0, z_mid])
                    cube([42.0, OUTLET_BOX_D - 4.0, OUTLET_BOX_H - 12.0], center = true);
            }

            // (b) Removable beveled NEMA dual-gang wall faceplate + 120V Duplex + Dual 100W USB-C PD!
            color(COL_OUTLET_FACEPLATE)
            difference() {
                union() {
                    // Main architectural trim faceplate seated flush against interior wall face
                    translate([0, y_face - 2.0, z_mid])
                        cube([OUTLET_BOX_W + 20.0, 10.0, OUTLET_BOX_H + 20.0], center = true);

                    // Left gang: Decora 120V 15A GFCI Duplex receptacle body protruding 2 mm proud
                    translate([-28.0, y_face - 6.0, z_mid])
                        cube([36.0, 8.0, 74.0], center = true);

                    // Right gang: Dual 100W USB-C PD DC module bezel protruding 2 mm proud
                    translate([+28.0, y_face - 6.0, z_mid])
                        cube([36.0, 8.0, 74.0], center = true);
                }

                // Realistic NEMA 5-15 Duplex 120V receptacle slots (upper & lower outlets)
                for (dz_out = [-19.0, +19.0]) {
                    // Neutral (left, taller) & Hot (right, shorter) blade slots
                    translate([-35.0, y_face - 9.0, z_mid + dz_out + 2.0])
                        cube([3.2, 10.0, 11.0], center = true);
                    translate([-21.0, y_face - 9.0, z_mid + dz_out + 2.0])
                        cube([3.2, 10.0, 8.5], center = true);
                    // U-ground hole centered below blade slots
                    translate([-28.0, y_face - 9.0, z_mid + dz_out - 8.5])
                        rotate([90, 0, 0])
                            cylinder(h = 10.0, d = 5.4, center = true, $fn = 12);
                }
                // Center GFCI TEST / RESET micro-recess
                translate([-28.0, y_face - 9.5, z_mid])
                    cube([14.0, 4.0, 6.0], center = true);

                // Dual 100W USB-C PD port slots on right gang
                for (dz_usb = [-15.0, +15.0]) {
                    translate([+28.0, y_face - 9.0, z_mid + dz_usb])
                        cube([13.0, 10.0, 5.0], center = true);
                }
            }

            // (c) Subtle color-coded AC (emerald) & DC USB-C (cyan) status LED lenses on faceplate!
            color(COL_PLUG_AC_EMERALD)
            translate([-28.0, y_face - 9.0, z_mid + 31.0])
                cube([8.0, 4.0, 3.6], center = true);
            color(COL_PLUG_DC_CYAN)
            translate([+28.0, y_face - 9.0, z_mid + 31.0])
                cube([8.0, 4.0, 3.6], center = true);
        }

        // Optional visible blind-mate power plugs for standalone preview
        if (show_plugs) {
            translate([width / 2.0 + 14.0, 12.0, 0])
                _blind_mate_power_plug(z_mid = z_mid, is_vertical = false, length = 36.0);
        }
    }
}

// Convenience wrapper for Specialized Built-In Household Outlet Wall Block
module block_type2_wall_outlet(
    width      = WALL_BLOCK_W,
    height     = WALL_BLOCK_H,
    thick      = WALL_BLOCK_T,
    show_plugs = false
) {
    block_type2_wall(
        width       = width,
        height      = height,
        thick       = thick,
        with_outlet = true,
        show_plugs  = show_plugs
    );
}

// =============================================================================
// TYPE 3: block_type3_door_single — Modular Single Door Frame Block Assembly
//   - Clear passage opening : 914 x 2,080 mm (36" x 82")
//   - Outer frame envelope  : 1,160 x 280 x 2,475 mm (2 x 580 mm wall modules!)
//   - Continuous-CF tension lintel: 265 mm deep (Z = 2120..2385) + 90 mm upper
//     service chase trough flanked by end jamb piers rising to Z = 2475 mm!
//   - Side dovetail keys/sockets + jamb-lintel-jamb 48V DC & 120V AC bridge!
// =============================================================================
module block_type3_door_single(
    clear_w         = DOOR_SINGLE_CLEAR_W,     // 914.0 mm
    clear_h         = DOOR_CLEAR_H,            // 2080.0 mm
    wall_t          = WALL_BLOCK_T,            // 280.0 mm
    show_bridge_bus = false
) {
    outer_w    = DOOR_SINGLE_OUTER_W;          // 1160.0 mm
    outer_h    = DOOR_SINGLE_OUTER_H;          // 2475.0 mm
    thresh_h   = DOOR_SINGLE_THRESHOLD_H;      // 40.0 mm
    lintel_h   = DOOR_SINGLE_LINTEL_H;         // 265.0 mm
    jamb_w     = (outer_w - clear_w) / 2.0;    // 123.0 mm
    z_open_top = thresh_h + clear_h;           // 2120.0 mm
    z_lint_top = z_open_top + lintel_h;        // 2385.0 mm (leaves 90 mm top utility trough!)

    union() {
        color(COL_HOME_GROUND)
        difference() {
            union() {
                // 1. Main outer portal monolith (1160 x 280 x 2475 mm)
                translate([0, 0, outer_h / 2.0])
                    cube([outer_w, wall_t, outer_h], center = true);

                // 2. +X side dovetail shear tongues (aligned exactly to 350 mm wall course sockets!)
                for (zc = [98.0, 252.0, 448.0, 602.0, 1148.0, 1848.0, 2248.0]) {
                    translate([outer_w / 2.0, 0, zc - 42.0])
                        linear_extrude(height = 84.0)
                            _side_shear_dovetail_2d();
                }

                // 3. Top vertical LEGO roof-deck alignment bosses on both jamb piers
                _lego_vertical_bosses(
                    xs    = [-(outer_w / 2.0 - jamb_w / 2.0), +(outer_w / 2.0 - jamb_w / 2.0)],
                    z_top = outer_h
                );
            }

            // 4. Exact 914 x 2,080 mm clear doorway passage cutout
            translate([0, 0, thresh_h + clear_h / 2.0])
                cube([clear_w, wall_t + 20.0, clear_h], center = true);

            // 5. Recessed top utility/plenum saddle trough above the 265 mm lintel (Z = 2385..2475)
            //    Leaves exact solid lintel height = DOOR_SINGLE_LINTEL_H (265 mm) at X = 0!
            translate([0, 0, (z_lint_top + outer_h) / 2.0 + 2.0])
                cube([clear_w - 20.0, wall_t + 20.0, (outer_h - z_lint_top) + 4.0], center = true);

            // 6. Architectural weather/thermal door-stop rebate step along jambs & header
            translate([0, -wall_t / 2.0 + 36.0, thresh_h + (clear_h + 24.0) / 2.0])
                cube([clear_w + 40.0, 74.0, clear_h + 24.0], center = true);

            // 7. -X side dovetail shear sockets (mating directly with wall & outlet blocks!)
            for (zc = [98.0, 252.0, 448.0, 602.0, 1148.0, 1848.0, 2248.0]) {
                translate([-outer_w / 2.0, 0, zc - 44.0])
                    linear_extrude(height = 88.0)
                        _side_shear_socket_2d();
            }

            // 8. Underside vertical LEGO floor-deck sockets
            _lego_vertical_sockets_cutout(xs = [-420.0, 0.0, 420.0]);

            // 9. Recessed front-face horizontal course lines on jambs (matches 350 mm wall courses!)
            for (c = [1 : 6]) {
                zc = c * WALL_BLOCK_H;
                for (sy = [-1, 1]) {
                    translate([0, sy * (wall_t / 2.0), zc])
                        cube([outer_w + 4.0, 8.0, 6.0], center = true);
                }
            }

            // 10. Recessed Jamb-Lintel-Jamb Electrical Jumper Chase (front inspection groove)
            for (sx = [-1, 1]) {
                // Vertical jamb raceway groove
                translate([sx * (outer_w / 2.0 - 52.0), -wall_t / 2.0 + 18.0, z_lint_top / 2.0 + 60.0])
                    cube([46.0, 40.0, z_lint_top - 100.0], center = true);
                // Side entry ports at Course 1 & Course 2 wall bus heights
                for (z_tap = [103.0, 247.0, 453.0, 597.0]) {
                    translate([sx * (outer_w / 2.0 - 20.0), 12.0, z_tap])
                        cube([48.0, 42.0, 36.0], center = true);
                }
            }
            // Horizontal lintel raceway slot bridging left jamb to right jamb
            translate([0, -wall_t / 2.0 + 18.0, z_open_top + lintel_h * 0.62])
                cube([outer_w - 84.0, 40.0, 64.0], center = true);
        }

        // 11. Continuous Carbon-Fiber Tension Lintel Rebar Chords embedded below raceway (3 ribs!)
        color(COL_DOOR_CF_LINTEL)
        for (dz = [34.0, 74.0, 114.0]) {
            translate([0, -wall_t / 2.0 + 10.0, z_open_top + dz])
                cube([outer_w - 60.0, 24.0, 16.0], center = true);
        }

        // 12. Thermal-break weather-sealed threshold wear strip at Z = 40 mm
        color(COL_EPDM_GASKET)
        translate([0, -18.0, thresh_h - 4.0])
            cube([clear_w + 10.0, 48.0, 12.0], center = true);

        // Optional visible jamb-lintel-jamb power bridge when previewed standalone
        if (show_bridge_bus) {
            _door_electrical_bridge_local(
                outer_w = outer_w,
                z_bridge = z_open_top + lintel_h * 0.64,
                y_face = -wall_t / 2.0 + 14.0
            );
        }
    }
}

// =============================================================================
// TYPE 4: block_type4_door_double — Modular Wide-Span Double Door Frame Assembly
//   - Clear wide-span opening: 1,828 x 2,080 mm (72" x 82")
//   - Outer frame envelope   : 2,320 x 280 x 2,475 mm (4 x 580 mm wall modules!)
//   - Deepened CF Box-Beam Lintel: 360 mm deep (Z = 2115..2475, > 265 mm single!)
//   - Twin jamb electrical jumper bridges + heavy CF tension ribs + sealed sill!
// =============================================================================
module block_type4_door_double(
    clear_w         = DOOR_DOUBLE_CLEAR_W,     // 1828.0 mm
    clear_h         = DOOR_CLEAR_H,            // 2080.0 mm
    wall_t          = WALL_BLOCK_T,            // 280.0 mm
    show_bridge_bus = false
) {
    outer_w    = DOOR_DOUBLE_OUTER_W;          // 2320.0 mm
    outer_h    = DOOR_DOUBLE_OUTER_H;          // 2475.0 mm
    thresh_h   = DOOR_DOUBLE_THRESHOLD_H;      // 35.0 mm
    lintel_h   = DOOR_DOUBLE_LINTEL_H;         // 360.0 mm (full depth Z = 2115..2475!)
    jamb_w     = (outer_w - clear_w) / 2.0;    // 246.0 mm
    z_open_top = thresh_h + clear_h;           // 2115.0 mm

    union() {
        color(COL_HOME_UPPER)
        difference() {
            union() {
                // 1. Main wide-span double door portal (2320 x 280 x 2475 mm)
                translate([0, 0, outer_h / 2.0])
                    cube([outer_w, wall_t, outer_h], center = true);

                // 2. +X side dovetail shear tongues (aligned exactly to 350 mm wall course intervals!)
                for (zc = [98.0, 252.0, 448.0, 602.0, 1148.0, 1848.0, 2248.0]) {
                    translate([outer_w / 2.0, 0, zc - 42.0])
                        linear_extrude(height = 84.0)
                            _side_shear_dovetail_2d();
                }

                // 3. Top vertical LEGO roof-deck alignment bosses along deep box-beam lintel
                _lego_vertical_bosses(
                    xs    = [-980.0, -490.0, 0.0, 490.0, 980.0],
                    z_top = outer_h
                );
            }

            // 4. Exact 1,828 x 2,080 mm wide-span clear double-door opening
            translate([0, 0, thresh_h + clear_h / 2.0])
                cube([clear_w, wall_t + 20.0, clear_h], center = true);

            // 5. Weather/thermal double-door stop rebate along both jambs & header
            translate([0, -wall_t / 2.0 + 38.0, thresh_h + (clear_h + 26.0) / 2.0])
                cube([clear_w + 48.0, 78.0, clear_h + 26.0], center = true);

            // 6. Structural box-beam weight-relief coffer pockets on rear face of deep 360 mm lintel
            for (cx = [-580.0, 0.0, 580.0]) {
                translate([cx, wall_t / 2.0 - 38.0, z_open_top + lintel_h / 2.0])
                    cube([420.0, 82.0, lintel_h - 140.0], center = true);
            }

            // 7. -X side dovetail shear sockets (mating flush with Single Door or Wall blocks!)
            for (zc = [98.0, 252.0, 448.0, 602.0, 1148.0, 1848.0, 2248.0]) {
                translate([-outer_w / 2.0, 0, zc - 44.0])
                    linear_extrude(height = 88.0)
                        _side_shear_socket_2d();
            }

            // 8. Underside vertical LEGO floor-deck sockets
            _lego_vertical_sockets_cutout(xs = [-980.0, -490.0, 0.0, 490.0, 980.0]);

            // 9. Horizontal course reveal grooves on jambs matching 350 mm wall courses
            for (c = [1 : 6]) {
                zc = c * WALL_BLOCK_H;
                for (sy = [-1, 1]) {
                    translate([0, sy * (wall_t / 2.0), zc])
                        cube([outer_w + 4.0, 8.0, 6.0], center = true);
                }
            }

            // 10. Twin Jamb & Deep Box-Beam Electrical Jumper Raceways (front inspection chase)
            for (sx = [-1, 1]) {
                translate([sx * (outer_w / 2.0 - 82.0), -wall_t / 2.0 + 18.0, (outer_h - 80.0) / 2.0 + 40.0])
                    cube([54.0, 42.0, outer_h - 140.0], center = true);
                for (z_tap = [103.0, 247.0, 453.0, 597.0]) {
                    translate([sx * (outer_w / 2.0 - 22.0), 12.0, z_tap])
                        cube([52.0, 42.0, 36.0], center = true);
                }
            }
            // Horizontal lintel power bridge trough across the full 2,320 mm box-beam header
            translate([0, -wall_t / 2.0 + 18.0, z_open_top + lintel_h * 0.68])
                cube([outer_w - 130.0, 42.0, 72.0], center = true);
        }

        // 11. Exposed Heavy Continuous Carbon-Fiber Box-Beam Tension Chords (5 structural ribs!)
        color(COL_DOOR_CF_LINTEL)
        for (dz = [34.0, 76.0, 118.0, 160.0, 322.0]) {
            translate([0, -wall_t / 2.0 + 10.0, z_open_top + dz])
                cube([outer_w - 80.0, 26.0, 18.0], center = true);
        }

        // 12. Low-profile thermal-break weather-sealed threshold strip
        color(COL_EPDM_GASKET)
        translate([0, -18.0, thresh_h - 4.0])
            cube([clear_w + 16.0, 56.0, 12.0], center = true);

        // Optional visible twin jamb-lintel-jamb power bridge
        if (show_bridge_bus) {
            _door_electrical_bridge_local(
                outer_w  = outer_w,
                z_bridge = z_open_top + lintel_h * 0.68,
                y_face   = -wall_t / 2.0 + 14.0
            );
        }
    }
}

// Helper: Door Jamb-Lintel-Jamb Dual Isolated Electrical Jumper Bridge (48V DC + 120V AC)
module _door_electrical_bridge_local(outer_w = 1160.0, z_bridge = 2300.0, y_face = -126.0, inset_x = 56.0) {
    x_jamb = outer_w / 2.0 - inset_x;
    z_dc_h = z_bridge - 22.0; // 48V SELV DC lower jumper rail
    z_ac_h = z_bridge + 22.0; // Isolated 120V AC upper jumper rail (44 mm center-to-center -> 28 mm clear!)

    // Amber 48V SELV DC Jamb-Lintel-Jamb Bus Bridge
    color(COL_PLUG_DC_AMBER)
    union() {
        for (sx = [-1, 1]) {
            translate([sx * (x_jamb - 11.0), y_face, (163.0 + z_dc_h) / 2.0])
                cube([14.0, 16.0, (z_dc_h - 163.0) + 14.0], center = true);
        }
        translate([0, y_face, z_dc_h])
            cube([2.0 * (x_jamb - 11.0) + 14.0, 16.0, 14.0], center = true);
    }

    // Emerald Double-Insulated 120V AC Jamb-Lintel-Jamb Quick-Connect Bridge
    color(COL_PLUG_AC_EMERALD)
    union() {
        for (sx = [-1, 1]) {
            translate([sx * (x_jamb + 11.0), y_face, (307.0 + z_ac_h) / 2.0])
                cube([14.0, 16.0, (z_ac_h - 307.0) + 14.0], center = true);
        }
        translate([0, y_face, z_ac_h])
            cube([2.0 * (x_jamb + 11.0) + 14.0, 16.0, 14.0], center = true);
    }
}

// =============================================================================
// EXPORTABLE PART: block_plug_connectors.stl
// Shared blind-mate 48V DC / 120V AC connectors, vertical floor/wall taps, and
// both Single & Double Door jamb-lintel-jamb jumper bridges in exact catalog
// assembly coordinates (matching config/tile_metrics.json["block_catalog_layout_mm"])!
// =============================================================================
module block_plug_connectors() {
    union() {
        // 1. Floor-to-Wall vertical blind-mate feed plugs under cat_wall_block (X = -1740, Z = 60)
        translate([-1740.0, 12.0, 60.0])
            _blind_mate_power_plug(is_vertical = true, length = 54.0);

        // 2. Wall-to-Outlet vertical inter-course blind-mate plugs (X = -1740, Z = 410)
        translate([-1740.0, 12.0, 410.0])
            _blind_mate_power_plug(is_vertical = true, length = 54.0);

        // 3. Horizontal internal busbars inside cat_wall_block & cat_outlet_block feeding toward Door 3
        //    (X = -1960 .. -1450 at Course 1 Z=60+103/247 & Course 2 Z=410+103/247)
        for (z_base = [60.0, 410.0]) {
            // 48V SELV DC busbar rail + right blind-mate plug at X = -1450
            color(COL_PLUG_DC_AMBER)
            translate([-1705.0, 12.0, z_base + 175.0 + PLUG_DC_Z_OFFSET])
                cube([530.0, 22.0, 18.0], center = true);
            // Isolated 120V AC conduit rail + right blind-mate plug at X = -1450
            color(COL_PLUG_AC_EMERALD)
            translate([-1705.0, 12.0, z_base + 175.0 + PLUG_AC_Z_OFFSET])
                rotate([0, 90, 0])
                    cylinder(h = 530.0, d = 22.0, center = true, $fn = 14);
            // Mating blind-mate connector block at X = -1450 (Wall/Outlet <-> Single Door!)
            translate([-1450.0, 12.0, z_base])
                _blind_mate_power_plug(z_mid = 175.0, is_vertical = false, length = 64.0);
        }

        // 4. Built-In Outlet Wall Block vertical feeder risers from dual busbars into NEMA box
        color(COL_PLUG_AC_EMERALD)
        translate([-1768.0, -48.0, 621.0])
            cube([16.0, 130.0, 74.0], center = true);
        color(COL_PLUG_DC_CYAN)
        translate([-1712.0, -48.0, 549.0])
            cube([16.0, 130.0, 74.0], center = true);

        // 5. Type 3 Single Door Jamb-Lintel-Jamb Dual Electrical Bridge (centered X = -870, Z_base = 60)
        translate([-870.0, 0, 60.0])
            _door_electrical_bridge_local(
                outer_w  = DOOR_SINGLE_OUTER_W,
                z_bridge = DOOR_SINGLE_THRESHOLD_H + DOOR_CLEAR_H + DOOR_SINGLE_LINTEL_H * 0.64,
                y_face   = -WALL_BLOCK_T / 2.0 + 14.0,
                inset_x  = 52.0
            );
        // Connecting short jumpers from Single Door side ports (Y=+12) forward to jamb raceway (Y=-126)
        for (sx = [-1, 1]) {
            xj = -870.0 + sx * (DOOR_SINGLE_OUTER_W / 2.0 - 52.0);
            color(COL_PLUG_DC_AMBER)
            translate([xj - sx * 11.0, -57.0, 60.0 + 175.0 + PLUG_DC_Z_OFFSET])
                cube([16.0, 152.0, 16.0], center = true);
            color(COL_PLUG_AC_EMERALD)
            translate([xj + sx * 11.0, -57.0, 60.0 + 175.0 + PLUG_AC_Z_OFFSET])
                cube([16.0, 152.0, 16.0], center = true);
        }

        // 6. Single Door <-> Double Door Horizontal Blind-Mate Connector Pair (X = -290)
        for (z_base = [60.0, 410.0]) {
            translate([-290.0, 12.0, z_base])
                _blind_mate_power_plug(z_mid = 175.0, is_vertical = false, length = 72.0);
        }

        // 7. Type 4 Double Door Twin-Jamb & Box-Lintel Dual Electrical Bridge (centered X = +870, Z_base = 60)
        translate([+870.0, 0, 60.0])
            _door_electrical_bridge_local(
                outer_w  = DOOR_DOUBLE_OUTER_W,
                z_bridge = DOOR_DOUBLE_THRESHOLD_H + DOOR_CLEAR_H + DOOR_DOUBLE_LINTEL_H * 0.68,
                y_face   = -WALL_BLOCK_T / 2.0 + 14.0,
                inset_x  = 82.0
            );
        for (sx = [-1, 1]) {
            xj = +870.0 + sx * (DOOR_DOUBLE_OUTER_W / 2.0 - 82.0);
            color(COL_PLUG_DC_AMBER)
            translate([xj - sx * 11.0, -57.0, 60.0 + 175.0 + PLUG_DC_Z_OFFSET])
                cube([16.0, 152.0, 16.0], center = true);
            color(COL_PLUG_AC_EMERALD)
            translate([xj + sx * 11.0, -57.0, 60.0 + 175.0 + PLUG_AC_Z_OFFSET])
                cube([16.0, 152.0, 16.0], center = true);
        }

        // 8. Top Roof-Deck Solar/Wind Blind-Mate Vertical Tap Plugs (X = +870, Z = 2535)
        translate([+870.0, 0, 2535.0])
            _blind_mate_power_plug(is_vertical = true, length = 60.0);
    }
}

// =============================================================================
// INTERACTIVE PLUG-TOGETHER SHOWCASE ASSEMBLY
//   plug_explode in [0.0 = snapped tightly together .. 1.0 = exploded joints]
//   Exact match to config/tile_metrics.json["block_catalog_layout_mm"]!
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

    // 1. Type 1 Floor Deck (tessellated hex slab under walls & doorways)
    translate([0, 0, -240.0 * e])
        for (xy = _CAT_FLOOR_TILES) {
            translate([xy[0], xy[1], 0])
                block_type1_floor_roof(role = "floor", render_beads = false, show_plugs = false);
        }

    // 2. Type 2 Structural Battery Wall Block (Course 1)
    translate([-1740.0 - 380.0 * e, 0, 60.0])
        block_type2_wall(with_outlet = false, show_plugs = false);

    // 3. Type 2-O Specialized Built-In Household Outlet Wall Block (Course 2, stacked!)
    translate([-1740.0 - 380.0 * e, 0, 410.0 + 240.0 * e])
        block_type2_wall_outlet(show_plugs = false);

    // 4. Type 3 Modular Single Door Frame Assembly (Center Anchor)
    translate([-870.0, 0, 60.0])
        block_type3_door_single(show_bridge_bus = false);

    // 5. Type 4 Modular Wide-Span Double Door Frame Assembly (Right Bay)
    translate([+870.0 + 420.0 * e, 0, 60.0])
        block_type4_door_double(show_bridge_bus = false);

    // 6. Type 1 Roof Deck (landing across top of Single & Double Door lintels)
    translate([0, 0, 2535.0 + 280.0 * e])
        for (xy = _CAT_ROOF_TILES) {
            translate([xy[0], xy[1], 0])
                block_type1_floor_roof(role = "roof", render_beads = false, show_plugs = false);
        }

    // 7. Shared Blind-Mate 48V DC & 120V AC Plug Connectors + Door Lintel Bridges
    if (show_power_bus) {
        translate([0, -140.0 * e, 0])
            block_plug_connectors();
    }
}

// =============================================================================
// 4-TYPE STANDALONE CATALOG LINEUP VIEW (for 12_four_block_types_catalog.png)
// Displays all 4 standardized block types + Built-In Outlet Block side-by-side!
// =============================================================================
module block_catalog_4types_lineup() {
    // 1. Type 1: Floor & Roof Deck Block (3-tile cluster so hex tessellation reads clearly!)
    translate([-2250.0, -180.0, 0]) {
        block_type1_floor_roof(role = "floor", render_beads = true, show_plugs = true);
        translate([262.4, 151.5, 0])
            block_type1_floor_roof(role = "floor", render_beads = true, show_plugs = false);
        translate([0, 303.0, 0])
            block_type1_floor_roof(role = "roof", render_beads = true, show_plugs = false);
    }

    // 2. Type 2: Structural Wall Block + Built-In Outlet Wall Block stacked & exploded slightly
    translate([-1380.0, 0, 0]) {
        block_type2_wall(with_outlet = false, show_plugs = true);
        translate([0, 0, 440.0])
            block_type2_wall_outlet(show_plugs = true);
    }

    // 3. Type 3: Single Door Frame Assembly (with visible lintel electrical jumper bridge!)
    translate([-250.0, 0, 0])
        block_type3_door_single(show_bridge_bus = true);

    // 4. Type 4: Wide-Span Double Door Frame Assembly (with deepened CF box-beam lintel!)
    translate([+1750.0, 0, 0])
        block_type4_door_double(show_bridge_bus = true);
}
