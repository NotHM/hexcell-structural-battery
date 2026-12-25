// =============================================================================
// lib/params.scad — HexCell Structural Battery Parameters, Presets & Asserts
// Units: millimeters (mm), SI derived metrics in lib/physics.scad
// Coordinate convention:
//   - Hex tile centered at (X=0, Y=0)
//   - Flat-top hex orientation: flat edges at Y = +/- TILE_FLAT_TO_FLAT/2
//   - Tile bottom face at Z = 0, top traffic surface at Z = TILE_HEIGHT
// =============================================================================

// --- Primary Hero Tile Geometry (Walkable/Driveway Hex Paver) ---
TILE_FLAT_TO_FLAT     = 300.0;   // Distance across opposite flat edges (mm)
TILE_HEIGHT           = 60.0;    // Total structural thickness (mm)
TILE_CORNER_CHAMFER   = 6.0;     // Edge-chipping relief bevel at hex vertices (mm)
TILE_TOP_BEVEL        = 3.0;     // Perimeter drainage micro-chamfer on upper rim (mm)
TILE_JOINT_GAP        = 3.0;     // Nominal expansion/gasket joint between tiles (mm)

// --- Internal Structural Layer Stack (sums cleanly inside TILE_HEIGHT) ---
BASE_BARRIER_T        = 10.0;    // Dense hydrophobic structural cement base (mm)
WEAR_CAP_T            = 12.0;    // High-strength textured traffic wear cap (mm)
ACTIVE_CAVITY_H       = TILE_HEIGHT - BASE_BARRIER_T - WEAR_CAP_T; // 38.0 mm
OUTER_SHELL_WALL_T    = 24.0;    // Perimeter structural concrete containment ring (mm)
ISOLATION_RING_T      = 8.0;     // Dielectric perimeter liner wall thickness (mm)
N_CELL_STACKS         = 3;       // Stacked sub-cell pairs inside ACTIVE_CAVITY_H
ELECTROLYTE_SEP_T     = 5.0;     // Alkaline cementitious separator gap thickness (mm)
CF_ELECTRODE_BED_T    = 3.5;     // Conductive mortar + CF electrode zone thickness (mm)

// --- 3D Concrete Printing (3DCP) Nozzle & Carbon-Fiber Tow Specs ---
NOZZLE_DIAMETER       = 12.0;    // Tile-scale 3DCP nozzle ID (mm)
LAYER_HEIGHT          = 5.0;     // 41.7% of nozzle diameter (optimal buildability)
BEAD_WIDTH            = 12.0;    // Nominal extruded mortar bead width (mm)
CF_TOW_DIAMETER       = 1.6;     // Continuous 12K/24K carbon-fiber tow thickness (mm)
CF_MESH_PITCH         = 18.0;    // Hex/triangular carbon-fiber lattice spacing (mm)
INTERDIG_FINGER_W     = 10.0;    // 3D-printed conductive CF-cement finger width (mm)
INTERDIG_SEP_GAP      = 6.0;     // Insulating cement separator gap (short guard, mm)

// --- Interlocking Poka-Yoke Shear Keys, Vertical LEGO Bosses & IP67 Edge Busbars ---
KEY_DEPTH             = 12.0;    // Protrusion of positive shear tongues past flat face (mm)
KEY_WIDTH             = 46.0;    // Combined shear key width per face (2 x 23 mm twin keys)
KEY_SINGLE_ROOT_W     = 18.0;    // Single twin-key root width at flat face (mm)
KEY_SINGLE_TIP_W      = 24.0;    // Single twin-key dovetail tip width (mm)
KEY_OFFSET_U          = 48.0;    // Symmetric tangent offset along hex face (mm)
KEY_CLEARANCE         = 0.4;     // Fabrication clearance inside mating sockets (mm)

