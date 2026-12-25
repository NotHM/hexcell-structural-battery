// =============================================================================
// lib/hex_math.scad — Pure Functional Hexagonal Geometry & Tessellation Toolkit
// Flat-top hex convention:
//   - Flat-to-flat distance w along Y (faces at +/- w/2)
//   - Circumradius R = w / sqrt(3), side length s = w / sqrt(3)
//   - Vertices at 0, 60, 120, 180, 240, 300 deg
//   - Face 0..5 outward normals at 30, 90, 150, 210, 270, 330 deg
//   - Opposite face of face i is (i + 3) % 6 (always opposite parity -> poka-yoke!)
// =============================================================================

// --- Scalar Hex Metrics ---
function hex_circumradius(w) = w / sqrt(3);
function hex_side_len(w)     = w / sqrt(3);
function hex_apothem(w)      = w / 2.0;
function hex_area_mm2(w, chamfer = 0) =
    (sqrt(3) / 2.0) * w * w
    - (chamfer > 0 ? 6.0 * (sqrt(3) / 4.0) * chamfer * chamfer : 0);

// --- Chamfered 2D Hexagon Vertex List (CCW, strictly non-self-intersecting) ---
// Each of the 6 vertices is beveled cleanly by distance `chamfer` along the
// adjacent edges (forming a flat chamfer of length `chamfer` at each corner).
function hex_vertices_2d(w, chamfer = 0) =
    let(
        R = hex_circumradius(w),
        s = hex_side_len(w),
        c = min(max(0, chamfer), s * 0.35),
        raw = [for (k = [0 : 5]) [R * cos(k * 60), R * sin(k * 60)]]
    )
    c <= 1e-4 ? raw :
    [for (k = [0 : 5])
        let(
            p_prev = raw[(k + 5) % 6],
            p_curr = raw[k],
            p_next = raw[(k + 1) % 6],
            d_in   = p_prev - p_curr,
            d_out  = p_next - p_curr,
            u_in   = d_in / norm(d_in),
            u_out  = d_out / norm(d_out)
        )
        each [p_curr + u_in * c, p_curr + u_out * c]
    ];

// 2D chamfered hex polygon module
module hex_2d(w, chamfer = 0) {
    polygon(points = hex_vertices_2d(w, chamfer));
}

// 2D chamfered hex ring (annulus between outer_w and inner_w)
module hex_ring_2d(outer_w, inner_w, outer_chamfer = 0, inner_chamfer = 0) {
    difference() {
        hex_2d(outer_w, outer_chamfer);
        hex_2d(inner_w, inner_chamfer);
    }
}

// --- Edge Local Coordinate Frame ---
// Returns [center_xy, normal_angle_deg] for face_idx in 0..5.
// Face 0: 30 deg (+), Face 1: 90 deg (-), Face 2: 150 deg (+),
// Face 3: 210 deg (-), Face 4: 270 deg (+), Face 5: 330 deg (-)
function hex_face_normal_deg(face_idx) = 30.0 + (face_idx % 6) * 60.0;

function hex_edge_frame(w, face_idx) =
    let(
        ang = hex_face_normal_deg(face_idx),
        r   = hex_apothem(w)
    )
    [[r * cos(ang), r * sin(ang)], ang];

// Transform child into the local coordinate frame of face_idx:
//   - Local +X = outward face normal
//   - Local +Y = CCW tangent along face
//   - Local +Z = world +Z
//   - Origin at face midpoint (apothem along face normal, Z = 0)
module on_hex_face(w, face_idx) {
    fr = hex_edge_frame(w, face_idx);
    translate([fr[0][0], fr[0][1], 0])
        rotate([0, 0, fr[1]])
            children();
}

// --- Axial (q, r) Grid Coordinates for Flat-Top Hexes ---
// Basis vectors align identically with Face 0 (30 deg) and Face 1 (90 deg):
//   q = (1, 0) -> [pitch * sqrt(3)/2, pitch / 2]   (30 deg, meets Face 0 <-> Face 3)
//   r = (0, 1) -> [0, pitch]                       (90 deg, meets Face 1 <-> Face 4)
function hex_axial_to_xy(q, r, pitch) = [
    pitch * (sqrt(3) / 2.0) * q,
    pitch * (r + 0.5 * q)
];

// Generate all (q, r) axial coords within hex Manhattan radius R (R=1 -> 7-tile flower, R=2 -> 19-tile)
// Ordered starting with center [0,0], then ring 1, then ring 2...
function hex_ring_coords(radius) =
    radius <= 0 ? [[0, 0]] :
    concat(
        [[0, 0]],
        [for (rad = [1 : radius])
            for (q = [-rad : rad])
                for (r = [-rad : rad])
                    let(s = -q - r)
                    if (max(abs(q), abs(r), abs(s)) == rad)
                        [q, r]
        ]
    );

// Generate rectangular patio/walkway axial (q, r) coordinates centered near origin
function hex_rect_patio_coords(cols, rows) =
    let(
        q0 = -floor(cols / 2),
        r0 = -floor(rows / 2)
    )
    [for (c = [0 : cols - 1])
        let(
            q = q0 + c,
            r_shift = floor(q / 2)
        )
        for (row = [0 : rows - 1])
            [q, r0 + row - r_shift]
    ];

// Return 6 neighbor offsets matching faces 0..5
function hex_neighbor_offsets() = [
    [ 1,  0], // Face 0 (30 deg)
    [ 0,  1], // Face 1 (90 deg)
    [-1,  1], // Face 2 (150 deg)
    [-1,  0], // Face 3 (210 deg)
    [ 0, -1], // Face 4 (270 deg)
    [ 1, -1]  // Face 5 (330 deg)
];
