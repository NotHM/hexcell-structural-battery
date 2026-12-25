// =============================================================================
// modules/lego_home_3level.scad — 3-Level Stacked HexCell LEGO Home & Utility Core
// Full Architectural Scale (millimeters), Ground Plane at Z = 0:
//   - Basement     (Level -1): Z = -2700 ..    -5 mm  (Earth-sheltered bunker +
//       Superheated Carbon Thermal Battery Vault, High-Efficiency Pellet Burner,
//       Earth-Coupled Cooling Loop, Plumber-Accessible Directional Airflow Diverter)
//   - First Floor  (Level  0): Z =     0 .. +2695 mm  (Stacked LEGO structural
//       battery walls, underfloor air-plenum slab, 48V BMS bus, live Swap-Out Block!)
//   - Second Floor (Level +1): Z = +2700 .. +5400 mm  (Stacked upper story +
//       Rooftop 8.4 kW Solar PV Array + 2.5 kW Rooftop Wind Turbine to Z ~ 8020 mm)
//
// Exports 13 watertight per-material binary STLs + complete assembled STL!
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>

// ---------- Shared Architectural Cutaway Mask (Opens Front-South-East Faces 4 & 5) ----------
// Keeps Faces 0 (30), 1 (90), 2 (150), 3 (210) standing intact while opening Faces 4 (270)
// and left 2/3 of Face 5 (330) so Basement, First Floor & Second Floor interiors read clearly.
module _home_cutaway_wedge_2d(keep_swap_wing = false) {
    R = HOME_HEX_FLAT_W * 1.15;
    if (keep_swap_wing) {
        // Leaves a clean returning structural wing on the right end of Face 5 (u > 180 mm)
        // to house the First Floor Swap-Out Structural Block facing the camera!
        polygon(points = [
            [-280.0,  -420.0],
            [R * cos(-132), R * sin(-132)],
            [R * cos(-85) * 1.35, R * sin(-85) * 1.35],
            [R * cos(-36), R * sin(-36)],
            [1850.0, -2150.0]
        ]);
    } else {
        polygon(points = [
            [0.0, 0.0],
            [R * cos(-132), R * sin(-132)],
            [R * cos(-75) * 1.4, R * sin(-75) * 1.4],
            [R * cos(-18), R * sin(-18)]
        ]);
    }
}

// Helper: Crisp architectural stacked LEGO block wall ring with horizontal course reveals,
// vertical staggered block joints, and exposed top vertical LEGO bosses along the rim.
module _stacked_lego_hex_walls(
    z0               = 0.0,
    z1               = 2475.0,
    flat_w           = HOME_HEX_FLAT_W,
    wall_t           = HOME_WALL_T,
    n_courses        = 7,
    keep_swap_wing   = false,
    with_windows     = true,
    with_top_boss    = true,
    door_double_face = -1,
    door_single_face = -1
) {
    h_wall   = z1 - z0;
    course_h = h_wall / n_courses;
    inner_w  = flat_w - 2.0 * wall_t;

    union() {
        difference() {
            // Base hexagonal perimeter structural wall shell
            translate([0, 0, z0])
                linear_extrude(height = h_wall)
                    difference() {
                        hex_ring_2d(flat_w, inner_w, 45.0, 30.0);
                        _home_cutaway_wedge_2d(keep_swap_wing = keep_swap_wing);
                    }

            // Crisp horizontal LEGO block course mortar-shadow grooves (outer + inner faces)
            for (c = [1 : n_courses - 1]) {
                zc = z0 + c * course_h;
                translate([0, 0, zc - 8.0])
                    linear_extrude(height = 16.0) {
                        hex_ring_2d(flat_w + 4.0, flat_w - 22.0, 45.0, 40.0);
                        hex_ring_2d(inner_w + 22.0, inner_w - 4.0, 34.0, 30.0);
                    }
            }

            // Staggered vertical LEGO block course seams across standing faces [0, 1, 2, 3, 5]
            for (fi = [0, 1, 2, 3, 5]) {
                on_hex_face(flat_w, fi) {
                    for (c = [0 : n_courses - 1]) {
                        zc    = z0 + (c + 0.5) * course_h;
                        shift = (c % 2 == 0) ? 0.0 : 290.0;
                        for (k = [-3 : 3]) {
                            u = k * 580.0 + shift;
                            if (abs(u) < 1680.0) {
                                translate([0.0, u, zc])
                                    cube([26.0, 16.0, course_h - 6.0], center = true);
                            }
                        }
                    }
                }
            }

            // Architectural recessed window openings on Faces 0, 2, 3 (excluding modular door faces!)
            if (with_windows) {
                for (fi = [0, 2, 3]) {
                    if (fi != door_double_face && fi != door_single_face) {
                        on_hex_face(flat_w, fi) {
                            translate([-wall_t / 2.0, 0.0, z0 + h_wall * 0.54])
                                cube([wall_t + 80.0, 1520.0, 1180.0], center = true);
                        }
                    }
                }
            }

            // V3 Type 4 Wide-Span Double Door Frame clear opening (1,828 x 2,080 mm)
            if (door_double_face >= 0) {
                on_hex_face(flat_w, door_double_face) {
                    dd_h = min(DOOR_CLEAR_H, h_wall - 340.0);
                    translate([-wall_t / 2.0, 0.0, z0 + 35.0 + dd_h / 2.0])
                        cube([wall_t + 90.0, DOOR_DOUBLE_CLEAR_W, dd_h], center = true);
                    // Weather/thermal stop rebate recess around double door opening
                    translate([-wall_t + 36.0, 0.0, z0 + 35.0 + (dd_h + 24.0) / 2.0])
                        cube([76.0, DOOR_DOUBLE_CLEAR_W + 64.0, dd_h + 24.0], center = true);
                }
            }

            // V3 Type 3 Modular Single Door Frame clear opening (914 x 2,000..2,080 mm)
            if (door_single_face >= 0) {
                on_hex_face(flat_w, door_single_face) {
                    sd_h = min(DOOR_CLEAR_H, h_wall - 240.0);
                    translate([-wall_t / 2.0, 0.0, z0 + 35.0 + sd_h / 2.0])
                        cube([wall_t + 90.0, DOOR_SINGLE_CLEAR_W, sd_h], center = true);
                    translate([-wall_t + 36.0, 0.0, z0 + 35.0 + (sd_h + 24.0) / 2.0])
                        cube([76.0, DOOR_SINGLE_CLEAR_W + 52.0, sd_h + 24.0], center = true);
                }
            }

            // First Floor exact Swap-Out Structural Block Pocket on Face 5 right wing
            if (keep_swap_wing) {
                on_hex_face(flat_w, HOME_SWAP_FACE) {
                    translate([-wall_t / 2.0, HOME_SWAP_TANGENT_U, HOME_SWAP_Z_CENTER])
                        cube([wall_t + 90.0, HOME_SWAP_BLOCK_W + 14.0, HOME_SWAP_BLOCK_H + 14.0], center = true);
                }
            }
        }

        // Architectural window frames & mullions seated cleanly inside window openings
        if (with_windows) {
            for (fi = [0, 2, 3]) {
                if (fi != door_double_face && fi != door_single_face) {
                    on_hex_face(flat_w, fi) {
                        zc_win = z0 + h_wall * 0.54;
                        // Bottom sill & top lintel frame bars
                        for (sz = [-1, 1]) {
                            translate([-wall_t / 2.0, 0.0, zc_win + sz * 565.0])
                                cube([wall_t - 40.0, 1540.0, 56.0], center = true);
                        }
                        // Outer jambs + center architectural mullion post
                        for (sy = [-745.0, 0.0, 745.0]) {
                            translate([-wall_t / 2.0, sy, zc_win])
                                cube([wall_t - 60.0, 52.0, 1180.0], center = true);
                        }
                        // Horizontal transom bar
                        translate([-wall_t / 2.0, 0.0, zc_win + 190.0])
                            cube([wall_t - 100.0, 1500.0, 42.0], center = true);
                    }
                }
            }
        }

        // V3 Type 4 Double Door Frame reinforced CF box-beam lintel trim & sealed threshold
        if (door_double_face >= 0) {
            on_hex_face(flat_w, door_double_face) {
                dd_h   = min(DOOR_CLEAR_H, h_wall - 340.0);
                z_head = z0 + 35.0 + dd_h;
                // Proud CF box-beam lintel header ribs on interior & exterior faces
                for (dz = [55.0, 135.0, 215.0]) {
                    translate([-wall_t / 2.0, 0.0, z_head + dz])
                        cube([wall_t + 26.0, DOOR_DOUBLE_OUTER_W - 60.0, 32.0], center = true);
                }
                // Reinforced structural side jamb casing collars
                for (sy = [-1, 1]) {
                    translate([-wall_t / 2.0, sy * (DOOR_DOUBLE_CLEAR_W / 2.0 + 48.0), z0 + (dd_h + 100.0) / 2.0])
                        cube([wall_t + 24.0, 96.0, dd_h + 100.0], center = true);
                }
                // Weather-sealed threshold plate at floor level
                translate([-wall_t / 2.0, 0.0, z0 + 22.0])
                    cube([wall_t + 16.0, DOOR_DOUBLE_CLEAR_W + 40.0, 44.0], center = true);
            }
        }

        // V3 Type 3 Single Door Frame continuous-CF lintel trim & sealed threshold
        if (door_single_face >= 0) {
            on_hex_face(flat_w, door_single_face) {
                sd_h   = min(DOOR_CLEAR_H, h_wall - 240.0);
                z_head = z0 + 35.0 + sd_h;
                for (dz = [48.0, 124.0]) {
                    translate([-wall_t / 2.0, 0.0, z_head + dz])
                        cube([wall_t + 24.0, DOOR_SINGLE_OUTER_W - 40.0, 28.0], center = true);
                }
                for (sy = [-1, 1]) {
                    translate([-wall_t / 2.0, sy * (DOOR_SINGLE_CLEAR_W / 2.0 + 42.0), z0 + (sd_h + 90.0) / 2.0])
                        cube([wall_t + 20.0, 84.0, sd_h + 90.0], center = true);
                }
                translate([-wall_t / 2.0, 0.0, z0 + 22.0])
                    cube([wall_t + 16.0, DOOR_SINGLE_CLEAR_W + 40.0, 44.0], center = true);
            }
        }

        // Subtle exposed top-rim vertical LEGO alignment bosses along cutaway walls
        if (with_top_boss) {
            for (fi = [0, 1, 2, 3]) {
                on_hex_face(flat_w, fi) {
                    for (u = [-1200.0, -600.0, 0.0, 600.0, 1200.0]) {
                        translate([-wall_t / 2.0, u, z1 - 2.0])
                            cylinder(h = 26.0, d1 = 96.0, d2 = 76.0, $fn = 12);
                    }
                }
            }
        }
    }
}

