// =============================================================================
// modules/shipping_pallet.scad — Standardized Pickup / Semi Freight Pallet Prop
// Demonstrates factory-printed HexCell structural battery LEGO block logistics:
//   - Standard 1200 x 1000 x 144 mm 4-way forklift freight pallet (Z = 0..144)
//   - 10 nested canonical 300 mm flat-to-flat HexCell LEGO blocks per layer
//   - 7 stacked layers = 70 Type 1A pavers (~669 kg blocks + 22 kg pallet = 691 kg gross)
//   - Any single V4 pallet (<= 712 kg gross) fits a standard half-ton pickup bed!
//   - Zero overhang on universal 1,200 x 1,000 mm ISO / semi / rail pallet!
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>

// Exact 10 nested canonical HexCell block XY centers strictly inside 1200 x 1000 mm
// Flat-top hex pitch: dx = 303 * sqrt(3)/2 = 262.406 mm, dy = 303.0 mm
// Outer span: X in [-566.8, +566.8] (1133.6 mm <= 1200), Y in [-453.0, +453.0] (906 mm <= 1000)
function pallet_layer_block_xy() =
    let(
        pitch = hex_tile_pitch(TILE_FLAT_TO_FLAT, TILE_JOINT_GAP),
        dx    = pitch * sqrt(3) / 2.0,
        dy    = pitch
    )
    [
        // Column 0 (x = -1.5 * dx = -393.6 mm)
        [-1.5 * dx, -0.5 * dy],
        [-1.5 * dx,  0.5 * dy],
        // Column 1 (x = -0.5 * dx = -131.2 mm)
        [-0.5 * dx, -1.0 * dy],
        [-0.5 * dx,  0.0],
        [-0.5 * dx,  1.0 * dy],
        // Column 2 (x = +0.5 * dx = +131.2 mm)
        [ 0.5 * dx, -0.5 * dy],
        [ 0.5 * dx,  0.5 * dy],
        // Column 3 (x = +1.5 * dx = +393.6 mm)
        [ 1.5 * dx, -1.0 * dy],
        [ 1.5 * dx,  0.0],
        [ 1.5 * dx,  1.0 * dy]
    ];

// Lightweight architectural HexCell LEGO block for multi-layer pallet stacking
// Preserves exact 300 x 60 mm hex footprint, recessed side busbar pockets,
// horizontal course seam bevel, vertical LEGO bosses on top, and center diverter hub.
module _pallet_hex_block(show_top_detail = false) {
    flat_w = TILE_FLAT_TO_FLAT;
    h      = TILE_HEIGHT;
    r_boss = LEGO_BOSS_RADIUS;

    union() {
        difference() {
            union() {
                // Main structural concrete hex prism with crisp top/bottom bevels
                translate([0, 0, 2.0])
                    linear_extrude(height = h - 4.0)
                        hex_2d(flat_w, TILE_CORNER_CHAMFER);

                // Bottom chamfered lead-in
                hull() {
                    translate([0, 0, 0.0])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w - 3.0, TILE_CORNER_CHAMFER - 1.0);
                    translate([0, 0, 2.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w, TILE_CORNER_CHAMFER);
                }

                // Top drainage rim bevel
                hull() {
                    translate([0, 0, h - 2.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w, TILE_CORNER_CHAMFER);
                    translate([0, 0, h - 0.1])
                        linear_extrude(height = 0.1)
                            hex_2d(flat_w - 4.0, TILE_CORNER_CHAMFER - 1.2);
                }
            }

            // 6 signature recessed side busbar pockets (instant visual HexCell identity!)
            for (fi = [0 : 5]) {
                on_hex_face(flat_w, fi)
                    translate([-4.0, 0, h / 2.0])
                        cube([10.0, BUSBAR_RECESS_W, BUSBAR_RECESS_H], center = true);
            }

            if (show_top_detail) {
                // Central plumber airflow diverter pocket
                translate([0, 0, h - 4.0])
                    cylinder(h = 5.0, d = DIVERTER_CHAMBER_D, $fn = 18);
            }
        }

        // Exposed vertical LEGO alignment bosses & central brass diverter hub on top course
        if (show_top_detail) {
            for (k = [0 : 5]) {
                rotate([0, 0, k * 60.0])
                    translate([r_boss, 0, h - 0.5])
                        cylinder(
                            h  = LEGO_BOSS_PROUD_H + 0.5,
                            d1 = LEGO_BOSS_BASE_D,
                            d2 = LEGO_BOSS_TOP_D,
                            $fn = 12
                        );
            }
            // Plumber diverter cap seated cleanly in top center
            translate([0, 0, h - 4.2])
                cylinder(h = 4.9, d = DIVERTER_BODY_D - 2.0, $fn = 18);
            translate([0, 0, h + 0.5])
                cylinder(h = 0.9, d = 20.0, $fn = 6);
        }
    }
}

// Standard 1200 x 1000 x 144 mm 4-Way Forklift Timber Freight Pallet (Z = 0..144)
// Deliberate 1.0 mm non-coplanar dimensional inset on spacer blocks & stringers avoids
// any float32 STL coplanar pinch edges -> guaranteed 0 non-manifold edges!
module _timber_freight_pallet() {
    pl = PALLET_L;
    pw = PALLET_W;
    bot_h = 22.0;
    blk_h = 78.0;
    str_h = 22.0;
    top_h = 22.0; // Total = 22 + 78 + 22 + 22 = 144 mm exact!

