// =============================================================================
// modules/tile_shell.scad — Parametric 3DCP Concrete Structural Shell
// Components:
//   - tile_base_concrete:  z = 0 .. 10 mm hydrophobic barrier + drainage ribs
//   - tile_walls_concrete: z = 10 .. 48 mm 3DCP ovoid-bead or smooth containment wall
//   - tile_wear_cap:       z = 48 .. 60 mm textured traffic wear cap + hot-swap keyway
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>
use <../lib/extrusion_3dcp.scad>
use <interlock_busbar.scad>

// ---------- 1. Hydrophobic Concrete Base Slab (z = 0 .. BASE_BARRIER_T) ----------
module tile_base_concrete(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    color(COL_CONCRETE_BASE)
    difference() {
        union() {
            // Solid dense hydrophobic hex base slab
            linear_extrude(height = BASE_BARRIER_T)
                hex_2d(flat_w, TILE_CORNER_CHAMFER);

            // Lower shear tongue segment on Positive faces [0, 2, 4] (z = 2.0 .. 10.0)
            tile_shear_tongues_3d(
                flat_w = flat_w,
                z0 = 2.0,
                z1 = BASE_BARRIER_T,
                bevel_top = false,
                bead_texture = false
            );
        }

        // Open-bottom shear sockets on Negative faces [1, 3, 5] (allows vertical hot-swap)
        tile_shear_sockets_cutout_3d(flat_w = flat_w, z0 = -1.0, z1 = BASE_BARRIER_T + 1.0);

        // 6 underside chamfered vertical LEGO alignment sockets (mating to lower block studs)
        tile_vertical_lego_sockets_cutout_3d(flat_w = flat_w);

        // 3 vertical corner block-cooling airflow risers linking underfloor plenum upward
        tile_block_cooling_risers_cutout_3d(flat_w = flat_w, z0 = -0.5, z1 = BASE_BARRIER_T + 1.0);

        // 6 recessed corner jack / pry notches for zero-demolition block swap-out
        tile_pry_notches_cutout_3d(flat_w = flat_w);

        // Integrated underfloor heating/cooling plenum airflow channels (4.5 mm tall)
        // Leaves solid outer bearing rim & central pedestal pad seated flat on Z = 0!
        translate([0, 0, -0.2])
            linear_extrude(height = UNDERFLOOR_DUCT_H + 0.2) {
                union() {
                    // Concentric underfloor thermal-air distribution plenums
                    hex_ring_2d(flat_w - 54.0, flat_w - 76.0, 4.0, 3.0);
                    hex_ring_2d(flat_w - 132.0, flat_w - 152.0, 3.0, 2.0);
                    // 6 radial underfloor airflow ducts connecting to the 6 corners & 3 vertical risers
                    for (k = [0 : 5]) {
                        rotate([0, 0, k * 60.0])
                            translate([flat_w * 0.28, 0])
                                square([flat_w * 0.56, UNDERFLOOR_DUCT_W], center = true);
                    }
                }
            }
    }
}

// ---------- 2. Perimeter 3DCP Concrete Containment Walls (z = 10 .. 48 mm) ----------
module tile_walls_concrete(
    flat_w       = TILE_FLAT_TO_FLAT,
    tile_h       = TILE_HEIGHT,
    render_beads = true,
    clip_z_frac  = 1.0
) {
    z0     = BASE_BARRIER_T;
    z1     = tile_h - WEAR_CAP_T;
    z_clip = z0 + (z1 - z0) * max(0.0, min(1.0, clip_z_frac));

    if (z_clip > z0 + 0.1) {
        color(COL_CONCRETE_WALL)
        difference() {
            union() {
                // Main perimeter concrete wall (3DCP ovoid beads OR smooth high-speed CSG)
                hex_3dcp_wall_stack(
                    outer_w      = flat_w,
                    inner_w      = hex_inner_cavity_w(flat_w),
                    z0           = z0,
                    z1           = z1,
                    layer_h      = LAYER_HEIGHT,
                    bead_w       = BEAD_WIDTH,
                    chamfer      = TILE_CORNER_CHAMFER,
                    render_beads = render_beads,
                    clip_z_frac  = clip_z_frac
                );

                // Positive faces [0, 2, 4] twin dovetail shear tongues
                tile_shear_tongues_3d(
                    flat_w       = flat_w,
                    z0           = z0,
                    z1           = z_clip,
                    bevel_top    = false,
                    bead_texture = render_beads
                );
            }

            // Negative faces [1, 3, 5] open-height dovetail shear sockets
            tile_shear_sockets_cutout_3d(flat_w = flat_w, z0 = z0 - 1.0, z1 = z1 + 1.0);

            // 6 recessed stainless steel busbar pockets + insulated feed-through conduits
            tile_busbar_pockets_cutout_3d(flat_w = flat_w);

            // Continuous IP67 EPDM gasket grooves (upper ring, lower ring, vertical busbar frames)
            tile_gasket_grooves_cutout_3d(flat_w = flat_w);

            // 3 vertical through-block cooling airflow risers inside solid corner piers [0, 120, 240]
            tile_block_cooling_risers_cutout_3d(flat_w = flat_w, z0 = z0 - 1.0, z1 = z1 + 1.0);
        }
    }
}

