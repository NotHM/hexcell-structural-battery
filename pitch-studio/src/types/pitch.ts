export type ChemistryId = 'hybrid_lfp' | 'chalmers_nife' | 'mit_ec3' | 'interdigitated_3dcp';

export type SceneMode =
  | 'factory_line'
  | 'universal_logistics'
  | 'single_tile'
  | 'array_7tile'
  | 'printing_3dcp'
  | 'hotswap_array'
  | 'patio_calculator'
  | 'mold_kit'
  | 'shipping_pallet'
  | 'lego_home_3level'
  | 'basement_thermal_hvac'
  | 'block_catalog_plug';

export type SeasonHvacMode = 'winter_heat' | 'summer_cool' | 'dual_flow';

export type DiverterMode = 'heat_floor' | 'cool_floor_blocks' | 'bypass';

export type RoomBuildStage = 'basement' | 'ground' | 'second' | 'all';

export type LogisticsFocusMode = 'flow' | 'rail' | 'semi' | 'pickup';

export type ThermalCoreMode = 'n2_graphite' | 'mgo_brick';

export type SpeakerId = 'narrator' | 'engineer' | 'skeptic' | string;

export type CatalogBlockNodeId =
  | 'cat_floor_block'
  | 'cat_wall_block'
  | 'cat_outlet_block'
  | 'cat_door_single'
  | 'cat_door_double'
  | 'cat_roof_block'
  | 'cat_plug_connectors';

export interface VoiceProfile {
  engine: string;
  voice: string;
  speed: number;
  label?: string;
  role?: string;
  color?: string;
}

export interface CameraPose {
  pos: [number, number, number];
  target: [number, number, number];
  fov: number;
}

export interface SceneState {
  mode: SceneMode;
  explode: number;
  cutaway: number;
  print_progress: number;
  chemistry: ChemistryId;
  highlight_nodes: string[];
  glow_seams: number;
  ion_flow: number;
  hotswap_lift: number;
  patio_area_m2: number;
  // V4 3-Level Modular Outpost (Basement, Ground Floor, Second Floor) & Thermal Core
  home_level_second: boolean;
  home_level_ground: boolean;
  home_level_basement: boolean;
  room_build_stage: RoomBuildStage;
  home_peel: number;
  home_swap_offset: number;
  solar_pv_kw: number;
  wind_turbine_kw: number;
  ground_pv_kw: number;
  carbon_temp_c: number;
  thermal_core_mode: ThermalCoreMode;
  pellet_burner_active: boolean;
  season_mode: SeasonHvacMode;
  diverter_mode: DiverterMode;
  // V4 Factory Line & Universal Intermodal Logistics
  factory_charge_progress: number;
  logistics_focus: LogisticsFocusMode;
  // 4-Type Plug-Together Block Catalog & Insulated Thermal Room state
  plug_explode: number;
  show_outlet_power: boolean;
  dhw_demand_active: boolean;
  thermal_room_xray: boolean;
}

export type SceneStatePatch = Omit<Partial<SceneState>, 'room_build_stage'> & {
  lift_center_tile?: number;
  printProgress?: number;
  highlightNodes?: string[];
  glowSeams?: number;
  ionFlow?: number;
  swap_offset?: number;
  wall_swap_offset?: number;
  thermal_temp_c?: number;
  core_temp_c?: number;
  pellet_active?: boolean;
  hvac_mode?: string;
  airflow_diverter?: string;
  level_peel?: number;
  peel_levels?: number;
  home_level_first?: boolean; // alias for home_level_ground
  show_second_floor?: boolean;
  show_ground_floor?: boolean;
  show_first_floor?: boolean;
  show_basement?: boolean;
  show_upper?: boolean;
  show_ground?: boolean;
  show_underground?: boolean;
  room_build_stage?: RoomBuildStage | number | string;
  roomBuildStage?: RoomBuildStage | number | string;
  logisticsFocus?: LogisticsFocusMode;
  thermalCoreMode?: ThermalCoreMode;
  factoryChargeProgress?: number;
  // V3/V4 catalog aliases
  plugExplode?: number;
  catalog_explode?: number;
  outlet_power?: boolean;
  showOutletPower?: boolean;
  power_trace?: boolean;
  dhw_active?: boolean;
  dhwDemandActive?: boolean;
  water_heater_demand?: boolean;
  hot_water_demand?: boolean;
  partition_xray?: boolean;
  thermalRoomXray?: boolean;
  thermal_xray?: boolean;
};

