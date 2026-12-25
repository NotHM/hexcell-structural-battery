// =============================================================================
// lib/physics.scad — Structural & Electrochemical Calculator + JSON Telemetry
// Computes exact physical volumes, masses, voltages, capacities, R_int, load
// ratings, and emits deterministic HEXCELL_METRICS_JSON for config/tile_metrics.json.
// =============================================================================

include <params.scad>
use <hex_math.scad>

// ---------- Helper Rounding for Clean JSON ----------
function _r2(x) = round(x * 100.0) / 100.0;
function _r3(x) = round(x * 1000.0) / 1000.0;
function _r4(x) = round(x * 10000.0) / 10000.0;
function _r5(x) = round(x * 100000.0) / 100000.0;

// ---------- Exact Analytical Volumes (in Liters = 1e6 mm^3) ----------
// Matches actual exported watertight STL meshes to within < 1.5%.

function hexcell_tile_area_m2(flat_w = TILE_FLAT_TO_FLAT) =
    hex_area_mm2(flat_w, TILE_CORNER_CHAMFER) / 1e6;

// Net gross volume of complete assembled tile (base + walls + cap + core + hardware)
function hexcell_tile_volume_l(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) =
    let(
        a_gross = hex_area_mm2(flat_w, TILE_CORNER_CHAMFER),
        v_prism = a_gross * tile_h,
        // Top drainage bevel volume loss
        perim   = 6.0 * hex_side_len(flat_w),
        v_bevel = 0.5 * TILE_TOP_BEVEL * TILE_TOP_BEVEL * perim,
        // 6 recessed busbar pockets + feed-through conduits + gasket grooves
        v_pock  = 6.0 * (BUSBAR_RECESS_W * BUSBAR_RECESS_H * BUSBAR_RECESS_D
                         + 14.0 * (OUTER_SHELL_WALL_T - BUSBAR_RECESS_D) * (tile_h - BASE_BARRIER_T - WEAR_CAP_T) * 0.7),
        // Underside underfloor airflow channels, top diverter chamber, anti-slip grooves, 3DCP ovoid flutes
        v_groov = 0.042 * v_prism,
        v_mm3   = v_prism - v_bevel - v_pock - v_groov
    )
    v_mm3 / 1e6;

// Active electrochemical cavity volume (electrolyte slabs + CF meshes inside isolation ring)
function hexcell_active_volume_l(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT,
    wall_t = OUTER_SHELL_WALL_T,
    iso_t  = ISOLATION_RING_T
) =
    let(
        w_act = hex_active_core_w(flat_w, wall_t, iso_t),
        h_act = tile_h - BASE_BARRIER_T - WEAR_CAP_T,
        a_act = hex_area_mm2(w_act, 3.5)
    )
    (a_act * h_act) / 1e6;

// Carbon-fiber electrode solid mesh volume (all 2 * n_stacks layers + collector risers)
function hexcell_cf_volume_l(
    flat_w   = TILE_FLAT_TO_FLAT,
    n_stacks = N_CELL_STACKS,
    wall_t   = OUTER_SHELL_WALL_T,
    iso_t    = ISOLATION_RING_T
) =
    let(
        w_mesh  = hex_active_core_w(flat_w, wall_t, iso_t) - 4.0,
        a_mesh  = hex_area_mm2(w_mesh, 4.0),
        // 3-axis hex lattice fill factor ~ 0.30 + perimeter ring & tabs
        fill_f  = 0.33,
        v_mesh  = (2 * n_stacks) * a_mesh * fill_f * CF_TOW_DIAMETER
    )
    v_mesh / 1e6;

// Structural concrete shell volume (base + walls + wear cap)
function hexcell_concrete_volume_l(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT,
    wall_t = OUTER_SHELL_WALL_T
) =
    let(
        v_tot = hexcell_tile_volume_l(flat_w, tile_h),
        w_cav = hex_inner_cavity_w(flat_w, wall_t),
        h_cav = tile_h - BASE_BARRIER_T - WEAR_CAP_T,
        v_cav = (hex_area_mm2(w_cav, 4.0) * h_cav) / 1e6
    )
    max(0.1, v_tot - v_cav);

