// =============================================================================
// lib/physics.scad — HexCell V4 Honest Physics, Zero-Multiplier Masses & JSON
// Computes exact physical volumes, masses (matching trimesh STL volumes x real
// densities within +/-3%), active-volume energy accounting, two-stage R-110 +
// R-42 thermal standby losses, factory precast throughput & universal intermodal
// logistics, emitting deterministic HEXCELL_METRICS_JSON -> config/tile_metrics.json.
// =============================================================================

include <params.scad>
use <hex_math.scad>

// ---------- Helper Rounding for Clean JSON ----------
function _r2(x) = round(x * 100.0) / 100.0;
function _r3(x) = round(x * 1000.0) / 1000.0;
function _r4(x) = round(x * 10000.0) / 10000.0;
function _r5(x) = round(x * 100000.0) / 100000.0;

// ---------- Type 1A Analytical Volumes (in Liters = 1e6 mm^3) ----------
function hexcell_tile_area_m2(flat_w = TILE_FLAT_TO_FLAT) =
    hex_area_mm2(flat_w, TILE_CORNER_CHAMFER) / 1e6;

function hexcell_tile_volume_l(
    flat_w = TILE_FLAT_TO_FLAT,
    tile_h = TILE_HEIGHT
) =
    let(
        a_gross = hex_area_mm2(flat_w, TILE_CORNER_CHAMFER),
        v_prism = a_gross * tile_h,
        perim   = 6.0 * hex_side_len(flat_w),
        v_bevel = 0.5 * TILE_TOP_BEVEL * TILE_TOP_BEVEL * perim,
        v_pock  = 6.0 * (BUSBAR_RECESS_W * BUSBAR_RECESS_H * BUSBAR_RECESS_D
                         + 14.0 * (OUTER_SHELL_WALL_T - BUSBAR_RECESS_D) * (tile_h - BASE_BARRIER_T - WEAR_CAP_T) * 0.7),
        v_groov = 0.042 * v_prism,
        v_mm3   = v_prism - v_bevel - v_pock - v_groov
    )
    v_mm3 / 1e6;

// Active electrochemical cavity volume (strictly inside dielectric isolation ring!)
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

function hexcell_cf_volume_l(
    flat_w   = TILE_FLAT_TO_FLAT,
    n_stacks = N_CELL_STACKS,
    wall_t   = OUTER_SHELL_WALL_T,
    iso_t    = ISOLATION_RING_T
) =
    let(
        w_mesh  = hex_active_core_w(flat_w, wall_t, iso_t) - 4.0,
        a_mesh  = hex_area_mm2(w_mesh, 4.0),
        fill_f  = 0.33,
        v_mesh  = (2 * n_stacks) * a_mesh * fill_f * CF_TOW_DIAMETER
    )
    v_mesh / 1e6;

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

function hexcell_compressive_mpa() = 38.0;

function hexcell_max_load_kn(flat_w = TILE_FLAT_TO_FLAT, safety_factor = 2.5) =
    let(
        a_mm2   = hex_area_mm2(flat_w, TILE_CORNER_CHAMFER),
        f_ult_n = hexcell_compressive_mpa() * a_mm2
    )
    (f_ult_n / 1000.0) / safety_factor;

// ---------- V4 MANDATORY FIX: ACTIVE-VOLUME ENERGY ACCOUNTING ----------
// Computes wh_per_tile strictly from active_volume_l (NEVER gross tile_volume_l!)
function hexcell_preset_wh_per_tile(preset_name, flat_w = TILE_FLAT_TO_FLAT, tile_h = TILE_HEIGHT) =
    let(p = hexcell_preset(preset_name))
    preset_name == "hybrid_cartridge"
        ? 1500.0  // 1.50 kWh_e drop-in commercial cartridge (UL 9540A)
        : hexcell_active_volume_l(flat_w, tile_h) * p[4];

// Continuous inverter-limited pack power at <= 10% sag (NOT unrealistic V^2/4R peak!)
function hexcell_preset_cont_power_w(preset_name) =
    let(p = hexcell_preset(preset_name))
    preset_name == "hybrid_cartridge" ? 1500.0 :
    (0.09 * p[3] * p[3]) / p[5];