export interface WordTrigger {
  word: string;
  action: SceneStatePatch;
}

export interface BeatDefinition {
  id: string;
  speaker: SpeakerId;
  text: string;
  camera: CameraPose;
  scene_state: SceneStatePatch;
  word_triggers?: WordTrigger[];
}

export interface HotspotDefinition {
  id: string;
  label: string;
  anchor_node: string;
  detour_id?: string;
}

export interface ActDefinition {
  id: string;
  title: string;
  subtitle?: string;
  duration_hint_s?: number;
  beats: BeatDefinition[];
  hotspots?: HotspotDefinition[];
}

export interface DetourDefinition {
  id: string;
  title: string;
  badge?: string;
  speaker: SpeakerId;
  anchor_node?: string;
  text: string;
  camera?: CameraPose;
  scene_state?: SceneStatePatch;
  word_triggers?: WordTrigger[];
}

export interface CalculatorReaction {
  id: string;
  title: string;
  threshold?: {
    min_area_m2?: number;
    max_area_m2?: number;
    chemistry?: ChemistryId;
    min_temp_c?: number;
    pellet_active?: boolean;
  };
  speaker: SpeakerId;
  text: string;
  camera?: CameraPose;
  scene_state?: SceneStatePatch;
  word_triggers?: WordTrigger[];
}

export interface StoryScript {
  project: string;
  version?: string;
  default_fps?: number;
  inter_beat_pause_s?: number;
  inter_act_pause_s?: number;
  voices: Record<string, VoiceProfile>;
  acts: ActDefinition[];
  detours: DetourDefinition[];
  calculator_reactions?: CalculatorReaction[];
}

export interface WordTiming {
  word: string;
  start: number;
  end: number;
}

export interface AudioClipMeta {
  id?: string;
  file?: string;
  url?: string;
  path?: string;
  duration_s?: number;
  duration?: number;
  start_s?: number;
  end_s?: number;
  speaker?: SpeakerId;
  text?: string;
  word_timings?: WordTiming[];
  rms_envelope?: number[];
  rms_fps?: number;
  lufs?: number;
}

export interface AudioActEntry {
  id: string;
  title?: string;
  start_s: number;
  end_s: number;
  duration_s?: number;
  beats?: Array<{
    id: string;
    start_s: number;
    end_s: number;
    duration_s?: number;
  }>;
}

export interface AudioManifest {
  total_duration_s: number;
  sample_rate?: number;
  rms_fps?: number;
  master_audio?: string;
  acts?: AudioActEntry[];
  clips: Record<string, AudioClipMeta>;
  detours?: string[] | Record<string, AudioClipMeta>;
}

export interface ChemistryPresetMetrics {
  label: string;
  cell_v: number;
  tile_v: number;
  wh_per_l: number;
  wh_per_l_active?: number;
  wh_per_l_gross?: number;
  wh_per_kg_gross?: number;
  wh_per_tile: number;
  cartridge_kwh_e?: number;
  rte_pct?: number;
  cycles: number;
  cost_per_tile_usd: number;
  cost_per_kwh_usd?: number;
  r_int_ohm?: number;
  peak_power_w?: number;
  note?: string;
}

export interface HomeCarbonThermalMetrics {
  volume_m3: number;
  mass_kg?: number;
  density_kg_m3?: number;
  graphite_density_kg_m3?: number;
  cp_kj_kg_k?: number;
  cp_kj_per_kg_k?: number;
  peak_temp_c: number;
  min_usable_temp_c: number;
  capacity_kwh_th: number;
  daily_winter_load_kwh_th?: number;
  days_winter_autonomy: number;
  enclosure?: string;
  mgo_alt_temp_c?: number;
  mgo_alt_capacity_kwh_th?: number;
}

