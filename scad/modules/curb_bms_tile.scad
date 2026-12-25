// =============================================================================
// modules/curb_bms_tile.scad — Perimeter 48V Smart BMS & SHM Junction Curb Tile
// Architectural straight-back concrete curb block mating cleanly to Face 1 (+Y)
// of a hex paver array via identical poka-yoke shear tongues & recessed busbar.
// Centered at (X=0, Y=0), bottom at Z=0. Front mating face lies at Y = -CURB_DEPTH/2.
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>
use <interlock_busbar.scad>

// ---------- 1. Architectural Concrete Curb Housing ----------
module curb_bms_housing() {
    cw = CURB_WIDTH;   // 300 mm
    cd = CURB_DEPTH;   // 160 mm (y = -80 .. +80)
    ch = CURB_HEIGHT;  // 96 mm
    y_front = -cd / 2.0; // -80 mm (mating face)

    color(COL_CURB_HOUSING)
    difference() {
        union() {
            // Main chamfered architectural concrete curb monolith
            hull() {
                // Base footprint (z = 0 .. ch - 10)
                linear_extrude(height = ch - 10.0)
                    polygon(points = [
                        [-cw/2 + 10,  y_front],
                        [ cw/2 - 10,  y_front],
                        [ cw/2,       y_front + 14],
                        [ cw/2,       cd/2 - 8],
                        [ cw/2 - 8,   cd/2],
                        [-cw/2 + 8,   cd/2],
                        [-cw/2,       cd/2 - 8],
                        [-cw/2,       y_front + 14]
                    ]);
                // Beveled curb crown (z = ch - 0.1 .. ch)
                translate([0, 3.0, ch - 0.1])
                    linear_extrude(height = 0.1)
                        polygon(points = [
                            [-cw/2 + 14,  y_front + 6],
                            [ cw/2 - 14,  y_front + 6],
                            [ cw/2 - 5,   y_front + 18],
                            [ cw/2 - 5,   cd/2 - 12],
                            [ cw/2 - 12,  cd/2 - 5],
                            [-cw/2 + 12,  cd/2 - 5],
                            [-cw/2 + 5,   cd/2 - 12],
                            [-cw/2 + 5,   y_front + 18]
                        ]);
            }

            // Twin Positive poka-yoke shear tongues protruding along -Y from y_front = -80 mm
            // Mates cleanly with Face 1 (+Y, Negative sockets) of the adjacent hex paver tile!
            translate([0, y_front, 2.0])
                rotate([0, 0, -90])
                    linear_extrude(height = TILE_HEIGHT - TILE_TOP_BEVEL - 2.0)
                        face_twin_tongues_2d();
        }

        // Front recessed busbar pocket at y_front = -80 mm, z = BUSBAR_CENTER_Z (30 mm)
        translate([0, y_front + BUSBAR_RECESS_D / 2.0 - 1.0, BUSBAR_CENTER_Z])
            cube([BUSBAR_RECESS_W, BUSBAR_RECESS_D + 2.0, BUSBAR_RECESS_H], center = true);

        // Internal busbar conduit running from front pocket up into BMS electronics bay
        translate([0, y_front + 30.0, 44.0])
            cube([24.0, 52.0, 34.0], center = true);

        // Top recessed IP67 aluminum electronics bay pocket
        translate([0, 6.0, ch - 24.0])
            cube([216.0, 96.0, 52.0], center = true);

        // Stepped sealing bezel lip around top electronics bay
        translate([0, 6.0, ch - 3.5])
            cube([228.0, 108.0, 10.0], center = true);

        // Rear twin MC4 / Anderson 48V DC solar & inverter cable conduit bores
        for (sx = [-55.0, 55.0]) {
            translate([sx, cd / 2.0 - 16.0, 48.0])
                rotate([90, 0, 0])
                    cylinder(h = 40.0, d = 24.0, center = true, $fn = 24);
        }

        // Front angled viewing notch for the 7-LED SHM/SOC diagnostic bar
        translate([0, y_front + 24.0, ch - 12.0])
            cube([132.0, 34.0, 26.0], center = true);
    }
}

// ---------- 2. Recessed IP67 48V BMS Electronics Bay, Heatsink & SHM Array ----------
module curb_bms_electronics() {
    ch      = CURB_HEIGHT;
    cd      = CURB_DEPTH;
    y_front = -cd / 2.0;

    union() {
        color(COL_CURB_ELECTRONICS) {
            // Sealed IP67 aluminum electronics enclosure & mounting flange
            translate([0, 6.0, ch - 23.0])
                cube([210.0, 90.0, 36.0], center = true);
            translate([0, 6.0, ch - 4.5])
                cube([224.0, 104.0, 5.0], center = true);

            // Finned anodized aluminum passive heatsink ribs on top cover
            for (i = [-5 : 5]) {
                translate([i * 15.0, 14.0, ch + 1.0])
                    cube([5.0, 66.0, 7.0], center = true);
            }

            // 4 corner stainless tamper-resistant hex mounting bolts on bezel
            for (sx = [-1, 1], sy = [-1, 1]) {
                translate([sx * 102.0, 6.0 + sy * 43.0, ch - 1.5])
                    cylinder(h = 4.0, d = 8.0, $fn = 6);
            }

            // 48V DIN-Rail DC Isolator Breaker housing (right side)
            translate([76.0, -24.0, ch - 1.0])
                cube([32.0, 24.0, 10.0], center = true);

            // 7-Segment State-of-Charge & EIS SHM bezel bar
            translate([0, y_front + 26.0, ch - 10.0])
                cube([122.0, 12.0, 12.0], center = true);

            // Rear twin IP67 MC4/Anderson 48V solar & inverter bulkhead cable glands
            for (sx = [-55.0, 55.0]) {
                translate([sx, cd / 2.0 + 9.0, 48.0])
                    rotate([-90, 0, 0]) {
                        cylinder(h = 22.0, d = 22.0, center = true, $fn = 24);
                        translate([0, 0, 11.0])
                            cylinder(h = 10.0, d = 26.0, center = true, $fn = 6);
                        translate([0, 0, 21.0])
                            cylinder(h = 14.0, d = 15.0, center = true, $fn = 20);
                    }
            }
        }

        // High-vis DC breaker switch toggle
        color([0.90, 0.28, 0.14])
        translate([76.0, -24.0, ch + 6.5])
            rotate([15, 0, 0])
                cube([18.0, 8.0, 10.0], center = true);

        // Luminous emerald SOC / Structural Health Monitoring 7-LED array
        color([0.14, 0.88, 0.48])
        for (k = [-3 : 3]) {
            translate([k * 15.0, y_front + 18.5, ch - 10.0])
                cube([9.0, 5.0, 6.5], center = true);
        }

        // Front mating 316L stainless steel positive busbar inside curb's mating pocket
        color(COL_BUSBAR_POS) {
            translate([0, y_front, 0])
                rotate([0, 0, -90])
                    translate([-6.5, 0, BUSBAR_CENTER_Z])
                        cube([4.2, BUSBAR_RECESS_W - 5.0, BUSBAR_RECESS_H - 3.6], center = true);
            translate([0, y_front, 0])
                rotate([0, 0, -90])
                    for (sy = [-1, 1])
                        translate([-3.1, sy * 6.5, BUSBAR_CENTER_Z])
                            cube([2.6, 4.2, BUSBAR_RECESS_H - 5.2], center = true);
        }
    }
}

// Complete assembled Curbside BMS Tile
module curb_bms_tile_assembly() {
    curb_bms_housing();
    curb_bms_electronics();
}
