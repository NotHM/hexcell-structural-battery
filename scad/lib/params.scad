// =============================================================================
// lib/params.scad — HexCell V4 Structural Battery Parameters, Presets & Asserts
// Single Source of Truth — Units: millimeters (mm), SI derived in lib/physics.scad
//
// V4 Architectural & Remediation Unification (HEXCELL-V4-REMEDIATION-SPEC-2026-05):
//   - SKU A: Core Structural Energy Shell (Types 1A/1B, 2/2-O, 3 KD, 4 KD)
//   - SKU B: Optional Isolated Thermal Vault Module (N2-inerted 1,200 C carbon
//            canister or 750 C MgO ETS inside 6-sided R-42 Basement Thermal Room)
//   - Unified Wall Module: HOME_WALL_T == WALL_BLOCK_T == 280.0 mm
//   - Unified Deck Depth : HOME_SLAB_T == TYPE1B_CASSETTE_H == 160.0 mm
//   - Unified Swap Block : HOME_SWAP_BLOCK_H == WALL_BLOCK_H == 350.0 mm
//   - Floor Names        : ["Basement", "Ground Floor", "Second Floor"]
// =============================================================================

// --- Primary Hero Tile Geometry (Type 1A: On-Grade Walkable Hex Paver) ---
// Strictly on-grade / composite topping — NEVER clear-spanning!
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
N_CELL_STACKS         = 3;       // 3 hermetically walled HDPE bipolar cell trays
ELECTROLYTE_SEP_T     = 5.0;     // Alkaline cementitious separator gap thickness (mm)
CF_ELECTRODE_BED_T    = 3.5;     // Conductive mortar + CF electrode zone thickness (mm)

// --- 3D Concrete Printing (3DCP) R&D Prototyping / Mold Tooling Nozzle Specs ---
NOZZLE_DIAMETER       = 12.0;    // R&D tile-scale 3DCP nozzle ID (mm)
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
LEGO_BOSS_PROUD_H     = 1.8;     // Protrusion above TILE_HEIGHT (Z_max = 61.8 mm)
LEGO_BOSS_MOAT_D      = 16.0;    // Recessed top drainage moat diameter around stud (mm)
LEGO_BOSS_MOAT_DEPTH  = 1.6;     // Moat recess depth below TILE_HEIGHT (mm)
LEGO_SOCKET_CLEAR     = 0.6;     // Radial clearance inside mating underside socket (mm)
LEGO_SOCKET_DEPTH     = 3.0;     // Underside alignment socket depth from Z = 0 (mm)

// Recessed corner jack / pry swap-out notches (on-grade Type 1A serviceability)
PRY_NOTCH_W           = 14.0;    // Corner pry-bar slot width (mm)
PRY_NOTCH_D           = 4.8;     // Corner pry-bar radial depth (clears LEGO socket by > 2.5 mm)
PRY_NOTCH_H           = 7.5;     // Corner pry-bar vertical height from Z = 0 (mm)

// Integrated On-Grade Underfloor Micro-Plenum & Plumber Rotary Airflow Diverter
UNDERFLOOR_DUCT_H     = 4.5;     // Underside micro-channel height on Type 1A paver (mm)
UNDERFLOOR_DUCT_W     = 13.0;    // Underside radial channel width (mm)
BLOCK_COOL_RISER_D    = 6.4;     // Corner vent bore for Type 1A paver (mm)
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
COL_CONCRETE_WALL     = [0.74, 0.73, 0.70]; // Sand-lightweight precast concrete
COL_CONCRETE_CAP      = [0.78, 0.77, 0.74]; // High-strength traffic wear cap
COL_ELECTROLYTE       = [0.36, 0.39, 0.43]; // Dark porous alkaline cement core
COL_ISOLATION_RING    = [0.85, 0.47, 0.02]; // Okabe-Ito amber dielectric / HDPE tray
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
COL_DIVERTER_BRASS    = [0.80, 0.64, 0.24]; // Machined brushed-brass airflow diverter