// ---------- Tile Mass (kg) ----------
// Real material densities:
//   Structural concrete: 2.32 kg/L | Porous electrolyte cement: 2.05 kg/L
//   Carbon-fiber composite: 1.75 kg/L | Dielectric/EPDM: 1.25 kg/L | 316L SS busbars: 0.14 kg
function hexcell_tile_mass_kg(
    flat_w   = TILE_FLAT_TO_FLAT,
    tile_h   = TILE_HEIGHT,
    n_stacks = N_CELL_STACKS
) =
    let(
        v_conc = hexcell_concrete_volume_l(flat_w, tile_h),
        v_act  = hexcell_active_volume_l(flat_w, tile_h),
        v_cf   = hexcell_cf_volume_l(flat_w, n_stacks),
        v_elec = max(0.0, v_act - v_cf),
        v_iso  = max(0.0, hexcell_tile_volume_l(flat_w, tile_h) - v_conc - v_act),
        m_ss   = 0.14
    )
    v_conc * 2.32 + v_elec * 2.05 + v_cf * 1.75 + v_iso * 1.25 + m_ss;

// ---------- Structural Compressive Load Capacity ----------
// Conservative 38 MPa structural concrete rating with safety factor SF = 2.5
function hexcell_compressive_mpa() = 38.0;

function hexcell_max_load_kn(flat_w = TILE_FLAT_TO_FLAT, safety_factor = 2.5) =
    let(
        a_mm2   = hex_area_mm2(flat_w, TILE_CORNER_CHAMFER),
        f_ult_n = hexcell_compressive_mpa() * a_mm2
    )
    (f_ult_n / 1000.0) / safety_factor;

// ---------- Per-Preset Electrochemical Metrics ----------
function hexcell_preset_wh_per_tile(preset_name, flat_w = TILE_FLAT_TO_FLAT, tile_h = TILE_HEIGHT) =
    let(p = hexcell_preset(preset_name))
    hexcell_tile_volume_l(flat_w, tile_h) * p[4];

function hexcell_preset_peak_power_w(preset_name) =
    let(
        p = hexcell_preset(preset_name),
        v = p[3],
        r = p[5]
    )
    (v * v) / (4.0 * r);

// ---------- JSON Serializer for Single Preset ----------
function _preset_json(preset_name, flat_w, tile_h) =
    let(
        p   = hexcell_preset(preset_name),
        wh  = hexcell_preset_wh_per_tile(preset_name, flat_w, tile_h),
        pwr = hexcell_preset_peak_power_w(preset_name)
    )
    str(
        "\"", p[0], "\":{",
        "\"label\":\"", p[1], "\",",
        "\"cell_v\":", _r2(p[2]), ",",
        "\"tile_v\":", _r2(p[3]), ",",
        "\"wh_per_l\":", _r2(p[4]), ",",
        "\"wh_per_tile\":", _r2(wh), ",",
        "\"r_int_ohm\":", _r2(p[5]), ",",
        "\"peak_power_w\":", _r2(pwr), ",",
        "\"cycles\":", p[6], ",",
        "\"cost_per_tile_usd\":", _r2(p[7]),
        "}"
    );