// Vertical LEGO stacking alignment bosses/sockets on the 6 solid corner piers
LEGO_BOSS_RADIUS      = 154.0;   // Dead-center on solid concrete corner pier (mm)
LEGO_BOSS_BASE_D      = 12.0;    // Alignment stud base diameter at Z = TILE_HEIGHT (mm)
LEGO_BOSS_TOP_D       = 9.8;     // Alignment stud chamfered top diameter (mm)
LEGO_BOSS_PROUD_H     = 1.8;     // Protrusion above TILE_HEIGHT (keeps Z_max = 61.8 <= 62.5 mm)
LEGO_BOSS_MOAT_D      = 16.0;    // Recessed top drainage moat diameter around stud (mm)
LEGO_BOSS_MOAT_DEPTH  = 1.6;     // Moat recess depth below TILE_HEIGHT (mm)
LEGO_SOCKET_CLEAR     = 0.6;     // Radial clearance inside mating underside socket (mm)
LEGO_SOCKET_DEPTH     = 3.0;     // Underside alignment socket depth from Z = 0 (mm)

// Recessed corner jack / pry swap-out notches (zero-demolition single-block replacement)
PRY_NOTCH_W           = 14.0;    // Corner pry-bar slot width (mm)
PRY_NOTCH_D           = 4.8;     // Corner pry-bar radial depth (clears LEGO socket by > 2.5 mm)
PRY_NOTCH_H           = 7.5;     // Corner pry-bar vertical height from Z = 0 (mm)

// Integrated Underfloor & Through-Block Cooling Channels + Plumber Rotary Airflow Diverter
UNDERFLOOR_DUCT_H     = 4.5;     // Underside underfloor plenum airflow channel height (mm)
UNDERFLOOR_DUCT_W     = 13.0;    // Underside radial airflow channel width (mm)
BLOCK_COOL_RISER_D    = 6.4;     // Vertical corner block-cooling air riser diameter (mm)
DIVERTER_CHAMBER_D    = 42.0;    // Top-center recessed plumber diverter chamber diameter (mm)
DIVERTER_CHAMBER_Z0   = 50.6;    // Chamber floor Z (leaves 2.6 mm solid cap above active core)
DIVERTER_BODY_D       = 39.6;    // Quarter-turn rotary diverter manifold OD (1.2 mm clear)
DIVERTER_RADIAL_H     = 3.6;     // Internal wear-cap radial cooling distribution duct height (mm)
DIVERTER_RADIAL_W     = 8.4;     // Internal wear-cap radial cooling distribution duct width (mm)

GASKET_GROOVE_W       = 4.5;     // EPDM compression cord groove height (mm)
GASKET_GROOVE_D       = 3.2;     // Groove radial depth (mm)
GASKET_PROTRUSION     = 1.2;     // EPDM bulb protrusion into 3.0 mm joint (<= 1.3 mm)
GASKET_LOWER_Z        = 13.5;    // Lower moisture-seal ring center Z (mm)
GASKET_UPPER_Z        = 44.5;    // Upper rainwater-seal ring center Z (mm)

BUSBAR_RECESS_W       = 28.0;    // Recessed stainless/CF contact pocket width (mm)
BUSBAR_RECESS_H       = 16.0;    // Contact pocket height (mm)
BUSBAR_RECESS_D       = 9.0;     // Contact pocket depth into outer shell (mm)
BUSBAR_CENTER_Z       = 30.0;    // Center Z of recessed busbar pockets (mm)
BUSBAR_ISOLATION_WALL = 8.0;     // Min insulating concrete margin around terminal (mm)

// --- Curbside 48V BMS Termination Tile Dimensions ---
CURB_WIDTH            = 300.0;   // Architectural curb width along X (mm)
CURB_DEPTH            = 160.0;   // Curb depth along Y (mm)
CURB_HEIGHT           = 96.0;    // Curb height above grade (36 mm proud of paver deck)

// --- Desktop FDM Reusable Formwork Mold Dimensions ---
MOLD_WALL_T           = 12.0;    // PETG formwork outer wall thickness (mm)
MOLD_HEIGHT           = TILE_HEIGHT + 8.0; // 68 mm (includes 8 mm top pouring rim)
MOLD_DRAFT_DEG        = 2.0;     // Demolding draft angle (deg)
FDM_PLATE_MAX_XY      = 250.0;   // Standard Bambu/Prusa build plate limit (mm)

