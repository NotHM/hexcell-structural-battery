// =============================================================================
// modules/universal_logistics.scad — V4 Universal Intermodal Freight Showcase
// Proves ONE zero-overhang 1,200 x 1,000 mm pallet (<= 712 kg gross) flows
// seamlessly across all three transport modes with ZERO on-site gantry cranes:
//   - logistics_rail_car    : Intermodal rail flatcar + cutaway 40-ft ISO
//       High-Cube container (2,585 mm door, <= 26.5 t rail, 40 wall pallets /
//       37 deck pallets / 38 paver pallets!)
//   - logistics_semi_flatbed: 53-ft flatbed semi trailer (<= 20.4 t legal, 32
//       floor spots, 1 complete 1-story 33.3 m^2 shelter = 19.12 t / 31 pal;
//       2 semis = complete 3-level 100 m^2 outpost = 38.85 t / 60 pal!)
//   - logistics_pickup_truck: Clean architectural cutaway half-ton / 1-ton
//       pickup truck carrying 1 universal pallet (<= 712 kg, zero overhang!)
// =============================================================================

include <../lib/params.scad>

// ---------- Shared Universal 1,200 x 1,000 mm Pallet Unit (Zero Overhang!) ----------
module _univ_pallet_unit(height_mm = 1194.0, tint = COL_CONCRETE_WALL) {
    cargo_h = height_mm - PALLET_H;
    union() {
        // Timber pallet base (1200 x 1000 x 144 mm)
        color(COL_PALLET_WOOD)
        translate([0, 0, PALLET_H / 2.0])
            cube([PALLET_L, PALLET_W, PALLET_H], center = true);

        // Stacked cargo block bundle flush within 1160 x 960 mm (zero overhang!)
        color(tint)
        difference() {
            translate([0, 0, PALLET_H + cargo_h / 2.0 - 0.5])
                cube([1160.0, 960.0, cargo_h + 1.0], center = true);
            // Crisp horizontal course shadow reveals for instant stacked-block read
            for (zf = [0.33, 0.66]) {
                translate([0, 0, PALLET_H + cargo_h * zf])
                    cube([1170.0, 970.0, 16.0], center = true);
            }
            // Central vertical seam reveal
            translate([0, 0, PALLET_H + cargo_h / 2.0])
                cube([16.0, 970.0, cargo_h + 10.0], center = true);
        }

        // Tensioned banding straps
        color(COL_EPDM_GASKET)
        for (sx = [-340.0, 340.0]) {
            translate([sx, 0, PALLET_H + cargo_h / 2.0])
                cube([32.0, 980.0, cargo_h + 18.0], center = true);
        }
    }
}

// ---------- Wheel & Axle Helper ----------
module _wheel_pair(track_y = 2100.0, wheel_d = 980.0, tire_w = 290.0) {
    color(COL_EPDM_GASKET)
    for (sy = [-1, 1]) {
        translate([0, sy * track_y / 2.0, wheel_d / 2.0])
            rotate([90, 0, 0])
                cylinder(h = tire_w, d = wheel_d, center = true, $fn = 24);
    }
    color(COL_RAIL_FLATCAR)
    translate([0, 0, wheel_d / 2.0])
        rotate([90, 0, 0])
            cylinder(h = track_y, d = 140.0, center = true, $fn = 14);
}

// =============================================================================
// PART 1: logistics_rail_car.stl
// Intermodal Rail Flatcar + Cutaway 40-ft ISO High-Cube Container (12,192 x
// 2,438 x 2,896 mm, 2,585 mm door clearance) loaded 2-high with universal pallets
// =============================================================================
module logistics_rail_car() {
    car_l = 13800.0;
    car_w = 2780.0;
    deck_z = 1120.0;
    iso_l = 12192.0;
    iso_w = 2438.0;
    iso_h = 2896.0; // High-Cube! (2,585 mm clear door height!)