// --- V4 Standardized 4-Type Structural Battery Block Catalog (mm) ---
// Type 1B: Post-Tensioned Ribbed Structural Spanning Cassette (5.44-5.56 m clear span!)
TYPE1B_CASSETTE_W          = 580.0;   // Matches 580 mm Type 2 wall course grid 1:1
TYPE1B_CASSETTE_L          = 480.0;   // 2x2 = 1,160 x 960 mm zero-overhang pallet fit!
TYPE1B_CASSETTE_H          = 160.0;   // Unified structural spanning deck depth
TYPE1B_FLANGE_T            = 45.0;    // Top compression flange thickness (mm)
TYPE1B_RIB_W               = 55.0;    // Width of each of the 2 structural ribs (mm)
TYPE1B_RIB_H               = 115.0;   // Open rib / HVAC utility chase depth (mm)
TYPE1B_RIB_CC              = 290.0;   // Rib center-to-center spacing (mm)
TYPE1B_PT_DUCT_D           = 22.0;    // Longitudinal PT strand duct ID in each rib (mm)
TYPE1B_CONCRETE_RHO        = 2.32;    // Normal-weight 38 MPa concrete (kg/L)

// Type 2: TRUE Hollow-Core Structural Wall Block (ACI 318 sand-lightweight concrete!)
WALL_BLOCK_W               = 580.0;   // Type 2 structural wall block width (mm)
WALL_BLOCK_H               = 350.0;   // Type 2 structural wall block height (mm)
WALL_BLOCK_T               = 280.0;   // Unified wall & door-frame thickness (mm)
WALL_FACE_SHELL_T          = 28.0;    // Front & rear face shell thickness (mm)
WALL_WEB_T                 = 30.0;    // Left, center & right web thickness (mm)
WALL_CORE_W                = 245.0;   // Width of each twin vertical hollow core (mm)
WALL_CORE_D                = 224.0;   // Depth of each twin vertical hollow core (mm)
WALL_PT_DUCT_D             = 28.0;    // Vertical M20 Duplex PT tie-rod duct ID (mm)
WALL_PT_BOSS_D             = 52.0;    // Local boss cylinder around PT duct (12 mm cover)
WALL_RACEWAY_D             = 32.0;    // Front interior -Y NEC Art. 604 dado reveal depth (mm)
WALL_RACEWAY_H             = 95.0;    // Front interior -Y NEC Art. 604 dado reveal height (mm)
WALL_RACEWAY_Z0            = 120.0;   // Dado raceway bottom elevation above block base (mm)
WALL_CONCRETE_RHO          = 1.95;    // ACI 318 sand-lightweight precast concrete (kg/L)
WALL_LEGO_BOSS_D           = 50.0;    // Top vertical LEGO alignment boss diameter (mm)
WALL_LEGO_BOSS_H           = 16.0;    // Top vertical LEGO alignment boss height (mm)
WALL_KEY_DEPTH             = 24.0;    // Side dovetail shear key protrusion (mm)
WALL_KEY_ROOT_W            = 48.0;    // Side dovetail root width along wall depth (mm)
WALL_KEY_TIP_W             = 64.0;    // Side dovetail tip width along wall depth (mm)

// Built-In Household Outlet Wall Block & Front-Accessible NEC Art. 604 Steel Raceway
OUTLET_BOX_W               = 114.0;   // NEMA dual-gang recessed box width (mm)
OUTLET_BOX_H               = 114.0;   // NEMA dual-gang recessed box height (mm)
OUTLET_BOX_D               = 72.0;    // NEMA dual-gang recessed box depth (mm)
OUTLET_AC_DC_CLEARANCE_MM  = 24.0;    // MANDATORY min 3D clear gap AC <-> DC (>= 24.0 mm!)
RACEWAY_AC_Z_OFFSET        = +26.0;   // Upper 120V AC compartment offset from raceway center (mm)
RACEWAY_DC_Z_OFFSET        = -26.0;   // Lower 48V SELV DC compartment offset from raceway center (mm)
PLUG_DC_Z_OFFSET           = -28.0;   // 48V SELV DC lower dado bus Z offset from mid-block (mm)
PLUG_AC_Z_OFFSET           = +28.0;   // Isolated 120V AC upper dado bus Z offset from mid-block (mm)