// Helper: Structural Floor Deck Slab with Integrated Underfloor Airflow Plenum Channels
// Visible right along the front cutaway edge so viewers see how warm/cool air flows under floors!
module _floor_deck_with_underfloor_channels(z0 = 0.0, slab_t = HOME_SLAB_T, flat_w = HOME_HEX_FLAT_W) {
    difference() {
        translate([0, 0, z0])
            linear_extrude(height = slab_t)
                hex_2d(flat_w, 45.0);

        // Exposed underfloor radiant/cooling air-plenum channels carved across the underside/fascia
        for (i = [-4 : 4]) {
            x_ch = i * 520.0;
            translate([x_ch, -400.0, z0 + 55.0])
                cube([180.0, flat_w * 0.92, 72.0], center = true);
        }
        // Transverse distribution plenum gallery connecting all underfloor channels
        translate([0, -1100.0, z0 + 55.0])
            cube([flat_w * 0.72, 220.0, 72.0], center = true);

        // Rear HVAC utility chase pass-through slot (lets vertical risers climb cleanly!)
        translate([-220.0, 1780.0, z0 + slab_t / 2.0])
            cube([460.0, 380.0, slab_t + 30.0], center = true);
    }
}

// =============================================================================
// PART 1: home_earth_cutaway.stl — Layered Earth / Subsoil Cutaway (Z <= 0)
// =============================================================================
module home_earth_cutaway() {
    color(COL_EARTH_SOIL)
    difference() {
        union() {
            // Main stratified terrain block strictly Z = -3050 .. 0.0 mm
            translate([0, 0, -3050.0])
                linear_extrude(height = 3050.0)
                    difference() {
                        // Wide architectural site pad
                        translate([0, 200.0])
                            square([10800.0, 9200.0], center = true);
                        // Wide-open front cutaway so Basement is completely visible from front-right!
                        polygon(points = [
                            [-2800.0, -4500.0],
                            [ 5600.0, -4500.0],
                            [ 5600.0,   450.0],
                            [ 2850.0,   450.0],
                            [ 1700.0, -1450.0],
                            [-2800.0, -1450.0]
                        ]);
                    }

            // Precast ground-level perimeter retaining curb collar around the hex bunker
            translate([0, 0, -140.0])
                linear_extrude(height = 140.0)
                    difference() {
                        hex_ring_2d(HOME_HEX_FLAT_W + 460.0, HOME_HEX_FLAT_W + 20.0, 60.0, 45.0);
                        polygon(points = [
                            [-2800.0, -4500.0],
                            [ 5600.0, -4500.0],
                            [ 5600.0,   450.0],
                            [ 2850.0,   450.0],
                            [ 1700.0, -1450.0],
                            [-2800.0, -1450.0]
                        ]);
                    }
        }

        // Exact hexagonal excavation pit for Basement bunker (Z = -2708 .. +40 mm)
        translate([0, 0, HOME_BASEMENT_Z0 - 8.0])
            linear_extrude(height = -HOME_BASEMENT_Z0 + 60.0)
                hex_2d(HOME_HEX_FLAT_W + 40.0, 45.0);

        // Subtle geological stratum reveal ledges on cutaway soil face
        for (z_str = [-320.0, -1420.0]) {
            translate([0, -1450.0, z_str])
                cube([11000.0, 80.0, 42.0], center = true);
        }

        // Open viewing trench on left soil bank revealing the buried Earth-Coupled Cooling Tubes!
        // Routed strictly forward of the Thermal Room partition (Y < -670) into the Cool Main Basement!
        for (y_tube = [-1160.0, -880.0]) {
            translate([-3700.0, y_tube, -2050.0])
                rotate([0, 90, 0])
                    cylinder(h = 2700.0, d = 310.0, center = true, $fn = 20);
        }
        // Cutaway front window into the front earth-tube trench so viewers see the cyan tube underground!
        translate([-3850.0, -1340.0, -2050.0])
            cube([2100.0, 620.0, 420.0], center = true);
        // Vertical snorkel bore at yard intake edge (X = -4850, Y = -1020)
        translate([-4850.0, -1020.0, -1025.0])
            cylinder(h = 2200.0, d = 320.0, center = true, $fn = 20);
    }
}

// =============================================================================
// PART 2: home_level_underground.stl — Basement Bunker (Strictly Z < 0!)
// =============================================================================
module home_level_underground() {
    z_bot = HOME_BASEMENT_Z0;                    // -2700.0 mm
    z_flr = HOME_BASEMENT_Z0 + HOME_BASEMENT_SLAB_T; // -2450.0 mm
    z_top = -5.0;                                // Strictly < 0.0 mm!

    color(COL_HOME_BASEMENT)
    union() {
        // 1. Heavy reinforced bunker foundation slab (Z = -2700 .. -2450 mm)
        translate([0, 0, z_bot])
            linear_extrude(height = HOME_BASEMENT_SLAB_T)
                hex_2d(HOME_HEX_FLAT_W, 45.0);

        // 2. Earth-sheltered stacked HexCell LEGO structural bunker walls (Z = -2450 .. -5 mm)
        _stacked_lego_hex_walls(
            z0             = z_flr,
            z1             = z_top - 26.0, // Top bosses reach z_top - 2 = -7 mm (strictly < 0!)
            flat_w         = HOME_HEX_FLAT_W,
            wall_t         = HOME_WALL_T + 40.0, // Extra-heavy 360 mm earth-retaining bunker walls
            n_courses      = 7,
            keep_swap_wing = false,
            with_windows   = false,
            with_top_boss  = true
        );

        // 3. Structural bunker pier column supporting front-right slab corner (keeps cutaway open!)
        translate([2520.0, -1450.0, (z_flr + z_top) / 2.0])
            cylinder(h = z_top - z_flr, d = 280.0, center = true, $fn = 6);

        // 4. Low refractory-concrete equipment plinth pads inside Insulated Thermal Room
        //    (Seats Carbon Vault, 80-gal Water Heater, and 15 kW Pellet Burner + Hopper cleanly!)
        translate([-1020.0, 620.0, z_flr + 18.0])
            cube([1980.0, 1980.0, 38.0], center = true);
        translate([DHW_TANK_XY[0], DHW_TANK_XY[1], z_flr + 18.0])
            cylinder(h = 38.0, d = DHW_TANK_D + 140.0, center = true, $fn = 24);
        translate([1620.0, 420.0, z_flr + 18.0])
            cube([1460.0, 920.0, 38.0], center = true);
    }
}

// =============================================================================
// PART 3: home_level_ground.stl — First Floor (Z = 0 .. 2695 mm)
// =============================================================================
module home_level_ground() {
    z0    = HOME_GROUND_Z0;          // 0.0 mm
    z_flr = z0 + HOME_SLAB_T;        // 220.0 mm
    z_top = HOME_UPPER_Z0 - 5.0;     // 2695.0 mm

    color(COL_HOME_GROUND)
    union() {
        // 1. First Floor structural hex deck with exposed underfloor air-plenum channels
        _floor_deck_with_underfloor_channels(z0 = z0, slab_t = HOME_SLAB_T, flat_w = HOME_HEX_FLAT_W);

        // 2. Stacked HexCell LEGO walls + First Floor Face 2 Type 4 Double Door + Swap-Out Wing!
        _stacked_lego_hex_walls(
            z0               = z_flr,
            z1               = z_top - 26.0,
            flat_w           = HOME_HEX_FLAT_W,
            wall_t           = HOME_WALL_T,
            n_courses        = 7,
            keep_swap_wing   = true,
            with_windows     = true,
            with_top_boss    = true,
            door_double_face = 2,
            door_single_face = -1
        );

        // 3. Recessed 48V Structural-Battery BMS Distribution Cabinet & Busbar Trunk on interior wall
        translate([1250.0, 2520.0, z_flr + 1320.0])
            cube([620.0, 180.0, 760.0], center = true);
        translate([1250.0, 2550.0, z_flr + 650.0])
            cube([120.0, 110.0, 1300.0], center = true);

        // 4. First Floor front-left interior support column & open stair landing block
        translate([-1650.0, -1350.0, (z_flr + z_top) / 2.0])
            cylinder(h = z_top - z_flr, d = 220.0, center = true, $fn = 6);

        // 5. Floor HVAC perimeter register frames on First Floor deck
        for (xy = [[-1300.0, -250.0], [950.0, -350.0]]) {
            translate([xy[0], xy[1], z_flr + 12.0])
                cube([420.0, 220.0, 26.0], center = true);
        }
    }
}

// =============================================================================
// PART 4: home_level_upper.stl — Second Floor & Roof Frame (Z = 2700 .. 5400 mm)
// =============================================================================
module home_level_upper() {
    z0       = HOME_UPPER_Z0;        // 2700.0 mm
    z_flr    = z0 + HOME_SLAB_T;     // 2920.0 mm
    z_roof0  = HOME_ROOF_Z - HOME_SLAB_T; // 5180.0 mm
    z_roof1  = HOME_ROOF_Z;          // 5400.0 mm