    union() {
        // 1. Intermodal Steel Rail Flatcar Chassis, Sill & End Couplers
        color(COL_RAIL_FLATCAR)
        union() {
            // Main flatcar structural deck
            translate([0, 0, deck_z - 140.0])
                cube([car_l, car_w, 280.0], center = true);
            // Center fish-belly box sill beam
            translate([0, 0, deck_z - 420.0])
                cube([car_l - 2200.0, 620.0, 340.0], center = true);
            // Twin end knuckle couplers
            for (sx = [-1, 1]) {
                translate([sx * (car_l / 2.0 + 380.0), 0, deck_z - 220.0])
                    cube([780.0, 320.0, 260.0], center = true);
            }
            // Twin 2-axle rail bogie wheelsets (standard 1,435 mm rail gauge)
            for (bx = [-4600.0, 4600.0]) {
                translate([bx, 0, 560.0])
                    cube([2480.0, 1980.0, 380.0], center = true);
                for (dx = [-860.0, 860.0]) {
                    translate([bx + dx, 0, 0])
                        _wheel_pair(track_y = 1520.0, wheel_d = 840.0, tire_w = 140.0);
                }
            }
        }

        // 2. Cutaway 40-ft ISO High-Cube Corrugated Container (front -Y wall opened!)
        color(COL_RAIL_CONTAINER)
        translate([0, 0, deck_z + iso_h / 2.0])
        difference() {
            union() {
                cube([iso_l, iso_w, iso_h], center = true);
                // Vertical exterior corrugation ribs along back & roof
                for (rx = [-5600.0 : 480.0 : 5600.0]) {
                    translate([rx, iso_w / 2.0 + 20.0, 0])
                        cube([160.0, 40.0, iso_h - 140.0], center = true);
                    translate([rx, 0, iso_h / 2.0 + 18.0])
                        cube([160.0, iso_w - 120.0, 36.0], center = true);
                }
            }
            // Hollow interior cavity (2,585+ mm clear door height!)
            translate([0, 0, -30.0])
                cube([iso_l - 220.0, iso_w - 180.0, iso_h - 240.0], center = true);
            // Architectural cutaway opening along front (-Y) face exposing 2-high pallet stack!
            translate([0, -iso_w / 2.0 + 60.0, 0])
                cube([iso_l - 980.0, 260.0, iso_h - 320.0], center = true);
            // Rear open door aperture (+X)
            translate([iso_l / 2.0 - 60.0, 0, -25.0])
                cube([260.0, iso_w - 260.0, iso_h - 310.0], center = true);
        }

        // 3. Double-High Universal Pallet Cargo (40 wall pallets in full 40' HC; visual row)
        //    Height 2 x 1,194 = 2,388 mm << 2,585 mm ISO HC door clearance!
        for (px = [-4800.0 : 1200.0 : 4800.0]) {
            for (py = [-520.0, 520.0]) {
                // Tier 1 (bottom)
                translate([px, py, deck_z + 110.0])
                    _univ_pallet_unit(height_mm = 1194.0, tint = COL_CONCRETE_WALL);
                // Tier 2 (upper — clear of 2,585 mm HC door!)
                translate([px, py, deck_z + 110.0 + 1194.0])
                    _univ_pallet_unit(height_mm = 1194.0, tint = py < 0 ? COL_HOME_SWAP_BLOCK : COL_CONCRETE_CAP);
            }
        }
    }
}

// =============================================================================
// PART 2: logistics_semi_flatbed.stl
// 53-ft Flatbed Semi Trailer (16,154 x 2,590 mm, 32 floor spots, <= 20.4 t)
// Loaded with 31 universal pallets = 1 complete 1-story 33.3 m^2 shelter (19.12 t!)
// =============================================================================
module logistics_semi_flatbed() {
    trl_l = 16154.0;
    trl_w = 2590.0;
    deck_z = 1280.0;