// Type 3 Single Door & Type 4 Double Door Knock-Down Bolted Frame Kits
// Every individual sub-piece is < 80 kg AND <= 1,160 mm (zero pallet overhang!)
DOOR_CLEAR_H               = 2080.0;  // Clear passage height (82", mm)
DOOR_SINGLE_CLEAR_W        = 914.0;   // Type 3 Single Door clear width (36", mm)
DOOR_SINGLE_OUTER_W        = 1160.0;  // 2 x 580 mm wall course modules (mm)
DOOR_SINGLE_OUTER_H        = 2475.0;  // Full story wall height (mm)
DOOR_SINGLE_JAMB_W         = (DOOR_SINGLE_OUTER_W - DOOR_SINGLE_CLEAR_W) / 2.0; // 123.0 mm
DOOR_SINGLE_THRESHOLD_H    = 50.0;    // Thermal-break precast threshold sill height (mm)
DOOR_SINGLE_LINTEL_H       = 265.0;   // Encased HSS 150x100x6.3 composite lintel depth (mm)

DOOR_DOUBLE_CLEAR_W        = 1828.0;  // Type 4 Double Door clear width (72", mm)
DOOR_DOUBLE_OUTER_W        = 2320.0;  // 4 x 580 mm wall course modules (mm)
DOOR_DOUBLE_OUTER_H        = 2475.0;  // Full story wall height (mm)
DOOR_DOUBLE_JAMB_W         = (DOOR_DOUBLE_OUTER_W - DOOR_DOUBLE_CLEAR_W) / 2.0; // 246.0 mm
DOOR_DOUBLE_THRESHOLD_H    = 45.0;    // Split thermal-break precast threshold sill height (mm)
DOOR_DOUBLE_LINTEL_H       = 360.0;   // Spliced encased HSS 200x100x6.3 box lintel depth (mm)

// --- 3-Level Stacked Modular Building Architectural Coordinates (Full Scale, mm) ---
// Z = 0 is Ground Plane:
//   Basement     : -2700 ..    -5 mm (Waterproofed envelope + 450 mm anti-flotation heel)
//   Ground Floor :     0 .. +2695 mm (160 mm Type 1B deck + 280 mm hollow walls)
//   Second Floor : +2700 .. +5540 mm (160 mm deck + walls + 160 mm Type 1B roof deck)
HOME_HEX_FLAT_W       = 6200.0;  // 6.2 m flat-to-flat -> 33.29 m^2/level (~100 m^2 over 3 levels)
HOME_WALL_T           = WALL_BLOCK_T;     // 280.0 mm UNIFIED with Type 2!
HOME_LEVEL_H          = 2700.0;  // Floor-to-floor architectural height (mm)
HOME_SLAB_T           = TYPE1B_CASSETTE_H;// 160.0 mm UNIFIED with Type 1B!
HOME_BASEMENT_SLAB_T  = 250.0;   // Heavy monolithic waterproofed basement slab (mm)
HOME_FOOTING_HEEL_W   = 450.0;   // Anti-flotation perimeter footing toe/heel (mm)
HOME_BASEMENT_Z0      = -2700.0; // Bottom of Basement foundation slab (mm)
HOME_GROUND_Z0        = 0.0;     // Ground Floor base plane (mm)
HOME_UPPER_Z0         = 2700.0;  // Second Floor base plane (mm)
HOME_ROOF_Z           = 5540.0;  // Second Floor roof deck top elevation (mm)