    color(COL_HOME_UPPER)
    union() {
        // 1. Second Floor structural hex deck with exposed underfloor air-plenum channels
        _floor_deck_with_underfloor_channels(z0 = z0, slab_t = HOME_SLAB_T, flat_w = HOME_HEX_FLAT_W);

        // 2. Stacked HexCell LEGO upper walls + Second Floor Face 0 Type 3 Single Door!
        _stacked_lego_hex_walls(
            z0               = z_flr,
            z1               = z_roof0,
            flat_w           = HOME_HEX_FLAT_W,
            wall_t           = HOME_WALL_T,
            n_courses        = 7,
            keep_swap_wing   = false,
            with_windows     = true,
            with_top_boss    = false,
            door_double_face = -1,
            door_single_face = 0
        );

        // 3. Structural Roof Deck Frame (full hex deck at Z = 5180 .. 5400 mm)
        translate([0, 0, z_roof0])
            linear_extrude(height = HOME_SLAB_T)
                hex_2d(HOME_HEX_FLAT_W + 160.0, 55.0);

        // 4. Low architectural parapet coping rim around rear/side roof edges (Z = 5400 .. 5540 mm)
        translate([0, 0, z_roof1 - 2.0])
            linear_extrude(height = 142.0)
                difference() {
                    hex_ring_2d(HOME_HEX_FLAT_W + 160.0, HOME_HEX_FLAT_W - 220.0, 55.0, 45.0);
                    _home_cutaway_wedge_2d(keep_swap_wing = false);
                }

        // 5. Upper floor front-left architectural hex column supporting roof overhang
        translate([-1650.0, -1350.0, (z_flr + z_roof0) / 2.0])
            cylinder(h = z_roof0 - z_flr, d = 220.0, center = true, $fn = 6);
    }
}

// =============================================================================
// PART 5: home_swap_block.stl — Modular First Floor Swap-Out Wall Block
// Exported cleanly seated at HOME_SWAP_HOME_MM (swap_offset = 0) so Blender &
// Three.js can slide it smoothly along HOME_SWAP_SLIDE_DIR = [+0.866, -0.5, 0]!
// =============================================================================
module home_swap_block(swap_offset = 0.0) {
    bw = HOME_SWAP_BLOCK_W - 24.0; // 556 mm core + 22 mm side key = 578 mm (strictly inside 594 mm pocket!)
    bh = HOME_SWAP_BLOCK_H - 16.0; // 364 mm core + 16 mm top boss = 380 mm (strictly inside 394 mm pocket!)
    bd = HOME_SWAP_BLOCK_D;        // 320 mm

    color(COL_HOME_SWAP_BLOCK)
    translate(HOME_SWAP_SLIDE_DIR * swap_offset)
    on_hex_face(HOME_HEX_FLAT_W, HOME_SWAP_FACE)
    translate([-bd / 2.0, HOME_SWAP_TANGENT_U, HOME_SWAP_Z_CENTER])
    union() {
        difference() {
            // Main modular HexCell structural wall block body
            cube([bd, bw, bh], center = true);

            // Recessed horizontal 3DCP course relief groove around exterior
            cube([bd + 4.0, bw + 4.0, 18.0], center = true);

            // Recessed 48V edge busbar terminal pocket on outward face (+X)
            translate([bd / 2.0 - 16.0, 0, 0])
                cube([36.0, 140.0, 90.0], center = true);

            // Bottom vertical LEGO alignment sockets + corner pry-bar swap notches
            for (sy = [-150.0, 150.0]) {
                translate([0, sy, -bh / 2.0 + 14.0])
                    cylinder(h = 34.0, d = 64.0, center = true, $fn = 16);
                translate([bd / 2.0 - 16.0, sy * 1.45, -bh / 2.0 + 18.0])
                    cube([38.0, 72.0, 44.0], center = true);
            }

            // Through-block vertical cooling air ports (connects to wall cooling header!)
            for (sy = [-150.0, 150.0]) {
                translate([0, sy, 0])
                    cylinder(h = bh + 60.0, d = 32.0, center = true, $fn = 14);
            }
        }

        // Exposed 48V copper-accent busbar terminal bars inside front pocket
        translate([bd / 2.0 - 22.0, 0, 0])
            cube([18.0, 96.0, 48.0], center = true);

        // Twin interlocking side dovetail shear keys on +Y side (total span <= 578 mm)
        for (sz = [-80.0, 80.0]) {
            translate([0, bw / 2.0 + 11.0, sz])
                cube([140.0, 22.0, 62.0], center = true);
        }
        // Top vertical LEGO alignment bosses (strictly inside 394 mm pocket height)
        for (sy = [-150.0, 150.0]) {
            translate([0, sy, bh / 2.0 + 7.5])
                cylinder(h = 16.0, d1 = 60.0, d2 = 46.0, center = true, $fn = 16);
        }
    }
}

// =============================================================================
// PART 6: home_carbon_vault.stl — Superheated Carbon Thermal Vault Shell (Z < 0)
// Thick rockwool + refractory insulated enclosure seated inside the left bay of
// the Insulated Basement Thermal Room (strictly behind partition Y = -450 mm)!
// BBox: X in [-1974, -32], Y in [-334, +1574], Z in [-2412, -538] (strictly Z < 0)
// =============================================================================
module home_carbon_vault() {
    cx = -1020.0;
    cy =   620.0;
    z0 = -2412.0;
    w  =  1860.0;
    d  =  1860.0;
    h  =  1780.0;
    wt =   210.0; // Thick multi-layer refractory brick + rockwool thermal insulation

    color(COL_CARBON_VAULT)
    translate([cx, cy, z0])
    union() {
        difference() {
            // Heavy outer insulated steel-jacketed refractory vault box
            translate([0, 0, h / 2.0])
                cube([w, d, h], center = true);

            // Interior thermal storage cavity (1440 x 1440 x 1360 mm)
            translate([0, 0, h / 2.0])
                cube([w - 2 * wt, d - 2 * wt, h - 2 * wt], center = true);

            // Front cutaway inspection window opening straight into the glowing carbon core!
            // Leaves sturdy top, bottom, left, right front refractory bezel frames so outer
            // bbox strictly encloses home_carbon_blocks in all 3 axes!
            translate([0, -d / 2.0 + wt / 2.0, h / 2.0])
                cube([w - 2 * wt - 80.0, wt + 80.0, h - 2 * wt - 100.0], center = true);
        }

        // Exterior structural steel tension bands & refractory corner angles
        for (zb = [140.0, h / 2.0, h - 140.0]) {
            translate([0, 0, zb])
                difference() {
                    cube([w + 48.0, d + 48.0, 56.0], center = true);
                    cube([w - 20.0, d - 20.0, 70.0], center = true);
                    translate([0, -d / 2.0 - 10.0, 0])
                        cube([w - 2 * wt - 80.0, 120.0, 80.0], center = true);
                }
        }

        // Top bolted thermal-core inspection hatch & high-voltage ceramic resistance bushings
        translate([0, 120.0, h + 32.0])
            cylinder(h = 68.0, d = 640.0, center = true, $fn = 24);
        for (sx = [-420.0, 420.0]) {
            translate([sx, -350.0, h + 46.0])
                cylinder(h = 96.0, d1 = 110.0, d2 = 76.0, center = true, $fn = 16);
        }

        // Side heat-exchanger flange collars (right hot-air / DHW / pellet coupling, X_max = -32)
        translate([w / 2.0 + 28.0, 180.0, h * 0.62])
            rotate([0, 90, 0])
                cylinder(h = 60.0, d = 340.0, center = true, $fn = 20);
        translate([w / 2.0 + 28.0, -180.0, h * 0.35])
            rotate([0, 90, 0])
                cylinder(h = 60.0, d = 280.0, center = true, $fn = 20);
    }
}

// =============================================================================
// PART 7: home_carbon_blocks.stl — Stacked 1,200 C Graphite Thermal Core (Z < 0)
// Strictly enclosed inside home_carbon_vault:
//   X in [-1650, -390], Y in [-10, +1250], Z in [-2152, -892]
// =============================================================================
module home_carbon_blocks() {
    cx = -1020.0;
    cy =   620.0;
    z0 = -2152.0; // 260 mm above vault floor -> strictly enclosed!

    color(COL_CARBON_GLOW)
    translate([cx, cy, z0])
    union() {
        // 3 Ceramic refractory base skid rails lifting graphite core for lower air plenum
        for (sx = [-440.0, 0.0, 440.0]) {
            translate([sx, 0, 36.0])
                cube([140.0, 1280.0, 72.0], center = true);
        }

        // 5 stacked courses of slotted high-density carbon/graphite thermal storage bricks
        // with horizontal & vertical hot-air heat-exchanger channels (~1.80 m^3 net carbon!)
        for (lyr = [0 : 4]) {
            zl = 70.0 + lyr * 242.0;
            // 4 x 4 grid of heavy graphite bricks per course fused via internal heat-bridge ribs
            for (ix = [0 : 3]) {
                for (iy = [0 : 3]) {
                    bx = -465.0 + ix * 310.0;
                    by = -465.0 + iy * 310.0;
                    translate([bx, by, zl + 94.0])
                        cube([260.0, 260.0, 188.0], center = true);
                }
            }
            // Internal serpentine electric resistance heating element rods weaving through each course!
            for (iy = [-310.0, 0.0, 310.0]) {
                translate([0, iy, zl + 204.0])
                    rotate([0, 90, 0])
                        cylinder(h = 1280.0, d = 38.0, center = true, $fn = 12);
            }
            // Cross tie bars uniting course cleanly into a single watertight manifold core
            for (ix = [-310.0, 310.0]) {
                translate([ix, 0, zl + 204.0])
                    rotate([90, 0, 0])
                        cylinder(h = 1240.0, d = 34.0, center = true, $fn = 12);
            }
        }

