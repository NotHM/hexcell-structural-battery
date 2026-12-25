// =============================================================================
// modules/factory_line.scad — V4 Automated Precast Mass-Manufacturing Cell &
// Palletized Pogo-Pin Pre-Charging / Inline EIS QC Rack
//
// Replaces slow on-site 3DCP gantries with factory-grade automation:
//   - factory_press_station: Automated vibro-compaction precast press
//       (240 blocks/hr/line, 15.0 s takt, $2.02/blk conversion, 6-8 hr steam
//       cure) + overhead 6-axis robotic hermetic cartridge & NEC Art. 604
//       raceway insertion gantry + exit roller conveyor!
//   - factory_charge_rack: Multi-tier automated stacking, steam-cure & 80-slot
//       pogo-pin palletized pre-charging & inline EIS QC rack (7,560 ch Ni-Fe
//       / 960 ch hybrid cartridge; <60 V SELV DOT non-hazmat pre-charge!).
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>

// ---------- Shared Lightweight Hollow Type 2 Block Prop for Factory Line ----------
module _factory_hollow_block(w = WALL_BLOCK_W, d = WALL_BLOCK_T, h = WALL_BLOCK_H) {
    difference() {
        translate([0, 0, h / 2.0])
            cube([w, d, h], center = true);
        for (sx = [-137.5, 137.5]) {
            translate([sx, 0, h / 2.0 + 1.0])
                cube([WALL_CORE_W, WALL_CORE_D, h + 10.0], center = true);
        }
        // Front NEC Art. 604 dado reveal
        translate([0, -d / 2.0 + WALL_RACEWAY_D / 2.0 - 1.0, WALL_RACEWAY_Z0 + WALL_RACEWAY_H / 2.0])
            cube([w + 4.0, WALL_RACEWAY_D + 2.0, WALL_RACEWAY_H], center = true);
    }
}

// ---------- Shared Factory Universal Pallet (1,200 x 1,000 mm, 6 hollow blocks/lyr) ----------
module _factory_pallet_tier(n_layers = 1, show_cartridges = true) {
    union() {
        // Timber pallet base (1200 x 1000 x 144 mm, seated Z = 0)
        color(COL_PALLET_WOOD)
        union() {
            for (y = [-440.0, 0.0, 440.0])
                translate([0, y, 11.0])
                    cube([PALLET_L, 120.0, 22.0], center = true);
            for (x = [-520.0, 0.0, 520.0])
                for (y = [-440.0, 0.0, 440.0])
                    translate([x, y, 61.0])
                        cube([154.0, 114.0, 80.0], center = true);
            translate([0, 0, 122.0])
                cube([PALLET_L, PALLET_W, 44.0], center = true);
        }

        // Stacked rows of hollow Type 2 blocks (2 along X = 1160 <= 1200, 3 along Y = 840 <= 1000)
        for (lyr = [0 : n_layers - 1]) {
            zl = PALLET_H + lyr * WALL_BLOCK_H - 0.5;
            for (ix = [-1, 1]) {
                for (iy = [-1, 0, 1]) {
                    bx = ix * (WALL_BLOCK_W / 2.0 + 2.0);
                    by = iy * (WALL_BLOCK_T + 8.0);
                    translate([bx, by, zl]) {
                        color(COL_CONCRETE_WALL)
                        _factory_hollow_block();
                        if (show_cartridges) {
                            // Hermetically sealed slide-in energy cartridges inside twin cores
                            color(COL_FACTORY_AMBER)
                            for (sx = [-137.5, 137.5]) {
                                translate([sx, 0, WALL_BLOCK_H * 0.52])
                                    cube([WALL_CORE_W - 24.0, WALL_CORE_D - 24.0, WALL_BLOCK_H - 42.0], center = true);
                            }
                        }
                    }
                }
            }
        }
    }
}

// =============================================================================
// PART 1: factory_press_station.stl
// Automated Vibro-Compaction Precast Block Press (240 blk/hr) + Overhead
// Robotic Cartridge & NEC Art. 604 Raceway Insertion Gantry + Exit Conveyor
// BBox: X in [-2400, +3200], Y in [-1800, +1800], Z in [0, 4450] mm
// =============================================================================
module factory_press_station() {
    union() {
        // 1. Heavy Anchored Concrete Equipment Skid Baseplate (Z = 0 .. 180 mm)
        color(COL_RAIL_FLATCAR)
        union() {
            translate([300.0, 0, 90.0])
                cube([5600.0, 3200.0, 180.0], center = true);
            // Yellow safety perimeter curbing rails
            for (sy = [-1, 1])
                color(COL_FACTORY_AMBER)
                translate([300.0, sy * 1550.0, 210.0])
                    cube([5560.0, 90.0, 62.0], center = true);
        }