// Exact Rooftop Wind Turbine Hub Center (honestly rated 0.75 kW @ 11 m/s, isolated mast)
HOME_WIND_MAST_XY     = [1650.0, 1350.0];
HOME_WIND_HUB_MM      = [1650.0, 1080.0, 7240.0];
HOME_WIND_ROTOR_R     = 920.0;   // 1.84 m rotor diameter (~0.75 kW @ 11 m/s)

// Exact Ground Floor Swap-Out Structural Block Home Position (Face 5 front-right wing, mm)
// Unified with Type 2 wall module: 580 x 350 x 280 mm!
HOME_SWAP_FACE        = 5;
HOME_SWAP_TANGENT_U   = 740.0;   // Offset toward right cutaway corner along Face 5 (mm)
HOME_SWAP_Z_CENTER    = 1340.0;  // Mid-wall height on Ground Floor (mm)
HOME_SWAP_BLOCK_W     = WALL_BLOCK_W; // 580.0 mm UNIFIED
HOME_SWAP_BLOCK_H     = WALL_BLOCK_H; // 350.0 mm UNIFIED
HOME_SWAP_BLOCK_D     = WALL_BLOCK_T; // 280.0 mm UNIFIED
HOME_SWAP_R_MID       = HOME_HEX_FLAT_W / 2.0 - HOME_WALL_T / 2.0; // 2960 mm radial center
HOME_SWAP_HOME_MM     = [
    HOME_SWAP_R_MID * cos(330) - HOME_SWAP_TANGENT_U * sin(330),
    HOME_SWAP_R_MID * sin(330) + HOME_SWAP_TANGENT_U * cos(330),
    HOME_SWAP_Z_CENTER
];
HOME_SWAP_SLIDE_DIR   = [cos(330), sin(330), 0.0];

// --- Universal Intermodal Pallet Logistics (Zero Overhang, <= 712 kg Gross) ---
PALLET_L              = 1200.0;  // Standard universal pallet length along X (mm)
PALLET_W              = 1000.0;  // Standard universal pallet width along Y (mm)
PALLET_H              = 144.0;   // Standard 4-way forklift pallet height (mm)
PALLET_TARE_KG        = 22.0;    // Heat-treated timber pallet tare mass (kg)
PALLET_BLOCKS_PER_LYR = 10;      // 10 nested canonical 300 mm Type 1A pavers per layer
PALLET_STACK_LAYERS   = 7;       // 7 layers = 70 pavers (691 kg gross <= 750 kg half-ton!)
TYPE1B_PER_PALLET     = 16;      // 4 layers x 4 (2x2 = 1160x960) = 712 kg gross
TYPE2_PER_PALLET      = 18;      // 3 layers x 6 = 654 kg gross (1,194 mm tall)

// --- V4 6-Sided R-42 Basement Thermal Room & 80-gal 140 F Indirect DHW (mm) ---
THERMAL_ROOM_WALL_T        = 280.0;   // True 6-sided R-42 mineral-wool composite partition (>= 267 mm wool + skins!)
THERMAL_ROOM_PARTITION_Y   = -560.0;  // Partition centerline Y in Basement
THERMAL_ROOM_DOOR_X        = 420.0;   // Embedded Type 3 Insulated Single Door X center (mm)
DHW_TANK_D                 = 610.0;   // 80 gal (300 L) indirect stainless tank OD (mm)
DHW_TANK_H                 = 1580.0;  // 80 gal indirect stainless tank body height (mm)
DHW_TANK_GAL               = 80;      // Domestic hot water storage volume (US gal)
DHW_TANK_L                 = 300;     // Domestic hot water storage volume (Liters)
DHW_TANK_XY                = [495.0, 1340.0]; // >= 340 mm clear of carbon vault canister!
PELLET_FLUE_Z_MAX          = 6480.0;  // NFPA 211 3-2-10 above-roof termination (>= 6,300 mm!)
PELLET_HOPPER_CLEARANCE_MM = 920.0;   // >= 914 mm (36") fire-separated hopper clearance!