    color(COL_PALLET_WOOD)
    union() {
        // 3 bottom runner skids along X (Y = -440, 0, +440) seated dead-flat on Z = 0
        for (y = [-440.0, 0.0, 440.0]) {
            translate([0, y, bot_h / 2.0])
                cube([pl, 120.0, bot_h], center = true);
        }

        // 9 solid spacer blocks inset 2 mm from runner/stringer edges (zero coplanar faces!)
        for (x = [-520.0, 0.0, 520.0]) {
            for (y = [-440.0, 0.0, 440.0]) {
                translate([x, y, bot_h + blk_h / 2.0])
                    cube([154.0, 114.0, blk_h + 2.0], center = true);
            }
        }

        // 3 transverse stringer boards along Y (X = -520, 0, +520)
        for (x = [-520.0, 0.0, 520.0]) {
            translate([x, 0, bot_h + blk_h + str_h / 2.0])
                cube([158.0, pw - 2.0, str_h + 2.0], center = true);
        }

        // 7 top deck planks along X spanning Y = -440 .. +440 (Z = 122 .. 144 mm)
        for (i = [0 : 6]) {
            y = -440.0 + i * (880.0 / 6.0);
            translate([0, y, PALLET_H - top_h / 2.0])
                cube([pl, 116.0, top_h], center = true);
        }
    }
}

// Tensioned Freight Strapping Bands hugging the actual nested HexCell columns tightly!
// Zero floating outer cage, zero coplanar overlaps -> 100% watertight manifold!
module _pallet_strapping_and_guards(n_layers = PALLET_STACK_LAYERS) {
    pitch  = hex_tile_pitch(TILE_FLAT_TO_FLAT, TILE_JOINT_GAP);
    dx     = pitch * sqrt(3) / 2.0; // 262.406 mm
    dy     = pitch;                 // 303.0 mm
    z_deck = PALLET_H;              // 144.0 mm
    z_top  = z_deck + n_layers * TILE_HEIGHT; // 624.0 mm

    band_t = 6.0;
    band_w = 26.0;

    // Exact tight bounding contact coordinates of the hex columns under each strap:
    // Transverse straps at X = -0.5*dx (-131.2) and +1.5*dx (+393.6) sit dead-center on
    // the 3-block columns whose flat faces reach Y = +/- 453.0 mm!
    y_edge = 453.5;

    // Longitudinal straps at Y = -0.5*dy (-151.5) and +0.5*dy (+151.5):
    // Leftmost Col 0 vertex at y = +/-151.5 reaches X = -393.6 - 168.0 = -561.6 mm;
    // Rightmost Col 3 sloped edge at y = +/-151.5 reaches X = +393.6 + 150.0 = +543.6 mm!
    x_left  = -564.0;
    x_right =  546.0;
    x_mid   = (x_left + x_right) / 2.0;
    x_span  = (x_right - x_left);