export interface HomeChargingSourcesMetrics {
  solar_pv_kw: number;
  ground_pv_optional_kw?: number;
  optional_ground_pv_kw?: number;
  wind_turbine_kw: number;
  wind_note?: string;
  pellet_burner_kw_th: number;
  efficiency?: number;
  pellet_efficiency?: number;
  hopper_kg?: number;
  pellet_hopper_kg?: number;
  flue_z_max_mm?: number;
  pellet_flue_z_max_mm?: number;
}

export interface HomeCoolingLoopMetrics {
  subsoil_temp_c: number;
  cooling_capacity_kw: number;
  borehole_depth_m?: number;
  loop_type?: string;
}

export interface HomeThermalRoomMetrics {
  partition_r_value?: number;
  R_value_imperial?: number;
  partition_thickness_mm?: number;
  partition_wall_t_mm?: number;
  partition_door_type?: string;
  // V4 honest two-stage thermal accounting
  vault_r_value?: number;
  vault_standby_loss_w?: number;
  vault_self_discharge_pct_per_day?: number;
  vault_self_discharge_pct_day?: number;
  mgo_vault_standby_loss_w?: number;
  mgo_self_discharge_pct_per_day?: number;
  habitable_zone_heat_leak_w?: number;
  summer_damper_leakage_w?: number;
  standby_loss_w?: number;
  // DHW
  dhw_tank_gal?: number;
  dhw_tank_l?: number;
  dhw_tank_diameter_mm?: number;
  dhw_tank_height_mm?: number;
  dhw_setpoint_f?: number;
  dhw_tmv_output_f?: number;
  dhw_recovery_kwh_th?: number;
  dhw_recovery_winter_kwh_th?: number;
  dhw_recoveries_per_carbon_charge?: number;
  winter_floor_damper_leakage_pct?: number;
  summer_floor_heat_kw?: number;
  pellet_co_heat_targets?: string[];
  partition_y_mm?: number;
}

export interface FactoryManufacturingMetrics {
  process?: string;
  blocks_per_hr?: number;
  blocks_per_hr_per_line?: number;
  takt_time_s: number;
  line_capex_m_usd?: number;
  line_capex_usd?: number;
  conversion_cost_usd_per_block?: number;
  conversion_cost_per_block_usd?: number;
  steam_cure_hours: number;
  steam_cure_temp_c?: number;
  kiln_footprint_m2?: number;
  charge_rack_slots?: number;
  pogo_rack_slots?: number;
  nife_charge_channels?: number;
  nife_formation_channels?: number;
  hybrid_charge_channels?: number;
  hybrid_formation_channels?: number;
  charge_rack_power_kw?: number;
  precharge_power_kw_ac?: number;
  eis_rapid_sweep_s?: number;
  eis_parallel_stations?: number;
  eis_rapid_stations?: number;
  kits_per_yr_per_line: number;
  hours_per_1880_kit?: number;
  kit_hours_1880_blocks?: number;
  qc_precharge_pct?: number;
  vs_3dcp_cost_range_usd?: string;
}

export interface CompactSkuShipment {
  pallets: number;
  net_t: number;
  gross_t: number;
  semis: number;
  rail_hc40: number;
}

export interface RemediationPhysicsMetrics {
  vault_standby_loss_w?: number;
  vault_self_discharge_pct_day?: number;
  mgo_alt_standby_loss_w?: number;
  mgo_alt_self_discharge_pct_day?: number;
  habitable_zone_heat_leak_w?: number;
  summer_damper_leakage_w?: number;
  inert_canister_gas?: string;
  inert_canister_co_ppm?: number;
  seismic_pt_rods?: number;
  seismic_pt_rod_spec?: string;
  seismic_clamp_force_kn?: number;
  shored_swap_load_kn?: number;
  routine_cartridge_swap_kg?: number;
  ac_dc_min_clearance_mm?: number;
  selv_max_charge_v?: number;
  anti_flotation_heel_mm?: number;
  fs_float_min?: number;
}