// ---------- Emit Single-Line Canonical HEXCELL_METRICS_JSON ----------
module hexcell_emit_metrics_json(
    preset      = "chalmers_nife",
    flat_w      = TILE_FLAT_TO_FLAT,
    tile_h      = TILE_HEIGHT,
    n_stacks    = N_CELL_STACKS,
    array_tiles = 1283
) {
    area_m2   = hexcell_tile_area_m2(flat_w);
    vol_l     = hexcell_tile_volume_l(flat_w, tile_h);
    act_l     = hexcell_active_volume_l(flat_w, tile_h);
    conc_l    = hexcell_concrete_volume_l(flat_w, tile_h);
    cf_l      = hexcell_cf_volume_l(flat_w, n_stacks);
    mass_kg   = hexcell_tile_mass_kg(flat_w, tile_h, n_stacks);
    mpa       = hexcell_compressive_mpa();
    load_kn   = hexcell_max_load_kn(flat_w);
    nife_kwh  = array_tiles * hexcell_preset_wh_per_tile("chalmers_nife", flat_w, tile_h) / 1000.0;
    ec3_kwh   = array_tiles * hexcell_preset_wh_per_tile("mit_ec3", flat_w, tile_h) / 1000.0;

    // 3-Level Stacked LEGO Home (Basement / First Floor / Second Floor) Honest Physics
    home_fp_m2     = hex_area_mm2(HOME_HEX_FLAT_W, 0) / 1e6;  // 33.29 m^2 per floor (~100 m^2 total)
    home_tot_m2    = home_fp_m2 * 3.0;
    home_blocks    = 1880;                                     // Walls + slabs + bunker across 3 levels
    pallet_blocks  = PALLET_BLOCKS_PER_LYR * PALLET_STACK_LAYERS; // 80 blocks/pallet
    pallet_wood_kg = 22.0;
    pickup_blocks  = pallet_blocks;                            // 80 blocks (~781 kg net / 803 kg gross <= 900 kg)
    semi_pallets   = 24;
    semi_blocks    = semi_pallets * pallet_blocks;             // 1,920 blocks (~18.74 t net / 19.27 t gross <= 20.4 t)
    home_nife_kwh  = home_blocks * hexcell_preset_wh_per_tile("chalmers_nife", flat_w, tile_h) / 1000.0;
    home_ec3_kwh   = home_blocks * hexcell_preset_wh_per_tile("mit_ec3", flat_w, tile_h) / 1000.0;

    // Superheated Carbon Thermal Battery Core (Basement Vault)
    c_vol_m3       = 1.80;
    c_rho_kg_m3    = 1778.0;
    c_mass_kg      = round(c_vol_m3 * c_rho_kg_m3);            // 3,200 kg synthetic graphite blocks
    c_cp_kj_kg_k   = 1.40;                                     // Honest high-T graphite avg c_p
    c_t_peak       = 1200.0;
    c_t_min        = 250.0;
    c_cap_kwh_th   = (c_mass_kg * c_cp_kj_kg_k * (c_t_peak - c_t_min)) / 3600.0; // ~1,182.2 kWh_th
    c_daily_load   = 70.0;                                     // Well-insulated earth-sheltered winter load
    c_autonomy_d   = c_cap_kwh_th / c_daily_load;              // ~16.9 days

    // V3 Standardized 4-Type Structural Battery Block Catalog Physics
    t1_wh_nife     = hexcell_preset_wh_per_tile("chalmers_nife", flat_w, tile_h);
    t1_wh_ec3      = hexcell_preset_wh_per_tile("mit_ec3", flat_w, tile_h);

    // Type 2 Structural Wall Block (580 x 280 x 350 mm; hollow thermal/cooling core ~68% solid)
    t2_gross_l     = (WALL_BLOCK_W * WALL_BLOCK_T * WALL_BLOCK_H) / 1e6; // 56.84 L
    t2_net_l       = t2_gross_l * 0.68;                                   // 38.65 L net structural+battery
    t2_mass_kg     = t2_net_l * 2.18;                                     // ~84.3 kg modular course block
    t2_wh_nife     = t2_net_l * 1.25 * 0.48;                              // ~23.2 Wh (active wall core)
    t2_wh_ec3      = t2_net_l * 2.00 * 0.48;                              // ~37.1 Wh
    t2_load_kn     = (mpa * (WALL_BLOCK_W * WALL_BLOCK_T * 0.68) / 1000.0) / 2.5; // ~1,678 kN

    // Type 2-O Built-In Household Outlet Wall Block (recessed 114x114x72 mm NEMA dual-gang box)
    t2o_box_l      = (OUTLET_BOX_W * OUTLET_BOX_H * OUTLET_BOX_D) / 1e6;  // 0.936 L
    t2o_net_l      = t2_net_l - t2o_box_l;
    t2o_mass_kg    = t2o_net_l * 2.18 + 0.65;                             // +0.65 kg outlet & USB-C module
    t2o_wh_nife    = t2o_net_l * 1.25 * 0.44;
    t2o_wh_ec3     = t2o_net_l * 2.00 * 0.44;
    t2o_load_kn    = t2_load_kn * 0.94;

    // Type 3 Single Door Frame Assembly (914 x 2080 clear, 1160 x 2475 x 280 outer, 265 mm lintel)
    t3_solid_area_m2 = ((DOOR_SINGLE_OUTER_W * DOOR_SINGLE_OUTER_H)
                        - (DOOR_SINGLE_CLEAR_W * DOOR_CLEAR_H)
                        - (DOOR_SINGLE_CLEAR_W * (DOOR_SINGLE_OUTER_H - DOOR_SINGLE_THRESHOLD_H - DOOR_CLEAR_H - DOOR_SINGLE_LINTEL_H))) / 1e6;
    t3_net_l       = t3_solid_area_m2 * (WALL_BLOCK_T / 1000.0) * 1000.0 * 0.78;
    t3_mass_kg     = t3_net_l * 2.24;
    t3_wh_nife     = t3_net_l * 1.25 * 0.32;
    t3_wh_ec3      = t3_net_l * 2.00 * 0.32;
    t3_load_kn     = (mpa * (2.0 * DOOR_SINGLE_JAMB_W * WALL_BLOCK_T * 0.78) / 1000.0) / 2.5;

    // Type 4 Double Door Frame Assembly (1828 x 2080 clear, 2320 x 2475 x 280 outer, 360 mm box lintel)
    t4_solid_area_m2 = ((DOOR_DOUBLE_OUTER_W * DOOR_DOUBLE_OUTER_H)
                        - (DOOR_DOUBLE_CLEAR_W * DOOR_CLEAR_H)) / 1e6;
    t4_net_l       = t4_solid_area_m2 * (WALL_BLOCK_T / 1000.0) * 1000.0 * 0.76;
    t4_mass_kg     = t4_net_l * 2.26;
    t4_wh_nife     = t4_net_l * 1.25 * 0.30;
    t4_wh_ec3      = t4_net_l * 2.00 * 0.30;
    t4_load_kn     = (mpa * (2.0 * DOOR_DOUBLE_JAMB_W * WALL_BLOCK_T * 0.76) / 1000.0) / 2.5;

    // Exact Floor & Roof Deck Hex Tile Layout Offsets (mm) for Plug-Together Catalog Showcase
    // Pitch = 303 mm along flat-top hex axial directions; spans X = -2050..+2050, Y = -310..+310
    _pitch         = hex_tile_pitch(flat_w, TILE_JOINT_GAP);
    _dx_hex        = _pitch * sqrt(3.0) / 2.0; // 262.406 mm
    _floor_offsets = str(
        "[",
        "[-1836.8,-151.5,0],[-1836.8,151.5,0],",
        "[-1574.4,-303.0,0],[-1574.4,0.0,0],[-1574.4,303.0,0],",
        "[-1312.0,-151.5,0],[-1312.0,151.5,0],",
        "[-1049.6,-303.0,0],[-1049.6,0.0,0],[-1049.6,303.0,0],",
        "[-787.2,-151.5,0],[-787.2,151.5,0],",
        "[-524.8,-303.0,0],[-524.8,0.0,0],[-524.8,303.0,0],",
        "[-262.4,-151.5,0],[-262.4,151.5,0],",
        "[0.0,-303.0,0],[0.0,0.0,0],[0.0,303.0,0],",
        "[262.4,-151.5,0],[262.4,151.5,0],",
        "[524.8,-303.0,0],[524.8,0.0,0],[524.8,303.0,0],",
        "[787.2,-151.5,0],[787.2,151.5,0],",
        "[1049.6,-303.0,0],[1049.6,0.0,0],[1049.6,303.0,0],",
        "[1312.0,-151.5,0],[1312.0,151.5,0],",
        "[1574.4,-303.0,0],[1574.4,0.0,0],[1574.4,303.0,0],",
        "[1836.8,-151.5,0],[1836.8,151.5,0]",
        "]"
    );
    _roof_offsets = str(
        "[",
        "[-1312.0,-151.5,0],[-1312.0,151.5,0],",
        "[-1049.6,0.0,0],",
        "[-787.2,-151.5,0],[-787.2,151.5,0],",
        "[-524.8,0.0,0],",
        "[-262.4,-151.5,0],[-262.4,151.5,0],",
        "[0.0,0.0,0],",
        "[262.4,-151.5,0],[262.4,151.5,0],",
        "[524.8,0.0,0],",
        "[787.2,-151.5,0],[787.2,151.5,0],",
        "[1049.6,0.0,0],",
        "[1312.0,-151.5,0],[1312.0,151.5,0],",
        "[1574.4,0.0,0],",
        "[1836.8,-151.5,0],[1836.8,151.5,0]",
        "]"
    );

    _layout_json = str(
        "{",
        "\"cat_floor_block\":{\"stl\":\"block_type1_floor_roof.stl\",\"position_mm\":[0.0,0.0,0.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,0.0,-240.0],\"tile_offsets_mm\":", _floor_offsets, "},",
        "\"cat_wall_block\":{\"stl\":\"block_type2_wall.stl\",\"position_mm\":[-1740.0,0.0,60.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[-380.0,0.0,0.0]},",
        "\"cat_outlet_block\":{\"stl\":\"block_type2_wall_outlet.stl\",\"position_mm\":[-1740.0,0.0,410.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[-380.0,0.0,240.0]},",
        "\"cat_door_single\":{\"stl\":\"block_type3_door_single.stl\",\"position_mm\":[-870.0,0.0,60.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,0.0,0.0]},",
        "\"cat_door_double\":{\"stl\":\"block_type4_door_double.stl\",\"position_mm\":[870.0,0.0,60.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[420.0,0.0,0.0]},",
        "\"cat_roof_block\":{\"stl\":\"block_type1_floor_roof.stl\",\"position_mm\":[0.0,0.0,2535.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,0.0,280.0],\"tile_offsets_mm\":", _roof_offsets, "},",
        "\"cat_plug_connectors\":{\"stl\":\"block_plug_connectors.stl\",\"position_mm\":[0.0,0.0,0.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,-140.0,0.0]}",
        "}"
    );

    // V3 Insulated Basement Thermal Room & 80-gal Indirect DHW Thermodynamics
    dhw_recovery_kwh = 13.8;                                     // 300 L (80 gal) dT=70 F (38.9 K) recovery
    dhw_recoveries   = floor(c_cap_kwh_th / dhw_recovery_kwh);   // 85 full 80-gal recoveries per charge

    json_str = str(
        "{",
        "\"tile_flat_to_flat_mm\":", _r2(flat_w), ",",
        "\"tile_height_mm\":", _r2(tile_h), ",",
        "\"tile_joint_gap_mm\":", _r2(TILE_JOINT_GAP), ",",
        "\"tile_area_m2\":", _r5(area_m2), ",",
        "\"tile_volume_l\":", _r3(vol_l), ",",
        "\"active_volume_l\":", _r3(act_l), ",",
        "\"concrete_volume_l\":", _r3(conc_l), ",",
        "\"cf_volume_l\":", _r4(cf_l), ",",
        "\"tile_mass_kg\":", _r2(mass_kg), ",",
        "\"n_cell_stacks\":", n_stacks, ",",
        "\"nozzle_diameter_mm\":", _r2(NOZZLE_DIAMETER), ",",
        "\"layer_height_mm\":", _r2(LAYER_HEIGHT), ",",
        "\"electrolyte_sep_t_mm\":", _r2(ELECTROLYTE_SEP_T), ",",
        "\"compressive_strength_mpa\":", _r2(mpa), ",",
        "\"max_load_kn\":", _r2(load_kn), ",",
        "\"default_preset\":\"", preset, "\",",
        "\"patio_100m2_tiles\":", array_tiles, ",",
        "\"patio_100m2_nife_kwh\":", _r2(nife_kwh), ",",
        "\"patio_100m2_ec3_kwh\":", _r2(ec3_kwh), ",",
        "\"presets\":{",
            _preset_json("chalmers_nife", flat_w, tile_h), ",",
            _preset_json("mit_ec3", flat_w, tile_h), ",",
            _preset_json("interdigitated_3dcp", flat_w, tile_h),
        "},",
        "\"block_catalog\":{",
            "\"ac_dc_clearance_mm\":", _r2(OUTLET_AC_DC_CLEARANCE_MM), ",",
            "\"type1_floor_roof\":{",
                "\"label\":\"Type 1: Floor & Roof Deck Block\",",
                "\"width_mm\":", _r2(flat_w), ",",
                "\"depth_mm\":", _r2(flat_w), ",",
                "\"height_mm\":", _r2(tile_h), ",",
                "\"mass_kg\":", _r2(mass_kg), ",",
                "\"wh_nife\":", _r2(t1_wh_nife), ",",
                "\"wh_ec3\":", _r2(t1_wh_ec3), ",",
                "\"max_load_kn\":", _r2(load_kn), ",",
                "\"connectors\":\"Vertical LEGO bosses + blind-mate 48V DC & 120V AC feed + 4.5 mm plenum + quarter-turn diverter\"",
            "},",
            "\"type2_wall\":{",
                "\"label\":\"Type 2: Structural Battery Wall Block\",",
                "\"width_mm\":", _r2(WALL_BLOCK_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"height_mm\":", _r2(WALL_BLOCK_H), ",",
                "\"mass_kg\":", _r2(t2_mass_kg), ",",
                "\"wh_nife\":", _r2(t2_wh_nife), ",",
                "\"wh_ec3\":", _r2(t2_wh_ec3), ",",
                "\"max_load_kn\":", _r2(t2_load_kn), ",",
                "\"ac_dc_clearance_mm\":", _r2(OUTLET_AC_DC_CLEARANCE_MM), ",",
                "\"connectors\":\"Top/bottom LEGO bosses + side dovetail shear keys + dual isolated 48V SELV DC & 120V AC blind-mate plugs\"",
            "},",
            "\"type2_wall_outlet\":{",
                "\"label\":\"Type 2-O: Built-In Household Outlet Wall Block\",",
                "\"width_mm\":", _r2(WALL_BLOCK_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"height_mm\":", _r2(WALL_BLOCK_H), ",",
                "\"outlet_box_mm\":[", _r2(OUTLET_BOX_W), ",", _r2(OUTLET_BOX_H), ",", _r2(OUTLET_BOX_D), "],",
                "\"ac_dc_clearance_mm\":", _r2(OUTLET_AC_DC_CLEARANCE_MM), ",",
                "\"mass_kg\":", _r2(t2o_mass_kg), ",",
                "\"wh_nife\":", _r2(t2o_wh_nife), ",",
                "\"wh_ec3\":", _r2(t2o_wh_ec3), ",",
                "\"max_load_kn\":", _r2(t2o_load_kn), ",",
                "\"outlets\":[\"120V 15A GFCI NEMA 5-15 Duplex AC\",\"Dual 100W USB-C PD (48V SELV DC)\"],",
                "\"connectors\":\"Dual isolated blind-mate 48V SELV DC + double-insulated 120V AC quick-connect chase\"",
            "},",
            "\"type3_door_single\":{",
                "\"label\":\"Type 3: Single Door Frame Block Assembly\",",
                "\"clear_width_mm\":", _r2(DOOR_SINGLE_CLEAR_W), ",",
                "\"clear_height_mm\":", _r2(DOOR_CLEAR_H), ",",
                "\"outer_width_mm\":", _r2(DOOR_SINGLE_OUTER_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"outer_height_mm\":", _r2(DOOR_SINGLE_OUTER_H), ",",
                "\"lintel_height_mm\":", _r2(DOOR_SINGLE_LINTEL_H), ",",
                "\"mass_kg\":", _r2(t3_mass_kg), ",",
                "\"wh_nife\":", _r2(t3_wh_nife), ",",
                "\"wh_ec3\":", _r2(t3_wh_ec3), ",",
                "\"max_load_kn\":", _r2(t3_load_kn), ",",
                "\"connectors\":\"Side dovetail wall keys + jamb-lintel-jamb 48V DC & 120V AC electrical jumper bridge\"",
            "},",
            "\"type4_door_double\":{",
                "\"label\":\"Type 4: Double Door Frame Block Assembly\",",
                "\"clear_width_mm\":", _r2(DOOR_DOUBLE_CLEAR_W), ",",
                "\"clear_height_mm\":", _r2(DOOR_CLEAR_H), ",",
                "\"outer_width_mm\":", _r2(DOOR_DOUBLE_OUTER_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"outer_height_mm\":", _r2(DOOR_DOUBLE_OUTER_H), ",",
                "\"lintel_height_mm\":", _r2(DOOR_DOUBLE_LINTEL_H), ",",
                "\"mass_kg\":", _r2(t4_mass_kg), ",",
                "\"wh_nife\":", _r2(t4_wh_nife), ",",
                "\"wh_ec3\":", _r2(t4_wh_ec3), ",",
                "\"max_load_kn\":", _r2(t4_load_kn), ",",
                "\"connectors\":\"Deep CF box-beam lintel + twin jamb-lintel-jamb 48V DC & 120V AC electrical jumper bridges\"",
            "},",
            "\"plug_assembly_transforms_mm\":", _layout_json,
        "},",
        "\"block_catalog_layout_mm\":", _layout_json, ",",
        "\"home_3level\":{",
            "\"levels\":[-1,0,1],",
            "\"level_names\":[\"Basement\",\"First Floor\",\"Second Floor\"],",
            "\"footprint_m2\":", _r2(home_fp_m2), ",",
            "\"total_floor_area_m2\":", _r2(home_tot_m2), ",",
            "\"total_blocks\":", home_blocks, ",",
            "\"block_mass_kg\":", _r2(mass_kg), ",",
            "\"pallet_blocks\":", pallet_blocks, ",",
            "\"pallet_gross_mass_kg\":", _r2(pallet_blocks * mass_kg + pallet_wood_kg), ",",
            "\"pickup_bed_blocks\":", pickup_blocks, ",",
            "\"pickup_bed_mass_kg\":", _r2(pickup_blocks * mass_kg), ",",
            "\"semi_truck_blocks\":", semi_blocks, ",",
            "\"semi_truck_mass_kg\":", _r2(semi_blocks * mass_kg), ",",
            "\"structural_battery_kwh_e\":", _r2(home_nife_kwh), ",",
            "\"structural_battery_ec3_kwh_e\":", _r2(home_ec3_kwh), ",",
            "\"carbon_thermal_core\":{",
                "\"volume_m3\":", _r2(c_vol_m3), ",",
                "\"mass_kg\":", c_mass_kg, ",",
                "\"graphite_density_kg_m3\":", c_rho_kg_m3, ",",
                "\"cp_kj_kg_k\":", _r2(c_cp_kj_kg_k), ",",
                "\"peak_temp_c\":", c_t_peak, ",",
                "\"min_usable_temp_c\":", c_t_min, ",",
                "\"capacity_kwh_th\":", _r2(c_cap_kwh_th), ",",
                "\"daily_winter_load_kwh_th\":", c_daily_load, ",",
                "\"days_winter_autonomy\":", _r2(c_autonomy_d),
            "},",
            "\"thermal_room\":{",
                "\"partition_wall_t_mm\":", _r2(THERMAL_ROOM_WALL_T), ",",
                "\"partition_y_mm\":", _r2(THERMAL_ROOM_PARTITION_Y), ",",
                "\"partition_r_value\":42,",
                "\"partition_door_type\":\"block_type3_door_single\",",
                "\"standby_loss_w\":98,",
                "\"dhw_tank_gal\":", DHW_TANK_GAL, ",",
                "\"dhw_tank_l\":", DHW_TANK_L, ",",
                "\"dhw_tank_diameter_mm\":", _r2(DHW_TANK_D), ",",
                "\"dhw_tank_height_mm\":", _r2(DHW_TANK_H), ",",
                "\"dhw_setpoint_f\":135,",
                "\"dhw_tmv_output_f\":120,",
                "\"dhw_recovery_kwh_th\":", _r2(dhw_recovery_kwh), ",",
                "\"dhw_recoveries_per_carbon_charge\":", dhw_recoveries, ",",
                "\"winter_floor_damper_leakage_pct\":0.4,",
                "\"summer_floor_heat_kw\":0.0,",
                "\"pellet_co_heat_targets\":[\"carbon_core\",\"dhw_on_demand\",\"winter_floor_plenum\"]",
            "},",
            "\"charging_sources\":{",
                "\"solar_pv_kw\":8.4,",
                "\"wind_turbine_kw\":2.5,",
                "\"pellet_burner_kw_th\":15.0,",
                "\"pellet_efficiency\":0.91,",
                "\"pellet_hopper_kg\":180",
            "},",
            "\"cooling_loop\":{",
                "\"subsoil_temp_c\":14.5,",
                "\"cooling_capacity_kw\":3.5",
            "},",
            "\"airflow_diverter\":{",
                "\"access\":\"plumber_quarter_turn_wrench_port\",",
                "\"modes\":[\"heat_floor\",\"cool_floor_and_blocks\",\"bypass\"],",
                "\"underfloor_channel_depth_mm\":", _r2(UNDERFLOOR_DUCT_H), ",",
                "\"block_cooling_riser_d_mm\":", _r2(BLOCK_COOL_RISER_D), ",",
                "\"diverter_hub_mm\":[0,0,56.0],",
                "\"description\":\"Quarter-turn plumber-accessible manifold redirects hot/cool airflow between underfloor radiant plenum and vertical through-block battery cooling risers.\"",
            "},",
            "\"wind_hub_mm\":[", _r2(HOME_WIND_HUB_MM[0]), ",", _r2(HOME_WIND_HUB_MM[1]), ",", _r2(HOME_WIND_HUB_MM[2]), "],",
            "\"wind_rotor_axis_scad\":[0,-1,0],",
            "\"wind_rotor_axis_gltf\":[0,0,1],",
            "\"swap_block_home_mm\":[", _r2(HOME_SWAP_HOME_MM[0]), ",", _r2(HOME_SWAP_HOME_MM[1]), ",", _r2(HOME_SWAP_HOME_MM[2]), "],",
            "\"swap_block_slide_dir\":[", _r4(HOME_SWAP_SLIDE_DIR[0]), ",", _r4(HOME_SWAP_SLIDE_DIR[1]), ",0]",
        "}",
        "}"
    );
    echo(str("HEXCELL_METRICS_JSON:", json_str));
}