// --- Mesh Resolution Defaults ---
HEX_FN                = 32;
BEAD_SEGS             = 10;

// --- Named Visual Material Palette (for OpenSCAD preview & 3MF export) ---
COL_CONCRETE_BASE     = [0.68, 0.67, 0.64]; // Dense hydrophobic concrete
COL_CONCRETE_WALL     = [0.74, 0.73, 0.70]; // Extruded 3DCP Portland mortar
COL_CONCRETE_CAP      = [0.78, 0.77, 0.74]; // High-strength traffic wear cap
COL_ELECTROLYTE       = [0.36, 0.39, 0.43]; // Dark porous alkaline cement core
COL_ISOLATION_RING    = [0.85, 0.47, 0.02]; // Okabe-Ito amber dielectric polymer
COL_CF_ANODE          = [0.16, 0.18, 0.22]; // Dark Fe-coated carbon-fiber anode
COL_CF_CATHODE        = [0.62, 0.67, 0.75]; // Brushed Ni-oxide carbon-fiber cathode
COL_EPDM_GASKET       = [0.12, 0.13, 0.15]; // Matte black IP67 EPDM rubber
COL_BUSBAR_POS        = [0.86, 0.50, 0.18]; // Copper-accented 316L positive busbar
COL_BUSBAR_NEG        = [0.22, 0.60, 0.80]; // Cyan-coded 316L negative busbar
COL_BRIDGE_CLIP       = [0.92, 0.62, 0.10]; // High-vis TPU insulated jumper bridge
COL_CURB_HOUSING      = [0.58, 0.59, 0.60]; // Architectural charcoal curb concrete
COL_CURB_ELECTRONICS  = [0.20, 0.36, 0.46]; // Anodized aluminum BMS + status bar
COL_NOZZLE_STEEL      = [0.76, 0.79, 0.82]; // Brushed stainless 3DCP printhead
COL_NOZZLE_ACCENT     = [0.18, 0.45, 0.72]; // Industrial gantry blue collar
COL_MOLD_PETG         = [0.14, 0.58, 0.76]; // Technical translucent-cyan PETG mold
COL_MOLD_JIG          = [0.90, 0.48, 0.08]; // High-contrast orange CF indexing jig
COL_DIVERTER_BRASS    = [0.80, 0.64, 0.24]; // Machined brushed-brass plumber airflow diverter

// --- 3-Level Stacked LEGO Home Architectural Coordinates (Full Scale, mm) ---
// Z = 0 is Ground Plane (Basement = -2700..0, First Floor = 0..2700, Second Floor = 2700..5400)
HOME_HEX_FLAT_W       = 6200.0;  // 6.2 m flat-to-flat -> 33.29 m^2/level (~100 m^2 over 3 levels)
HOME_WALL_T           = 320.0;   // Structural stacked LEGO wall thickness (mm)
HOME_LEVEL_H          = 2700.0;  // Floor-to-floor architectural height (mm)
HOME_SLAB_T           = 220.0;   // Structural hex floor/roof deck slab thickness (mm)
HOME_BASEMENT_SLAB_T  = 250.0;   // Heavy underground bunker foundation slab (mm)
HOME_BASEMENT_Z0      = -2700.0; // Bottom of underground bunker foundation slab (mm)
HOME_GROUND_Z0        = 0.0;     // First Floor base plane (mm)
HOME_UPPER_Z0         = 2700.0;  // Second Floor base plane (mm)
HOME_ROOF_Z           = 5400.0;  // Second Floor roof deck top elevation (mm)

// Exact Rooftop Wind Turbine Hub Center (mm, OpenSCAD Z-up; hub spins around local Y -> glTF Z)
HOME_WIND_MAST_XY     = [1650.0, 1350.0];
HOME_WIND_HUB_MM      = [1650.0, 1080.0, 7100.0];
HOME_WIND_ROTOR_R     = 920.0;   // 1.84 m rotor diameter (~2.5 kW architectural turbine)