        // Vertical busbar collector posts joining all 5 heating element layers at left & right ends
        for (sx = [-590.0, 590.0]) {
            translate([sx, 0, 640.0])
                cube([52.0, 760.0, 1140.0], center = true);
        }
    }
}

// =============================================================================
// PART 8: home_pellet_burner.stl — 15 kW_th High-Efficiency Biomass Pellet Furnace
// Seated cleanly in the right bay of the Insulated Basement Thermal Room (Z < 0,
// strictly behind partition Y = -450 mm, ZERO collision with Carbon Vault or
// 80-gal Water Heater!), with sealed direct-vent outdoor combustion intake &
// dual thermal coupling manifold flanges!
// BBox: X in [+640, +2380], Y in [+40, +1820], Z in [-2412, -220] (strictly Z < 0)
// =============================================================================
module home_pellet_burner() {
    z0 = -2412.0;
    fx = 1280.0;
    fy =  460.0;
    hx = 1980.0;
    hy =  360.0;

    color(COL_PELLET_BURNER)
    union() {
        // 1. Main insulated cast-iron/steel combustion furnace cabinet (X = 970..1590, Y = 100..820)
        difference() {
            translate([fx, fy, z0 + 680.0])
                cube([620.0, 720.0, 1360.0], center = true);

            // Recessed front glowing firebox inspection slit & ash drawer reveal
            translate([fx, fy - 360.0, z0 + 780.0])
                cube([320.0, 80.0, 240.0], center = true);
            translate([fx, fy - 360.0, z0 + 260.0])
                cube([420.0, 60.0, 160.0], center = true);
        }

        // Front cast-iron firebox door frame & handle
        translate([fx, fy - 370.0, z0 + 780.0])
            difference() {
                cube([380.0, 42.0, 300.0], center = true);
                cube([260.0, 60.0, 180.0], center = true);
            }

        // Top finned gas-to-air secondary heat exchanger dome
        translate([fx, fy, z0 + 1480.0])
            cylinder(h = 260.0, d = 540.0, center = true, $fn = 24);

        // 2. 180 kg Conical Gravity Biomass Pellet Hopper (right of furnace, X = 1980, Y = 360)
        translate([hx, hy, z0 + 1240.0])
            cube([640.0, 640.0, 740.0], center = true);
        // Sloped top hinged fill lid
        translate([hx, hy, z0 + 1630.0])
            cube([680.0, 680.0, 46.0], center = true);
        // Lower conical hopper funnel tapering down to auger trough
        hull() {
            translate([hx, hy, z0 + 880.0])
                cube([640.0, 640.0, 20.0], center = true);
            translate([hx, hy, z0 + 340.0])
                cube([220.0, 220.0, 20.0], center = true);
        }
        // 4 Hopper structural steel support legs grounded solidly to basement plinth
        for (sx = [-260.0, 260.0]) {
            for (sy = [-260.0, 260.0]) {
                translate([hx + sx, hy + sy, z0 + 440.0])
                    cube([54.0, 54.0, 880.0], center = true);
            }
        }

        // 3. Inclined Motorized Screw-Auger Pellet Feed Tube (hopper bottom -> burner firebox)
        hull() {
            translate([hx - 20.0, hy + 20.0, z0 + 380.0])
                sphere(d = 120.0, $fn = 16);
            translate([fx + 270.0, fy - 20.0, z0 + 760.0])
                sphere(d = 120.0, $fn = 16);
        }
        // Auger drive gearmotor housing at hopper base
        translate([hx + 160.0, hy + 20.0, z0 + 360.0])
            rotate([0, 90, 0])
                cylinder(h = 220.0, d = 160.0, center = true, $fn = 16);

        // 4. Dual Thermal Coupling Flanged Output Stubs (Carbon Core + DHW/Winter Header)
        //    Stops cleanly at X = +640 mm -> 672 mm clear of Carbon Vault & 300+ mm clear of Water Heater!
        translate([810.0, fy + 40.0, z0 + 1090.0])
            rotate([0, 90, 0])
                cylinder(h = 340.0, d = 230.0, center = true, $fn = 20);
        translate([650.0, fy + 40.0, z0 + 1090.0])
            rotate([0, 90, 0])
                cylinder(h = 34.0, d = 300.0, center = true, $fn = 20);
        // Secondary upper coupling flange to Winter Floor / DHW Manifold
        translate([fx - 120.0, fy + 40.0, z0 + 1690.0])
            cylinder(h = 220.0, d = 200.0, center = true, $fn = 18);

        // 5. Sealed Direct-Vent Outdoor Combustion Air Intake Duct (exiting right-rear bunker wall)
        translate([fx + 140.0, fy + 380.0, z0 + 520.0])
            rotate([90, 0, 0])
                cylinder(h = 240.0, d = 150.0, center = true, $fn = 16);
        translate([1880.0, fy + 440.0, z0 + 520.0])
            rotate([0, 90, 0])
                cylinder(h = 980.0, d = 150.0, center = true, $fn = 16);

        // 6. Double-Wall Insulated Stainless Flue Riser & Rear Balanced-Flue Exhaust (Z <= -220 < 0)
        //    X in [1180, 1380] -> 495 mm clear of 80-gal Water Heater (X_max = +685)!
        translate([fx, fy + 460.0, z0 + 1320.0])
            rotate([90, 0, 0])
                cylinder(h = 260.0, d = 190.0, center = true, $fn = 18);
        translate([fx, fy + 580.0, z0 + 1740.0])
            cylinder(h = 880.0, d = 200.0, center = true, $fn = 18);
        translate([fx, fy + 940.0, z0 + 2080.0])
            rotate([90, 0, 0])
                cylinder(h = 820.0, d = 200.0, center = true, $fn = 18);
    }
}

// =============================================================================
// PART 9: home_hvac_hot_air.stl — Hot-Air Heat Exchanger, Plumber Diverter
// Manifold, Underfloor Radiant Plenums & Multi-Floor Rising Supply Ductwork
// =============================================================================
module home_hvac_hot_air() {
    color(COL_HVAC_HOT)
    union() {
        // 1. Hot-Air Extraction Plenum Box tucked cleanly beside Carbon Vault upper-right port
        //    (keeps Type 3 Thermal Room doorway sightline to the 80-gal Water Heater 100% open!)
        translate([95.0, 800.0, -1060.0])
            cube([300.0, 340.0, 340.0], center = true);
        // Connecting insulated round duct from Carbon Vault upper side flange into extraction plenum
        translate([-10.0, 800.0, -1060.0])
            rotate([0, 90, 0])
                cylinder(h = 220.0, d = 220.0, center = true, $fn = 20);

        // 2. Vertical Feed Trunk rising to Thermal Room Ceiling Plumber Diverter Manifold
        translate([120.0, 800.0, -760.0])
            cylinder(h = 560.0, d = 210.0, center = true, $fn = 20);

        // 3. PROMINENT PLUMBER-ACCESSIBLE QUARTER-TURN DIRECTIONAL AIRFLOW DIVERTER MANIFOLD
        //    (Positioned cleanly inside Thermal Room ceiling before the Winter Floor Damper!)
        translate([120.0, 280.0, -480.0])
            rotate([90, 0, 0])
                cylinder(h = 1040.0, d = 210.0, center = true, $fn = 20);
        // Heavy machined diverter valve barrel + flanges
        translate([120.0, -240.0, -480.0])
            cylinder(h = 270.0, d = 290.0, center = true, $fn = 24);
        // Front quarter-turn plumber T-wrench operating stem & lever (strictly behind partition!)
        translate([120.0, -365.0, -480.0])
            rotate([90, 0, 0])
                cylinder(h = 80.0, d = 60.0, center = true, $fn = 16);
        translate([120.0, -402.0, -480.0])
            rotate([0, 35, 0])
                cube([260.0, 32.0, 42.0], center = true);

        // 4. First Floor Underfloor Radiant Hot-Air Plenum Header & Branch Ducts (Z = -165 mm)
        //    Routes EXCLUSIVELY through the single Winter-Only Floor Heat Isolation Damper at
        //    (X = 120, Y = -560, Z = -185) — ZERO un-gated ducts pierce the R-42 partition wall!
        translate([120.0, -240.0, -310.0])
            cylinder(h = 260.0, d = 190.0, center = true, $fn = 18);
        // Single insulated pass-through trunk feeding directly through the Winter Floor Damper
        translate([120.0, -610.0, -185.0])
            cube([190.0, 800.0, 110.0], center = true);
        // Downstream First Floor Underfloor Distribution Header strictly on Main Basement ceiling (Y = -980)
        translate([0.0, -980.0, -165.0])
            cube([2400.0, 160.0, 105.0], center = true);
        for (xb = [-1020.0, -340.0, 340.0, 1020.0]) {
            translate([xb, -1320.0, -165.0])
                cube([140.0, 620.0, 100.0], center = true);
        }

        // 5. Rear Insulated Hot-Air Vertical Supply Riser Trunk climbing Basement -> 1st -> 2nd Floor!
        //    (X = -220, Y = +1780 mm inside utility chase, Z = -520 .. +4820 mm)
        translate([-50.0, 1070.0, -480.0])
            rotate([90, 0, -14])
                cylinder(h = 1480.0, d = 220.0, center = true, $fn = 20);
        translate([-220.0, 1780.0, 2150.0])
            cube([240.0, 220.0, 5340.0], center = true);

        // 6. First Floor Living Room Hot-Air Supply Duct & Architectural Register (Z = 340 mm)
        translate([-220.0, 1180.0, 340.0])
            cube([210.0, 1280.0, 150.0], center = true);
        translate([420.0, 620.0, 340.0])
            cube([1320.0, 180.0, 140.0], center = true);
        // Supply diffuser hood
        translate([950.0, 220.0, 340.0])
            cube([280.0, 680.0, 150.0], center = true);