    color([0.14, 0.16, 0.20])
    union() {
        // 1. Two tight transverse freight strapping loops along Y hugging the 3-block columns!
        for (x_col = [-0.5 * dx, 1.5 * dx]) {
            // Top strap resting cleanly across the stacked hex caps (with top edge protector pads)
            translate([x_col, 0, z_top + band_t / 2.0 + 1.0])
                cube([band_w, 2 * y_edge + 2 * band_t, band_t], center = true);
            // Bottom return strap tucked cleanly under top deck boards (Z = 114..120)
            translate([x_col, 0, z_deck - 27.0])
                cube([band_w, 2 * y_edge + 2 * band_t, band_t], center = true);
            // Front & back vertical strap legs hugging the flat hex faces directly!
            for (s = [-1, 1]) {
                translate([x_col, s * (y_edge + band_t / 2.0), (z_deck - 27.0 + z_top + 4.0) / 2.0])
                    cube([band_w, band_t, (z_top - z_deck) + 34.0], center = true);
                // Molded corner tension buckle / edge protector pad at top shoulder
                translate([x_col, s * (y_edge - 4.0), z_top - 4.0])
                    cube([band_w + 14.0, 26.0, 22.0], center = true);
            }
        }

        // 2. Two tight longitudinal freight strapping loops along X (at Y = +/- 151.5 mm)
        //    Offset +7 mm higher on top & -7 mm lower under deck -> zero coplanar intersections!
        for (y_row = [-0.5 * dy, 0.5 * dy]) {
            // Top longitudinal strap
            translate([x_mid, y_row, z_top + band_t / 2.0 + 7.5])
                cube([x_span + 2 * band_t, band_w, band_t], center = true);
            // Bottom return strap under pallet deck
            translate([x_mid, y_row, z_deck - 34.0])
                cube([x_span + 2 * band_t, band_w, band_t], center = true);
            // Left vertical strap leg hugging Col 0 vertex
            translate([x_left - band_t / 2.0, y_row, (z_deck - 34.0 + z_top + 10.5) / 2.0])
                cube([band_t, band_w, (z_top - z_deck) + 48.0], center = true);
            // Right vertical strap leg hugging Col 3 flat/chamfer edge
            translate([x_right + band_t / 2.0, y_row, (z_deck - 34.0 + z_top + 10.5) / 2.0])
                cube([band_t, band_w, (z_top - z_deck) + 48.0], center = true);
            // Left & right top shoulder protector pads
            translate([x_left + 4.0, y_row, z_top + 2.0])
                cube([28.0, band_w + 14.0, 22.0], center = true);
            translate([x_right - 4.0, y_row, z_top + 2.0])
                cube([28.0, band_w + 14.0, 22.0], center = true);
        }
    }
}

// ---------- Exportable Part & Assembly: Loaded HexCell Freight Shipping Pallet ----------
module shipping_pallet_stack(n_layers = PALLET_STACK_LAYERS) {
    coords = pallet_layer_block_xy();

    union() {
        // 1. Timber 4-way forklift freight pallet (1200 x 1000 x 144 mm, Z = 0..144)
        _timber_freight_pallet();

        // 2. Stacked layers of factory-printed HexCell structural battery LEGO blocks
        color(COL_CONCRETE_WALL)
        for (lyr = [0 : n_layers - 1]) {
            z_base = PALLET_H + lyr * TILE_HEIGHT - 0.3;
            is_top = (lyr == n_layers - 1);
            for (xy = coords) {
                translate([xy[0], xy[1], z_base])
                    _pallet_hex_block(show_top_detail = is_top);
            }
        }

        // 3. Tight tensioned freight strapping bands & shoulder protectors
        _pallet_strapping_and_guards(n_layers = n_layers);
    }
}

module shipping_pallet_assembled(n_layers = PALLET_STACK_LAYERS) {
    shipping_pallet_stack(n_layers = n_layers);
}