// Exact First Floor Swap-Out Structural Block Home Position (Face 5 front-right wing, mm)
// Face 5 normal = 330 deg -> outward unit vector [+cos(30), -sin(30), 0] = [+0.8660, -0.5000, 0]
HOME_SWAP_FACE        = 5;
HOME_SWAP_TANGENT_U   = 740.0;   // Offset toward right cutaway corner along Face 5 (mm)
HOME_SWAP_Z_CENTER    = 1340.0;  // Mid-wall height on First Floor (mm)
HOME_SWAP_BLOCK_W     = 580.0;   // Modular wall block width (2x hex course module, mm)
HOME_SWAP_BLOCK_H     = 380.0;   // Modular wall block height (mm)
HOME_SWAP_BLOCK_D     = 320.0;   // Wall thickness depth (mm)
HOME_SWAP_R_MID       = HOME_HEX_FLAT_W / 2.0 - HOME_WALL_T / 2.0; // 2940 mm radial center
HOME_SWAP_HOME_MM     = [
    HOME_SWAP_R_MID * cos(330) - HOME_SWAP_TANGENT_U * sin(330),
    HOME_SWAP_R_MID * sin(330) + HOME_SWAP_TANGENT_U * cos(330),
    HOME_SWAP_Z_CENTER
];
HOME_SWAP_SLIDE_DIR   = [cos(330), sin(330), 0.0];

// --- Shipping Pallet Logistics Dimensions (Standard ISO / Pickup Freight, mm) ---
PALLET_L              = 1200.0;  // Standard freight pallet length along X (mm)
PALLET_W              = 1000.0;  // Standard freight pallet width along Y (mm)
PALLET_H              = 144.0;   // Standard 4-way forklift pallet height (mm)
PALLET_BLOCKS_PER_LYR = 10;      // 10 nested canonical 300 mm hex blocks per layer
PALLET_STACK_LAYERS   = 8;       // 8 layers -> 80 blocks (~803 kg gross -> 1 half-ton pickup!)

// --- 3-Level Home Architectural & Utility Color Palette ---
COL_EARTH_SOIL        = [0.36, 0.27, 0.19]; // Layered dark topsoil / subsoil earth cutaway
COL_HOME_BASEMENT     = [0.54, 0.56, 0.58]; // Heavy precast earth-sheltered bunker concrete
COL_HOME_GROUND       = [0.76, 0.74, 0.70]; // First Floor stacked LEGO structural battery blocks
COL_HOME_UPPER        = [0.80, 0.78, 0.74]; // Second Floor stacked LEGO structural battery blocks
COL_HOME_SWAP_BLOCK   = [0.92, 0.62, 0.14]; // Highlighted amber-gold swappable structural wall block
COL_CARBON_VAULT      = [0.32, 0.34, 0.37]; // Insulated refractory steel & rockwool thermal vault
COL_CARBON_GLOW       = [0.98, 0.42, 0.08]; // 1,200 C incandescent superheated carbon thermal blocks
COL_PELLET_BURNER     = [0.24, 0.25, 0.27]; // Industrial charcoal/steel high-efficiency pellet furnace
COL_HVAC_HOT          = [0.88, 0.44, 0.16]; // Insulated warm-copper hot-air distribution ductwork
COL_HVAC_COOL         = [0.18, 0.66, 0.84]; // Cool slate-cyan earth-coupled underground cooling loop
COL_SOLAR_PV          = [0.12, 0.22, 0.42]; // Deep monocrystalline silicon PV panels + racking
COL_WIND_MAST         = [0.88, 0.90, 0.92]; // Matte white architectural wind turbine tower & nacelle
COL_WIND_ROTOR        = [0.94, 0.95, 0.96]; // Aerodynamic 3-blade fiberglass wind turbine rotor
COL_PALLET_WOOD       = [0.68, 0.52, 0.32]; // Heat-treated timber freight shipping pallet