        // 7. Second Floor Underfloor Heating Plenum + Upper Supply Register (Z = 2560 & 3040 mm)
        translate([-220.0, 920.0, 2550.0])
            cube([200.0, 1780.0, 130.0], center = true);
        translate([0.0, 120.0, 2550.0])
            cube([2400.0, 180.0, 120.0], center = true);
        translate([-220.0, 1220.0, 3040.0])
            cube([210.0, 1180.0, 150.0], center = true);
        translate([560.0, 720.0, 3040.0])
            cube([1580.0, 180.0, 140.0], center = true);

        // 8. Second Floor Upper Ceiling Return/Supply Diffuser Boot (Z = 4780 mm)
        translate([-220.0, 1380.0, 4760.0])
            cube([260.0, 860.0, 170.0], center = true);
    }
}

// =============================================================================
// PART 10: home_hvac_cooling.stl — Underground Earth-Coupled Cooling Loop (14.5 C)
// Routed cleanly into the Cool Habitable Main Basement (Y < -670, strictly in
// front of the R-42 Thermal Room partition!) + Underfloor & Block Cooling Ducts!
// =============================================================================
module home_hvac_cooling() {
    color(COL_HVAC_COOL)
    union() {
        // 1. Above-Ground Hooded Fresh-Air Yard Intake Snorkel (X = -4850, Y = -1020)
        translate([-4850.0, -1020.0, -820.0])
            cylinder(h = 2500.0, d = 240.0, center = true, $fn = 20);
        // Rain hood cap on intake snorkel
        translate([-4850.0, -1020.0, 460.0])
            cylinder(h = 120.0, d1 = 440.0, d2 = 160.0, center = true, $fn = 20);
        // Lower underground manifold header splitting into twin subsoil earth-tubes
        translate([-4850.0, -1020.0, -2050.0])
            cube([280.0, 620.0, 280.0], center = true);

        // 2. Twin Buried Subsoil Earth-Coupled Cooling Tubes (Y = -1160 & -880, Z = -2050 mm)
        for (yt = [-1160.0, -880.0]) {
            translate([-3550.0, yt, -2050.0])
                rotate([0, 90, 0])
                    cylinder(h = 2640.0, d = 210.0, center = true, $fn = 20);
            for (xr = [-4500.0 : 280.0 : -2600.0]) {
                translate([xr, yt, -2050.0])
                    rotate([0, 90, 0])
                        cylinder(h = 36.0, d = 258.0, center = true, $fn = 20);
            }
        }

        // 3. Cool Main Basement Earth-Cooling Coil Box & Bypass Blower (X = -2150, Y = -1020)
        translate([-2200.0, -1020.0, -2050.0])
            cube([380.0, 640.0, 320.0], center = true);
        translate([-2150.0, -1020.0, -1820.0])
            cube([440.0, 460.0, 1080.0], center = true);
        translate([-2150.0, -1020.0, -1120.0])
            rotate([90, 0, 0])
                cylinder(h = 320.0, d = 440.0, center = true, $fn = 22);

        // 4. Rising Cold-Air Trunk to Cool Basement Plumber Cooling/Block-Cooling Diverter Valve!
        translate([-2150.0, -1020.0, -820.0])
            cylinder(h = 680.0, d = 210.0, center = true, $fn = 18);
        translate([-1320.0, -1020.0, -520.0])
            rotate([0, 90, 0])
                cylinder(h = 1720.0, d = 200.0, center = true, $fn = 18);

        // Plumber-Accessible Cold-Air Diverter Valve Body & Handle (X = -460, Y = -1020, Z = -520)
        translate([-460.0, -1020.0, -520.0])
            cylinder(h = 260.0, d = 280.0, center = true, $fn = 22);
        translate([-460.0, -1180.0, -520.0])
            rotate([90, 0, 0])
                cylinder(h = 90.0, d = 56.0, center = true, $fn = 14);
        translate([-460.0, -1225.0, -520.0])
            rotate([0, -35, 0])
                cube([260.0, 34.0, 44.0], center = true);

        // 5. Underfloor Cool-Air Branch feeding beneath First Floor structural deck (Z = -315 mm, 45 mm clear below hot header!)
        translate([-460.0, -1020.0, -410.0])
            cylinder(h = 240.0, d = 170.0, center = true, $fn = 18);
        translate([-1020.0, -1160.0, -315.0])
            cube([1420.0, 160.0, 105.0], center = true);

        // 6. Through-Block Structural Battery-Wall Cooling Header & Vertical Risers!
        //    Climbs cleanly up left wall in Cool Main Basement (X = -2220, Y = -920 -> zero Thermal Room intrusion!)
        translate([-2220.0, -920.0, 2130.0])
            cylinder(h = 5320.0, d = 165.0, center = true, $fn = 18);

        // Horizontal wall-block cooling manifold taps on First Floor & Second Floor
        for (zt = [520.0, 1920.0, 3220.0, 4620.0]) {
            translate([-2220.0, -920.0, zt])
                rotate([90, 0, 30])
                    cylinder(h = 1120.0, d = 110.0, center = true, $fn = 14);
        }

        // Cool-air supply branch crossing ceiling into First & Second Floor living zones
        translate([-1540.0, -920.0, 2550.0])
            cube([1420.0, 160.0, 115.0], center = true);
        translate([-1540.0, -920.0, 4760.0])
            cube([1420.0, 160.0, 125.0], center = true);
    }
}

// =============================================================================
// PART 11: home_solar_array.stl — Rooftop 8.4 kW Solar PV Array (Z >= 5390 mm)
// Mounted cleanly on Second Floor roof deck (Z = 5400 mm), tilted 28 deg South!
// =============================================================================
module home_solar_array() {
    z_roof = HOME_ROOF_Z; // 5400.0 mm
    tilt   = 28.0;

    color(COL_SOLAR_PV)
    union() {
        // Two angled south-facing PV rows (10 large monocrystalline modules = 8.4 kW peak)
        for (row_y = [-1150.0, 520.0]) {
            row_x0 = (row_y > 0) ? -1900.0 : -1900.0;
            n_mods = (row_y > 0) ? 4 : 5; // Rear row clears right-back Wind Turbine corner!

            for (i = [0 : n_mods - 1]) {
                px = row_x0 + i * 710.0;
                // Tilted aluminum racking frame & PV panel module
                translate([px, row_y, z_roof + 380.0])
                    rotate([tilt, 0, 0])
                        union() {
                            // Panel solid frame + crystalline silicon cell bed
                            difference() {
                                cube([670.0, 1160.0, 48.0], center = true);
                                // Crisp recessed PV cell face reveal
                                translate([0, 0, 14.0])
                                    cube([615.0, 1105.0, 26.0], center = true);
                            }
                            // Active cell laminate seated cleanly inside frame (zero z-fight)
                            translate([0, 0, 4.0])
                                cube([620.0, 1110.0, 26.0], center = true);
                            // Crisp cross muntin cell busbars on PV face
                            for (sy = [-360.0, 0.0, 360.0]) {
                                translate([0, sy, 19.0])
                                    cube([618.0, 14.0, 10.0], center = true);
                            }
                            translate([0, 0, 19.0])
                                cube([14.0, 1108.0, 10.0], center = true);
                        }

                // Vertical aluminum support struts anchored cleanly down to roof deck Z = 5400 mm
                // Front low leg
                translate([px, row_y - 440.0, z_roof + 90.0])
                    cube([54.0, 54.0, 180.0], center = true);
                // Rear tall leg
                translate([px, row_y + 440.0, z_roof + 310.0])
                    cube([54.0, 54.0, 620.0], center = true);
                // Roof anchor mounting foot pads seated flush at Z = 5400 mm
                for (ly = [-440.0, 440.0]) {
                    translate([px, row_y + ly, z_roof + 16.0])
                        cube([140.0, 140.0, 32.0], center = true);
                }
            }

            // Longitudinal aluminum purlin rails tying all modules in the row together
            row_len = n_mods * 710.0 - 40.0;
            row_cx  = row_x0 + (n_mods - 1) * 710.0 / 2.0;
            for (ly = [-440.0, 440.0]) {
                rail_z = (ly < 0) ? (z_roof + 165.0) : (z_roof + 595.0);
                translate([row_cx, row_y + ly, rail_z])
                    cube([row_len, 46.0, 46.0], center = true);
            }
        }

        // Roof-mounted DC Combiner Box & Roof-Penetration Conduit Gland (strictly Z >= 5390 mm)
        translate([-220.0, 1620.0, z_roof + 180.0])
            cube([380.0, 260.0, 360.0], center = true);
        // Connecting DC conduit bridge from rear PV rail into combiner box
        translate([-220.0, 1280.0, z_roof + 120.0])
            rotate([90, 0, 0])
                cylinder(h = 740.0, d = 64.0, center = true, $fn = 14);
        // Roof-entry conduit gland seated right on roof deck
        translate([-220.0, 1780.0, z_roof + 70.0])
            cylinder(h = 160.0, d = 96.0, center = true, $fn = 16);
    }
}

// =============================================================================
// PART 12: home_wind_mast.stl — Rooftop 2.5 kW Wind Turbine Tower & Nacelle
// Mounted on Second Floor roof deck at HOME_WIND_MAST_XY = [1650, 1350], Z >= 5400!
// Nacelle nose rotor shaft meets HOME_WIND_HUB_MM = [1650, 1080, 7100] cleanly!
// =============================================================================
module home_wind_mast() {
    mx     = HOME_WIND_MAST_XY[0]; // 1650.0 mm
    my     = HOME_WIND_MAST_XY[1]; // 1350.0 mm
    z_roof = HOME_ROOF_Z;          // 5400.0 mm
    z_hub  = HOME_WIND_HUB_MM[2];  // 7100.0 mm
    y_hub  = HOME_WIND_HUB_MM[1];  // 1080.0 mm

