export type ChemistryId = 'chalmers_nife' | 'mit_ec3' | 'interdigitated_3dcp';

export type SceneMode =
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
  // 3-Level LEGO Home, Thermal Core, & Plumber Diverter state
  home_level_second: boolean;
  home_level_first: boolean;
  home_level_basement: boolean;
  home_peel: number;
  home_swap_offset: number;
  solar_pv_kw: number;
  wind_turbine_kw: number;
  carbon_temp_c: number;
  pellet_burner_active: boolean;
  season_mode: SeasonHvacMode;
  diverter_mode: DiverterMode;
  // V3 4-Type Plug-Together Block Catalog & Insulated Thermal Room state
  plug_explode: number;
  show_outlet_power: boolean;
  dhw_demand_active: boolean;
  thermal_room_xray: boolean;
}

export type SceneStatePatch = Partial<SceneState> & {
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
  show_second_floor?: boolean;
  show_first_floor?: boolean;
  show_basement?: boolean;
  show_upper?: boolean;
  show_ground?: boolean;
  show_underground?: boolean;
  // V3 aliases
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
  wh_per_tile: number;
  cycles: number;
  cost_per_tile_usd: number;
  r_int_ohm?: number;
  peak_power_w?: number;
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
}

export interface HomeChargingSourcesMetrics {
  solar_pv_kw: number;
  wind_turbine_kw: number;
  pellet_burner_kw_th: number;
  efficiency?: number;
  pellet_efficiency?: number;
  hopper_kg?: number;
  pellet_hopper_kg?: number;
}

export interface HomeCoolingLoopMetrics {
  subsoil_temp_c: number;
  cooling_capacity_kw: number;
}

export interface HomeThermalRoomMetrics {
  partition_r_value?: number;
  R_value_imperial?: number;
  partition_thickness_mm?: number;
  partition_wall_t_mm?: number;
  partition_door_type?: string;
  standby_loss_w?: number;
  dhw_tank_gal?: number;
  dhw_tank_l?: number;
  dhw_tank_diameter_mm?: number;
  dhw_tank_height_mm?: number;
  dhw_setpoint_f?: number;
  dhw_tmv_output_f?: number;
  dhw_recovery_kwh_th?: number;
  dhw_recoveries_per_carbon_charge?: number;
  winter_floor_damper_leakage_pct?: number;
  summer_floor_heat_kw?: number;
  pellet_co_heat_targets?: string[];
  partition_y_mm?: number;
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
  wh_per_block?: number;
  wh_nife?: number;
  wh_ec3?: number;
  max_load_kn?: number;
  ac_dc_clearance_mm?: number;
  connector_spec?: string;
  connectors?: string;
  outlets?: string[];
}

export interface BlockCatalogMetrics {
  ac_dc_clearance_mm?: number;
  outlet_ac_dc_clearance_mm?: number;
  type1_floor_roof?: BlockCatalogEntry;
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
  pallet_blocks?: number;
  pallet_gross_mass_kg?: number;
  pickup_bed_blocks: number;
  pickup_bed_mass_kg?: number;
  pickup_payload_kg?: number;
  semi_truck_blocks: number;
  semi_truck_mass_kg?: number;
  semi_payload_kg?: number;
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
  presets: Record<ChemistryId, ChemistryPresetMetrics> & Record<string, ChemistryPresetMetrics>;
  home_3level?: Home3LevelMetrics;
  block_catalog?: BlockCatalogMetrics;
  block_catalog_layout_mm?: Record<string, BlockCatalogNodeTransform>;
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
  x: number; // 0..1 normalized screen X
  y: number; // 0..1 normalized screen Y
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
  home_level_first?: boolean;
  home_level_basement?: boolean;
  home_peel?: number;
  home_swap_offset?: number;
  solar_pv_kw?: number;
  wind_turbine_kw?: number;
  carbon_temp_c?: number;
  pellet_burner_active?: boolean;
  season_mode?: SeasonHvacMode;
  diverter_mode?: DiverterMode;
  // V3 overrides
  plug_explode?: number;
  show_outlet_power?: boolean;
  dhw_demand_active?: boolean;
  thermal_room_xray?: boolean;
}