// --- V3 Standardized 4-Type Structural Battery Block Catalog (mm) ---
// Matches lego_home_3level.scad course grid (580 mm module, 280 mm wall thickness)
WALL_BLOCK_W               = 580.0;   // Type 2 structural wall block width (mm)
WALL_BLOCK_H               = 350.0;   // Type 2 structural wall block height (mm)
WALL_BLOCK_T               = 280.0;   // Standardized wall & door-frame thickness (mm)
WALL_SHELL_T               = 38.0;    // Outer concrete containment thickness (mm)
WALL_LEGO_BOSS_D           = 54.0;    // Top vertical LEGO alignment boss diameter (mm)
WALL_LEGO_BOSS_H           = 16.0;    // Top vertical LEGO alignment boss height (mm)
WALL_KEY_DEPTH             = 24.0;    // Side dovetail shear key protrusion (mm)
WALL_KEY_ROOT_W            = 48.0;    // Side dovetail root width along wall depth (mm)
WALL_KEY_TIP_W             = 64.0;    // Side dovetail tip width along wall depth (mm)

// Built-In Household Outlet Wall Block & Dual-Bus Electrical Safety Separation
OUTLET_BOX_W               = 114.0;   // NEMA dual-gang recessed box width (mm)
OUTLET_BOX_H               = 114.0;   // NEMA dual-gang recessed box height (mm)
OUTLET_BOX_D               = 72.0;    // NEMA dual-gang recessed box depth (mm)
OUTLET_AC_DC_CLEARANCE_MM  = 24.0;    // Min dielectric clearance between 120V AC & 48V DC (>= 12 mm!)
PLUG_DC_Z_OFFSET           = -72.0;   // 48V SELV DC blind-mate plug Z offset from mid-block (mm)
PLUG_AC_Z_OFFSET           = +72.0;   // Isolated 120V AC quick-connect Z offset from mid-block (mm)

// Type 3 Single Door & Type 4 Double Door Modular Structural Frame Kits (mm)
DOOR_CLEAR_H               = 2080.0;  // Clear passage height (82", mm)
DOOR_SINGLE_CLEAR_W        = 914.0;   // Type 3 Single Door clear width (36", mm)
DOOR_SINGLE_OUTER_W        = 1160.0;  // 2 x 580 mm wall course modules (mm)
DOOR_SINGLE_OUTER_H        = 2475.0;  // Full story wall height (mm)
DOOR_SINGLE_JAMB_W         = (DOOR_SINGLE_OUTER_W - DOOR_SINGLE_CLEAR_W) / 2.0; // 123.0 mm
DOOR_SINGLE_THRESHOLD_H    = 40.0;    // Sealed thermal-break threshold height (mm)
DOOR_SINGLE_LINTEL_H       = 265.0;   // Continuous-CF tension lintel beam depth (mm)

DOOR_DOUBLE_CLEAR_W        = 1828.0;  // Type 4 Double Door clear width (72", mm)
DOOR_DOUBLE_OUTER_W        = 2320.0;  // 4 x 580 mm wall course modules (mm)
DOOR_DOUBLE_OUTER_H        = 2475.0;  // Full story wall height (mm)
DOOR_DOUBLE_JAMB_W         = (DOOR_DOUBLE_OUTER_W - DOOR_DOUBLE_CLEAR_W) / 2.0; // 246.0 mm
DOOR_DOUBLE_THRESHOLD_H    = 35.0;    // Low-profile weather-sealed threshold height (mm)
DOOR_DOUBLE_LINTEL_H       = 360.0;   // Deepened CF box-beam lintel (> DOOR_SINGLE_LINTEL_H!)

// --- V3 Partitioned Insulated Basement Thermal Room & 80-gal Indirect DHW (mm) ---
THERMAL_ROOM_WALL_T        = 220.0;   // R-42 composite concrete + rockwool partition wall (>= 180 mm!)
THERMAL_ROOM_PARTITION_Y   = -560.0;  // Partition centerline Y in Basement (Thermal Room is Y > -450)
THERMAL_ROOM_DOOR_X        = 420.0;   // Embedded Type 3 Insulated Single Door X center (mm)
DHW_TANK_D                 = 610.0;   // 80 gal (300 L) indirect stainless tank OD (mm)
DHW_TANK_H                 = 1580.0;  // 80 gal indirect stainless tank body height (mm)
DHW_TANK_GAL               = 80;      // Domestic hot water storage volume (US gal)
DHW_TANK_L                 = 300;     // Domestic hot water storage volume (Liters)
DHW_TANK_XY                = [380.0, 1340.0]; // Seated cleanly inside Basement Thermal Room

