// =============================================================================
// lib/extrusion_3dcp.scad — Watertight 3DCP Ovoid Bead Sweeper & CF Electrodes
// Pure OpenSCAD Manifold geometry engine: zero external library dependencies.
// =============================================================================

include <params.scad>
use <hex_math.scad>

// ---------- Vector Utilities ----------
function _v2len(v)  = sqrt(v[0]*v[0] + v[1]*v[1]);
function _v2unit(v) = let(l = _v2len(v)) l > 1e-9 ? [v[0]/l, v[1]/l] : [1, 0];
function _v2dot(a, b) = a[0]*b[0] + a[1]*b[1];

// ---------- Ovoid / Stadium 3DCP Mortar Bead Cross-Section ----------
// Generates `segs` 2D profile points [rx, rz] ordered CCW in (n_in, +Z) plane:
// flat top/bottom inter-layer bond pads + semicircular curved outer flanks.
function _ovoid_profile_2d(w, h, segs = BEAD_SEGS) =
    let(
        r_f   = min(h / 2.0, w / 2.0),
        half_flat = max(0.0, (w - 2.0 * r_f) / 2.0),
        half_segs = max(4, floor(segs / 2))
    )
    concat(
        // Right semicircle (+rx side): -90 deg -> +90 deg
        [for (k = [0 : half_segs - 1])
            let(a = -90.0 + k * 180.0 / (half_segs - 1))
            [half_flat + r_f * cos(a), r_f * sin(a)]
        ],
        // Left semicircle (-rx side): +90 deg -> +270 deg
        [for (k = [0 : half_segs - 1])
            let(a = 90.0 + k * 180.0 / (half_segs - 1))
            [-half_flat + r_f * cos(a), r_f * sin(a)]
        ]
    );

// ---------- Watertight Planar Closed/Open Ovoid Bead Sweeper ----------
// Sweeps a horizontal 3DCP ovoid mortar bead along a 2D or 3D planar polyline
// at constant Z (takes Z from points[0][2] when 3D, or 0 when 2D).
// Winding: strictly CW from outside -> positive signed volume, 0 non-manifold edges!
module sweep_ovoid_bead(points, w = BEAD_WIDTH, h = LAYER_HEIGHT, closed = true, segs = BEAD_SEGS) {
    n = len(points);
    assert(n >= (closed ? 3 : 2), "sweep_ovoid_bead requires >= 3 closed or >= 2 open points");

    z_base = len(points[0]) >= 3 ? points[0][2] : 0.0;
    pts2   = [for (p = points) [p[0], p[1]]];
    prof   = _ovoid_profile_2d(w, h, segs);
    m      = len(prof);

    // Compute inward-pointing unit miter vector at each vertex (CCW planar loop)
    // For CCW edge tangent t = [tx, ty], inward normal is n_in = [-ty, tx].
    // Check signed area to ensure CCW orientation automatically.
    area2 = [for (i = [0 : n - 1])
        let(p0 = pts2[i], p1 = pts2[(i + 1) % n])
        p0[0]*p1[1] - p1[0]*p0[1]
    ];
    sum_area = [for (s = 0, i = 0; i <= n; s = (i < n ? s + area2[i] : s), i = i + 1) s][n];
    p_ccw = (closed && sum_area < 0) ? [for (i = [n - 1 : -1 : 0]) pts2[i]] : pts2;

    miters = [for (i = [0 : n - 1])
        let(
            p_prev = closed ? p_ccw[(i + n - 1) % n] : (i > 0 ? p_ccw[i - 1] : p_ccw[0]),
            p_curr = p_ccw[i],
            p_next = closed ? p_ccw[(i + 1) % n] : (i < n - 1 ? p_ccw[i + 1] : p_ccw[n - 1]),
            t0     = (closed || i > 0)     ? _v2unit(p_curr - p_prev) : _v2unit(p_next - p_curr),
            t1     = (closed || i < n - 1) ? _v2unit(p_next - p_curr) : _v2unit(p_curr - p_prev),
            n0     = [-t0[1], t0[0]],
            n1     = [-t1[1], t1[0]],
            bis    = n0 + n1,
            blen   = _v2len(bis),
            n_avg  = blen > 1e-6 ? bis / blen : n1,
            cos_h  = max(0.35, _v2dot(n_avg, n1)),
            scale  = min(1.8, 1.0 / cos_h)
        )
        [n_avg[0] * scale, n_avg[1] * scale]
    ];

