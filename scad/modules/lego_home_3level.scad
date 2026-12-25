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
    z0             = 0.0,
    z1             = 2475.0,
    flat_w         = HOME_HEX_FLAT_W,
    wall_t         = HOME_WALL_T,
    n_courses      = 7,
    keep_swap_wing = false,
    with_windows   = true,
    with_top_boss  = true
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

            // Architectural recessed window openings on Faces 0, 2, 3 (above-ground levels)
            if (with_windows) {
                for (fi = [0, 2, 3]) {
                    on_hex_face(flat_w, fi) {
                        translate([-wall_t / 2.0, 0.0, z0 + h_wall * 0.54])
                            cube([wall_t + 80.0, 1520.0, 1180.0], center = true);
                    }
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
        for (y_tube = [-550.0, 150.0]) {
            translate([-3700.0, y_tube, -2050.0])
                rotate([0, 90, 0])
                    cylinder(h = 2700.0, d = 310.0, center = true, $fn = 20);
        }
        // Cutaway front window into the front earth-tube trench so viewers see the cyan tube underground!
        translate([-3850.0, -1050.0, -2050.0])
            cube([2100.0, 980.0, 420.0], center = true);
        // Vertical snorkel bore at yard intake edge (X = -4850)
        translate([-4850.0, -200.0, -1025.0])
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

        // 4. Low refractory-concrete equipment plinth pads for Carbon Vault & Pellet Furnace
        translate([-950.0, 550.0, z_flr + 18.0])
            cube([2020.0, 2020.0, 38.0], center = true);
        translate([1150.0, 750.0, z_flr + 18.0])
            cube([1320.0, 1120.0, 38.0], center = true);

        // 5. Rear mechanical bay structural divider half-wall
        translate([220.0, 1620.0, z_flr + 980.0])
            cube([180.0, 1100.0, 1960.0], center = true);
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

        // 2. Stacked HexCell LEGO walls + window mullions + Face 5 Swap-Out Block Wing!
        _stacked_lego_hex_walls(
            z0             = z_flr,
            z1             = z_top - 26.0,
            flat_w         = HOME_HEX_FLAT_W,
            wall_t         = HOME_WALL_T,
            n_courses      = 7,
            keep_swap_wing = true,
            with_windows   = true,
            with_top_boss  = true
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

        // 2. Stacked HexCell LEGO upper walls + panoramic window mullions
        _stacked_lego_hex_walls(
            z0             = z_flr,
            z1             = z_roof0,
            flat_w         = HOME_HEX_FLAT_W,
            wall_t         = HOME_WALL_T,
            n_courses      = 7,
            keep_swap_wing = false,
            with_windows   = true,
            with_top_boss  = false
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
// Thick rockwool + refractory insulated enclosure strictly enclosing carbon blocks!
// BBox: X in [-1900, 0], Y in [-400, +1500], Z in [-2412, -612] (strictly Z < 0)
// =============================================================================
module home_carbon_vault() {
    cx = -950.0;
    cy =  550.0;
    z0 = -2412.0;
    w  = 1900.0;
    d  = 1900.0;
    h  = 1800.0;
    wt = 220.0; // Thick multi-layer refractory brick + rockwool thermal insulation

    color(COL_CARBON_VAULT)
    translate([cx, cy, z0])
    union() {
        difference() {
            // Heavy outer insulated steel-jacketed refractory vault box
            translate([0, 0, h / 2.0])
                cube([w, d, h], center = true);

            // Interior thermal storage cavity (1460 x 1460 x 1360 mm)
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

        // Side heat-exchanger flange collars (left intake, right hot-air / pellet coupling)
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
//   X in [-1610, -290], Y in [-110, +1210], Z in [-2152, -872]
// =============================================================================
module home_carbon_blocks() {
    cx = -950.0;
    cy =  550.0;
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
// Strictly in Basement (Z = -2412 .. -220 mm): hopper, screw auger, combustion
// chamber with firebox view slit, heat-exchanger coupling to carbon vault, & flue!
// =============================================================================
module home_pellet_burner() {
    z0 = -2412.0;

    color(COL_PELLET_BURNER)
    union() {
        // 1. Main insulated cast-iron/steel combustion furnace cabinet (X = 640..1280, Y = 340..1120)
        difference() {
            translate([960.0, 730.0, z0 + 680.0])
                cube([640.0, 780.0, 1360.0], center = true);

            // Recessed front glowing firebox inspection slit & ash drawer reveal
            translate([960.0, 340.0, z0 + 780.0])
                cube([320.0, 80.0, 240.0], center = true);
            translate([960.0, 340.0, z0 + 260.0])
                cube([420.0, 60.0, 160.0], center = true);
        }

        // Front cast-iron firebox door frame & handle
        translate([960.0, 330.0, z0 + 780.0])
            difference() {
                cube([380.0, 42.0, 300.0], center = true);
                cube([260.0, 60.0, 180.0], center = true);
            }

        // Top finned gas-to-air secondary heat exchanger dome
        translate([960.0, 730.0, z0 + 1480.0])
            cylinder(h = 260.0, d = 560.0, center = true, $fn = 24);

        // 2. 180 kg Conical Gravity Biomass Pellet Hopper (right of furnace, X = 1680, Y = 820)
        // Upper square/cylindrical storage bin
        translate([1680.0, 820.0, z0 + 1240.0])
            cube([680.0, 680.0, 740.0], center = true);
        // Sloped top hinged fill lid
        translate([1680.0, 820.0, z0 + 1630.0])
            cube([720.0, 720.0, 46.0], center = true);
        // Lower conical hopper funnel tapering down to auger trough
        hull() {
            translate([1680.0, 820.0, z0 + 880.0])
                cube([680.0, 680.0, 20.0], center = true);
            translate([1680.0, 820.0, z0 + 340.0])
                cube([220.0, 220.0, 20.0], center = true);
        }
        // 4 Hopper structural steel support legs grounded solidly to basement plinth
        for (sx = [-280.0, 280.0]) {
            for (sy = [-280.0, 280.0]) {
                translate([1680.0 + sx, 820.0 + sy, z0 + 440.0])
                    cube([54.0, 54.0, 880.0], center = true);
            }
        }

        // 3. Inclined Motorized Screw-Auger Pellet Feed Tube (hopper bottom -> burner firebox)
        hull() {
            translate([1660.0, 800.0, z0 + 380.0])
                sphere(d = 120.0, $fn = 16);
            translate([1240.0, 740.0, z0 + 760.0])
                sphere(d = 120.0, $fn = 16);
        }
        // Auger drive gearmotor housing at hopper base
        translate([1820.0, 800.0, z0 + 360.0])
            rotate([0, 90, 0])
                cylinder(h = 220.0, d = 160.0, center = true, $fn = 16);

        // 4. Insulated Heat-Exchanger Coupling Duct into Superheated Carbon Vault (X = 0..660)
        translate([320.0, 730.0, z0 + 1120.0])
            rotate([0, 90, 0])
                cylinder(h = 680.0, d = 260.0, center = true, $fn = 20);
        // Flanged joint rings
        for (xf = [40.0, 600.0]) {
            translate([xf, 730.0, z0 + 1120.0])
                rotate([0, 90, 0])
                    cylinder(h = 36.0, d = 330.0, center = true, $fn = 20);
        }

        // 5. Double-Wall Insulated Stainless Flue Riser & Rear Balanced-Flue Exhaust Elbow (Z < 0)
        translate([960.0, 1210.0, z0 + 1320.0])
            rotate([90, 0, 0])
                cylinder(h = 260.0, d = 190.0, center = true, $fn = 18);
        translate([960.0, 1340.0, z0 + 1740.0])
            cylinder(h = 880.0, d = 200.0, center = true, $fn = 18);
        // Upper rear wall exhaust thimble stub (stays strictly Z <= -220 mm inside Basement)
        translate([960.0, 1780.0, z0 + 2080.0])
            rotate([90, 0, 0])
                cylinder(h = 920.0, d = 200.0, center = true, $fn = 18);
    }
}

// =============================================================================
// PART 9: home_hvac_hot_air.stl — Hot-Air Heat Exchanger, Plumber Diverter
// Manifold, Underfloor Radiant Plenums & Multi-Floor Rising Supply Ductwork
// =============================================================================
module home_hvac_hot_air() {
    color(COL_HVAC_HOT)
    union() {
        // 1. Hot-Air Extraction Plenum Box docked on Carbon Vault top-right outlet (Z = -1320..-980)
        translate([120.0, 360.0, -1160.0])
            cube([380.0, 420.0, 380.0], center = true);
        // Connecting insulated round duct from Carbon Vault side port into extraction plenum
        translate([-10.0, 360.0, -1160.0])
            rotate([0, 90, 0])
                cylinder(h = 260.0, d = 240.0, center = true, $fn = 20);

        // 2. Vertical Feed Trunk rising to Basement Ceiling Plumber Directional Diverter Manifold
        translate([120.0, 360.0, -760.0])
            cylinder(h = 560.0, d = 230.0, center = true, $fn = 20);

        // 3. PROMINENT PLUMBER-ACCESSIBLE QUARTER-TURN DIRECTIONAL AIRFLOW DIVERTER MANIFOLD
        //    (Positioned in open Basement front-center ceiling at X = 120, Y = -220, Z = -480 mm!)
        //    Allows plumber/HVAC tech to redirect hot air to Underfloor Heating Plenum vs. Risers!
        translate([120.0, 70.0, -480.0])
            rotate([90, 0, 0])
                cylinder(h = 620.0, d = 230.0, center = true, $fn = 20);
        // Heavy machined diverter valve barrel + flanges
        translate([120.0, -240.0, -480.0])
            cylinder(h = 290.0, d = 310.0, center = true, $fn = 24);
        // Front quarter-turn plumber T-wrench operating stem & lever facing the cutaway camera!
        translate([120.0, -415.0, -480.0])
            rotate([90, 0, 0])
                cylinder(h = 110.0, d = 64.0, center = true, $fn = 16);
        translate([120.0, -460.0, -480.0])
            rotate([0, 35, 0])
                cube([300.0, 36.0, 48.0], center = true);

        // 4. First Floor Underfloor Radiant Hot-Air Plenum Header & Branch Ducts (Z = -210 mm)
        //    Runs directly underneath First Floor structural deck slab!
        translate([120.0, -240.0, -300.0])
            cylinder(h = 240.0, d = 200.0, center = true, $fn = 18);
        translate([0.0, -240.0, -195.0])
            cube([2800.0, 190.0, 130.0], center = true);
        for (xb = [-1150.0, -380.0, 380.0, 1150.0]) {
            translate([xb, -580.0, -195.0])
                cube([160.0, 880.0, 120.0], center = true);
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
// + Cooling Coil / Bypass Blower + Underfloor & Through-Block Battery Cooling Ducts
// =============================================================================
module home_hvac_cooling() {
    color(COL_HVAC_COOL)
    union() {
        // 1. Above-Ground Hooded Fresh-Air Yard Intake Snorkel (X = -4850, Y = -200, Z = -2050..+460)
        translate([-4850.0, -200.0, -820.0])
            cylinder(h = 2500.0, d = 240.0, center = true, $fn = 20);
        // Rain hood cap on intake snorkel
        translate([-4850.0, -200.0, 460.0])
            cylinder(h = 120.0, d1 = 440.0, d2 = 160.0, center = true, $fn = 20);
        // Lower underground manifold header splitting into twin subsoil earth-tubes
        translate([-4850.0, -200.0, -2050.0])
            cube([280.0, 960.0, 280.0], center = true);

        // 2. Twin Buried Subsoil Earth-Coupled Cooling Tubes (X = -4850..-2250, Z = -2050 mm)
        //    Running through cool ~14.5 C deep earth with thermal-exchange stiffening ribs!
        for (yt = [-550.0, 150.0]) {
            translate([-3550.0, yt, -2050.0])
                rotate([0, 90, 0])
                    cylinder(h = 2640.0, d = 210.0, center = true, $fn = 20);
            // Heat-exchange corrugation rings visible in cutaway soil trench
            for (xr = [-4500.0 : 280.0 : -2600.0]) {
                translate([xr, yt, -2050.0])
                    rotate([0, 90, 0])
                        cylinder(h = 36.0, d = 258.0, center = true, $fn = 20);
            }
        }

        // 3. Basement Earth-Cooling Coil Box, HEPA Filter & Bypass Damper Blower (X = -2180, Y = -320)
        translate([-2200.0, -200.0, -2050.0])
            cube([380.0, 980.0, 320.0], center = true);
        // Vertical cooling coil & bypass blower cabinet grounded cleanly in basement
        translate([-2150.0, -680.0, -1820.0])
            cube([440.0, 480.0, 1080.0], center = true);
        // Centrifugal cold-air blower scroll housing
        translate([-2150.0, -680.0, -1120.0])
            rotate([90, 0, 0])
                cylinder(h = 320.0, d = 440.0, center = true, $fn = 22);

        // 4. Rising Cold-Air Trunk to Basement Plumber Cooling/Block-Cooling Diverter Valve!
        translate([-2150.0, -680.0, -820.0])
            cylinder(h = 680.0, d = 210.0, center = true, $fn = 18);
        // Horizontal cold-air header across Basement ceiling toward plumber diverter station
        translate([-1320.0, -680.0, -520.0])
            rotate([0, 90, 0])
                cylinder(h = 1720.0, d = 200.0, center = true, $fn = 18);

        // Plumber-Accessible Cold-Air Diverter Valve Body & Handle (X = -460, Y = -680, Z = -520)
        // Switches cool 14.5 C earth-tube air between Underfloor Cooling & Battery-Block Cooling!
        translate([-460.0, -680.0, -520.0])
            cylinder(h = 260.0, d = 280.0, center = true, $fn = 22);
        translate([-460.0, -840.0, -520.0])
            rotate([90, 0, 0])
                cylinder(h = 90.0, d = 56.0, center = true, $fn = 14);
        translate([-460.0, -885.0, -520.0])
            rotate([0, -35, 0])
                cube([260.0, 34.0, 44.0], center = true);

        // 5. Underfloor Cool-Air Branch feeding beneath First Floor structural deck (Z = -195 mm)
        translate([-460.0, -680.0, -340.0])
            cylinder(h = 280.0, d = 180.0, center = true, $fn = 18);
        translate([-950.0, -980.0, -195.0])
            cube([1450.0, 170.0, 115.0], center = true);

        // 6. Through-Block Structural Battery-Wall Cooling Header & Vertical Risers!
        //    Feeds cool subsoil air straight up through the stacked hex wall cooling risers!
        //    Left wall cooling riser (X = -2220, Y = +860, Z = -520 .. +4780 mm)
        translate([-2180.0, 100.0, -520.0])
            rotate([90, 0, 0])
                cylinder(h = 1600.0, d = 180.0, center = true, $fn = 18);
        translate([-2220.0, 860.0, 2130.0])
            cylinder(h = 5320.0, d = 165.0, center = true, $fn = 18);

        // Horizontal wall-block cooling manifold taps on First Floor (Z = 520, 1920) & Second Floor (Z = 3220, 4620)
        for (zt = [520.0, 1920.0, 3220.0, 4620.0]) {
            translate([-2220.0, 860.0, zt])
                rotate([90, 0, 30])
                    cylinder(h = 1120.0, d = 110.0, center = true, $fn = 14);
        }

        // Cool-air supply branch crossing rear ceiling into First & Second Floor living zones
        translate([-1540.0, 860.0, 2550.0])
            cube([1420.0, 160.0, 115.0], center = true);
        translate([-1540.0, 860.0, 4760.0])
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
    home_carbon_vault();
    home_carbon_blocks();
    home_pellet_burner();
    home_hvac_hot_air();
    home_hvac_cooling();

    if (show_ground) {
        home_level_ground();
        home_swap_block(swap_offset = swap_offset);
    }
    if (show_upper) {
        home_level_upper();
    }
    if (show_roof) {
        home_solar_array();
        home_wind_mast();
        translate(HOME_WIND_HUB_MM)
            home_wind_rotor(rotor_angle = rotor_angle);
    }
}

// Dedicated Basement Carbon Thermal Core + Pellet Burner + Plumber Diverter + Cooling Focus View
module basement_thermal_hvac_assembly() {
    home_earth_cutaway();
    home_level_underground();
    home_carbon_vault();
    home_carbon_blocks();
    home_pellet_burner();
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