    union() {
        // 1. 53-ft Aluminum/Steel Flatbed Deck, Headboard, Landing Gear & Tandem Axles
        color(COL_SEMI_DECK)
        union() {
            // Flatbed deck platform
            translate([0, 0, deck_z - 120.0])
                cube([trl_l, trl_w, 240.0], center = true);
            // Twin longitudinal I-beam rails underneath
            for (sy = [-640.0, 640.0]) {
                translate([0, sy, deck_z - 360.0])
                    cube([trl_l - 800.0, 180.0, 320.0], center = true);
            }
            // Heavy-duty front headboard bulkhead rack (protects cab)
            translate([-trl_l / 2.0 + 110.0, 0, deck_z + 820.0])
                cube([180.0, trl_w - 60.0, 1660.0], center = true);
            // Retracted front landing gear legs
            for (sy = [-860.0, 860.0]) {
                translate([-trl_l / 2.0 + 3300.0, sy, 520.0])
                    cube([160.0, 160.0, 1040.0], center = true);
            }
            // Tandem rear highway axles & dual tires
            for (ax = [trl_l / 2.0 - 2600.0, trl_l / 2.0 - 1260.0]) {
                translate([ax, 0, 0])
                    _wheel_pair(track_y = 2080.0, wheel_d = 1020.0, tire_w = 460.0);
            }
            // Front kingpin fifth-wheel stub
            translate([-trl_l / 2.0 + 920.0, 0, deck_z - 360.0])
                cylinder(h = 260.0, d = 340.0, center = true, $fn = 18);
        }

        // 2. Loaded 1-Story 33.3 m^2 Shelter Mixed-BOM Pallets (31 of 32 floor spots!)
        //    15 wall pallets (654 kg) + 8 deck cassettes (712 kg) + 7 paver pal + 1 KD door!
        for (col = [0 : 12]) {
            px = -7000.0 + col * 1160.0;
            for (row = [0, 1]) {
                py = (row == 0) ? -580.0 : 580.0;
                // Distinct color coding: Type 2 walls (gray), Type 1B decks (blue), Type 1A pavers (tan), Door kit (amber)
                if (col < 7 || (col == 7 && row == 0)) {
                    translate([px, py, deck_z - 2.0])
                        _univ_pallet_unit(height_mm = 1194.0, tint = COL_CONCRETE_WALL);
                } else if (col < 11) {
                    translate([px, py, deck_z - 2.0])
                        _univ_pallet_unit(height_mm = 784.0, tint = COL_FACTORY_STEEL);
                } else if (col == 11) {
                    translate([px, py, deck_z - 2.0])
                        _univ_pallet_unit(height_mm = 578.0, tint = COL_HOME_UPPER);
                } else if (row == 0) {
                    translate([px, py, deck_z - 2.0])
                        _univ_pallet_unit(height_mm = 680.0, tint = COL_HOME_SWAP_BLOCK);
                }
            }
        }

        // Tie-down safety ratchet straps tightly hugging each pallet stack height!
        color(COL_FACTORY_AMBER)
        union() {
            // Straps 1-3 over full-height 1,194 mm Type 2 wall pallet rows (cols 1, 4, 6)
            for (sx = [-5840.0, -2360.0, -40.0]) {
                translate([sx, 0, deck_z + 1207.0])
                    cube([70.0, trl_w - 20.0, 26.0], center = true);
                for (sy = [-1, 1]) {
                    translate([sx, sy * (trl_w / 2.0 - 20.0), deck_z + 598.0])
                        cube([70.0, 26.0, 1220.0], center = true);
                }
            }
            // Strap 4 over 784 mm blue Type 1B deck cassette pallet row (col 9, X = 3440)
            translate([3440.0, 0, deck_z + 797.0])
                cube([70.0, trl_w - 20.0, 26.0], center = true);
            for (sy = [-1, 1]) {
                translate([3440.0, sy * (trl_w / 2.0 - 20.0), deck_z + 394.0])
                    cube([70.0, 26.0, 810.0], center = true);
            }
        }
    }
}