    ring_verts = [
        for (i = [0 : n - 1])
            for (j = [0 : m - 1])
                [
                    p_ccw[i][0] + prof[j][0] * miters[i][0],
                    p_ccw[i][1] + prof[j][0] * miters[i][1],
                    z_base + prof[j][1]
                ]
    ];

    seg_count = closed ? n : n - 1;
    side_faces = [
        for (i = [0 : seg_count - 1])
            let(i1 = (i + 1) % n)
            for (j = [0 : m - 1])
                let(
                    j1 = (j + 1) % m,
                    a0 = i  * m + j,
                    a1 = i  * m + j1,
                    b0 = i1 * m + j,
                    b1 = i1 * m + j1
                )
                each [
                    [a0, b1, a1],
                    [a0, b0, b1]
                ]
    ];

    if (closed) {
        polyhedron(points = ring_verts, faces = side_faces, convexity = 10);
    } else {
        c0_idx = n * m;
        c1_idx = c0_idx + 1;
        all_verts = concat(ring_verts, [
            [p_ccw[0][0],     p_ccw[0][1],     z_base],
            [p_ccw[n - 1][0], p_ccw[n - 1][1], z_base]
        ]);
        start_cap = [for (j = [0 : m - 1]) [c0_idx, j, (j + 1) % m]];
        end_cap   = [for (j = [0 : m - 1])
            let(base = (n - 1) * m)
            [c1_idx, base + (j + 1) % m, base + j]
        ];
        polyhedron(
            points = all_verts,
            faces  = concat(side_faces, start_cap, end_cap),
            convexity = 10
        );
    }
}

// ---------- 3DCP Hexagonal Perimeter Wall Stack ----------
// Builds either smooth CSG perimeter walls or stacked watertight ovoid mortar beads.
// Two concentric overlapping mortar beads span OUTER_SHELL_WALL_T (24 mm = 2 x 12 mm).
module hex_3dcp_wall_stack(
    outer_w      = TILE_FLAT_TO_FLAT,
    inner_w      = hex_inner_cavity_w(),
    z0           = BASE_BARRIER_T,
    z1           = TILE_HEIGHT - WEAR_CAP_T,
    layer_h      = LAYER_HEIGHT,
    bead_w       = BEAD_WIDTH,
    chamfer      = TILE_CORNER_CHAMFER,
    render_beads = true,
    clip_z_frac  = 1.0
) {
    z_clip = z0 + (z1 - z0) * max(0.0, min(1.0, clip_z_frac));
    if (z_clip > z0 + 0.05) {
        if (!render_beads) {
            translate([0, 0, z0])
                linear_extrude(height = z_clip - z0)
                    hex_ring_2d(outer_w, inner_w, chamfer, max(0, chamfer * 0.6));
        } else {
            // Compute how many concentric beads span the wall thickness
            wall_t    = (outer_w - inner_w) / 2.0;
            n_passes  = max(1, round(wall_t / bead_w));
            pass_step = wall_t / n_passes;
            // Overlap adjacent beads horizontally & vertically for 100% solid watertight fusion
            eff_bw    = pass_step + 1.1;
            eff_bh    = layer_h + 0.65;
            n_layers  = ceil((z1 - z0) / layer_h);

            intersection() {
                // Clean vertical trim to [z0, z_clip]
                translate([0, 0, z0])
                    linear_extrude(height = z_clip - z0)
                        hex_2d(outer_w + 4.0, chamfer);

                union() {
                    // Thin recessed internal fusion web guarantees zero air voids between passes
                    if (n_passes >= 2) {
                        mid_outer = outer_w - 2.0 * (pass_step * 0.55);
                        mid_inner = inner_w + 2.0 * (pass_step * 0.55);
                        if (mid_outer > mid_inner + 1.0) {
                            translate([0, 0, z0])
                                linear_extrude(height = z1 - z0)
                                    hex_ring_2d(mid_outer, mid_inner, chamfer * 0.85, chamfer * 0.65);
                        }
                    }

                    for (li = [0 : n_layers - 1]) {
                        zc = z0 + (li + 0.5) * layer_h;
                        if (zc - eff_bh / 2.0 < z_clip) {
                            for (pi = [0 : n_passes - 1]) {
                                w_pass = outer_w - (2 * pi + 1) * pass_step;
                                c_pass = max(1.0, chamfer * (w_pass / outer_w));
                                pts2   = hex_vertices_2d(w_pass, c_pass);
                                pts3   = [for (p = pts2) [p[0], p[1], zc]];
                                sweep_ovoid_bead(pts3, w = eff_bw, h = eff_bh, closed = true, segs = BEAD_SEGS);
                            }
                        }
                    }
                }
            }
        }
    }
}