    color(COL_WIND_MAST)
    union() {
        // 1. Bolted structural roof anchor baseplate + 6 stiffening gussets (Z = 5400 mm)
        translate([mx, my, z_roof + 22.0])
            cylinder(h = 44.0, d = 560.0, center = true, $fn = 24);
        for (k = [0 : 5]) {
            translate([mx, my, z_roof + 140.0])
                rotate([0, 0, k * 60.0])
                    translate([165.0, 0, 0])
                        cube([160.0, 28.0, 240.0], center = true);
        }

        // 2. Tapered tubular steel wind tower mast (Z = 5420 .. 7040 mm)
        translate([mx, my, z_roof + 20.0])
            cylinder(h = (z_hub - z_roof) - 60.0, d1 = 270.0, d2 = 168.0, $fn = 24);

        // 3. Yaw bearing collar at mast crown
        translate([mx, my, z_hub - 70.0])
            cylinder(h = 110.0, d = 220.0, center = true, $fn = 24);

        // 4. Streamlined aerodynamic generator nacelle aligned along Y (facing -Y wind!)
        hull() {
            // Front generator nose face (Y = 1130 mm, 50 mm behind hub center Y = 1080)
            translate([mx, y_hub + 55.0, z_hub])
                rotate([90, 0, 0])
                    cylinder(h = 40.0, d = 230.0, center = true, $fn = 24);
            // Mid generator housing
            translate([mx, my + 40.0, z_hub])
                rotate([90, 0, 0])
                    cylinder(h = 160.0, d = 290.0, center = true, $fn = 24);
            // Tapered rear tail boom socket
            translate([mx, my + 420.0, z_hub])
                rotate([90, 0, 0])
                    cylinder(h = 40.0, d = 140.0, center = true, $fn = 24);
        }

        // Forward rotor drive-shaft stub terminating cleanly at nacelle nose (Y = 1095 mm)
        translate([mx, y_hub + 35.0, z_hub])
            rotate([90, 0, 0])
                cylinder(h = 80.0, d = 110.0, center = true, $fn = 20);

        // 5. Rear yaw tail boom & swept vertical aerodynamic stabilizer fin
        translate([mx, my + 620.0, z_hub])
            rotate([90, 0, 0])
                cylinder(h = 480.0, d = 56.0, center = true, $fn = 16);
        // Swept tail vane fin
        translate([mx, my + 840.0, z_hub + 120.0])
            hull() {
                translate([0, -100.0, -120.0]) cube([24.0, 220.0, 120.0], center = true);
                translate([0,   60.0,  190.0]) cube([18.0, 150.0, 160.0], center = true);
            }
    }
}

// =============================================================================
// PART 13: home_wind_rotor.stl — 3-Blade Aerodynamic Rotor Centered at [0,0,0]
// Spin axis: Local Y ([0, -1, 0] nose pointing -Y in OpenSCAD -> +Z in glTF!)
// Exact world mounting position: HOME_WIND_HUB_MM = [1650.0, 1080.0, 7100.0]
// =============================================================================
module _single_wind_blade(R = HOME_WIND_ROTOR_R) {
    // 4-station twisted & tapered aerodynamic airfoil blade rising along local +Z
    stations = [
        // [r_z, chord, thick, twist_deg, y_sweep]
        [ 70.0,  72.0, 44.0, 22.0,  0.0],
        [240.0, 148.0, 36.0, 16.0, -6.0],
        [580.0, 106.0, 22.0,  9.0, -14.0],
        [R,       42.0, 10.0,  4.0, -22.0]
    ];

    for (i = [0 : len(stations) - 2]) {
        s0 = stations[i];
        s1 = stations[i + 1];
        hull() {
            translate([0, s0[4], s0[0]])
                rotate([0, 0, s0[3]])
                    scale([s0[1], s0[2], 1.0])
                        cylinder(h = 2.0, d = 1.0, center = true, $fn = 16);
            translate([0, s1[4], s1[0]])
                rotate([0, 0, s1[3]])
                    scale([s1[1], s1[2], 1.0])
                        cylinder(h = 2.0, d = 1.0, center = true, $fn = 16);
        }
    }
}

module home_wind_rotor(rotor_angle = 18.0) {
    color(COL_WIND_ROTOR)
    rotate([0, rotor_angle, 0]) // Spins smoothly around local Y-axis!
    union() {
        // Aerodynamic parabolic nose spinner pointing along -Y (centered at [0, 0, 0])
        hull() {
            translate([0, 46.0, 0])
                rotate([90, 0, 0])
                    cylinder(h = 24.0, d = 210.0, center = true, $fn = 24);
            translate([0, -20.0, 0])
                rotate([90, 0, 0])
                    cylinder(h = 40.0, d = 175.0, center = true, $fn = 24);
            translate([0, -96.0, 0])
                sphere(d = 56.0, $fn = 20);
        }

        // Rear hub mounting collar mating cleanly to wind mast nacelle shaft
        translate([0, 56.0, 0])
            rotate([90, 0, 0])
                cylinder(h = 36.0, d = 136.0, center = true, $fn = 20);

        // 3 equidistant aerodynamic airfoil blades at 0, 120, 240 deg in XZ plane
        for (k = [0 : 2]) {
            rotate([0, k * 120.0, 0])
                _single_wind_blade(R = HOME_WIND_ROTOR_R);
        }
    }
}

// =============================================================================
// PART 14 (V3 NEW): home_thermal_room_partition.stl
// 220 mm thick R-42+ composite structural + rockwool thermal-break partition
// wall separating the Cool Habitable Main Basement from the Super-Insulated
// Basement Thermal Room (Z = -2448 .. -15 mm, Y = -560 mm, strictly Z < 0!),
// with an embedded Type 3 Insulated Single Door Frame (914 x 2,080 mm) and
// upper cutaway sightline bays exposing the golden R-42 rockwool core!
// =============================================================================
module home_thermal_room_partition() {
    y_part   = THERMAL_ROOM_PARTITION_Y;           // -560.0 mm (Y in [-670, -450])
    wt       = THERMAL_ROOM_WALL_T;                //  220.0 mm
    z_bot    = -2448.0;                            // Seated on Basement slab (-2450)
    z_top    = -15.0;                              // Strictly < 0 (meets ceiling soffit)
    h_part   = z_top - z_bot;                      // 2433.0 mm
    dx_door  = THERMAL_ROOM_DOOR_X;                // +420.0 mm (opens into central aisle!)
    z_cut    = -1380.0;                            // Sightline cutaway knee-wall top (1,068 mm tall)
    z_hdr    = -195.0;                             // Top ceiling bulkhead header soffit
    inner_w  = HOME_HEX_FLAT_W - 2.0 * (HOME_WALL_T + 40.0) - 8.0; // Strictly inside bunker walls!

    intersection() {
        // Clip cleanly to Basement interior hex boundary so zero wall protrudes outdoors
        translate([0, 0, z_bot - 10.0])
            linear_extrude(height = h_part + 20.0)
                hex_2d(inner_w, 30.0);

        union() {
            // 1. Structural Composite Concrete Partition Leaves (front & rear skins + Type 3 Door Frame)
            color(COL_HOME_BASEMENT)
            difference() {
                // Full-width 220 mm thick partition monolith across Basement
                translate([0, y_part, (z_bot + z_top) / 2.0])
                    cube([5700.0, wt, h_part], center = true);

                // Embedded Type 3 Insulated Single Door clear opening (914 x 2,080 mm)
                translate([dx_door, y_part, z_bot + 40.0 + DOOR_CLEAR_H / 2.0])
                    cube([DOOR_SINGLE_CLEAR_W, wt + 40.0, DOOR_CLEAR_H], center = true);

                // Door-stop weather & thermal gasket rebate around Type 3 opening
                translate([dx_door, y_part - wt / 2.0 + 36.0, z_bot + 40.0 + (DOOR_CLEAR_H + 28.0) / 2.0])
                    cube([DOOR_SINGLE_CLEAR_W + 52.0, 76.0, DOOR_CLEAR_H + 28.0], center = true);

                // Left cutaway observation bay (reveals glowing 1,200 C Carbon Vault cleanly!)
                translate([-1330.0, y_part, (z_cut + z_hdr) / 2.0])
                    cube([2180.0, wt + 40.0, z_hdr - z_cut], center = true);

                // Right cutaway observation bay (reveals 15 kW Pellet Burner + Hopper cleanly!)
                translate([+1750.0, y_part, (z_cut + z_hdr) / 2.0])
                    cube([1340.0, wt + 40.0, z_hdr - z_cut], center = true);

                // Stepped top cutaway lip exposing the central 100 mm golden rockwool thermal-break core
                translate([-1330.0, y_part, z_cut - 18.0])
                    cube([2180.0, 108.0, 44.0], center = true);
                translate([+1750.0, y_part, z_cut - 18.0])
                    cube([1340.0, 108.0, 44.0], center = true);

                // Horizontal LEGO block course reveals across front & rear concrete faces
                for (c = [1 : 6]) {
                    zc = z_bot + c * 350.0;
                    for (sy = [-1, 1]) {
                        translate([0, y_part + sy * (wt / 2.0), zc])
                            cube([5700.0, 10.0, 10.0], center = true);
                    }
                }

                // Ceiling bulkhead aperture for the Winter-Only Floor Heat Isolation Damper duct
                translate([120.0, y_part, -185.0])
                    cube([290.0, wt + 40.0, 190.0], center = true);
            }

            // 2. Exposed Golden R-42 Mineral Rockwool Thermal-Break Core Reveal along Cutaway Ledges
            color(COL_ROCKWOOL_INSUL)
            union() {
                translate([-1330.0, y_part, z_cut - 14.0])
                    cube([2176.0, 100.0, 42.0], center = true);
                translate([+1750.0, y_part, z_cut - 14.0])
                    cube([1336.0, 100.0, 42.0], center = true);
                // Vertical rockwool thermal-break reveal strips inside cutaway bay reveals
                for (xr = [-240.0, +1080.0]) {
                    translate([xr, y_part, (z_cut + z_hdr) / 2.0])
                        cube([28.0, 104.0, (z_hdr - z_cut) + 20.0], center = true);
                }
            }

            // 3. Embedded Type 3 Insulated Single Door Frame Casing, CF Lintel Ribs & Thermal Sill
            color(COL_DOOR_CF_LINTEL)
            union() {
                // Continuous CF tension lintel chords above Type 3 insulated door opening
                for (dz = [42.0, 104.0, 166.0]) {
                    translate([dx_door, y_part, z_bot + 40.0 + DOOR_CLEAR_H + dz])
                        cube([DOOR_SINGLE_OUTER_W - 20.0, wt + 22.0, 22.0], center = true);
                }
                // Insulated perimeter door jamb trim & double-gasket thermal threshold
                for (sx = [-1, 1]) {
                    translate([dx_door + sx * (DOOR_SINGLE_CLEAR_W / 2.0 + 36.0), y_part, z_bot + 40.0 + DOOR_CLEAR_H / 2.0])
                        cube([72.0, wt + 20.0, DOOR_CLEAR_H + 40.0], center = true);
                }
                translate([dx_door, y_part, z_bot + 24.0])
                    cube([DOOR_SINGLE_CLEAR_W + 60.0, wt + 18.0, 48.0], center = true);
            }
        }
    }
}