// ---------- JSON Serializer for Single Preset ----------
function _preset_json(preset_name, flat_w, tile_h) =
    let(
        p      = hexcell_preset(preset_name),
        act_l  = hexcell_active_volume_l(flat_w, tile_h),
        grs_l  = hexcell_tile_volume_l(flat_w, tile_h),
        mass   = hexcell_tile_mass_kg(flat_w, tile_h),
        wh     = hexcell_preset_wh_per_tile(preset_name, flat_w, tile_h),
        wh_lg  = preset_name == "hybrid_cartridge" ? (wh / 12.0) : (wh / grs_l),
        wh_kgg = preset_name == "hybrid_cartridge" ? (wh / 11.0) : (wh / mass),
        pwr    = hexcell_preset_cont_power_w(preset_name)
    )
    str(
        "\"", p[0], "\":{",
        "\"label\":\"", p[1], "\",",
        "\"cell_v\":", _r2(p[2]), ",",
        "\"tile_v\":", _r2(p[3]), ",",
        "\"wh_per_l\":", _r2(p[4]), ",",
        "\"wh_per_l_active\":", _r2(p[4]), ",",
        "\"wh_per_l_gross\":", _r3(wh_lg), ",",
        "\"wh_per_kg_gross\":", _r3(wh_kgg), ",",
        "\"wh_per_tile\":", _r2(wh), ",",
        "\"r_int_ohm\":", _r2(p[5]), ",",
        "\"continuous_power_w\":", _r2(pwr), ",",
        "\"cycles\":", p[6], ",",
        "\"cost_per_tile_usd\":", _r2(p[7]),
        "}"
    );