// --- V3 Material Preview Colors ---
COL_OUTLET_FACEPLATE       = [0.93, 0.94, 0.95]; // Crisp matte-white/nickel NEMA dual-gang faceplate
COL_PLUG_AC_EMERALD        = [0.06, 0.72, 0.50]; // Isolated 120V AC Wieland-style quick-connect
COL_PLUG_DC_AMBER          = [0.96, 0.62, 0.04]; // 48V SELV DC structural battery blade plug
COL_PLUG_DC_CYAN           = [0.22, 0.74, 0.97]; // 48V SELV DC negative / USB-C PD bus
COL_ROCKWOOL_INSUL         = [0.82, 0.68, 0.28]; // Golden R-42 mineral rockwool thermal-break core
COL_DHW_STAINLESS          = [0.78, 0.81, 0.85]; // Brushed 316L stainless indirect water heater jacket
COL_DHW_COPPER_COIL        = [0.85, 0.45, 0.22]; // Internal helical copper DHW heat-exchange coil
COL_DAMPER_ANODIZED        = [0.28, 0.34, 0.42]; // Anodized steel Winter-Only Floor Isolation Damper
COL_DOOR_CF_LINTEL         = [0.18, 0.20, 0.24]; // Exposed continuous carbon-fiber lintel rebar chords

// --- Derived Dimensions Helper ---
function hex_inner_cavity_w(flat_w = TILE_FLAT_TO_FLAT, wall_t = OUTER_SHELL_WALL_T) =
    flat_w - 2 * wall_t;

function hex_active_core_w(flat_w = TILE_FLAT_TO_FLAT, wall_t = OUTER_SHELL_WALL_T, iso_t = ISOLATION_RING_T) =
    flat_w - 2 * wall_t - 2 * iso_t;

function hex_tile_pitch(flat_w = TILE_FLAT_TO_FLAT, joint_gap = TILE_JOINT_GAP) =
    flat_w + joint_gap;

// --- Chemistry Presets Lookup Table ---
// Grounded strictly in peer-reviewed Chalmers Ni-Fe & MIT ec3 structural cement benchmarks.
function hexcell_preset(name = "chalmers_nife") =
    name == "mit_ec3" ? [
        "mit_ec3",
        "MIT ec3 Carbon-Cement Supercapacitor",
        1.5,    // cell_v (nominal operating voltage per stack cell)
        4.5,    // tile_v (3 bipolar sub-cells in series)
        2.0,    // wh_per_l (honest ~2.0 Wh/L structural cement supercap)
        0.18,   // r_int_ohm (low ESR carbon-black percolated network)
        12000,  // cycles (>10,000 deep cycles)
        18.50   // cost_per_tile_usd (cement + nanocarbon black + KCl + SS busbars)
    ] :
    name == "interdigitated_3dcp" ? [
        "interdigitated_3dcp",
        "3DCP Dual-Extrusion Interdigitated Cell",
        1.2,    // cell_v
        1.2,    // tile_v (single-plane dual-extruded high-surface-area comb)
        1.6,    // wh_per_l (enhanced interfacial contact area)
        0.26,   // r_int_ohm (short horizontal ion path cuts R_int)
        4000,   // cycles
        16.50   // cost_per_tile_usd (automated gantry deposition)
    ] :
    // Default: "chalmers_nife"
    [
        "chalmers_nife",
        "Chalmers Ni-Fe Rechargeable Cement Battery",
        1.2,    // cell_v (NiOOH / Fe alkaline aqueous cell)
        3.6,    // tile_v (3 bipolar sub-cells -> 13S = 46.8 V nominal 48V bus)
        1.25,   // wh_per_l (honest 0.8-1.5 Wh/L peer-reviewed range)
        0.42,   // r_int_ohm
        2500,   // cycles (rechargeable alkaline concrete battery)
        14.80   // cost_per_tile_usd (Portland cement + Ni/Fe CF mesh + busbars)
    ];

