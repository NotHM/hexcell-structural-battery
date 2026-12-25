// =============================================================================
// modules/printer_gantry_prop.scad — Dual 3DCP Mortar + Continuous CF Printhead
// CRITICAL ORIGIN CONTRACT:
//   - Ø12 mm mortar extrusion nozzle exit tip centered at EXACT local origin [0, 0, 0]!
//   - Printhead extends vertically upward (+Z) to Z = 235 mm.
//   - Used directly in 3DCP animation (`toolpath_3dcp.json`) and Blender GLB export.
// =============================================================================

include <../lib/params.scad>

module printer_nozzle_head(nozzle_d = NOZZLE_DIAMETER) {
    $fn = 32;

    union() {
        // 1. Tapered Stainless Steel 3DCP Extrusion Nozzle (tip at Z = 0!)
        color(COL_NOZZLE_STEEL) {
            // Nozzle exit tip ring (Z = 0 .. 10 mm, OD = nozzle_d + 5 mm)
            difference() {
                cylinder(h = 10.0, d1 = nozzle_d + 4.0, d2 = nozzle_d + 7.0);
                translate([0, 0, -0.5])
                    cylinder(h = 11.0, d = nozzle_d - 2.0); // Clean recessed orifice cue
            }
            // Conical pressure-transition nozzle cone (Z = 10 .. 46 mm)
            translate([0, 0, 10.0])
                cylinder(h = 36.0, d1 = nozzle_d + 7.0, d2 = 46.0);

            // Lower bolted flange collar (Z = 46 .. 56 mm)
            translate([0, 0, 46.0])
                cylinder(h = 10.0, d = 62.0);
            for (k = [0 : 5]) {
                rotate([0, 0, k * 60.0])
                    translate([25.5, 0, 56.0])
                        cylinder(h = 5.0, d = 6.0, $fn = 6);
            }

            // Progressive-cavity concrete auger barrel (Z = 56 .. 166 mm)
            translate([0, 0, 56.0])
                cylinder(h = 110.0, d = 52.0);

            // Barrel thermal stiffening rings
            for (zr = [76.0, 96.0, 116.0, 148.0]) {
                translate([0, 0, zr])
                    cylinder(h = 5.0, d = 58.0);
            }

            // Side concrete mortar hose feed inlet stub on -X side (Z = 132 mm)
            translate([-36.0, 0, 132.0])
                rotate([0, -68, 0]) {
                    cylinder(h = 52.0, d = 28.0, center = true);
                    translate([0, 0, 24.0])
                        cylinder(h = 8.0, d = 36.0, center = true);
                }
        }

        // 2. Industrial Gantry Carriage Clamp & Planetary Auger Drive Motor (Z = 166 .. 236 mm)
        color(COL_NOZZLE_ACCENT) {
            // Upper flange + gantry carriage mount plate
            translate([0, 0, 166.0])
                cylinder(h = 10.0, d = 66.0);
            translate([-8.0, 0, 186.0])
                cube([76.0, 68.0, 24.0], center = true);

            // Servo / planetary auger drive motor housing (Z = 198 .. 236 mm)
            translate([0, 0, 217.0])
                cube([54.0, 54.0, 38.0], center = true);
            translate([0, 0, 236.0])
                cylinder(h = 6.0, d = 34.0);
        }

        // 3. Side-Mounted Continuous Carbon-Fiber (CCF) Co-Extrusion Spool & Feed Needle (+X)
        color(COL_NOZZLE_STEEL) {
            // Cantilever support arm from barrel to CF spool hub
            translate([38.0, 0, 152.0])
                cube([62.0, 14.0, 12.0], center = true);

            // CF tow spool axle & flanged filament reel (centered at [68, 0, 152])
            translate([68.0, 0, 152.0])
                rotate([90, 0, 0]) {
                    cylinder(h = 34.0, d = 16.0, center = true);
                    // Front & back spool flanges (Ø78 mm)
                    for (sy = [-14.0, 14.0])
                        translate([0, 0, sy])
                            cylinder(h = 3.5, d = 78.0, center = true);
                }
        }

        // Wound dark carbon-fiber tow pack on the spool
        color(COL_CF_ANODE)
        translate([68.0, 0, 152.0])
            rotate([90, 0, 0])
                cylinder(h = 24.5, d = 66.0, center = true);

        // Pinch-roller CCF tensioner block + curved stainless tow guide needle feeding into Z = 2 mm!
        color(COL_NOZZLE_ACCENT)
        translate([46.0, 0, 96.0])
            cube([24.0, 22.0, 24.0], center = true);

        color(COL_NOZZLE_STEEL) {
            // Support strut holding tensioner to auger barrel
            translate([31.0, 0, 96.0])
                cube([24.0, 12.0, 12.0], center = true);

            // Upper feed tube from spool down to tensioner
            hull() {
                translate([60.0, 0, 124.0]) sphere(d = 6.0, $fn = 16);
                translate([46.0, 0, 106.0]) sphere(d = 6.0, $fn = 16);
            }

            // Curved stainless CCF needle delivering continuous CF tow right into the wet bead!
            hull() {
                translate([44.0, 0, 86.0]) sphere(d = 5.5, $fn = 16);
                translate([30.0, 0, 42.0]) sphere(d = 5.0, $fn = 16);
            }
            hull() {
                translate([30.0, 0, 42.0]) sphere(d = 5.0, $fn = 16);
                translate([11.5, 0, 4.0])  sphere(d = 4.2, $fn = 16);
            }
        }
    }
}