// ---------- Continuous Carbon-Fiber Hexagonal/Triangular Mesh Layer ----------
// Authentic woven continuous-CF tow grid clipped cleanly to active hex zone,
// bordered by a solid perimeter collector bus ring and radial collector tabs
// terminating into designated positive [0,2,4] or negative [1,3,5] edge faces.
module cf_hex_mesh_layer(
    flat_w     = hex_active_core_w() - 4.0,
    pitch      = CF_MESH_PITCH,
    tow_d      = CF_TOW_DIAMETER,
    tab_faces  = [0, 2, 4],
    tab_reach  = TILE_FLAT_TO_FLAT / 2.0 - 17.0, // Reaches r = 133 mm (inside wall feed-through)
    tab_w      = 12.0
) {
    R_max  = hex_circumradius(flat_w) + pitch;
    n_line = ceil(R_max / pitch) + 1;
    bar_w  = max(1.6, tow_d * 1.15);

    linear_extrude(height = tow_d, center = true) {
        union() {
            // 3-axis triangular/hexagonal woven continuous carbon-fiber lattice
            intersection() {
                hex_2d(flat_w, chamfer = 4.0);
                union() {
                    for (ang = [0, 60, 120]) {
                        rotate([0, 0, ang])
                            for (k = [-n_line : n_line]) {
                                translate([0, k * pitch])
                                    square([2 * R_max + 20, bar_w], center = true);
                            }
                    }
                }
            }

            // Continuous perimeter CF collector frame ring (joins all tow ends cleanly)
            hex_ring_2d(flat_w, flat_w - 6.0, 4.0, 3.0);

            // Folded collector tabs extending cleanly into designated busbar conduits
            for (fi = tab_faces) {
                ang = hex_face_normal_deg(fi);
                r0  = hex_apothem(flat_w) - 4.0;
                len_tab = max(6.0, tab_reach - r0);
                rotate([0, 0, ang])
                    translate([r0 + len_tab / 2.0, 0])
                        square([len_tab, tab_w], center = true);
            }
        }
    }
}

// ---------- 2D Interdigitated Electrode Comb Profile ----------
// polarity = +1 (Cathode, spine at -Y / Face 4 at 270 deg, fingers extending +Y)
// polarity = -1 (Anode,   spine at +Y / Face 1 at 90 deg,  fingers extending -Y)
// Mathematically guaranteed separation >= sep_gap between opposing combs!
module _interdig_comb_raw_2d(flat_w, finger_w, sep_gap, polarity = 1, tab_reach = 134.0) {
    pitch    = finger_w + sep_gap;
    half_y   = hex_apothem(flat_w) - 6.0; // Spine centerline near +/- Y flat edge
    spine_t  = finger_w + 2.0;
    n_pair   = floor((hex_circumradius(flat_w) - 10.0) / (2 * pitch));
    finger_l = 2.0 * half_y - spine_t - sep_gap;

    union() {
        intersection() {
            hex_2d(flat_w, chamfer = 4.0);
            union() {
                // Main horizontal collector spine at -Y (+1 cathode) or +Y (-1 anode)
                translate([0, -polarity * (half_y - spine_t / 2.0)])
                    square([flat_w * 1.15, spine_t], center = true);

                // Interleaved vertical conductive CF-cement fingers
                for (k = [-n_pair : n_pair]) {
                    x_pos = (polarity > 0 ? (2 * k) : (2 * k + 1)) * pitch;
                    // Shift finger away from opposite spine by exact sep_gap
                    y_center = -polarity * (sep_gap / 2.0);
                    translate([x_pos, y_center])
                        square([finger_w, finger_l], center = true);
                }
            }
        }