export interface PalletSpec {
  sku: string;
  label: string;
  piece_dims_mm: string;
  piece_mass_kg: number;
  blocks_per_pallet: number;
  pallet_height_mm: number;
  pallet_gross_kg: number;
  half_ton_pallets: number;
  one_ton_pallets: number;
  semi_53ft_pallets: number;
  iso40_hc_rail_pallets: number;
  iso40_hc_dray_pallets: number;
}

export interface SkuShipmentSpec {
  id: string;
  label: string;
  footprint_m2: number;
  stories: number;
  total_pallets: number;
  net_mass_t: number;
  gross_mass_t: number;
  semi_53ft_count: number;
  iso40_hc_rail_count: number;
  max_pallet_gross_kg: number;
  bom_summary: string;
  cartridge_count_range?: [number, number];
  cartridge_kwh_e_range?: [number, number];
}

export interface UniversalLogisticsMetrics {
  pallet_dims_mm: [number, number, number];
  pallet_tare_kg: number;
  max_pallet_gross_kg: number;
  zero_overhang: boolean;
  zero_site_gantry?: boolean;
  half_ton_pickup_cap_kg?: number;
  pickup_halfton_cap_kg?: number;
  one_ton_pickup_cap_kg?: number;
  semi_53ft_cap_t?: number;
  semi_53ft_payload_cap_t?: number;
  semi_53ft_floor_spots: number;
  semi_53ft_pallets?: number;
  iso40_hc_door_mm?: number;
  rail_iso40_hc_door_h_mm?: number;
  iso40_hc_rail_cap_t?: number;
  rail_iso40_payload_cap_t?: number;
  iso40_hc_dray_cap_t?: number;
  freight_usd_per_blk_500mi_rail?: number;
  freight_usd_per_blk_500mi_semi?: number;
  freight_usd_per_block_500mi?: number;
  skus?: PalletSpec[];
  shelter_sku_a?: SkuShipmentSpec;
  outpost_sku_ab?: SkuShipmentSpec;
  shelter_1story_33m2?: CompactSkuShipment;
  outpost_3level_100m2?: CompactSkuShipment;
}

export interface BlockCatalogNodeTransform {
  stl?: string;
  pos_mm?: [number, number, number];
  position_mm?: [number, number, number];
  snapped_pos_mm?: [number, number, number];
  explode_mm?: [number, number, number];
  explode_vec_mm?: [number, number, number];
  explode_offset_mm?: [number, number, number];
  rot_deg?: [number, number, number];
  rotation_deg?: [number, number, number];
  tile_offsets_mm?: Array<[number, number, number]>;
}

export interface BlockCatalogEntry {
  type_id?: string;
  label?: string;
  width_mm?: number;
  outer_width_mm?: number;
  depth_mm?: number;
  height_mm?: number;
  outer_height_mm?: number;
  clear_w_mm?: number;
  clear_width_mm?: number;
  clear_h_mm?: number;
  clear_height_mm?: number;
  lintel_h_mm?: number;
  lintel_height_mm?: number;
  mass_kg?: number;
  piece_count?: number;
  max_piece_kg?: number;
  max_piece_len_mm?: number;
  wh_per_block?: number;
  wh_nife?: number;
  wh_ec3?: number;
  cartridge_kwh_e?: number;
  max_load_kn?: number;
  ac_dc_clearance_mm?: number;
  connector_spec?: string;
  connectors?: string;
  outlets?: string[];
  role_note?: string;
}

export interface BlockCatalogMetrics {
  ac_dc_clearance_mm?: number;
  outlet_ac_dc_clearance_mm?: number;
  type1_floor_roof?: BlockCatalogEntry;
  type1a_paver?: BlockCatalogEntry;
  type1b_cassette?: BlockCatalogEntry;
  type2_wall?: BlockCatalogEntry;
  type2_wall_outlet?: BlockCatalogEntry;
  type3_door_single?: BlockCatalogEntry;
  type4_door_double?: BlockCatalogEntry;
  plug_assembly_transforms_mm?: Record<string, BlockCatalogNodeTransform>;
}