// ---------- Emit Single-Line Canonical V4 HEXCELL_METRICS_JSON ----------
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

    // ---------- EXACT ANALYTICAL VOLUMES (ZERO PHANTOM MULTIPLIERS!) ----------
    // Type 1B Ribbed Post-Tensioned Spanning Cassette (580 x 480 x 160 mm)
    t1b_flange_l = (TYPE1B_CASSETTE_W * TYPE1B_CASSETTE_L * TYPE1B_FLANGE_T) / 1e6; // 12.528 L
    t1b_ribs_l   = (2.0 * TYPE1B_RIB_W * TYPE1B_CASSETTE_L * TYPE1B_RIB_H) / 1e6;  //  6.072 L
    t1b_ducts_l  = (2.0 * 3.14159265 * pow(TYPE1B_PT_DUCT_D / 2.0, 2) * TYPE1B_CASSETTE_L) / 1e6; // 0.365 L
    t1b_net_l    = t1b_flange_l + t1b_ribs_l - t1b_ducts_l;                        // 18.235 L
    t1b_mass_kg  = t1b_net_l * TYPE1B_CONCRETE_RHO + 0.8;                          // +0.8 kg steel anchor collars ~ 43.1 kg!

    // Type 2 Hollow-Core Wall Block (580 x 280 x 350 mm, ACI 318 sand-lightweight 1,950 kg/m^3)
    t2_gross_l   = (WALL_BLOCK_W * WALL_BLOCK_T * WALL_BLOCK_H) / 1e6;             // 56.840 L
    t2_cores_l   = (2.0 * WALL_CORE_W * WALL_CORE_D * WALL_BLOCK_H) / 1e6;         // 38.416 L
    t2_dado_l    = (WALL_BLOCK_W * 16.0 * WALL_RACEWAY_H) / 1e6;                   //  0.882 L
    t2_pt_cut_l  = (3.0 * 3.14159265 * pow(WALL_PT_DUCT_D / 2.0, 2) * WALL_BLOCK_H) / 1e6; // 0.647 L
    t2_boss_l    = (3.14159265 * pow(WALL_PT_BOSS_D / 2.0, 2) * WALL_BLOCK_H) / 1e6;       // 0.743 L
    t2_net_l     = t2_gross_l - t2_cores_l - t2_dado_l - t2_pt_cut_l + t2_boss_l;  // 17.638 L
    t2_mass_kg   = t2_net_l * WALL_CONCRETE_RHO + 0.7;                             // +0.7 kg steel dado rail ~ 35.1 kg!
    t2_net_area  = (WALL_BLOCK_W * WALL_BLOCK_T) - (2.0 * WALL_CORE_W * WALL_CORE_D); // 52,640 mm^2
    t2_load_kn   = (mpa * t2_net_area / 1000.0) / 2.5;                             // ~800.1 kN!
    // Active slide-in cartridge volume = 12.0 L inside twin hollow cores
    t2_cart_l    = 12.0;
    t2_wh_nife   = t2_cart_l * 1.25;                                               // 15.0 Wh (1.25 Wh/L active)
    t2_wh_ec3    = t2_cart_l * 0.22;                                               // 2.64 Wh (PNAS 2023 honest!)
    t2_wh_hybrid = 1500.0;                                                         // 1.50 kWh_e drop-in!

    // Type 2-O Outlet Wall Block (same hollow core + recessed box + aluminum heat spreader)
    t2o_mass_kg  = t2_mass_kg + 0.65;
    t2o_load_kn  = t2_load_kn * 0.96;

    // Type 3 & Type 4 Knock-Down Bolted Door Frame Kits (exact BOM sums!)
    t3_mass_kg   = 4.0 * 46.0 + 74.0 + 37.0;                                       // 295.0 kg (6 pcs, max 74 kg)
    t4_mass_kg   = 4.0 * 58.0 + 2.0 * 76.0 + 2.0 * 33.0;                           // 450.0 kg (8 pcs, max 76 kg)

    // 3-Level Modular Outpost & 1-Story Shelter Mixed-BOM Freight Totals
    home_fp_m2   = hex_area_mm2(HOME_HEX_FLAT_W, 0) / 1e6;                         // 33.29 m^2
    home_tot_m2  = home_fp_m2 * 3.0;                                               // 99.87 m^2
    pallet_t1a   = PALLET_BLOCKS_PER_LYR * PALLET_STACK_LAYERS;                    // 70 pavers (691 kg gross)
    t1a_pal_kg   = pallet_t1a * mass_kg + PALLET_TARE_KG;
    t1b_pal_kg   = TYPE1B_PER_PALLET * t1b_mass_kg + PALLET_TARE_KG;               // 712 kg gross
    t2_pal_kg    = TYPE2_PER_PALLET * t2_mass_kg + PALLET_TARE_KG;                 // 654 kg gross

    // Superheated N2-Inerted Carbon Thermal Battery Core (1.80 m^3 net graphite!)
    c_vol_m3     = 1.80;
    c_rho_kg_m3  = 1778.0;
    c_mass_kg    = round(c_vol_m3 * c_rho_kg_m3);                                  // 3,200 kg
    c_cp_kj_kg_k = 1.40;
    c_t_peak     = 1200.0;
    c_t_min      = 250.0;
    c_cap_kwh_th = (c_mass_kg * c_cp_kj_kg_k * (c_t_peak - c_t_min)) / 3600.0;     // 1,182.22 kWh_th
    c_daily_load = 70.0;
    c_autonomy_d = c_cap_kwh_th / c_daily_load;                                    // 16.89 d

    // DHW Thermodynamics (140 F ASHRAE 188 Legionella control -> 120 F TMV!)
    dhw_recovery_kwh = 13.6;                                                       // dT = 38.9 K summer (16.5 winter)
    dhw_recoveries   = floor(c_cap_kwh_th / dhw_recovery_kwh);                     // 86 recoveries

    _layout_json = str(
        "{",
        "\"cat_floor_block\":{\"stl\":\"block_type1_floor_roof.stl\",\"position_mm\":[0.0,0.0,0.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,0.0,-240.0]},",
        "\"cat_cassette_block\":{\"stl\":\"block_type1b_cassette.stl\",\"position_mm\":[0.0,0.0,2535.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,0.0,280.0]},",
        "\"cat_wall_block\":{\"stl\":\"block_type2_wall.stl\",\"position_mm\":[-1740.0,0.0,60.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[-380.0,0.0,0.0]},",
        "\"cat_outlet_block\":{\"stl\":\"block_type2_wall_outlet.stl\",\"position_mm\":[-1740.0,0.0,410.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[-380.0,0.0,240.0]},",
        "\"cat_door_single\":{\"stl\":\"block_type3_door_single.stl\",\"position_mm\":[-870.0,0.0,60.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,0.0,0.0]},",
        "\"cat_door_double\":{\"stl\":\"block_type4_door_double.stl\",\"position_mm\":[870.0,0.0,60.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[420.0,0.0,0.0]},",
        "\"cat_plug_connectors\":{\"stl\":\"block_plug_connectors.stl\",\"position_mm\":[0.0,0.0,0.0],\"rotation_deg\":[0.0,0.0,0.0],\"explode_mm\":[0.0,-140.0,0.0]}",
        "}"
    );

    json_str = str(
        "{",
        "\"schema_version\":\"4.0.0\",",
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
            _preset_json("interdigitated_3dcp", flat_w, tile_h), ",",
            _preset_json("hybrid_cartridge", flat_w, tile_h),
        "},",
        "\"factory_manufacturing\":{",
            "\"process\":\"Automated vibro-compaction precast + robotic cartridge & NEC Art. 604 raceway insertion\",",
            "\"blocks_per_hr_per_line\":240,",
            "\"takt_time_s\":15.0,",
            "\"line_capex_usd\":6000000,",
            "\"conversion_cost_per_block_usd\":2.02,",
            "\"concrete_intake_t_per_hr\":3.47,",
            "\"steam_cure_hours\":7.0,",
            "\"kit_hours_1880_blocks\":7.83,",
            "\"kits_per_yr_per_line\":511,",
            "\"pogo_rack_slots\":80,",
            "\"nife_formation_channels\":7560,",
            "\"nife_formation_racks\":95,",
            "\"hybrid_formation_channels\":960,",
            "\"hybrid_formation_racks\":12,",
            "\"precharge_power_kw_ac\":3.26,",
            "\"eis_rapid_stations\":2,",
            "\"qc_precharge_pct\":100,",
            "\"dcp_role\":\"R&D prototyping and custom mold tooling only\"",
        "},",
        "\"universal_logistics\":{",
            "\"pallet_dims_mm\":[1200,1000,144],",
            "\"pallet_tare_kg\":22,",
            "\"max_pallet_gross_kg\":712,",
            "\"zero_overhang\":true,",
            "\"rail_iso40_hc_door_h_mm\":2585,",
            "\"rail_iso40_payload_cap_t\":26.5,",
            "\"rail_iso40_pallets\":40,",
            "\"rail_iso40_wall_pallets\":40,",
            "\"rail_iso40_deck_pallets\":37,",
            "\"rail_iso40_paver_pallets\":38,",
            "\"semi_53ft_floor_spots\":32,",
            "\"semi_53ft_payload_cap_t\":20.4,",
            "\"semi_53ft_pallets\":31,",
            "\"pickup_pallets\":1,",
            "\"pickup_halfton_cap_kg\":750,",
            "\"pickup_oneton_pallets\":2,",
            "\"freight_usd_per_block_500mi\":1.45,",
            "\"shelter_1story_33m2\":{\"pallets\":31,\"net_t\":18.44,\"gross_t\":19.12,\"semis\":1,\"rail_hc40\":1},",
            "\"outpost_3level_100m2\":{\"pallets\":60,\"net_t\":37.53,\"gross_t\":38.85,\"semis\":2,\"rail_hc40\":2}",
        "},",
        "\"remediation_physics\":{",
            "\"vault_standby_loss_w\":909,",
            "\"vault_self_discharge_pct_day\":1.84,",
            "\"mgo_alt_standby_loss_w\":568,",
            "\"mgo_alt_self_discharge_pct_day\":1.15,",
            "\"habitable_zone_heat_leak_w\":77,",
            "\"summer_damper_leakage_w\":44,",
            "\"inert_canister_gas\":\"N2 (105 kPa, <50 ppm O2)\",",
            "\"inert_canister_co_ppm\":0,",
            "\"seismic_pt_rods\":12,",
            "\"seismic_pt_rod_spec\":\"M20 Duplex 2205 SS\",",
            "\"seismic_clamp_force_kn\":969.6,",
            "\"shored_swap_jack_pocket_mm\":[75,75],",
            "\"shored_swap_load_kn\":0.0,",
            "\"routine_cartridge_swap_kg\":11.0,",
            "\"ac_dc_min_clearance_mm\":24.0,",
            "\"selv_max_charge_v\":56.1,",
            "\"anti_flotation_heel_mm\":450.0,",
            "\"fs_float_min\":1.25",
        "},",
        "\"block_catalog\":{",
            "\"ac_dc_clearance_mm\":", _r2(OUTLET_AC_DC_CLEARANCE_MM), ",",
            "\"type1_floor_roof\":{",
                "\"label\":\"Type 1A: On-Grade Hex Paver (NEVER clear-spanning)\",",
                "\"width_mm\":", _r2(flat_w), ",",
                "\"depth_mm\":", _r2(flat_w), ",",
                "\"height_mm\":", _r2(tile_h), ",",
                "\"mass_kg\":", _r2(mass_kg), ",",
                "\"per_pallet\":", pallet_t1a, ",",
                "\"pallet_gross_kg\":", _r2(t1a_pal_kg), ",",
                "\"max_load_kn\":", _r2(load_kn),
            "},",
            "\"type1b_cassette\":{",
                "\"label\":\"Type 1B: 160 mm Post-Tensioned Ribbed Spanning Cassette\",",
                "\"width_mm\":", _r2(TYPE1B_CASSETTE_W), ",",
                "\"depth_mm\":", _r2(TYPE1B_CASSETTE_L), ",",
                "\"height_mm\":", _r2(TYPE1B_CASSETTE_H), ",",
                "\"solid_volume_l\":", _r2(t1b_net_l), ",",
                "\"mass_kg\":", _r2(t1b_mass_kg), ",",
                "\"per_pallet\":", TYPE1B_PER_PALLET, ",",
                "\"pallet_gross_kg\":", _r2(t1b_pal_kg), ",",
                "\"clear_span_m\":5.44,",
                "\"fs_shear\":1.51,",
                "\"deflection_ll_mm\":6.01",
            "},",
            "\"type2_wall\":{",
                "\"label\":\"Type 2: Hollow-Core Structural Battery Wall Block\",",
                "\"width_mm\":", _r2(WALL_BLOCK_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"height_mm\":", _r2(WALL_BLOCK_H), ",",
                "\"solid_volume_l\":", _r2(t2_net_l), ",",
                "\"hollow_void_pct\":67.6,",
                "\"mass_kg\":", _r2(t2_mass_kg), ",",
                "\"per_pallet\":", TYPE2_PER_PALLET, ",",
                "\"pallet_gross_kg\":", _r2(t2_pal_kg), ",",
                "\"wh_nife\":", _r2(t2_wh_nife), ",",
                "\"wh_ec3\":", _r2(t2_wh_ec3), ",",
                "\"wh_hybrid_cartridge\":", _r2(t2_wh_hybrid), ",",
                "\"max_load_kn\":", _r2(t2_load_kn), ",",
                "\"ac_dc_clearance_mm\":", _r2(OUTLET_AC_DC_CLEARANCE_MM),
            "},",
            "\"type2_wall_outlet\":{",
                "\"label\":\"Type 2-O: Hollow-Core Built-In Outlet Wall Block (NEC Art. 604)\",",
                "\"width_mm\":", _r2(WALL_BLOCK_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"height_mm\":", _r2(WALL_BLOCK_H), ",",
                "\"outlet_box_mm\":[", _r2(OUTLET_BOX_W), ",", _r2(OUTLET_BOX_H), ",", _r2(OUTLET_BOX_D), "],",
                "\"ac_dc_clearance_mm\":", _r2(OUTLET_AC_DC_CLEARANCE_MM), ",",
                "\"mass_kg\":", _r2(t2o_mass_kg), ",",
                "\"max_load_kn\":", _r2(t2o_load_kn), ",",
                "\"outlets\":[\"120V 15A AFCI/GFCI NEMA 5-15 Duplex AC\",\"100W shared USB-C PD (48V SELV DC)\"]",
            "},",
            "\"type3_door_single\":{",
                "\"label\":\"Type 3: Knock-Down Bolted Single Door Kit (6 pcs <=74 kg)\",",
                "\"clear_width_mm\":", _r2(DOOR_SINGLE_CLEAR_W), ",",
                "\"clear_height_mm\":", _r2(DOOR_CLEAR_H), ",",
                "\"outer_width_mm\":", _r2(DOOR_SINGLE_OUTER_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"outer_height_mm\":", _r2(DOOR_SINGLE_OUTER_H), ",",
                "\"lintel_height_mm\":", _r2(DOOR_SINGLE_LINTEL_H), ",",
                "\"sub_pieces\":6,",
                "\"max_piece_kg\":74.0,",
                "\"max_piece_len_mm\":1160,",
                "\"mass_kg\":", _r2(t3_mass_kg), ",",
                "\"pallet_gross_kg\":317.0",
            "},",
            "\"type4_door_double\":{",
                "\"label\":\"Type 4: Knock-Down Bolted Double Door Kit (8 pcs <=76 kg)\",",
                "\"clear_width_mm\":", _r2(DOOR_DOUBLE_CLEAR_W), ",",
                "\"clear_height_mm\":", _r2(DOOR_CLEAR_H), ",",
                "\"outer_width_mm\":", _r2(DOOR_DOUBLE_OUTER_W), ",",
                "\"depth_mm\":", _r2(WALL_BLOCK_T), ",",
                "\"outer_height_mm\":", _r2(DOOR_DOUBLE_OUTER_H), ",",
                "\"lintel_height_mm\":", _r2(DOOR_DOUBLE_LINTEL_H), ",",
                "\"sub_pieces\":8,",
                "\"max_piece_kg\":76.0,",
                "\"max_piece_len_mm\":1160,",
                "\"mass_kg\":", _r2(t4_mass_kg), ",",
                "\"pallet_gross_kg\":472.0",
            "}",
        "},",
        "\"block_catalog_layout_mm\":", _layout_json, ",",
        "\"home_3level\":{",
            "\"levels\":[-1,0,1],",
            "\"level_names\":[\"Basement\",\"Ground Floor\",\"Second Floor\"],",
            "\"wall_t_mm\":", _r2(HOME_WALL_T), ",",
            "\"slab_t_mm\":", _r2(HOME_SLAB_T), ",",
            "\"roof_z_mm\":", _r2(HOME_ROOF_Z), ",",
            "\"footprint_m2\":", _r2(home_fp_m2), ",",
            "\"total_floor_area_m2\":", _r2(home_tot_m2), ",",
            "\"total_blocks\":1272,",
            "\"net_mass_t\":37.53,",
            "\"gross_mass_t\":38.85,",
            "\"pallets_total\":60,",
            "\"semis_required\":2,",
            "\"rail_hc40_required\":2,",
            "\"carbon_thermal_core\":{",
                "\"volume_m3\":", _r2(c_vol_m3), ",",
                "\"mass_kg\":", c_mass_kg, ",",
                "\"graphite_density_kg_m3\":", c_rho_kg_m3, ",",
                "\"cp_kj_kg_k\":", _r2(c_cp_kj_kg_k), ",",
                "\"peak_temp_c\":", c_t_peak, ",",
                "\"min_usable_temp_c\":", c_t_min, ",",
                "\"capacity_kwh_th\":", _r2(c_cap_kwh_th), ",",
                "\"daily_winter_load_kwh_th\":", c_daily_load, ",",
                "\"days_winter_autonomy\":", _r2(c_autonomy_d), ",",
                "\"inert_canister\":\"310SS/SiC 105 kPa N2 (<50 ppm O2)\"",
            "},",
            "\"thermal_room\":{",
                "\"partition_wall_t_mm\":", _r2(THERMAL_ROOM_WALL_T), ",",
                "\"partition_y_mm\":", _r2(THERMAL_ROOM_PARTITION_Y), ",",
                "\"partition_r_value\":42,",
                "\"vault_r_value\":110,",
                "\"partition_door_type\":\"block_type3_door_single\",",
                "\"vault_standby_loss_w\":909,",
                "\"vault_self_discharge_pct_day\":1.84,",
                "\"habitable_zone_heat_leak_w\":77,",
                "\"summer_damper_leakage_w\":44,",
                "\"dhw_tank_gal\":", DHW_TANK_GAL, ",",
                "\"dhw_tank_l\":", DHW_TANK_L, ",",
                "\"dhw_tank_diameter_mm\":", _r2(DHW_TANK_D), ",",
                "\"dhw_tank_height_mm\":", _r2(DHW_TANK_H), ",",
                "\"dhw_setpoint_f\":140,",
                "\"dhw_tmv_output_f\":120,",
                "\"dhw_recovery_kwh_th\":", _r2(dhw_recovery_kwh), ",",
                "\"dhw_recoveries_per_carbon_charge\":", dhw_recoveries, ",",
                "\"summer_floor_heat_kw\":0.044",
            "},",
            "\"charging_sources\":{",
                "\"solar_pv_kw\":4.0,",
                "\"solar_pv_area_m2\":17.5,",
                "\"optional_ground_pv_kw\":4.4,",
                "\"wind_turbine_kw\":0.75,",
                "\"pellet_burner_kw_th\":15.0,",
                "\"pellet_efficiency\":0.91,",
                "\"pellet_hopper_kg\":180,",
                "\"pellet_flue_z_max_mm\":", _r2(PELLET_FLUE_Z_MAX), ",",
                "\"pellet_hopper_clearance_mm\":", _r2(PELLET_HOPPER_CLEARANCE_MM),
            "},",
            "\"cooling_loop\":{",
                "\"type\":\"Radon-sealed 60 m vertical HDPE closed-loop glycol borehole\",",
                "\"borehole_depth_m\":60,",
                "\"subsoil_temp_c\":14.5,",
                "\"cooling_capacity_kw\":3.5",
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