// --- Compile-Time Manufacturability & Electrical Short-Circuit Safety Guards ---
module hexcell_validate_params(
    flat_w           = TILE_FLAT_TO_FLAT,
    tile_h           = TILE_HEIGHT,
    wall_t           = OUTER_SHELL_WALL_T,
    nozzle_d         = NOZZLE_DIAMETER,
    layer_h          = LAYER_HEIGHT,
    bead_w           = BEAD_WIDTH,
    sep_t            = ELECTROLYTE_SEP_T,
    base_t           = BASE_BARRIER_T,
    cap_t            = WEAR_CAP_T,
    n_stacks         = N_CELL_STACKS,
    bed_t            = CF_ELECTRODE_BED_T,
    tow_d            = CF_TOW_DIAMETER,
    interdig_gap     = INTERDIG_SEP_GAP,
    ac_dc_clear      = OUTLET_AC_DC_CLEARANCE_MM,
    thermal_wall_t   = THERMAL_ROOM_WALL_T,
    single_lintel_h  = DOOR_SINGLE_LINTEL_H,
    double_lintel_h  = DOOR_DOUBLE_LINTEL_H
) {
    assert(flat_w >= 180.0,
           str("TILE_FLAT_TO_FLAT (", flat_w, " mm) too small for structural hex paver (min 180 mm)."));
    assert(wall_t >= 2.0 * bead_w - 0.01,
           str("Outer concrete wall (", wall_t, " mm) must be >= 2x 3DCP bead width (", 2*bead_w, " mm) for watertightness."));
    assert(layer_h >= 0.25 * nozzle_d - 0.001 && layer_h <= 0.55 * nozzle_d + 0.001,
           str("3DCP layer height (", layer_h, " mm) must stay within 25%-55% of nozzle diameter (", nozzle_d, " mm)."));
    assert(sep_t >= 3.0,
           str("Cementitious separator thickness (", sep_t, " mm) < 3.0 mm risks carbon-fiber short-circuiting."));
    assert(interdig_gap >= 4.5,
           str("Interdigitated separator gap (", interdig_gap, " mm) < 4.5 mm risks electrode short-circuiting."));
    assert(base_t + cap_t + n_stacks * (2.0 * bed_t + sep_t) <= tile_h + 0.01,
           str("Internal cell stack exceeds available TILE_HEIGHT (", tile_h, " mm)."));
    assert(base_t + cap_t + 2 * n_stacks * tow_d + (2 * n_stacks - 1) * sep_t <= tile_h + 0.01,
           str("Stacked CF meshes + separator gaps exceed ACTIVE_CAVITY_H (", tile_h - base_t - cap_t, " mm)."));
    assert(wall_t > (KEY_DEPTH - TILE_JOINT_GAP) + KEY_CLEARANCE + 8.0,
           "Outer concrete wall too thin to house interlocking shear key sockets safely.");
    assert(wall_t > BUSBAR_RECESS_D + BUSBAR_ISOLATION_WALL,
           "Outer concrete wall too thin to isolate recessed edge busbar pockets.");
    assert(ac_dc_clear >= 12.0,
           str("OUTLET_AC_DC_CLEARANCE_MM (", ac_dc_clear, " mm) < 12.0 mm violates NEC dielectric isolation between 120V AC chase and 48V DC structural electrodes."));
    assert(thermal_wall_t >= 180.0,
           str("THERMAL_ROOM_WALL_T (", thermal_wall_t, " mm) < 180.0 mm insufficient for R-40+ insulated Basement Thermal Room partition."));
    assert(double_lintel_h > single_lintel_h,
           str("DOOR_DOUBLE_LINTEL_H (", double_lintel_h, " mm) must strictly exceed DOOR_SINGLE_LINTEL_H (", single_lintel_h, " mm) for 2x clear door span."));
}

// Execute top-level compile-time guards immediately on include
hexcell_validate_params();