// =============================================================================
// PART 15 (V3 NEW): home_water_heater.stl — 80 gal (300 L) Indirect Double-Wall
// Stainless Domestic Water Heater (Ø610 x 1,580 mm) seated strictly inside the
// Insulated Basement Thermal Room (Z < 0, behind partition, ZERO clash!):
//   - Cutaway stainless outer jacket showing internal helical copper heat coil
//   - 120 F Anti-Scald TMV mixing valve, T&P relief line, expansion tank
//   - Insulated DHW supply/return bulkhead risers climbing cleanly to Z = -22 mm
// BBox: X in [+75, +685], Y in [+1035, +1890], Z in [-2412, -22] (strictly Z < 0)
// =============================================================================
module home_water_heater() {
    wx   = DHW_TANK_XY[0]; // +380.0 mm
    wy   = DHW_TANK_XY[1]; // +1340.0 mm
    z0   = -2412.0;        // Seated solidly on Basement Thermal Room plinth
    td   = DHW_TANK_D;     // 610.0 mm OD
    th   = DHW_TANK_H;     // 1580.0 mm tank height (Z = -2360 .. -780)
    z_b  = z0 + 52.0;      // -2360.0 mm tank bottom dome base
    z_t  = z_b + th;       // -780.0 mm tank top shoulder

    union() {
        // 1. Brushed Stainless 80-gal Insulated Jacket with Front Cutaway Window + Support Skirt
        color(COL_DHW_STAINLESS)
        union() {
            // Circular structural steel plinth skirt grounded to Z = -2412
            translate([wx, wy, z0 + 36.0])
                cylinder(h = 72.0, d = td - 36.0, center = true, $fn = 28);

            // Main Ø610 x 1,580 mm double-wall insulated stainless water heater cylinder
            // with clean front cutaway opening (-Y facing Type 3 doorway) revealing copper coil!
            difference() {
                union() {
                    translate([wx, wy, z_b])
                        cylinder(h = th, d = td, $fn = 32);
                    // Top spun-stainless dome cap
                    translate([wx, wy, z_t - 4.0])
                        cylinder(h = 64.0, d1 = td, d2 = td - 140.0, $fn = 32);
                }

                // Interior cutaway cavity (leaves 48 mm double-wall polyurethane insulation shell!)
                translate([wx, wy, z_b + 110.0])
                    cylinder(h = th - 220.0, d = td - 96.0, $fn = 28);

                // Front cutaway viewing window (-Y quadrant facing doorway & camera!)
                translate([wx, wy - td * 0.34, z_b + th * 0.48])
                    cube([td * 0.66, td * 0.56, th * 0.64], center = true);
            }

            // Potable Thermal Expansion Tank mounted behind tank crown (Y in [1670, 1890])
            translate([wx, wy + 440.0, z_t - 260.0])
                cylinder(h = 340.0, d = 220.0, center = true, $fn = 20);
            // Expansion tank bracket arm joining main tank rear
            translate([wx, wy + 340.0, z_t - 260.0])
                cube([90.0, 220.0, 64.0], center = true);
            // Expansion tank tee feeder pipe to top cold manifold
            translate([wx, wy + 440.0, z_t - 20.0])
                cylinder(h = 180.0, d = 42.0, center = true, $fn = 14);
            translate([wx + 80.0, wy + 250.0, z_t + 60.0])
                rotate([90, 0, -22])
                    cylinder(h = 440.0, d = 40.0, center = true, $fn = 14);
        }

        // 2. Internal Helical Double-Wall Copper Indirect Heat-Exchange Coil (visible inside cutaway!)
        color(COL_DHW_COPPER_COIL)
        union() {
            // 7 stacked toroidal/helical finned copper heat-exchanger rings inside lower/mid tank
            for (k = [0 : 6]) {
                zc = z_b + 210.0 + k * 135.0;
                translate([wx, wy, zc])
                    rotate_extrude($fn = 24)
                        translate([172.0, 0, 0])
                            circle(d = 46.0, $fn = 12);
            }
            // Internal vertical copper coil manifold spine joining all 7 helical loops cleanly
            for (sx = [-172.0, +172.0]) {
                translate([wx + sx, wy, z_b + 615.0])
                    cylinder(h = 860.0, d = 42.0, center = true, $fn = 12);
            }
            // Side indirect heat-exchanger inlet & outlet brass flange stubs solidly joining coil to jacket
            for (zp = [z_b + 280.0, z_b + 880.0]) {
                translate([wx, wy - td / 2.0 + 95.0, zp])
                    rotate([90, 0, 0])
                        cylinder(h = 260.0, d = 56.0, center = true, $fn = 16);
            }
        }

        // 3. Top 120 F Anti-Scald TMV Mixing Valve, T&P Relief Line & Insulated DHW Ceiling Risers!
        color(COL_DIVERTER_BRASS)
        union() {
            // 120 F Thermostatic Mixing Valve (TMV) brass manifold block on top of tank
            translate([wx - 60.0, wy - 40.0, z_t + 165.0])
                cube([190.0, 96.0, 96.0], center = true);
            // TMV temperature adjustment cap knob
            translate([wx - 60.0, wy - 105.0, z_t + 165.0])
                rotate([90, 0, 0])
                    cylinder(h = 56.0, d = 72.0, center = true, $fn = 18);
            // Hot outlet & cold inlet vertical brass nipples into tank dome
            for (sx = [-110.0, +110.0]) {
                translate([wx + sx, wy - 40.0, z_t + 90.0])
                    cylinder(h = 170.0, d = 52.0, center = true, $fn = 16);
            }
            // Cross-over tempering cold-bypass bridge into TMV
            translate([wx + 10.0, wy - 40.0, z_t + 165.0])
                rotate([0, 90, 0])
                    cylinder(h = 220.0, d = 44.0, center = true, $fn = 14);
            // Side T&P Safety Relief Valve + vertical floor discharge pipe
            translate([wx + td / 2.0 - 10.0, wy, z_t - 180.0])
                rotate([0, 90, 0])
                    cylinder(h = 90.0, d = 48.0, center = true, $fn = 14);
            translate([wx + td / 2.0 + 18.0, wy, z_b + 720.0])
                cylinder(h = 1380.0, d = 34.0, center = true, $fn = 14);
        }

        // 4. Insulated DHW Supply (120 F Hot) & Cold Return Risers up to Ceiling Bulkhead (Z = -22 < 0!)
        color(COL_HVAC_HOT)
        union() {
            // 120 F Insulated Hot DHW Supply Riser climbing straight to First & Second Floor bulkhead
            translate([wx - 110.0, wy - 40.0, (z_t + 180.0 + (-26.0)) / 2.0])
                cylinder(h = (-26.0) - (z_t + 180.0), d = 76.0, center = true, $fn = 18);
            // Ceiling bulkhead firestop/insulation collar (Z_max = -22 mm strictly < 0!)
            translate([wx - 110.0, wy - 40.0, -44.0])
                cylinder(h = 44.0, d = 136.0, center = true, $fn = 18);
        }
        color(COL_HVAC_COOL)
        union() {
            // Insulated Cold Domestic Feed / Recirculation Return Riser to ceiling bulkhead
            translate([wx + 110.0, wy - 40.0, (z_t + 160.0 + (-26.0)) / 2.0])
                cylinder(h = (-26.0) - (z_t + 160.0), d = 72.0, center = true, $fn = 18);
            translate([wx + 110.0, wy - 40.0, -44.0])
                cylinder(h = 44.0, d = 132.0, center = true, $fn = 18);
        }
    }
}