export interface Home3LevelMetrics {
  levels?: number[];
  level_names?: string[];
  floor_names?: string[];
  footprint_m2: number;
  total_floor_area_m2?: number;
  total_blocks: number;
  block_mass_kg?: number;
  wall_block_t_mm?: number;
  slab_t_mm?: number;
  pallet_blocks?: number;
  pallet_gross_mass_kg?: number;
  pickup_bed_blocks: number;
  pickup_bed_mass_kg?: number;
  pickup_payload_kg?: number;
  semi_truck_blocks: number;
  semi_truck_mass_kg?: number;
  semi_payload_kg?: number;
  pt_tie_rods_count?: number;
  pt_clamping_kn?: number;
  structural_battery_kwh_e: number;
  structural_battery_ec3_kwh_e?: number;
  structural_battery_kwh_e_ec3?: number;
  carbon_thermal_core: HomeCarbonThermalMetrics;
  charging_sources: HomeChargingSourcesMetrics;
  cooling_loop: HomeCoolingLoopMetrics;
  thermal_room?: HomeThermalRoomMetrics;
  wind_hub_mm?: [number, number, number];
  wind_rotor_axis_scad?: [number, number, number];
  wind_rotor_axis_gltf?: [number, number, number];
  swap_block_home_mm?: [number, number, number];
  swap_block_slide_dir?: [number, number, number];
}

export interface TileMetrics {
  schema_version?: string;
  tile_flat_to_flat_mm: number;
  tile_height_mm: number;
  tile_joint_gap_mm: number;
  tile_area_m2: number;
  tile_volume_l: number;
  active_volume_l: number;
  tile_mass_kg: number;
  n_cell_stacks: number;
  nozzle_diameter_mm: number;
  layer_height_mm: number;
  electrolyte_sep_t_mm: number;
  compressive_strength_mpa: number;
  max_load_kn: number;
  presets: Record<string, ChemistryPresetMetrics>;
  home_3level?: Home3LevelMetrics;
  block_catalog?: BlockCatalogMetrics;
  block_catalog_layout_mm?: Record<string, BlockCatalogNodeTransform>;
  factory_manufacturing?: FactoryManufacturingMetrics;
  universal_logistics?: UniversalLogisticsMetrics;
  remediation_physics?: RemediationPhysicsMetrics;
}

export interface ToolpathLayer {
  layer_idx: number;
  z_mm: number;
  material: string;
  cf_active: boolean;
  points: [number, number, number][];
}

export interface Toolpath3DCP {
  unit: string;
  tile_height_mm: number;
  layer_height_mm: number;
  nozzle_diameter_mm: number;
  layers: ToolpathLayer[];
}

export interface ProjectedHotspot {
  id: string;
  label: string;
  anchorNode: string;
  x: number;
  y: number;
  visible: boolean;
}

export interface LayerInspectInfo {
  nodeName: string;
  title: string;
  subtitle: string;
  spec: string;
  color: string;
}

export interface UserOverrides {
  explode?: number;
  cutaway?: number;
  print_progress?: number;
  chemistry?: ChemistryId;
  mode?: SceneMode;
  hotswap_lift?: number;
  patio_area_m2?: number;
  tile_thickness_mm?: number;
  home_level_second?: boolean;
  home_level_ground?: boolean;
  home_level_basement?: boolean;
  room_build_stage?: RoomBuildStage;
  home_peel?: number;
  home_swap_offset?: number;
  solar_pv_kw?: number;
  wind_turbine_kw?: number;
  ground_pv_kw?: number;
  carbon_temp_c?: number;
  thermal_core_mode?: ThermalCoreMode;
  pellet_burner_active?: boolean;
  season_mode?: SeasonHvacMode;
  diverter_mode?: DiverterMode;
  factory_charge_progress?: number;
  logistics_focus?: LogisticsFocusMode;
  // V4 catalog & thermal room overrides
  plug_explode?: number;
  show_outlet_power?: boolean;
  dhw_demand_active?: boolean;
  thermal_room_xray?: boolean;
}

export interface AuditResolutionItem {
  id: string;
  severity: 'P0' | 'P1';
  domain: 'Safety & Thermal' | 'Electrical & Code' | 'Structural & Logistics' | 'Chemistry & Biz';
  defect: string;
  v4Fix: string;
  specRef: string;
}