// ---------- 3. High-Strength Traffic Wear Cap (z = 48 .. 60 mm + 1.8 mm LEGO Bosses) ----------
module tile_wear_cap(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    z0     = tile_h - WEAR_CAP_T;
    z_bev  = tile_h - TILE_TOP_BEVEL;
    r_boss = LEGO_BOSS_RADIUS * (flat_w / TILE_FLAT_TO_FLAT);

    color(COL_CONCRETE_CAP)
    difference() {
        union() {
            difference() {
                union() {
                    // Lower straight portion of wear cap (z = 48 .. 57 mm)
                    translate([0, 0, z0])
                        linear_extrude(height = WEAR_CAP_T - TILE_TOP_BEVEL)
                            hex_2d(flat_w, TILE_CORNER_CHAMFER);

                    // Top 45-deg drainage rim bevel (z = 57 .. 60 mm) via clean watertight hull
                    hull() {
                        translate([0, 0, z_bev - 0.05])
                            linear_extrude(height = 0.05)
                                hex_2d(flat_w, TILE_CORNER_CHAMFER);
                        translate([0, 0, tile_h - 0.05])
                            linear_extrude(height = 0.05)
                                hex_2d(flat_w - 2.0 * TILE_TOP_BEVEL, max(2.0, TILE_CORNER_CHAMFER - 1.5));
                    }

                    // Upper positive shear tongue segment with drop-in chamfer (z = 48 .. 57 mm)
                    tile_shear_tongues_3d(
                        flat_w       = flat_w,
                        z0           = z0,
                        z1           = z_bev,
                        bevel_top    = true,
                        bead_texture = false
                    );
                }

                // 6 recessed top moats around vertical LEGO alignment studs
                tile_vertical_lego_moat_cutout_3d(flat_w = flat_w, tile_h = tile_h);
            }

            // 6 vertical LEGO alignment bosses rising inside the corner moats (Z_max = 61.8 mm)
            tile_vertical_lego_bosses_3d(flat_w = flat_w, tile_h = tile_h);
        }

        // Open-top negative shear sockets (z = 48 .. 61 mm -> enables vertical hot-swap lift)
        tile_shear_sockets_cutout_3d(flat_w = flat_w, z0 = z0 - 1.0, z1 = tile_h + 1.0);

        // Top architectural anti-slip geometric hex micro-grooves & radial runoff slots
        translate([0, 0, tile_h - 1.4])
            linear_extrude(height = 2.0) {
                union() {
                    hex_ring_2d(flat_w - 46.0, flat_w - 52.0, 4.0, 3.5);
                    hex_ring_2d(flat_w - 104.0, flat_w - 110.0, 3.0, 2.5);
                    hex_ring_2d(flat_w - 166.0, flat_w - 172.0, 2.5, 2.0);
                    // 6 crisp radial drainage micro-channels stopping cleanly before boss moats
                    for (k = [0 : 5]) {
                        rotate([0, 0, k * 60.0])
                            translate([flat_w * 0.28, 0])
                                square([flat_w * 0.36, 3.0], center = true);
                    }
                }
            }

        // Central plumber-accessible quarter-turn rotary airflow diverter valve chamber
        // (Floor at Z = 50.6 mm leaves 2.6 mm solid concrete cap above active electrode stack!)
        translate([0, 0, DIVERTER_CHAMBER_Z0])
            cylinder(h = (tile_h - DIVERTER_CHAMBER_Z0) + 1.2, d = DIVERTER_CHAMBER_D, $fn = 36);
        translate([0, 0, tile_h - 1.6])
            cylinder(h = 2.4, d1 = DIVERTER_CHAMBER_D, d2 = DIVERTER_CHAMBER_D + 3.2, $fn = 36);

        // 3 internal radial cooling ducts inside wear cap linking diverter chamber to corner risers
        for (ang = [0, 120, 240]) {
            rotate([0, 0, ang])
                translate([r_boss / 2.0 + 4.0, 0, DIVERTER_CHAMBER_Z0 + 1.0 + DIVERTER_RADIAL_H / 2.0])
                    cube([r_boss - 8.0, DIVERTER_RADIAL_W, DIVERTER_RADIAL_H], center = true);
        }

        // 3 vertical ported block-cooling airflow bores opening through hollow LEGO bosses [0,120,240]
        tile_block_cooling_risers_cutout_3d(
            flat_w = flat_w,
            z0     = z0 - 1.0,
            z1     = tile_h + LEGO_BOSS_PROUD_H + 1.5
        );

        // Subtle polarity relief micro-dots near the 6 outer flat rims (3 '+' bars, 3 '-' dots)
        for (fi = [0, 2, 4]) {
            on_hex_face(flat_w - 22.0, fi)
                translate([0, 0, tile_h - 1.2]) {
                    cube([1.8, 7.0, 2.0], center = true);
                    cube([7.0, 1.8, 2.0], center = true);
                }
        }
        for (fi = [1, 3, 5]) {
            on_hex_face(flat_w - 22.0, fi)
                translate([0, 0, tile_h - 1.2])
                    cube([1.8, 7.0, 2.0], center = true);
        }
    }
}