// --- V4 Material Preview Colors (Home, Factory & Intermodal Logistics) ---
COL_EARTH_SOIL        = [0.36, 0.27, 0.19]; // Layered dark topsoil / subsoil earth cutaway
COL_HOME_BASEMENT     = [0.54, 0.56, 0.58]; // Waterproofed cast/grouted concrete basement
COL_HOME_GROUND       = [0.76, 0.74, 0.70]; // Ground Floor stacked hollow-core wall blocks
COL_HOME_UPPER        = [0.80, 0.78, 0.74]; // Second Floor stacked hollow-core wall blocks
COL_HOME_SWAP_BLOCK   = [0.92, 0.62, 0.14]; // Highlighted amber-gold swappable structural block
COL_CARBON_VAULT      = [0.32, 0.34, 0.37]; // Microporous silica R-110 vault shell
COL_INERT_CANISTER    = [0.64, 0.68, 0.73]; // Hermetic N2-inerted 310SS/SiC pressure canister
COL_CARBON_GLOW       = [0.98, 0.42, 0.08]; // 1,200 C synthetic graphite thermal brick core
COL_PELLET_BURNER     = [0.24, 0.25, 0.27]; // Code-vented 15 kW_th pellet furnace & baffle
COL_HVAC_HOT          = [0.88, 0.44, 0.16]; // Insulated closed-loop refractory HX / DHW hot loop
COL_HVAC_COOL         = [0.18, 0.66, 0.84]; // Radon-sealed 60 m closed-loop glycol cooling loop
COL_SOLAR_PV          = [0.12, 0.22, 0.42]; // Honest 4.0 kW monocrystalline rooftop PV panels
COL_WIND_MAST         = [0.88, 0.90, 0.92]; // Isolated mast & nacelle (0.75 kW rated)
COL_WIND_ROTOR        = [0.94, 0.95, 0.96]; // Aerodynamic 3-blade fiberglass rotor
COL_PALLET_WOOD       = [0.68, 0.52, 0.32]; // Heat-treated timber universal freight pallet
COL_OUTLET_FACEPLATE  = [0.93, 0.94, 0.95]; // Crisp matte-white/nickel NEMA dual-gang faceplate
COL_PLUG_AC_EMERALD   = [0.06, 0.72, 0.50]; // Isolated 120V AC Art. 604 harness
COL_PLUG_DC_AMBER     = [0.96, 0.62, 0.04]; // 48V SELV DC bus
COL_PLUG_DC_CYAN      = [0.22, 0.74, 0.97]; // 48V SELV DC USB-C PD bus
COL_STEEL_RACEWAY     = [0.46, 0.50, 0.55]; // Grounded snap-cover NEC Art. 604 steel raceway
COL_STEEL_SPLICE      = [0.32, 0.36, 0.41]; // Structural HSS lintel & bolted KD splice plates
COL_SHORING_COLLAR    = [0.24, 0.48, 0.74]; // 75x75 shoring pockets & load-transfer header collar
COL_ROCKWOOL_INSUL    = [0.82, 0.68, 0.28]; // Golden R-42 mineral wool thermal-break core
COL_DHW_STAINLESS     = [0.78, 0.81, 0.85]; // Brushed 316L stainless indirect water heater jacket
COL_DHW_COPPER_COIL   = [0.85, 0.45, 0.22]; // Internal helical copper DHW heat-exchange coil
COL_DAMPER_ANODIZED   = [0.28, 0.34, 0.42]; // Anodized steel Winter-Only Floor Isolation Damper
COL_DOOR_CF_LINTEL    = [0.18, 0.20, 0.24]; // Continuous HSS/CF encased lintel core
COL_FACTORY_STEEL     = [0.19, 0.38, 0.60]; // Automated precast press & gantry industrial blue
COL_FACTORY_AMBER     = [0.92, 0.58, 0.12]; // Robotic arm safety amber
COL_CHARGE_LED_GREEN  = [0.12, 0.84, 0.44]; // Formation rack pre-charge EIS pass indicator
COL_RAIL_CONTAINER    = [0.16, 0.34, 0.48]; // 40-ft ISO High-Cube corrugated rail container
COL_RAIL_FLATCAR      = [0.26, 0.28, 0.31]; // Intermodal rail flatcar chassis & bogies
COL_SEMI_DECK         = [0.34, 0.36, 0.38]; // 53-ft flatbed semi trailer deck & axles
COL_PICKUP_BODY       = [0.24, 0.42, 0.58]; // Architectural cutaway pickup truck cab & bed