// =============================================================================
// PART 16 (V3 NEW): home_thermal_dampers.stl
//   (a) Winter-Only Floor Heat Isolation Damper seated right at the Thermal
//       Room ceiling bulkhead before First & Second Floor underfloor plenums!
//   (b) Short Insulated Year-Round On-Demand DHW Heat-Exchange Loop (air-to-
//       water coil box + ECM circulator pump + insulated supply/return loop)
//       linking Carbon Vault & Pellet Burner directly to the 80-gal Water Heater
//       strictly inside the Thermal Room (Z < 0)!
// =============================================================================
module home_thermal_dampers() {
    union() {
        // (A) WINTER-ONLY FLOOR HEAT ISOLATION DAMPER AT THERMAL ROOM CEILING BULKHEAD
        //     Sits right inside the partition ceiling bulkhead aperture (X = 120, Y = -560, Z = -185)
        color(COL_DAMPER_ANODIZED)
        union() {
            // Heavy insulated rectangular damper frame straddling the partition bulkhead
            difference() {
                translate([120.0, THERMAL_ROOM_PARTITION_Y, -185.0])
                    cube([276.0, THERMAL_ROOM_WALL_T + 96.0, 176.0], center = true);
                translate([120.0, THERMAL_ROOM_PARTITION_Y, -185.0])
                    cube([224.0, THERMAL_ROOM_WALL_T + 120.0, 124.0], center = true);
            }
            // Twin opposing insulated airtight steel sealing damper blades (shown CLOSED/angled)
            for (dz_b = [-28.0, +28.0]) {
                translate([120.0, THERMAL_ROOM_PARTITION_Y, -185.0 + dz_b])
                    rotate([14, 0, 0])
                        cube([222.0, 18.0, 54.0], center = true);
            }
            // External motorized spring-return actuator box & position lever on front face!
            translate([285.0, THERMAL_ROOM_PARTITION_Y - 120.0, -185.0])
                cube([92.0, 110.0, 120.0], center = true);
            translate([120.0, THERMAL_ROOM_PARTITION_Y - 155.0, -185.0])
                rotate([90, 0, 0])
                    cylinder(h = 46.0, d = 42.0, center = true, $fn = 16);
            // Secondary rear-riser Winter-Only Isolation Damper on rear HVAC trunk (X = -220, Y = +1780)
            translate([-220.0, 1780.0, -240.0])
                cube([320.0, 300.0, 170.0], center = true);
            translate([-400.0, 1780.0, -240.0])
                cube([90.0, 120.0, 110.0], center = true);
        }

        // (B) ON-DEMAND DHW HEAT-EXCHANGE LOOP (AIR-TO-WATER COIL + ECM CIRCULATOR + DUCTS)
        //     Bridges Carbon Vault (X = -32) & Pellet Burner (X = +640) -> 80-gal Water Heater (Y = +1035)!
        color(COL_DAMPER_ANODIZED)
        union() {
            // Insulated Air-to-Water DHW Heat-Exchanger Coil Cabinet (X in [+100, +420], Y in [+420, +760])
            translate([260.0, 590.0, -1420.0])
                cube([320.0, 340.0, 460.0], center = true);
            // Motorized On-Demand DHW Air-Inlet Damper Collar facing Carbon Vault right flange
            translate([35.0, 500.0, -1320.0])
                rotate([0, 90, 0])
                    cylinder(h = 160.0, d = 220.0, center = true, $fn = 18);
            // Backup Pellet Burner Coupling Bridge into DHW Coil Cabinet (X = +420..+640)
            translate([530.0, 500.0, -1320.0])
                rotate([0, 90, 0])
                    cylinder(h = 240.0, d = 210.0, center = true, $fn = 18);
            // Vertical bypass feeder duct linking DHW coil cabinet to upper Winter Floor Plenum header
            translate([260.0, 590.0, -960.0])
                cylinder(h = 480.0, d = 190.0, center = true, $fn = 18);
        }

        // ECM Variable-Speed Hydronic Circulator Pump & Insulated Copper DHW Loop Pipes
        color(COL_DHW_COPPER_COIL)
        union() {
            // ECM Circulator volute + brushless motor housing (X = 380, Y = 860, Z = -1520)
            translate([380.0, 860.0, -1520.0])
                rotate([0, 90, 0])
                    cylinder(h = 150.0, d = 150.0, center = true, $fn = 20);
            translate([490.0, 860.0, -1520.0])
                rotate([0, 90, 0])
                    cylinder(h = 130.0, d = 110.0, center = true, $fn = 18);

            // Insulated copper hydronic hot supply loop (Heat Exchanger -> Water Heater upper coil port)
            translate([380.0, 860.0, -1480.0])
                rotate([90, 0, 0])
                    cylinder(h = 440.0, d = 54.0, center = true, $fn = 16);
            // Insulated copper hydronic return loop (Water Heater lower coil port -> ECM -> Heat Exchanger)
            translate([380.0, 860.0, -2080.0])
                rotate([90, 0, 0])
                    cylinder(h = 440.0, d = 54.0, center = true, $fn = 16);
            translate([380.0, 660.0, -1780.0])
                cylinder(h = 640.0, d = 54.0, center = true, $fn = 16);
        }
    }
}

// =============================================================================
// PART 17 (V3 NEW): home_outlet_blocks.stl — Visible Built-In Household Outlet
// Wall Blocks Mounted on First & Second Floor Interior Cutaway Walls!
// (120V NEMA 5-15 Duplex + Dual 100W USB-C PD + Plug-Together Busbar Strips)
// =============================================================================
module _single_home_outlet_unit() {
    // Local frame: +X = outward wall normal, so interior room faces -X!
    // Unit sits flush on inner wall surface (x = -HOME_WALL_T) protruding 28 mm into interior.
    union() {
        // Recessed architectural wall block highlight panel (580 x 350 mm course module face)
        color(COL_HOME_SWAP_BLOCK)
        translate([-HOME_WALL_T - 6.0, 0, 0])
            cube([24.0, WALL_BLOCK_W, WALL_BLOCK_H], center = true);

        // Dual isolated horizontal plug-together busbar trace ribs (48V DC lower, 120V AC upper)
        color(COL_PLUG_DC_AMBER)
        translate([-HOME_WALL_T - 19.0, 0, PLUG_DC_Z_OFFSET])
            cube([12.0, WALL_BLOCK_W + 40.0, 18.0], center = true);
        color(COL_PLUG_AC_EMERALD)
        translate([-HOME_WALL_T - 19.0, 0, PLUG_AC_Z_OFFSET])
            cube([12.0, WALL_BLOCK_W + 40.0, 18.0], center = true);

        // Crisp NEMA Dual-Gang Wall Faceplate (148 x 148 mm) + 120V Duplex + USB-C PD modules
        color(COL_OUTLET_FACEPLATE)
        difference() {
            union() {
                translate([-HOME_WALL_T - 20.0, 0, 0])
                    cube([18.0, OUTLET_BOX_W + 34.0, OUTLET_BOX_H + 34.0], center = true);
                for (sy = [-32.0, +32.0]) {
                    translate([-HOME_WALL_T - 28.0, sy, 0])
                        cube([10.0, 42.0, 82.0], center = true);
                }
            }
            // Duplex 120V blade slots & USB-C ports carved crisply into faceplate
            for (dz = [-20.0, +20.0]) {
                translate([-HOME_WALL_T - 32.0, -32.0, dz])
                    cube([12.0, 18.0, 12.0], center = true);
                translate([-HOME_WALL_T - 32.0, +32.0, dz])
                    cube([12.0, 18.0, 7.0], center = true);
            }
        }
    }
}

module home_outlet_blocks() {
    union() {
        // First Floor Interior Built-In Outlet Wall Blocks (Z = 640 mm — waist/receptacle height!)
        // Face 1 (Rear Center interior wall, wide-open solid wall facing cutaway camera!)
        for (u = [-700.0, +460.0]) {
            on_hex_face(HOME_HEX_FLAT_W, 1)
                translate([0, u, 640.0])
                    _single_home_outlet_unit();
        }
        // Face 3 (Left interior wall, cleanly below window sill Z = 860 mm)
        on_hex_face(HOME_HEX_FLAT_W, 3)
            translate([0, +240.0, 620.0])
                _single_home_outlet_unit();

        // Second Floor Interior Built-In Outlet Wall Blocks (Z = 3300 mm — cleanly below window sills!)
        for (u = [-700.0, +620.0]) {
            on_hex_face(HOME_HEX_FLAT_W, 1)
                translate([0, u, 3320.0])
                    _single_home_outlet_unit();
        }
        on_hex_face(HOME_HEX_FLAT_W, 2)
            translate([0, +620.0, 3300.0])
                _single_home_outlet_unit();
    }
}

// =============================================================================
// Full 3-Level Assembled Home & Basement Cutaway Convenience Assemblies
// =============================================================================
module lego_home_3level_assembled(
    swap_offset  = 0.0,
    rotor_angle  = 18.0,
    show_earth   = true,
    show_upper   = true,
    show_ground  = true,
    show_roof    = true
) {
    if (show_earth) {
        home_earth_cutaway();
    }
    home_level_underground();
    home_thermal_room_partition();
    home_carbon_vault();
    home_carbon_blocks();
    home_water_heater();
    home_pellet_burner();
    home_thermal_dampers();
    home_hvac_hot_air();
    home_hvac_cooling();

    if (show_ground) {
        home_level_ground();
        home_swap_block(swap_offset = swap_offset);
    }
    if (show_upper) {
        home_level_upper();
    }
    if (show_ground || show_upper) {
        home_outlet_blocks();
    }
    if (show_roof) {
        home_solar_array();
        home_wind_mast();
        translate(HOME_WIND_HUB_MM)
            home_wind_rotor(rotor_angle = rotor_angle);
    }
}

// Dedicated Basement Carbon Thermal Core + Insulated Thermal Room + 80-gal Water Heater + Dampers View
module basement_thermal_hvac_assembly() {
    home_earth_cutaway();
    home_level_underground();
    home_thermal_room_partition();
    home_carbon_vault();
    home_carbon_blocks();
    home_water_heater();
    home_pellet_burner();
    home_thermal_dampers();
    // Clip tall upper-floor HVAC risers right at Z = +450 mm for dramatic unobstructed Basement closeup!
    intersection() {
        union() {
            home_hvac_hot_air();
            home_hvac_cooling();
        }
        translate([0, 0, -1200.0])
            cube([12000.0, 10000.0, 3500.0], center = true);
    }
}

// Dedicated V3 Super-Insulated Basement Thermal Room Closeup (clean front-angle view without outer earth clutter!)
module basement_thermal_room_assembly() {
    home_level_underground();
    home_thermal_room_partition();
    home_carbon_vault();
    home_carbon_blocks();
    home_water_heater();
    home_pellet_burner();
    home_thermal_dampers();
    intersection() {
        union() {
            home_hvac_hot_air();
            home_hvac_cooling();
        }
        translate([0, 0, -1200.0])
            cube([9000.0, 8000.0, 2600.0], center = true);
    }
}