        // Radial busbar collector tab connecting spine cleanly to Face 4 (+1) or Face 1 (-1)
        face_ang = polarity > 0 ? 270.0 : 90.0;
        r0       = half_y - spine_t;
        t_len    = max(8.0, tab_reach - r0);
        rotate([0, 0, face_ang])
            translate([r0 + t_len / 2.0, 0])
                square([t_len, 14.0], center = true);
    }
}

module cf_interdigitated_comb_2d(
    flat_w    = hex_active_core_w() - 6.0,
    finger_w  = INTERDIG_FINGER_W,
    sep_gap   = INTERDIG_SEP_GAP,
    polarity  = 1,
    tab_reach = TILE_FLAT_TO_FLAT / 2.0 - 16.0
) {
    // Explicit boolean short-circuit guard: subtract opposing comb inflated by exact sep_gap!
    difference() {
        _interdig_comb_raw_2d(flat_w, finger_w, sep_gap, polarity, tab_reach);
        offset(delta = sep_gap)
            _interdig_comb_raw_2d(flat_w, finger_w, sep_gap, -polarity, tab_reach);
    }
}

// 3D extruded interdigitated comb with subtle 3DCP horizontal layer striations
module cf_interdigitated_comb(
    flat_w    = hex_active_core_w() - 6.0,
    finger_w  = INTERDIG_FINGER_W,
    sep_gap   = INTERDIG_SEP_GAP,
    h         = ACTIVE_CAVITY_H - 4.0,
    polarity  = 1,
    tab_reach = TILE_FLAT_TO_FLAT / 2.0 - 16.0
) {
    layer_h  = LAYER_HEIGHT;
    n_layers = max(1, floor(h / layer_h));
    actual_h = n_layers * layer_h;

    // Slight layer relief chamfer keeps authentic 3DCP printed look while preserving >= sep_gap!
    union() {
        // Core continuous prism slightly inset (-0.35 mm) for clean watertight fusion
        linear_extrude(height = actual_h)
            offset(delta = -0.35)
                cf_interdigitated_comb_2d(flat_w, finger_w, sep_gap, polarity, tab_reach);

        // Stacked 3DCP extruded bands (exact nominal width at mid-layer, recessed at seams)
        for (i = [0 : n_layers - 1]) {
            translate([0, 0, i * layer_h + 0.45])
                linear_extrude(height = layer_h - 0.9)
                    cf_interdigitated_comb_2d(flat_w, finger_w, sep_gap, polarity, tab_reach);
        }
    }
}

// ---------- Deterministic 3DCP Toolpath Waypoint Generator ----------
// Mirrors scad/scripts/export_toolpath.py identically (< 0.01 mm agreement)
// Returns list of [x, y, z] points for a single hex bead pass at flat-to-flat w and height z.
function generate_3dcp_hex_loop(w, z, chamfer = TILE_CORNER_CHAMFER) =
    let(
        pts2 = hex_vertices_2d(w, chamfer),
        n    = len(pts2)
    )
    [for (i = [0 : n])
        let(p = pts2[i % n])
        [p[0], p[1], z]
    ];

function generate_3dcp_toolpath_points(
    w       = TILE_FLAT_TO_FLAT,
    h       = TILE_HEIGHT,
    layer_h = LAYER_HEIGHT,
    bead_w  = BEAD_WIDTH
) =
    let(
        n_layers = floor(h / layer_h),
        w_outer  = w - bead_w,
        w_inner  = w - 3.0 * bead_w
    )
    [for (li = [0 : n_layers - 1])
        let(z = (li + 0.5) * layer_h)
        each concat(
            generate_3dcp_hex_loop(w_outer, z, TILE_CORNER_CHAMFER * (w_outer / w)),
            generate_3dcp_hex_loop(w_inner, z, TILE_CORNER_CHAMFER * (w_inner / w))
        )
    ];