        // 2. Automated Multi-Cavity Vibro-Compaction Precast Press Frame (center X = -1000)
        color(COL_FACTORY_STEEL)
        union() {
            // 4 Heavy H-column vertical press uprights
            for (sx = [-1980.0, -20.0]) {
                for (sy = [-1120.0, 1120.0]) {
                    translate([sx, sy, 2000.0])
                        cube([260.0, 260.0, 3680.0], center = true);
                }
            }
            // Lower vibro-compaction hydraulic platen bed
            translate([-1000.0, 0, 620.0])
                cube([2100.0, 2360.0, 880.0], center = true);
            // Upper press crown crosshead beam
            translate([-1000.0, 0, 3620.0])
                cube([2280.0, 2500.0, 460.0], center = true);
            // Twin side stabilizing cross-beams
            for (sy = [-1120.0, 1120.0]) {
                translate([-1000.0, sy, 1850.0])
                    cube([2020.0, 180.0, 240.0], center = true);
            }
            // Dual main hydraulic compaction cylinders descending from crown
            for (sy = [-460.0, 460.0]) {
                translate([-1000.0, sy, 2980.0])
                    cylinder(h = 980.0, d = 290.0, center = true, $fn = 24);
                translate([-1000.0, sy, 2340.0])
                    cylinder(h = 520.0, d = 160.0, center = true, $fn = 20);
            }
            // Top pressurized concrete batching hopper & metering chute (3.47 t/hr)
            hull() {
                translate([-1000.0, 0, 4340.0])
                    cube([1640.0, 1640.0, 160.0], center = true);
                translate([-1000.0, 0, 3840.0])
                    cube([760.0, 760.0, 80.0], center = true);
            }
        }

        // Compaction tamper head plate + active mold cavity casting 2x Type 2 hollow blocks
        color(COL_STEEL_SPLICE)
        translate([-1000.0, 0, 2060.0])
            cube([1420.0, 1280.0, 150.0], center = true);
        color(COL_FACTORY_AMBER)
        translate([-1000.0, 0, 1240.0])
            cube([1540.0, 1340.0, 380.0], center = true);

        // Emerging fresh-molded hollow-core Type 2 blocks on press platen
        color(COL_CONCRETE_WALL)
        for (sy = [-320.0, 320.0]) {
            translate([-1000.0, sy, 1060.0])
                _factory_hollow_block();
        }

        // 3. Automated Roller Conveyor Bed (X = -120 .. +3000 mm, Z_top = 840 mm)
        color(COL_STEEL_RACEWAY)
        union() {
            for (sy = [-660.0, 660.0]) {
                translate([1440.0, sy, 760.0])
                    cube([3140.0, 96.0, 160.0], center = true);
                for (lx = [200.0, 1440.0, 2680.0]) {
                    translate([lx, sy, 440.0])
                        cube([100.0, 100.0, 560.0], center = true);
                }
            }
            // Individual motorized conveyor rollers
            for (rx = [60.0 : 220.0 : 2920.0]) {
                translate([rx, 0, 780.0])
                    rotate([90, 0, 0])
                        cylinder(h = 1240.0, d = 96.0, center = true, $fn = 14);
            }
        }

        // Blocks riding exit conveyor toward robotic insertion & palletizing
        for (bx = [860.0, 1620.0, 2380.0]) {
            translate([bx, -160.0, 826.0]) {
                color(COL_CONCRETE_WALL)
                _factory_hollow_block();
                if (bx >= 1600.0) {
                    // Inserted hermetic battery cartridge visible on post-robot blocks!
                    color(COL_CHARGE_LED_GREEN)
                    for (sx = [-137.5, 137.5]) {
                        translate([sx, 0, WALL_BLOCK_H * 0.56])
                            cube([WALL_CORE_W - 28.0, WALL_CORE_D - 28.0, WALL_BLOCK_H - 38.0], center = true);
                    }
                    // Front snap-cover NEC Art. 604 steel dado raceway
                    color(COL_STEEL_RACEWAY)
                    translate([0, -WALL_BLOCK_T / 2.0 + 16.0, WALL_RACEWAY_Z0 + WALL_RACEWAY_H / 2.0])
                        cube([WALL_BLOCK_W - 8.0, 26.0, WALL_RACEWAY_H - 8.0], center = true);
                }
            }
        }

        // 4. Overhead Robotic Cartridge & Raceway Insertion Gantry (X = +1280 mm)
        color(COL_FACTORY_STEEL)
        union() {
            for (sy = [-1160.0, 1160.0]) {
                translate([1360.0, sy, 1840.0])
                    cube([180.0, 180.0, 3360.0], center = true);
            }
            translate([1360.0, 0, 3440.0])
                cube([240.0, 2520.0, 220.0], center = true);
        }

        // 6-axis articulated safety-amber robotic insertion arm descending toward conveyor
        color(COL_FACTORY_AMBER)
        union() {
            translate([1360.0, 140.0, 3260.0])
                cube([420.0, 440.0, 240.0], center = true);
            // Upper arm boom
            hull() {
                translate([1360.0, 140.0, 3140.0]) sphere(d = 210.0, $fn = 16);
                translate([1620.0, 340.0, 2260.0]) sphere(d = 170.0, $fn = 16);
            }
            // Forearm reaching over hollow block cores
            hull() {
                translate([1620.0, 340.0, 2260.0]) sphere(d = 160.0, $fn = 16);
                translate([1620.0, -160.0, 1480.0]) sphere(d = 120.0, $fn = 16);
            }
            // Vacuum/magnetic cartridge gripper head holding live cartridge
            translate([1620.0, -160.0, 1340.0])
                cube([460.0, 190.0, 96.0], center = true);
        }