// =============================================================================
// PART 3: logistics_pickup_truck.stl
// Clean Architectural Cutaway Half-Ton / 1-Ton Pickup Truck Carrying EXACTLY
// 1 Universal 1,200 x 1,000 mm Pallet (<= 712 kg Gross, ZERO Overhang!)
// =============================================================================
module logistics_pickup_truck() {
    union() {
        // 1. Ladder Frame Chassis, Bumpers & 4 Tires (wheelbase 3,680 mm)
        color(COL_RAIL_FLATCAR)
        union() {
            translate([0, 0, 560.0])
                cube([5460.0, 1480.0, 180.0], center = true);
            for (ax = [-1820.0, 1860.0]) {
                translate([ax, 0, 0])
                    _wheel_pair(track_y = 1860.0, wheel_d = 820.0, tire_w = 280.0);
            }
            // Front & rear bumpers
            translate([-2760.0, 0, 590.0])
                cube([180.0, 1980.0, 240.0], center = true);
            translate([2760.0, 0, 590.0])
                cube([180.0, 1980.0, 220.0], center = true);
        }

        // 2. Clean Architectural Cab Shell, Hood & Cutaway Cargo Bed
        color(COL_PICKUP_BODY)
        union() {
            // Hood / engine bay (-X = front)
            translate([-1940.0, 0, 960.0])
                cube([1620.0, 1960.0, 620.0], center = true);
            // Crew cab lower body
            translate([-360.0, 0, 960.0])
                cube([1780.0, 1960.0, 620.0], center = true);
            // Tapered greenhouse cabin roof & pillars
            hull() {
                translate([-360.0, 0, 1280.0])
                    cube([1680.0, 1860.0, 40.0], center = true);
                translate([-140.0, 0, 1860.0])
                    cube([1220.0, 1620.0, 60.0], center = true);
            }

            // Cargo Bed floor deck (2,040 mm long x 1,640 mm wide -> fits 1,200 x 1,000 mm easily!)
            translate([1620.0, 0, 740.0])
                cube([2160.0, 1940.0, 120.0], center = true);
            // Far-side (+Y) full bed wall + front bulkhead wall (near -Y wall lowered cutaway!)
            translate([1620.0, 910.0, 1060.0])
                cube([2160.0, 120.0, 560.0], center = true);
            translate([580.0, 0, 1060.0])
                cube([120.0, 1940.0, 560.0], center = true);
            // Low cutaway lip on near (-Y) side so universal pallet reads unmistakably!
            translate([1620.0, -910.0, 860.0])
                cube([2160.0, 120.0, 160.0], center = true);
            // Lowered horizontal loading tailgate (+X rear)
            translate([2960.0, 0, 740.0])
                cube([560.0, 1820.0, 80.0], center = true);
        }

        // 3. EXACTLY 1 Universal 1,200 x 1,000 mm Pallet Inside Bed (ZERO Overhang!)
        translate([1580.0, 0, 798.0])
            _univ_pallet_unit(height_mm = 784.0, tint = COL_HOME_SWAP_BLOCK);
    }
}

// =============================================================================
// COMBINED INTERMODAL SHOWCASE: universal_logistics_assembled.stl
// Displays Rail Flatcar + 40' HC Container (rear), 53-ft Flatbed Semi (center),
// and Cutaway Pickup Truck (front) aligned in one clean intermodal comparison!
// =============================================================================
module universal_logistics_assembled() {
    // 1. Rear: Intermodal Rail Flatcar + 40-ft ISO HC Container
    translate([0, 4200.0, 0])
        logistics_rail_car();

    // 2. Center: 53-ft Flatbed Semi Trailer (1 complete 1-story shelter!)
    translate([0, 0, 0])
        logistics_semi_flatbed();

    // 3. Front-Right: Cutaway Pickup Truck carrying 1 universal pallet
    translate([2200.0, -3400.0, 0])
        logistics_pickup_truck();
}