// --- Derived Dimensions Helper ---
function hex_inner_cavity_w(flat_w = TILE_FLAT_TO_FLAT, wall_t = OUTER_SHELL_WALL_T) =
    flat_w - 2 * wall_t;

function hex_active_core_w(flat_w = TILE_FLAT_TO_FLAT, wall_t = OUTER_SHELL_WALL_T, iso_t = ISOLATION_RING_T) =
    flat_w - 2 * wall_t - 2 * iso_t;

function hex_tile_pitch(flat_w = TILE_FLAT_TO_FLAT, joint_gap = TILE_JOINT_GAP) =
    flat_w + joint_gap;

// --- V4 Honest Chemistry Presets Lookup Table (Active-Volume Basis!) ---
// Grounded strictly in peer-reviewed Chalmers Ni-Fe, MIT ec3 PNAS 2023,
// and UL 9540A hybrid slide-in cartridge benchmarks.
function hexcell_preset(name = "chalmers_nife") =
    name == "mit_ec3" ? [
        "mit_ec3",
        "MIT ec3 Carbon-Cement Supercapacitor (Aqueous KCl <=1.20V)",
        1.20,   // cell_v (aqueous KCl clamped below 1.23 V water splitting!)
        3.60,   // tile_v (3 hermetic HDPE bipolar trays -> 11S = 39.6V nom / <=43.2V peak SELV)
        0.22,   // wh_per_l_active (PNAS 2023 honest baseline; lab target 2.0 Wh/L noted in JSON)
        0.18,   // r_int_ohm
        12000,  // cycles
        18.50   // cost_per_tile_usd
    ] :
    name == "interdigitated_3dcp" ? [
        "interdigitated_3dcp",
        "3DCP R&D Dual-Extrusion Interdigitated Cell",
        1.20,   // cell_v
        1.20,   // tile_v (single-plane dual-extruded comb)
        1.60,   // wh_per_l_active (R&D target)
        0.26,   // r_int_ohm
        4000,   // cycles
        16.50   // cost_per_tile_usd
    ] :
    name == "hybrid_cartridge" ? [
        "hybrid_cartridge",
        "UL 9540A Hybrid Slide-In Cartridge (LFP/Na-ion, 1.50 kWh_e)",
        3.20,   // cell_v
        51.20,  // module_v (51.2V nom / 56.0V peak < 60V SELV)
        250.0,  // wh_per_l_active (240-280 Wh/L commercial range)
        0.04,   // r_int_ohm
        5000,   // cycles (4,000-6,000 cycles, 11-16 yr)
        320.00  // incremental cartridge cost USD (~$213/kWh_e)
    ] :
    // Default: "chalmers_nife"
    [
        "chalmers_nife",
        "Chalmers Ni-Fe Rechargeable Cement Battery (10S/11S SELV)",
        1.20,   // cell_v (NiOOH / Fe alkaline aqueous cell)
        3.60,   // tile_v (3 discrete hermetic HDPE bipolar trays; 10S=36V nom / 51V peak <60V)
        1.25,   // wh_per_l_active (0.80-1.25 Wh/L literature range!)
        0.42,   // r_int_ohm
        2500,   // cycles (~6.8 yr @ 1/d -> cartridge swap!)
        14.80   // cost_per_tile_usd
    ];

