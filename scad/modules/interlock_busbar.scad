// =============================================================================
// modules/interlock_busbar.scad — Poka-Yoke Shear Keys, IP67 Gasket & Busbars
// Face polarity convention:
//   - Positive faces [0, 2, 4] (30, 150, 270 deg): Twin dovetail shear TONGUES
//   - Negative faces [1, 3, 5] (90, 210, 330 deg): Twin dovetail shear SOCKETS
//   - Opposite face (i + 3) % 6 ALWAYS has opposite parity -> zero-rotation
//     tessellation, impossible reversed polarity, vertical hot-swap lift!
// =============================================================================

include <../lib/params.scad>
use <../lib/hex_math.scad>

// ---------- 2D Dovetail Tongue & Socket Profiles (in face-local XY) ----------
// Local +X = outward face normal (x=0 is tile flat face), +Y = tangent along face.
module _single_tongue_2d(clearance = 0.0) {
    r_half   = KEY_SINGLE_ROOT_W / 2.0 - clearance;
    tip_half = KEY_SINGLE_TIP_W / 2.0  - clearance;
    d_neck   = TILE_JOINT_GAP;
    d_tip    = KEY_DEPTH - clearance;
    polygon(points = [
        [-4.0,  -r_half],
        [d_neck, -r_half],
        [d_tip,  -tip_half],
        [d_tip,   tip_half],
        [d_neck,  r_half],
        [-4.0,   r_half]
    ]);
}

// Matching socket cut into negative faces (x <= 0 is inward into tile concrete)
// Neighbor's tongue enters from x = 0 (neighbor d = 3.0) to x = -9.0 (neighbor d = 12.0).
// Pure 4-vertex trapezoid extending smoothly past x = 0 to x = +2.5 (zero coplanar vertices at x = 0!).
module _single_socket_2d(clearance = KEY_CLEARANCE) {
    // Slope compensation for exact normal clearance along dovetail flanks
    c_side   = clearance * 1.12;
    r_half   = KEY_SINGLE_ROOT_W / 2.0 + c_side;
    tip_half = KEY_SINGLE_TIP_W / 2.0  + c_side;
    d_in     = KEY_DEPTH - TILE_JOINT_GAP;       // 9.0 mm nominal penetration
    d_back   = d_in + clearance;                 // 9.4 mm socket floor
    slope    = (KEY_SINGLE_TIP_W - KEY_SINGLE_ROOT_W) / (2.0 * d_in);
    back_h   = tip_half + slope * clearance;
    out_x    = 2.5;
    out_h    = max(2.0, r_half - slope * out_x);
    polygon(points = [
        [ out_x,  -out_h],
        [-d_back, -back_h],
        [-d_back,  back_h],
        [ out_x,   out_h]
    ]);
}

// Twin tongues on one face (in face-local 2D)
module face_twin_tongues_2d() {
    for (s = [-1, 1]) {
        translate([0, s * KEY_OFFSET_U])
            _single_tongue_2d(0.0);
    }
}

// Twin sockets on one face (in face-local 2D)
module face_twin_sockets_2d(extra_clear = 0.0) {
    for (s = [-1, 1]) {
        translate([0, s * KEY_OFFSET_U])
            _single_socket_2d(KEY_CLEARANCE + extra_clear);
    }
}