        // 5. Operator HMI & Inline PLC Takt Control Cabinet (front-left)
        color(COL_CURB_ELECTRONICS)
        union() {
            translate([420.0, -1240.0, 1060.0])
                cube([620.0, 420.0, 1780.0], center = true);
        }
        color(COL_CHARGE_LED_GREEN)
        translate([420.0, -1456.0, 1440.0])
            cube([440.0, 22.0, 260.0], center = true);
    }
}

// =============================================================================
// PART 2: factory_charge_rack.stl
// Multi-Tier Automated Stacking, Steam-Cure & 80-Slot Pogo-Pin Pre-Charging /
// Inline EIS QC Rack (7,560 ch Ni-Fe / 960 ch hybrid, <60 V SELV!)
// BBox: X in [-2400, +2400], Y in [-800, +800], Z in [0, 3980] mm
// =============================================================================
module factory_charge_rack() {
    bay_xs = [-1460.0, 0.0, 1460.0];
    tier_zs = [200.0, 1140.0, 2080.0, 3020.0];

    union() {
        // 1. Anchored Steel Racking Uprights, Baseplates & Cross-Beams
        color(COL_FACTORY_STEEL)
        union() {
            for (ux = [-2180.0, -730.0, 730.0, 2180.0]) {
                for (uy = [-620.0, 620.0]) {
                    translate([ux, uy, 1940.0])
                        cube([120.0, 120.0, 3880.0], center = true);
                    translate([ux, uy, 22.0])
                        cube([260.0, 260.0, 44.0], center = true);
                }
                // Side X-bracing bars
                translate([ux, 0, 1940.0])
                    cube([90.0, 1240.0, 90.0], center = true);
            }
            // Tier pallet support ledger beams (front & back)
            for (tz = tier_zs) {
                for (uy = [-540.0, 540.0]) {
                    translate([0, uy, tz - 48.0])
                        cube([4460.0, 96.0, 96.0], center = true);
                }
            }
            // Top structural crown tie beam
            for (uy = [-620.0, 620.0])
                translate([0, uy, 3860.0])
                    cube([4500.0, 110.0, 110.0], center = true);
        }

        // 2. Loaded Universal HexCell Pallets on Racks (12 pallets across 3 bays x 4 tiers)
        for (bi = [0 : len(bay_xs) - 1]) {
            for (ti = [0 : len(tier_zs) - 1]) {
                bx = bay_xs[bi];
                tz = tier_zs[ti];
                translate([bx, 0, tz])
                    _factory_pallet_tier(n_layers = 1, show_cartridges = true);

                // Overhead spring-loaded gold/copper pogo-pin charging busbar manifold
                color(COL_PLUG_DC_AMBER)
                translate([bx, 0, tz + 640.0])
                    cube([1180.0, 820.0, 56.0], center = true);
                color(COL_BUSBAR_POS)
                for (px = [-320.0, 320.0]) {
                    for (py = [-280.0, 0.0, 280.0]) {
                        translate([bx + px, py, tz + 556.0])
                            cylinder(h = 126.0, d = 34.0, center = true, $fn = 12);
                    }
                }

                // Front LED Pre-Charge / EIS Pass Status Bar (green = pass, amber = charging)
                color((ti + bi) % 3 == 0 ? COL_FACTORY_AMBER : COL_CHARGE_LED_GREEN)
                translate([bx, -640.0, tz + 640.0])
                    cube([980.0, 36.0, 46.0], center = true);
            }
        }

        // 3. Inline Rapid Multi-Sine EIS QC & 3.26 kW SELV DC Formation Power Cabinet (right end)
        color(COL_CURB_ELECTRONICS)
        translate([2520.0, 0, 1540.0])
            cube([560.0, 1180.0, 3080.0], center = true);
        // Heavy insulated DC charging busbar vertical riser connecting cabinet to all 4 tiers
        color(COL_PLUG_DC_AMBER)
        translate([2220.0, 480.0, 1940.0])
            cube([84.0, 84.0, 3400.0], center = true);
        color(COL_PLUG_DC_CYAN)
        translate([2220.0, -480.0, 1940.0])
            cube([84.0, 84.0, 3400.0], center = true);
        // Front EIS impedance sweep monitor bezel
        color(COL_CHARGE_LED_GREEN)
        translate([2520.0, -596.0, 1960.0])
            cube([380.0, 22.0, 320.0], center = true);
    }
}

// ---------- Combined Factory Mass-Manufacturing Line Showcase ----------
module factory_line_assembled() {
    translate([-2600.0, 0, 0])
        factory_press_station();
    translate([3600.0, 0, 0])
        factory_charge_rack();
}