// --- Compile-Time Manufacturability, Unification & Electrical Safety Guards ---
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
           str("Outer concrete wall (", wall_t, " mm) must be >= 2x 3DCP bead width (", 2*bead_w, " mm)."));
    assert(layer_h >= 0.25 * nozzle_d - 0.001 && layer_h <= 0.55 * nozzle_d + 0.001,
           str("3DCP layer height (", layer_h, " mm) must stay within 25%-55% of nozzle diameter."));
    assert(sep_t >= 3.0,
           str("Cementitious separator thickness (", sep_t, " mm) < 3.0 mm risks short-circuiting."));
    assert(interdig_gap >= 4.5,
           str("Interdigitated separator gap (", interdig_gap, " mm) < 4.5 mm risks short-circuiting."));
    assert(base_t + cap_t + n_stacks * (2.0 * bed_t + sep_t) <= tile_h + 0.01,
           str("Internal cell stack exceeds available TILE_HEIGHT (", tile_h, " mm)."));
    assert(base_t + cap_t + 2 * n_stacks * tow_d + (2 * n_stacks - 1) * sep_t <= tile_h + 0.01,
           str("Stacked CF meshes + separator gaps exceed ACTIVE_CAVITY_H."));
    assert(wall_t > (KEY_DEPTH - TILE_JOINT_GAP) + KEY_CLEARANCE + 8.0,
           "Outer concrete wall too thin to house interlocking shear key sockets safely.");
    assert(wall_t > BUSBAR_RECESS_D + BUSBAR_ISOLATION_WALL,
           "Outer concrete wall too thin to isolate recessed edge busbar pockets.");
    assert(ac_dc_clear >= 24.0,
           str("V4 NEC 300.3(C)(1)/725.136(A): OUTLET_AC_DC_CLEARANCE_MM (", ac_dc_clear, " mm) MUST be >= 24.0 mm!"));
    assert(thermal_wall_t >= 260.0,
           str("V4 THERMAL_ROOM_WALL_T (", thermal_wall_t, " mm) < 260 mm insufficient for true R-42 mineral-wool partition."));
    assert(double_lintel_h > single_lintel_h,
           str("DOOR_DOUBLE_LINTEL_H (", double_lintel_h, " mm) must strictly exceed DOOR_SINGLE_LINTEL_H."));
    // V4 Global Dimensional Unification Asserts
    assert(HOME_WALL_T == WALL_BLOCK_T,
           "V4 Unification Error: HOME_WALL_T must equal WALL_BLOCK_T (280.0 mm).");
    assert(HOME_SLAB_T == TYPE1B_CASSETTE_H,
           "V4 Unification Error: HOME_SLAB_T must equal TYPE1B_CASSETTE_H (160.0 mm).");
    assert(HOME_SWAP_BLOCK_H == WALL_BLOCK_H && HOME_SWAP_BLOCK_D == WALL_BLOCK_T,
           "V4 Unification Error: HOME_SWAP_BLOCK must match WALL_BLOCK_H x WALL_BLOCK_T (350 x 280 mm).");
    assert(PELLET_FLUE_Z_MAX >= 6300.0,
           "V4 NFPA 211 Error: PELLET_FLUE_Z_MAX must terminate >= 6300 mm above grade!");
    assert(PELLET_HOPPER_CLEARANCE_MM >= 914.0,
           "V4 Fire Safety Error: PELLET_HOPPER_CLEARANCE_MM must be >= 914 mm (36 in)!");
}

// Execute top-level compile-time guards immediately on include
hexcell_validate_params();