// All 3 Positive faces' twin shear tongues extruded for Z span [z0, z1]
module tile_shear_tongues_3d(
    flat_w       = TILE_FLAT_TO_FLAT,
    z0           = 2.0,
    z1           = TILE_HEIGHT - TILE_TOP_BEVEL,
    bevel_top    = false,
    bead_texture = false
) {
    h = z1 - z0;
    if (h > 0.1) {
        for (fi = [0, 2, 4]) {
            on_hex_face(flat_w, fi) {
                if (!bevel_top) {
                    if (!bead_texture) {
                        translate([0, 0, z0])
                            linear_extrude(height = h)
                                face_twin_tongues_2d();
                    } else {
                        // Subtle 3DCP horizontal layer ribs matching LAYER_HEIGHT courses
                        union() {
                            translate([0, 0, z0])
                                linear_extrude(height = h)
                                    offset(delta = -0.35)
                                        face_twin_tongues_2d();
                            n_l = ceil(h / LAYER_HEIGHT);
                            for (k = [0 : n_l - 1]) {
                                zl = z0 + k * LAYER_HEIGHT;
                                lh = min(LAYER_HEIGHT - 0.85, z1 - zl - 0.3);
                                if (lh > 0.4) {
                                    translate([0, 0, zl + 0.4])
                                        linear_extrude(height = lh)
                                            face_twin_tongues_2d();
                                }
                            }
                        }
                    }
                } else {
                    // Upper wear-cap segment with smooth chamfer on each CONVEX half separately
                    // (avoiding hull() over the concave dovetail neck so mating clearance stays exact 0.40 mm!)
                    ch = min(1.8, h * 0.30);
                    r_h   = KEY_SINGLE_ROOT_W / 2.0;
                    t_h   = KEY_SINGLE_TIP_W / 2.0;
                    d_n   = TILE_JOINT_GAP;
                    d_t   = KEY_DEPTH;
                    for (s = [-1, 1]) {
                        translate([0, s * KEY_OFFSET_U, 0]) {
                            union() {
                                // Main vertical tongue up to chamfer base
                                translate([0, 0, z0])
                                    linear_extrude(height = h - ch)
                                        _single_tongue_2d(0.0);

                                // Convex Part A: straight neck [-4..d_n+0.15] tapered cleanly inward
                                hull() {
                                    translate([0, 0, z1 - ch - 0.05])
                                        linear_extrude(height = 0.05)
                                            polygon([[-4.0, -r_h], [d_n + 0.15, -r_h], [d_n + 0.15, r_h], [-4.0, r_h]]);
                                    translate([0, 0, z1 - 0.05])
                                        linear_extrude(height = 0.05)
                                            polygon([[-4.0, -(r_h - 0.6)], [d_n + 0.15, -(r_h - 0.6)], [d_n + 0.15, (r_h - 0.6)], [-4.0, (r_h - 0.6)]]);
                                }

                                // Convex Part B: dovetail flare [d_n..d_t] tapered cleanly inward
                                hull() {
                                    translate([0, 0, z1 - ch - 0.05])
                                        linear_extrude(height = 0.05)
                                            polygon([[d_n, -r_h], [d_t, -t_h], [d_t, t_h], [d_n, r_h]]);
                                    translate([0, 0, z1 - 0.05])
                                        linear_extrude(height = 0.05)
                                            polygon([[d_n, -(r_h - 0.6)], [d_t - 0.6, -(t_h - 0.6)], [d_t - 0.6, (t_h - 0.6)], [d_n, (r_h - 0.6)]]);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

// All 3 Negative faces' twin shear socket cutouts (open top & bottom for vertical hot-swap)
module tile_shear_sockets_cutout_3d(
    flat_w = TILE_FLAT_TO_FLAT,
    z0     = -1.0,
    z1     = TILE_HEIGHT + 1.0
) {
    for (fi = [1, 3, 5]) {
        on_hex_face(flat_w, fi) {
            translate([0, 0, z0])
                linear_extrude(height = z1 - z0)
                    face_twin_sockets_2d();
        }
    }
}

// ---------- 2D Tile Contour With Sockets Cut (for EPDM Gasket Tracing) ----------
module _tile_contour_with_sockets_2d(flat_w = TILE_FLAT_TO_FLAT) {
    difference() {
        hex_2d(flat_w, TILE_CORNER_CHAMFER);
        for (fi = [1, 3, 5]) {
            on_hex_face(flat_w, fi)
                face_twin_sockets_2d();
        }
    }
}

// 2D EPDM gasket horizontal ring profile:
// Protrudes GASKET_PROTRUSION (1.2 mm) along flat faces for IP67 compression seal,
// stays strictly flush/recessed inside sockets & across tongue roots (zero clash!).
module _epdm_ring_2d(flat_w = TILE_FLAT_TO_FLAT, radial_expand = 0.0) {
    difference() {
        union() {
            // Flat-face protruding seal segments (trimmed back at shear key zones)
            difference() {
                hex_2d(flat_w + 2.0 * (GASKET_PROTRUSION + radial_expand), TILE_CORNER_CHAMFER);
                // Keepout around sockets on negative faces (0.4 mm clear of mating tongues)
                for (fi = [1, 3, 5]) {
                    on_hex_face(flat_w, fi)
                        for (s = [-1, 1])
                            translate([0, s * KEY_OFFSET_U])
                                offset(delta = 0.35)
                                    _single_socket_2d(KEY_CLEARANCE);
                }
                // Keepout flush across positive tongue roots so gasket does not step onto tongue neck
                for (fi = [0, 2, 4]) {
                    on_hex_face(flat_w, fi)
                        for (s = [-1, 1])
                            translate([2.0, s * KEY_OFFSET_U])
                                square([4.4, KEY_SINGLE_ROOT_W + 2.0], center = true);
                }
            }
            // Inner seated cord lining the concrete perimeter cleanly behind sockets
            offset(delta = radial_expand)
                _tile_contour_with_sockets_2d(flat_w);
        }
        // Inner groove floor
        offset(delta = -(GASKET_GROOVE_D + radial_expand))
            _tile_contour_with_sockets_2d(flat_w);
    }
}

// ---------- Cutouts For tile_shell.scad (Busbar Pockets, Conduits, Gasket Grooves) ----------
module tile_busbar_pockets_cutout_3d(flat_w = TILE_FLAT_TO_FLAT) {
    for (fi = [0 : 5]) {
        on_hex_face(flat_w, fi) {
            // Outer recessed stainless busbar pocket
            translate([-BUSBAR_RECESS_D / 2.0 + 1.0, 0, BUSBAR_CENTER_Z])
                cube([BUSBAR_RECESS_D + 2.0, BUSBAR_RECESS_W, BUSBAR_RECESS_H], center = true);

            // Inner insulated feed-through conduit connecting active cavity to pocket rear
            conduit_x0 = -(OUTER_SHELL_WALL_T + 2.0);
            conduit_x1 = -(BUSBAR_RECESS_D - 0.5);
            conduit_l  = conduit_x1 - conduit_x0;
            translate([(conduit_x0 + conduit_x1) / 2.0, 0, BASE_BARRIER_T + ACTIVE_CAVITY_H / 2.0])
                cube([conduit_l, 14.0, ACTIVE_CAVITY_H - 1.5], center = true);
        }
    }
}

module tile_gasket_grooves_cutout_3d(flat_w = TILE_FLAT_TO_FLAT) {
    union() {
        // Upper & lower continuous IP67 perimeter gasket grooves:
        // Uniform 2D offset(+0.25 mm) around exact gasket profile guarantees zero coplanar edges anywhere!
        for (zg = [GASKET_LOWER_Z, GASKET_UPPER_Z]) {
            translate([0, 0, zg - (GASKET_GROOVE_W + 0.5) / 2.0])
                linear_extrude(height = GASKET_GROOVE_W + 0.5)
                    offset(delta = 0.25)
                        _epdm_ring_2d(flat_w, radial_expand = 0.0);
        }
        // Vertical EPDM window-frame side channels framing every busbar pocket
        for (fi = [0 : 5]) {
            on_hex_face(flat_w, fi) {
                for (sy = [-1, 1]) {
                    translate([-GASKET_GROOVE_D / 2.0 + 1.0, sy * (BUSBAR_RECESS_W / 2.0 + 2.2), BUSBAR_CENTER_Z])
                        cube([GASKET_GROOVE_D + 2.8, 3.8, GASKET_UPPER_Z - GASKET_LOWER_Z + 1.2], center = true);
                }
            }
        }
    }
}

// ---------- Exportable Part: IP67 Dual-Ring + Busbar-Frame EPDM Gasket ----------
module tile_epdm_gasket(flat_w = TILE_FLAT_TO_FLAT) {
    color(COL_EPDM_GASKET)
    union() {
        // Lower groundwater-barrier ring & upper rainwater-barrier ring
        for (zg = [GASKET_LOWER_Z, GASKET_UPPER_Z]) {
            translate([0, 0, zg - GASKET_GROOVE_W / 2.0])
                linear_extrude(height = GASKET_GROOVE_W)
                    _epdm_ring_2d(flat_w, radial_expand = 0.0);
        }
        // 12 vertical EPDM window-frame seals flanking all 6 busbar pockets
        // Radially inset 0.35 mm inside the horizontal rings' outer/inner faces -> zero coplanar slivers!
        for (fi = [0 : 5]) {
            on_hex_face(flat_w, fi) {
                for (sy = [-1, 1]) {
                    translate([-(GASKET_GROOVE_D - GASKET_PROTRUSION) / 2.0,
                               sy * (BUSBAR_RECESS_W / 2.0 + 2.2),
                               BUSBAR_CENTER_Z])
                        cube([GASKET_GROOVE_D + GASKET_PROTRUSION - 0.7,
                              3.2,
                              GASKET_UPPER_Z - GASKET_LOWER_Z], center = true);
                }
            }
        }
    }
}

// ---------- Single Recessed 316L Stainless Busbar (Face-Local Frame) ----------
module _single_busbar_3d(is_pos = true) {
    union() {
        // Main stainless steel backing bar seated inside pocket (x = -8.6 .. -4.4)
        translate([-6.5, 0, BUSBAR_CENTER_Z])
            cube([4.2, BUSBAR_RECESS_W - 5.0, BUSBAR_RECESS_H - 3.6], center = true);

        // Dual raised spring-contact rails (reach x = -1.8 mm, strictly recessed inside x = 0!)
        for (sy = [-1, 1]) {
            translate([-3.1, sy * 6.5, BUSBAR_CENTER_Z])
                cube([2.6, 4.2, BUSBAR_RECESS_H - 5.2], center = true);
        }

        // Rear feed-through contact stud mating cleanly to vertical CF collector riser (r = 136 mm -> x = -14 mm)
        translate([-11.2, 0, BUSBAR_CENTER_Z])
            cube([6.0, 10.0, 10.0], center = true);

        // Embossed polarity symbol (+ or -) centered between contact rails
        if (is_pos) {
            translate([-3.8, 0, BUSBAR_CENTER_Z]) {
                cube([1.6, 5.6, 1.4], center = true);
                cube([1.6, 1.4, 5.6], center = true);
            }
        } else {
            translate([-3.8, 0, BUSBAR_CENTER_Z])
                cube([1.6, 5.6, 1.4], center = true);
        }
    }
}

// ---------- Exportable Part: Positive Recessed Busbars (Faces 0, 2, 4) ----------
module tile_busbar_pos(flat_w = TILE_FLAT_TO_FLAT) {
    color(COL_BUSBAR_POS)
    union() {
        for (fi = [0, 2, 4]) {
            on_hex_face(flat_w, fi)
                _single_busbar_3d(is_pos = true);
        }
    }
}

// ---------- Exportable Part: Negative Recessed Busbars (Faces 1, 3, 5) ----------
module tile_busbar_neg(flat_w = TILE_FLAT_TO_FLAT) {
    color(COL_BUSBAR_NEG)
    union() {
        for (fi = [1, 3, 5]) {
            on_hex_face(flat_w, fi)
                _single_busbar_3d(is_pos = false);
        }
    }
}

// ---------- Snap-In Series/Parallel Insulated Busbar Bridge Clip ----------
// Bridges across TILE_JOINT_GAP (3.0 mm) between Tile A's face (x = 0)
// and adjacent Tile B's mating face (x = +3.0 mm).
module busbar_bridge_local(mode = "series") {
    x_mid = TILE_JOINT_GAP / 2.0; // +1.5 mm (dead center of joint gap)
    color(COL_BRIDGE_CLIP)
    union() {
        // Central TPU-overmolded insulated bridge spine straddling the 3.0 mm joint
        translate([x_mid, 0, BUSBAR_CENTER_Z])
            cube([5.2, 18.0, 11.4], center = true);

        // Dual spring-blade contact wings reaching into both neighbors' recessed busbar pockets
        for (sy = [-1, 1]) {
            translate([x_mid, sy * 6.5, BUSBAR_CENTER_Z])
                cube([6.8, 3.6, 9.6], center = true);
        }

        // Upper insulated finger-pull tab for tool-free hot-swap isolation
        translate([x_mid, 0, BUSBAR_CENTER_Z + 8.0])
            cube([2.4, 14.0, 6.0], center = true);
        translate([x_mid, 0, BUSBAR_CENTER_Z + 11.2])
            cube([4.4, 14.0, 2.0], center = true);

        // Mode indicator rib (vertical bar for series, twin side bars for parallel)
        if (mode == "parallel") {
            for (sy = [-1, 1])
                translate([x_mid, sy * 4.5, BUSBAR_CENTER_Z + 12.6])
                    cube([3.2, 1.8, 1.4], center = true);
        }
    }
}

// Exportable hero bridge clip docked cleanly on Face 0 (30 deg)
module tile_bridge_clip(flat_w = TILE_FLAT_TO_FLAT, face_idx = 0, mode = "series") {
    on_hex_face(flat_w, face_idx)
        busbar_bridge_local(mode = mode);
}

// =============================================================================
// Vertical LEGO Alignment Bosses / Sockets, Pry Swap Notches & Airflow Diverter
// =============================================================================

// 6 top vertical LEGO stacking alignment studs on solid concrete corner piers
// (r = LEGO_BOSS_RADIUS * scale; peak Z = tile_h + 1.8 = 61.8 mm <= 62.5 mm)
module tile_vertical_lego_bosses_3d(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    r_boss = LEGO_BOSS_RADIUS * (flat_w / TILE_FLAT_TO_FLAT);
    z_base = tile_h - LEGO_BOSS_MOAT_DEPTH - 0.6;
    for (k = [0 : 5]) {
        rotate([0, 0, k * 60.0])
            translate([r_boss, 0, 0])
                union() {
                    // Lower cylindrical shank anchored deep inside moat floor
                    translate([0, 0, z_base])
                        cylinder(h = LEGO_BOSS_MOAT_DEPTH + 0.65, d = LEGO_BOSS_BASE_D, $fn = 24);
                    // Proud beveled LEGO alignment frustum (Z = tile_h .. tile_h + 1.8 mm)
                    translate([0, 0, tile_h - 0.05])
                        cylinder(
                            h  = LEGO_BOSS_PROUD_H + 0.05,
                            d1 = LEGO_BOSS_BASE_D,
                            d2 = LEGO_BOSS_TOP_D,
                            $fn = 24
                        );
                }
    }
}

// 6 recessed drainage moat pockets around top LEGO alignment studs
module tile_vertical_lego_moat_cutout_3d(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) {
    r_boss = LEGO_BOSS_RADIUS * (flat_w / TILE_FLAT_TO_FLAT);
    for (k = [0 : 5]) {
        rotate([0, 0, k * 60.0])
            translate([r_boss, 0, tile_h - LEGO_BOSS_MOAT_DEPTH])
                cylinder(
                    h  = LEGO_BOSS_MOAT_DEPTH + 1.2,
                    d1 = LEGO_BOSS_MOAT_D - 1.0,
                    d2 = LEGO_BOSS_MOAT_D + 0.8,
                    $fn = 24
                );
    }
}

// 6 underside chamfered vertical LEGO mating sockets (0.6 mm radial / 1.2 mm axial clearance)
module tile_vertical_lego_sockets_cutout_3d(flat_w = TILE_FLAT_TO_FLAT) {
    r_boss = LEGO_BOSS_RADIUS * (flat_w / TILE_FLAT_TO_FLAT);
    d_bot  = LEGO_BOSS_BASE_D + 2.0 * LEGO_SOCKET_CLEAR + 1.0; // Lead-in entry chamfer
    d_top  = LEGO_BOSS_TOP_D  + 2.0 * LEGO_SOCKET_CLEAR;
    for (k = [0 : 5]) {
        rotate([0, 0, k * 60.0])
            translate([r_boss, 0, -0.3])
                cylinder(
                    h  = LEGO_SOCKET_DEPTH + 0.3,
                    d1 = d_bot,
                    d2 = d_top,
                    $fn = 24
                );
    }
}

// 6 recessed corner jack / pry swap-out notches (Z = 0 .. PRY_NOTCH_H)
module tile_pry_notches_cutout_3d(flat_w = TILE_FLAT_TO_FLAT) {
    r_corner = hex_circumradius(flat_w) - TILE_CORNER_CHAMFER * cos(30.0);
    for (k = [0 : 5]) {
        rotate([0, 0, k * 60.0])
            translate([r_corner - PRY_NOTCH_D / 2.0 + 1.5, 0, PRY_NOTCH_H / 2.0 - 0.3])
                cube([PRY_NOTCH_D + 3.0, PRY_NOTCH_W, PRY_NOTCH_H + 0.6], center = true);
    }
}

// 3 vertical through-block thermal-air cooling risers inside solid corner piers [0, 120, 240 deg]
module tile_block_cooling_risers_cutout_3d(
    flat_w = TILE_FLAT_TO_FLAT,
    z0     = -0.5,
    z1     = TILE_HEIGHT + LEGO_BOSS_PROUD_H + 1.0
) {
    r_boss = LEGO_BOSS_RADIUS * (flat_w / TILE_FLAT_TO_FLAT);
    for (ang = [0, 120, 240]) {
        rotate([0, 0, ang])
            translate([r_boss, 0, z0])
                cylinder(h = z1 - z0, d = BLOCK_COOL_RISER_D, $fn = 20);
    }
}

// ---------- Exportable Part: Plumber-Accessible Quarter-Turn Rotary Airflow Diverter ----------
// Centered strictly at (0, 0) in tile_wear_cap chamber (Z = 51.0 .. 61.2 mm) so Three.js &
// Blender rotate it smoothly around its true local axis to redirect hot/cool air between
// underfloor radiant heating/cooling channels and vertical through-block cooling risers!
module tile_airflow_diverter(
    flat_w      = TILE_FLAT_TO_FLAT,
    tile_h      = TILE_HEIGHT,
    valve_angle = 0.0
) {
    z_bot  = DIVERTER_CHAMBER_Z0 + 0.4; // 51.0 mm (0.4 mm clear of concrete chamber floor)
    z_mid  = tile_h - 2.4;              // 57.6 mm (underside of top flush plumber cap)
    z_cap  = tile_h + 0.3;              // 60.3 mm (flush serviceable brass bezel top)
    h_drum = z_mid - z_bot;             // 6.6 mm rotary baffle vane height

    color(COL_DIVERTER_BRASS)
    rotate([0, 0, valve_angle])
    union() {
        // 1. Central rotary valve shaft hub
        translate([0, 0, z_bot])
            cylinder(h = (z_cap - z_bot) - 0.1, d = 15.0, $fn = 28);

        // 2. Three 120-deg quarter-turn directional diverter baffle vanes
        //    (Turning 60-90 deg aligns open transfer sectors with either the 3 corner
        //     block-cooling risers [0,120,240] or the underfloor bypass vents [60,180,300]!)
        for (ang = [30, 150, 270]) {
            rotate([0, 0, ang])
                translate([DIVERTER_BODY_D * 0.24, 0, z_bot + h_drum / 2.0])
                    cube([DIVERTER_BODY_D * 0.48, 5.2, h_drum], center = true);
        }

        // 3. Lower retention guide ring linking all 3 vanes into a rigid single-piece rotor
        translate([0, 0, z_bot])
            linear_extrude(height = 1.6)
                difference() {
                    circle(d = DIVERTER_BODY_D - 1.2, $fn = 36);
                    circle(d = DIVERTER_BODY_D - 7.6, $fn = 36);
                }

        // 4. Flush machined plumber-accessible service flange cap (with recessed hex wrench socket)
        difference() {
            union() {
                translate([0, 0, z_mid - 0.3])
                    cylinder(h = (z_cap - z_mid) + 0.3, d = DIVERTER_BODY_D, $fn = 36);

                // Raised directional flow pointer arrow + 16 mm hex wrench collar on top face
                translate([0, 0, z_cap - 0.1])
                    cylinder(h = 0.9, d = 22.0, $fn = 6);

                // Crisp directional arrow pointing along +X showing active airflow route
                translate([0, 0, z_cap - 0.1])
                    linear_extrude(height = 1.0)
                        polygon(points = [
                            [-11.0, -2.4],
                            [  9.0, -2.4],
                            [  9.0, -5.6],
                            [ 17.5,  0.0],
                            [  9.0,  5.6],
                            [  9.0,  2.4],
                            [-11.0,  2.4]
                        ]);
            }
            // Standard 12 mm internal square/hex plumber wrench drive recess (4.0 mm deep)
            translate([0, 0, z_cap - 3.2])
                cylinder(h = 5.0, d = 12.2, $fn = 6);
        }
    }
}
