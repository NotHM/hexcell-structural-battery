import type {
  AudioClipMeta,
  AudioManifest,
  CameraPose,
  ChemistryId,
  DetourDefinition,
  DiverterMode,
  HotspotDefinition,
  LogisticsFocusMode,
  RoomBuildStage,
  SceneMode,
  SceneState,
  SceneStatePatch,
  SeasonHvacMode,
  SpeakerId,
  StoryScript,
  ThermalCoreMode,
  UserOverrides,
  WordTiming,
  WordTrigger,
} from '../types/pitch';

export const DEFAULT_CAMERA: CameraPose = {
  pos: [7.2, 4.2, 8.6],
  target: [0, 1.3, 0],
  fov: 38,
};

export const DEFAULT_SCENE_STATE: SceneState = {
  mode: 'factory_line',
  explode: 0,
  cutaway: 0,
  print_progress: 1,
  chemistry: 'hybrid_lfp',
  highlight_nodes: ['factory_press_station'],
  glow_seams: 0.4,
  ion_flow: 0.3,
  hotswap_lift: 0,
  patio_area_m2: 100,
  home_level_second: true,
  home_level_ground: true,
  home_level_basement: true,
  room_build_stage: 'all',
  home_peel: 0,
  home_swap_offset: 0,
  solar_pv_kw: 4.0,
  ground_pv_kw: 0,
  wind_turbine_kw: 0.75,
  carbon_temp_c: 1200,
  thermal_core_mode: 'n2_graphite',
  pellet_burner_active: true,
  season_mode: 'dual_flow',
  diverter_mode: 'heat_floor',
  factory_charge_progress: 0.85,
  logistics_focus: 'flow',
  plug_explode: 0,
  show_outlet_power: true,
  dhw_demand_active: false,
  thermal_room_xray: false,
};

const DETOUR_MODE_DEFAULT_CAMERAS: Record<SceneMode, CameraPose> = {
  factory_line: { pos: [6.4, 3.4, 7.6], target: [0.2, 1.2, 0], fov: 37 },
  universal_logistics: { pos: [11.2, 4.5, 12.6], target: [0, 1.0, 0], fov: 38 },
  single_tile: { pos: [0.42, 0.3, 0.46], target: [0, 0.06, 0], fov: 34 },
  array_7tile: { pos: [0.95, 0.62, 1.08], target: [0, 0.04, 0], fov: 36 },
  printing_3dcp: { pos: [0.4, 0.32, 0.42], target: [0, 0.05, 0], fov: 35 },
  hotswap_array: { pos: [0.88, 0.58, 0.96], target: [0, 0.07, 0], fov: 35 },
  patio_calculator: { pos: [1.85, 1.35, 2.05], target: [0, 0.04, 0], fov: 40 },
  mold_kit: { pos: [0.44, 0.34, 0.48], target: [0, 0.04, 0], fov: 35 },
  shipping_pallet: { pos: [1.65, 1.05, 1.85], target: [0, 0.35, 0], fov: 35 },
  lego_home_3level: { pos: [13.2, 5.2, 16.0], target: [0, 1.65, 0], fov: 40 },
  basement_thermal_hvac: { pos: [5.2, -0.55, 5.8], target: [0, -1.35, -0.3], fov: 37 },
  block_catalog_plug: { pos: [4.8, 2.3, 5.9], target: [-0.35, 1.2, 0], fov: 38 },
};

export function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

export function cubicEaseInOut(t: number): number {
  const x = clamp(t, 0, 1);
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

export function lerp(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

export function lerpVec3(
  a: [number, number, number],
  b: [number, number, number],
  t: number,
): [number, number, number] {
  return [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
}

export function interpolateCamera(from: CameraPose, to: CameraPose, rawT: number): CameraPose {
  const t = cubicEaseInOut(rawT);
  return {
    pos: lerpVec3(from.pos, to.pos, t),
    target: lerpVec3(from.target, to.target, t),
    fov: lerp(from.fov, to.fov, t),
  };
}

function normalizeSeasonMode(val?: string): SeasonHvacMode | undefined {
  if (!val) return undefined;
  const s = val.toLowerCase();
  if (s.includes('cool') || s.includes('summer')) return 'summer_cool';
  if (s.includes('dual') || s.includes('both')) return 'dual_flow';
  if (s.includes('heat') || s.includes('winter')) return 'winter_heat';
  return undefined;
}

function normalizeDiverterMode(val?: string): DiverterMode | undefined {
  if (!val) return undefined;
  const s = val.toLowerCase();
  if (s.includes('cool') || s.includes('block')) return 'cool_floor_blocks';
  if (s.includes('bypass') || s.includes('direct')) return 'bypass';
  if (s.includes('heat') || s.includes('warm')) return 'heat_floor';
  return undefined;
}

export function levelsForBuildStage(stage: RoomBuildStage): {
  home_level_basement: boolean;
  home_level_ground: boolean;
  home_level_second: boolean;
} {
  switch (stage) {
    case 'basement':
      return { home_level_basement: true, home_level_ground: false, home_level_second: false };
    case 'ground':
      return { home_level_basement: true, home_level_ground: true, home_level_second: false };
    case 'second':
    case 'all':
    default:
      return { home_level_basement: true, home_level_ground: true, home_level_second: true };
  }
}

export function normalizeRoomBuildStage(val?: RoomBuildStage | number | string): RoomBuildStage | undefined {
  if (val === undefined || val === null) return undefined;
  if (val === 1 || val === '1' || val === 'basement') return 'basement';
  if (val === 2 || val === '2' || val === 'ground') return 'ground';
  if (val === 3 || val === '3' || val === 'second') return 'second';
  if (val === 4 || val === '4' || val === 'all') return 'all';
  return undefined;
}

export function normalizePatch(patch?: SceneStatePatch): Partial<SceneState> {
  if (!patch) return {};
  const out: Partial<SceneState> = {};
  if (patch.mode !== undefined) out.mode = patch.mode;
  if (patch.explode !== undefined) out.explode = patch.explode;
  if (patch.cutaway !== undefined) out.cutaway = patch.cutaway;
  if (patch.print_progress !== undefined) out.print_progress = patch.print_progress;
  else if (patch.printProgress !== undefined) out.print_progress = patch.printProgress;
  if (patch.chemistry !== undefined) out.chemistry = patch.chemistry;
  if (patch.highlight_nodes !== undefined) out.highlight_nodes = patch.highlight_nodes;
  else if (patch.highlightNodes !== undefined) out.highlight_nodes = patch.highlightNodes;
  if (patch.glow_seams !== undefined) out.glow_seams = patch.glow_seams;
  else if (patch.glowSeams !== undefined) out.glow_seams = patch.glowSeams;
  if (patch.ion_flow !== undefined) out.ion_flow = patch.ion_flow;
  else if (patch.ionFlow !== undefined) out.ion_flow = patch.ionFlow;
  if (patch.hotswap_lift !== undefined) out.hotswap_lift = patch.hotswap_lift;
  else if (patch.lift_center_tile !== undefined) out.hotswap_lift = patch.lift_center_tile;
  if (patch.patio_area_m2 !== undefined) out.patio_area_m2 = patch.patio_area_m2;

  const stage = normalizeRoomBuildStage(patch.room_build_stage ?? patch.roomBuildStage);
  if (stage !== undefined) {
    out.room_build_stage = stage;
    const levels = levelsForBuildStage(stage);
    out.home_level_basement = levels.home_level_basement;
    out.home_level_ground = levels.home_level_ground;
    out.home_level_second = levels.home_level_second;
  }

  // Floor visibility (Basement / Ground Floor / Second Floor)
  if (patch.home_level_second !== undefined) out.home_level_second = patch.home_level_second;
  else if (patch.show_second_floor !== undefined) out.home_level_second = patch.show_second_floor;
  else if (patch.show_upper !== undefined) out.home_level_second = patch.show_upper;

  if (patch.home_level_ground !== undefined) out.home_level_ground = patch.home_level_ground;
  else if (patch.home_level_first !== undefined) out.home_level_ground = patch.home_level_first;
  else if (patch.show_ground_floor !== undefined) out.home_level_ground = patch.show_ground_floor;
  else if (patch.show_first_floor !== undefined) out.home_level_ground = patch.show_first_floor;
  else if (patch.show_ground !== undefined) out.home_level_ground = patch.show_ground;

  if (patch.home_level_basement !== undefined) out.home_level_basement = patch.home_level_basement;
  else if (patch.show_basement !== undefined) out.home_level_basement = patch.show_basement;
  else if (patch.show_underground !== undefined) out.home_level_basement = patch.show_underground;

  if (patch.home_peel !== undefined) out.home_peel = patch.home_peel;
  else if (patch.level_peel !== undefined) out.home_peel = patch.level_peel;
  else if (patch.peel_levels !== undefined) out.home_peel = patch.peel_levels;

  if (patch.home_swap_offset !== undefined) out.home_swap_offset = patch.home_swap_offset;
  else if (patch.swap_offset !== undefined) out.home_swap_offset = patch.swap_offset;
  else if (patch.wall_swap_offset !== undefined) out.home_swap_offset = patch.wall_swap_offset;

  if (patch.solar_pv_kw !== undefined) out.solar_pv_kw = patch.solar_pv_kw;
  if (patch.ground_pv_kw !== undefined) out.ground_pv_kw = patch.ground_pv_kw;
  if (patch.wind_turbine_kw !== undefined) out.wind_turbine_kw = patch.wind_turbine_kw;

  if (patch.carbon_temp_c !== undefined) out.carbon_temp_c = patch.carbon_temp_c;
  else if (patch.thermal_temp_c !== undefined) out.carbon_temp_c = patch.thermal_temp_c;
  else if (patch.core_temp_c !== undefined) out.carbon_temp_c = patch.core_temp_c;

  const coreMode = patch.thermal_core_mode ?? patch.thermalCoreMode;
  if (coreMode !== undefined) out.thermal_core_mode = coreMode;

  if (patch.pellet_burner_active !== undefined) out.pellet_burner_active = patch.pellet_burner_active;
  else if (patch.pellet_active !== undefined) out.pellet_burner_active = patch.pellet_active;

  const season = normalizeSeasonMode(patch.season_mode ?? patch.hvac_mode);
  if (season !== undefined) out.season_mode = season;

  const diverter = normalizeDiverterMode(patch.diverter_mode ?? patch.airflow_diverter);
  if (diverter !== undefined) out.diverter_mode = diverter;

  // V4 Factory & Logistics
  const chargeProg = patch.factory_charge_progress ?? patch.factoryChargeProgress;
  if (chargeProg !== undefined) out.factory_charge_progress = clamp(chargeProg, 0, 1);

  const logFocus = patch.logistics_focus ?? patch.logisticsFocus;
  if (logFocus !== undefined) out.logistics_focus = logFocus;

  // Block Catalog & Thermal Room aliases
  if (patch.plug_explode !== undefined) out.plug_explode = clamp(patch.plug_explode, 0, 1);
  else if (patch.plugExplode !== undefined) out.plug_explode = clamp(patch.plugExplode, 0, 1);
  else if (patch.catalog_explode !== undefined) out.plug_explode = clamp(patch.catalog_explode, 0, 1);

  if (patch.show_outlet_power !== undefined) out.show_outlet_power = patch.show_outlet_power;
  else if (patch.showOutletPower !== undefined) out.show_outlet_power = patch.showOutletPower;
  else if (patch.outlet_power !== undefined) out.show_outlet_power = patch.outlet_power;
  else if (patch.power_trace !== undefined) out.show_outlet_power = patch.power_trace;

  if (patch.dhw_demand_active !== undefined) out.dhw_demand_active = patch.dhw_demand_active;
  else if (patch.dhwDemandActive !== undefined) out.dhw_demand_active = patch.dhwDemandActive;
  else if (patch.dhw_active !== undefined) out.dhw_demand_active = patch.dhw_active;
  else if (patch.water_heater_demand !== undefined) out.dhw_demand_active = patch.water_heater_demand;
  else if (patch.hot_water_demand !== undefined) out.dhw_demand_active = patch.hot_water_demand;

  if (patch.thermal_room_xray !== undefined) out.thermal_room_xray = patch.thermal_room_xray;
  else if (patch.thermalRoomXray !== undefined) out.thermal_room_xray = patch.thermalRoomXray;
  else if (patch.partition_xray !== undefined) out.thermal_room_xray = patch.partition_xray;
  else if (patch.thermal_xray !== undefined) out.thermal_room_xray = patch.thermal_xray;

  return out;
}

export function mergeSceneState(base: SceneState, patch?: SceneStatePatch): SceneState {
  const p = normalizePatch(patch);
  return {
    mode: p.mode ?? base.mode,
    explode: p.explode ?? base.explode,
    cutaway: p.cutaway ?? base.cutaway,
    print_progress: p.print_progress ?? base.print_progress,
    chemistry: p.chemistry ?? base.chemistry,
    highlight_nodes: p.highlight_nodes ?? base.highlight_nodes,
    glow_seams: p.glow_seams ?? base.glow_seams,
    ion_flow: p.ion_flow ?? base.ion_flow,
    hotswap_lift: p.hotswap_lift ?? base.hotswap_lift,
    patio_area_m2: p.patio_area_m2 ?? base.patio_area_m2,
    home_level_second: p.home_level_second ?? base.home_level_second,
    home_level_ground: p.home_level_ground ?? base.home_level_ground,
    home_level_basement: p.home_level_basement ?? base.home_level_basement,
    room_build_stage: p.room_build_stage ?? base.room_build_stage,
    home_peel: p.home_peel ?? base.home_peel,
    home_swap_offset: p.home_swap_offset ?? base.home_swap_offset,
    solar_pv_kw: p.solar_pv_kw ?? base.solar_pv_kw,
    ground_pv_kw: p.ground_pv_kw ?? base.ground_pv_kw,
    wind_turbine_kw: p.wind_turbine_kw ?? base.wind_turbine_kw,
    carbon_temp_c: p.carbon_temp_c ?? base.carbon_temp_c,
    thermal_core_mode: p.thermal_core_mode ?? base.thermal_core_mode,
    pellet_burner_active: p.pellet_burner_active ?? base.pellet_burner_active,
    season_mode: p.season_mode ?? base.season_mode,
    diverter_mode: p.diverter_mode ?? base.diverter_mode,
    factory_charge_progress: p.factory_charge_progress ?? base.factory_charge_progress,
    logistics_focus: p.logistics_focus ?? base.logistics_focus,
    plug_explode: p.plug_explode ?? base.plug_explode,
    show_outlet_power: p.show_outlet_power ?? base.show_outlet_power,
    dhw_demand_active: p.dhw_demand_active ?? base.dhw_demand_active,
    thermal_room_xray: p.thermal_room_xray ?? base.thermal_room_xray,
  };
}

export function interpolateSceneState(from: SceneState, to: SceneState, rawT: number): SceneState {
  const t = cubicEaseInOut(rawT);
  return {
    mode: t < 0.35 ? from.mode : to.mode,
    explode: lerp(from.explode, to.explode, t),
    cutaway: lerp(from.cutaway, to.cutaway, t),
    print_progress: lerp(from.print_progress, to.print_progress, t),
    chemistry: t < 0.45 ? from.chemistry : to.chemistry,
    highlight_nodes: t < 0.35 ? from.highlight_nodes : to.highlight_nodes,
    glow_seams: lerp(from.glow_seams, to.glow_seams, t),
    ion_flow: lerp(from.ion_flow, to.ion_flow, t),
    hotswap_lift: lerp(from.hotswap_lift, to.hotswap_lift, t),
    patio_area_m2: lerp(from.patio_area_m2, to.patio_area_m2, t),
    home_level_second: t < 0.4 ? from.home_level_second : to.home_level_second,
    home_level_ground: t < 0.4 ? from.home_level_ground : to.home_level_ground,
    home_level_basement: t < 0.4 ? from.home_level_basement : to.home_level_basement,
    room_build_stage: t < 0.4 ? from.room_build_stage : to.room_build_stage,
    home_peel: lerp(from.home_peel, to.home_peel, t),
    home_swap_offset: lerp(from.home_swap_offset, to.home_swap_offset, t),
    solar_pv_kw: lerp(from.solar_pv_kw, to.solar_pv_kw, t),
    ground_pv_kw: lerp(from.ground_pv_kw, to.ground_pv_kw, t),
    wind_turbine_kw: lerp(from.wind_turbine_kw, to.wind_turbine_kw, t),
    carbon_temp_c: lerp(from.carbon_temp_c, to.carbon_temp_c, t),
    thermal_core_mode: t < 0.4 ? from.thermal_core_mode : to.thermal_core_mode,
    pellet_burner_active: t < 0.4 ? from.pellet_burner_active : to.pellet_burner_active,
    season_mode: t < 0.4 ? from.season_mode : to.season_mode,
    diverter_mode: t < 0.4 ? from.diverter_mode : to.diverter_mode,
    factory_charge_progress: lerp(from.factory_charge_progress, to.factory_charge_progress, t),
    logistics_focus: t < 0.4 ? from.logistics_focus : to.logistics_focus,
    plug_explode: lerp(from.plug_explode, to.plug_explode, t),
    show_outlet_power: t < 0.4 ? from.show_outlet_power : to.show_outlet_power,
    dhw_demand_active: t < 0.4 ? from.dhw_demand_active : to.dhw_demand_active,
    thermal_room_xray: t < 0.4 ? from.thermal_room_xray : to.thermal_room_xray,
  };
}

export function normalizeWordToken(word: string): string {
  return word.toLowerCase().replace(/[^a-z0-9]/g, '');
}

export function normalizeAudioUrl(clip?: AudioClipMeta, fallbackId?: string): string | null {
  if (!clip) return fallbackId ? `./audio/clips/${fallbackId}.m4a` : null;
  const raw = clip.url || clip.file || clip.path;
  if (!raw) return fallbackId ? `./audio/clips/${fallbackId}.m4a` : null;
  if (raw.startsWith('http://') || raw.startsWith('https://') || raw.startsWith('./') || raw.startsWith('/')) {
    if (raw.startsWith('/audio/')) return `.${raw}`;
    return raw;
  }
  if (raw.startsWith('audio/')) return `./${raw}`;
  if (raw.startsWith('clips/')) return `./audio/${raw}`;
  return `./audio/clips/${raw}`;
}

function synthesizeWordTimings(text: string, durationS: number): WordTiming[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  const totalChars = words.reduce((acc, w) => acc + Math.max(2, w.length), 0);
  let cursor = 0;
  return words.map((word) => {
    const slice = (Math.max(2, word.length) / totalChars) * durationS;
    const start = cursor;
    const end = Math.min(durationS, cursor + slice);
    cursor = end;
    return { word, start, end };
  });
}

function synthesizeRmsEnvelope(durationS: number, fps = 30): number[] {
  const count = Math.max(1, Math.ceil(durationS * fps));
  return Array.from({ length: count }, (_, idx) => {
    const t = idx / fps;
    const wave = 0.42 + 0.28 * Math.sin(t * 7.3) + 0.16 * Math.sin(t * 17.1) + 0.1 * Math.cos(t * 3.1);
    return clamp(wave, 0.08, 0.96);
  });
}

export interface ScheduledBeat {
  id: string;
  actId: string;
  actIndex: number;
  beatIndex: number;
  speaker: SpeakerId;
  text: string;
  startS: number;
  endS: number;
  durationS: number;
  audioUrl: string | null;
  camera: CameraPose;
  sceneState: SceneState;
  wordTimings: WordTiming[];
  rmsEnvelope: number[];
  rmsFps: number;
  wordTriggers: WordTrigger[];
}

export interface ScheduledAct {
  id: string;
  index: number;
  title: string;
  subtitle: string;
  startS: number;
  endS: number;
  durationS: number;
  hotspots: HotspotDefinition[];
  beatIds: string[];
}

export interface ScheduledDetour {
  id: string;
  title: string;
  badge: string;
  speaker: SpeakerId;
  anchorNode?: string;
  text: string;
  durationS: number;
  audioUrl: string | null;
  camera: CameraPose;
  sceneState: SceneState;
  wordTimings: WordTiming[];
  rmsEnvelope: number[];
  rmsFps: number;
  wordTriggers: WordTrigger[];
  isReaction?: boolean;
}

export interface CompiledTimeline {
  project: string;
  totalDurationS: number;
  acts: ScheduledAct[];
  beats: ScheduledBeat[];
  detours: Record<string, ScheduledDetour>;
  detourList: ScheduledDetour[];
}

export function buildTimeline(script: StoryScript, manifest: AudioManifest | null): CompiledTimeline {
  const interBeatPause = script.inter_beat_pause_s ?? 0.35;
  const interActPause = script.inter_act_pause_s ?? 0.7;
  const defaultRmsFps = manifest?.rms_fps ?? 30;

  const manifestBeatTimes = new Map<string, { start_s: number; end_s: number }>();
  if (manifest?.acts) {
    for (const actEntry of manifest.acts) {
      if (actEntry.beats) {
        for (const b of actEntry.beats) {
          manifestBeatTimes.set(b.id, { start_s: b.start_s, end_s: b.end_s });
        }
      }
    }
  }

  const beats: ScheduledBeat[] = [];
  const acts: ScheduledAct[] = [];
  let cursor = 0;
  let runningState: SceneState = { ...DEFAULT_SCENE_STATE };

  script.acts.forEach((act, actIndex) => {
    const actStart = cursor;
    const actBeatIds: string[] = [];

    act.beats.forEach((beat, beatIndex) => {
      const clipMeta = manifest?.clips?.[beat.id];
      const manifestTiming = manifestBeatTimes.get(beat.id);

      const estimatedDuration = Math.max(2.2, beat.text.split(/\s+/).length / 2.65);
      const durationS =
        clipMeta?.duration_s ??
        clipMeta?.duration ??
        (manifestTiming ? Math.max(0.5, manifestTiming.end_s - manifestTiming.start_s) : estimatedDuration);

      const startS = clipMeta?.start_s ?? manifestTiming?.start_s ?? cursor;
      const endS = clipMeta?.end_s ?? manifestTiming?.end_s ?? startS + durationS;

      runningState = mergeSceneState(runningState, beat.scene_state);

      const wordTimings =
        clipMeta?.word_timings && clipMeta.word_timings.length > 0
          ? clipMeta.word_timings
          : synthesizeWordTimings(beat.text, Math.max(0.5, endS - startS));

      const rmsEnvelope =
        clipMeta?.rms_envelope && clipMeta.rms_envelope.length > 0
          ? clipMeta.rms_envelope
          : synthesizeRmsEnvelope(Math.max(0.5, endS - startS), clipMeta?.rms_fps ?? defaultRmsFps);

      beats.push({
        id: beat.id,
        actId: act.id,
        actIndex,
        beatIndex,
        speaker: beat.speaker,
        text: beat.text,
        startS,
        endS,
        durationS: Math.max(0.1, endS - startS),
        audioUrl: normalizeAudioUrl(clipMeta, beat.id),
        camera: beat.camera ?? DEFAULT_CAMERA,
        sceneState: { ...runningState },
        wordTimings,
        rmsEnvelope,
        rmsFps: clipMeta?.rms_fps ?? defaultRmsFps,
        wordTriggers: beat.word_triggers ?? [],
      });

      actBeatIds.push(beat.id);
      cursor = endS + (beatIndex < act.beats.length - 1 ? interBeatPause : 0);
    });

    const actBeats = beats.filter((b) => b.actId === act.id);
    const resolvedActStart = actBeats.length > 0 ? actBeats[0].startS : actStart;
    const resolvedActEnd = actBeats.length > 0 ? actBeats[actBeats.length - 1].endS : cursor;

    acts.push({
      id: act.id,
      index: actIndex,
      title: act.title,
      subtitle: act.subtitle ?? `Act ${actIndex + 1}`,
      startS: resolvedActStart,
      endS: resolvedActEnd,
      durationS: Math.max(0.1, resolvedActEnd - resolvedActStart),
      hotspots: act.hotspots ?? [],
      beatIds: actBeatIds,
    });

    if (actIndex < script.acts.length - 1) {
      cursor = resolvedActEnd + interActPause;
    } else {
      cursor = resolvedActEnd;
    }
  });

  const lastBeatEnd = beats.length > 0 ? beats[beats.length - 1].endS : 0;
  const totalDurationS = Math.max(lastBeatEnd, manifest?.total_duration_s ?? 0, 1);

  const detours: Record<string, ScheduledDetour> = {};
  const detourList: ScheduledDetour[] = [];

  const registerDetour = (def: DetourDefinition, isReaction = false) => {
    const clipMeta = manifest?.clips?.[def.id];
    const estimatedDuration = Math.max(2.5, def.text.split(/\s+/).length / 2.65);
    const durationS = clipMeta?.duration_s ?? clipMeta?.duration ?? estimatedDuration;
    const wordTimings =
      clipMeta?.word_timings && clipMeta.word_timings.length > 0
        ? clipMeta.word_timings
        : synthesizeWordTimings(def.text, durationS);
    const rmsEnvelope =
      clipMeta?.rms_envelope && clipMeta.rms_envelope.length > 0
        ? clipMeta.rms_envelope
        : synthesizeRmsEnvelope(durationS, clipMeta?.rms_fps ?? defaultRmsFps);

    const mergedState = mergeSceneState(DEFAULT_SCENE_STATE, def.scene_state);
    const compiled: ScheduledDetour = {
      id: def.id,
      title: def.title,
      badge: def.badge ?? (isReaction ? 'Live Telemetry' : 'Engineer Deep-Dive'),
      speaker: def.speaker,
      anchorNode: def.anchor_node,
      text: def.text,
      durationS,
      audioUrl: normalizeAudioUrl(clipMeta, def.id),
      camera: def.camera ?? DETOUR_MODE_DEFAULT_CAMERAS[mergedState.mode] ?? DEFAULT_CAMERA,
      sceneState: mergedState,
      wordTimings,
      rmsEnvelope,
      rmsFps: clipMeta?.rms_fps ?? defaultRmsFps,
      wordTriggers: def.word_triggers ?? [],
      isReaction,
    };
    detours[def.id] = compiled;
    if (!isReaction) detourList.push(compiled);
  };

  for (const d of script.detours ?? []) {
    registerDetour(d, false);
  }
  for (const r of script.calculator_reactions ?? []) {
    registerDetour(
      {
        id: r.id,
        title: r.title,
        badge: 'System Insight',
        speaker: r.speaker,
        text: r.text,
        camera: r.camera,
        scene_state: r.scene_state,
        word_triggers: r.word_triggers,
      },
      true,
    );
  }

  return {
    project: script.project,
    totalDurationS,
    acts,
    beats,
    detours,
    detourList,
  };
}

export interface WordTriggerEvent {
  clipId: string;
  word: string;
  triggerTimeS: number;
  action: SceneStatePatch;
}

export interface DetourReturnEntry {
  mainTimeS: number;
  wasPlaying: boolean;
  actId: string;
}

export interface DirectorSnapshot {
  isPlaying: boolean;
  isEnded: boolean;
  isSandbox: boolean;
  mainTimeS: number;
  totalDurationS: number;
  progress: number;
  activeAct: ScheduledAct | null;
  activeBeat: ScheduledBeat | null;
  activeDetour: ScheduledDetour | null;
  detourTimeS: number;
  detourProgress: number;
  detourStackDepth: number;
  activeClipId: string | null;
  activeClipLocalTimeS: number;
  activeClipAudioUrl: string | null;
  activeSpeaker: SpeakerId;
  captionText: string;
  wordTimings: WordTiming[];
  activeWordIndex: number;
  rmsLevel: number;
  rmsBars: number[];
  camera: CameraPose;
  sceneState: SceneState;
  effectiveSceneState: SceneState;
  cameraOverride: boolean;
  userOverrides: UserOverrides;
  activeHotspots: HotspotDefinition[];
  firedTriggerWords: string[];
}

function sampleRmsBars(envelope: number[], localTimeS: number, fps: number, numBars = 16): { level: number; bars: number[] } {
  if (!envelope || envelope.length === 0) {
    return { level: 0, bars: new Array(numBars).fill(0.08) };
  }
  const centerIdx = clamp(Math.floor(localTimeS * fps), 0, envelope.length - 1);
  const level = clamp(envelope[centerIdx] ?? 0, 0, 1);
  const half = Math.floor(numBars / 2);
  const bars: number[] = [];
  for (let i = 0; i < numBars; i++) {
    const idx = clamp(centerIdx + (i - half), 0, envelope.length - 1);
    const v = clamp(envelope[idx] ?? level, 0.05, 1);
    const shape = 0.72 + 0.28 * Math.cos(((i - half) / half) * (Math.PI * 0.5));
    bars.push(clamp(v * shape, 0.06, 1));
  }
  return { level, bars };
}

function findActiveWordIndex(timings: WordTiming[], localTimeS: number): number {
  if (timings.length === 0 || localTimeS < 0) return -1;
  for (let i = 0; i < timings.length; i++) {
    if (localTimeS >= timings[i].start && localTimeS <= timings[i].end + 0.08) {
      return i;
    }
  }
  let last = -1;
  for (let i = 0; i < timings.length; i++) {
    if (localTimeS >= timings[i].start) last = i;
  }
  return last;
}

function evaluateWordTriggers(
  baseState: SceneState,
  wordTriggers: WordTrigger[],
  wordTimings: WordTiming[],
  localTimeS: number,
): { state: SceneState; firedWords: string[]; triggered: Array<{ word: string; start: number; action: SceneStatePatch }> } {
  let state = { ...baseState };
  const firedWords: string[] = [];
  const triggered: Array<{ word: string; start: number; action: SceneStatePatch }> = [];

  for (const trigger of wordTriggers) {
    const targetToken = normalizeWordToken(trigger.word);
    const match = wordTimings.find((wt) => {
      const wtToken = normalizeWordToken(wt.word);
      return wtToken === targetToken || wtToken.startsWith(targetToken) || (targetToken.length >= 4 && wtToken.includes(targetToken));
    });
    if (match && localTimeS >= match.start) {
      const blend = clamp((localTimeS - match.start) / 0.45, 0, 1);
      const patchedTarget = mergeSceneState(state, trigger.action);
      state = interpolateSceneState(state, patchedTarget, blend);
      firedWords.push(trigger.word);
      triggered.push({ word: trigger.word, start: match.start, action: trigger.action });
    }
  }

  return { state, firedWords, triggered };
}

export function evaluateMainTimeline(
  timeline: CompiledTimeline,
  rawTimeS: number,
): {
  timeS: number;
  activeAct: ScheduledAct | null;
  activeBeat: ScheduledBeat | null;
  localTimeS: number;
  camera: CameraPose;
  sceneState: SceneState;
  activeWordIndex: number;
  rmsLevel: number;
  rmsBars: number[];
  firedWords: string[];
  triggeredEvents: Array<{ word: string; start: number; action: SceneStatePatch }>;
} {
  const timeS = clamp(rawTimeS, 0, timeline.totalDurationS);
  const { beats, acts } = timeline;

  if (beats.length === 0) {
    return {
      timeS,
      activeAct: null,
      activeBeat: null,
      localTimeS: 0,
      camera: DEFAULT_CAMERA,
      sceneState: DEFAULT_SCENE_STATE,
      activeWordIndex: -1,
      rmsLevel: 0,
      rmsBars: new Array(16).fill(0.08),
      firedWords: [],
      triggeredEvents: [],
    };
  }

  let beatIdx = beats.length - 1;
  for (let i = 0; i < beats.length; i++) {
    if (timeS < beats[i].endS) {
      beatIdx = i;
      break;
    }
  }

  const currentBeat = beats[beatIdx];
  const prevBeat = beatIdx > 0 ? beats[beatIdx - 1] : null;
  const localTimeS = Math.max(0, timeS - currentBeat.startS);

  const transitionWindow = 1.25;
  let camera = currentBeat.camera;
  let baseState = currentBeat.sceneState;

  if (prevBeat) {
    const isActOrModeChange =
      prevBeat.actId !== currentBeat.actId || prevBeat.sceneState.mode !== currentBeat.sceneState.mode;

    if (isActOrModeChange && timeS >= currentBeat.startS) {
      camera = currentBeat.camera;
      baseState = currentBeat.sceneState;
    } else {
      const gapStart = prevBeat.endS;
      const blendStart = Math.min(gapStart, currentBeat.startS);
      const blendDuration = isActOrModeChange
        ? Math.max(0.25, currentBeat.startS - gapStart)
        : Math.max(transitionWindow, currentBeat.startS - gapStart + 0.9);
      const t = clamp((timeS - blendStart) / blendDuration, 0, 1);

      const prevSettled = evaluateWordTriggers(
        prevBeat.sceneState,
        prevBeat.wordTriggers,
        prevBeat.wordTimings,
        prevBeat.durationS + 1,
      ).state;

      camera = interpolateCamera(prevBeat.camera, currentBeat.camera, t);
      baseState = interpolateSceneState(prevSettled, currentBeat.sceneState, t);
    }
  }

  if (currentBeat.sceneState.mode === 'printing_3dcp') {
    const prevPrint = prevBeat && prevBeat.sceneState.mode === 'printing_3dcp' ? prevBeat.sceneState.print_progress : 0.04;
    const targetPrint = currentBeat.sceneState.print_progress;
    const beatFrac = clamp(localTimeS / Math.max(0.25, currentBeat.durationS), 0, 1);
    baseState = {
      ...baseState,
      print_progress: lerp(prevPrint, targetPrint, cubicEaseInOut(beatFrac)),
    };
  }

  const isInsideAudio = timeS >= currentBeat.startS;
  const triggerEval = isInsideAudio
    ? evaluateWordTriggers(baseState, currentBeat.wordTriggers, currentBeat.wordTimings, localTimeS)
    : { state: baseState, firedWords: [], triggered: [] };

  const activeWordIndex = isInsideAudio ? findActiveWordIndex(currentBeat.wordTimings, localTimeS) : -1;
  const rms = isInsideAudio
    ? sampleRmsBars(currentBeat.rmsEnvelope, localTimeS, currentBeat.rmsFps)
    : { level: 0.04, bars: new Array(16).fill(0.06) };

  const activeAct = acts[currentBeat.actIndex] ?? acts[0] ?? null;

  return {
    timeS,
    activeAct,
    activeBeat: currentBeat,
    localTimeS,
    camera,
    sceneState: triggerEval.state,
    activeWordIndex,
    rmsLevel: rms.level,
    rmsBars: rms.bars,
    firedWords: triggerEval.firedWords,
    triggeredEvents: triggerEval.triggered,
  };
}

export type SnapshotListener = (snapshot: DirectorSnapshot) => void;
export type WordTriggerListener = (event: WordTriggerEvent) => void;

export class DirectorController {
  private timeline: CompiledTimeline;
  private isPlaying = false;
  private isEnded = false;
  private isSandbox = false;
  private mainTimeS = 0;
  private activeDetour: ScheduledDetour | null = null;
  private detourTimeS = 0;
  private detourAutoReturnDelayS = 1.6;
  private detourPostEndElapsedS = 0;
  private detourStack: DetourReturnEntry[] = [];
  private cameraOverride = false;
  private userOverrides: UserOverrides = {};
  private emittedTriggerKeys = new Set<string>();
  private listeners = new Set<SnapshotListener>();
  private wordTriggerListeners = new Set<WordTriggerListener>();
  private cachedSnapshot: DirectorSnapshot;

  constructor(script: StoryScript, manifest: AudioManifest | null = null) {
    this.timeline = buildTimeline(script, manifest);
    this.cachedSnapshot = this.computeSnapshot();
  }

  public getTimeline(): CompiledTimeline {
    return this.timeline;
  }

  public updateSources(script: StoryScript, manifest: AudioManifest | null): void {
    const prevTime = this.mainTimeS;
    this.timeline = buildTimeline(script, manifest);
    this.mainTimeS = clamp(prevTime, 0, this.timeline.totalDurationS);
    this.notify();
  }

  public getSnapshot(): DirectorSnapshot {
    return this.cachedSnapshot;
  }

  public subscribe(listener: SnapshotListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  public onWordTrigger(listener: WordTriggerListener): () => void {
    this.wordTriggerListeners.add(listener);
    return () => {
      this.wordTriggerListeners.delete(listener);
    };
  }

  public play(): void {
    if (this.isEnded && !this.activeDetour) {
      this.mainTimeS = 0;
      this.isEnded = false;
      this.emittedTriggerKeys.clear();
    }
    this.isSandbox = false;
    this.isPlaying = true;
    this.notify();
  }

  public pause(): void {
    this.isPlaying = false;
    this.notify();
  }

  public togglePlay(): void {
    if (this.isPlaying) {
      this.pause();
    } else {
      this.play();
    }
  }

  public seek(timeS: number): void {
    if (this.activeDetour) {
      this.activeDetour = null;
      this.detourTimeS = 0;
      this.detourPostEndElapsedS = 0;
      this.detourStack = [];
    }
    this.mainTimeS = clamp(timeS, 0, this.timeline.totalDurationS);
    this.isEnded = this.mainTimeS >= this.timeline.totalDurationS - 0.02;
    this.isSandbox = false;
    this.emittedTriggerKeys.clear();
    this.notify();
  }

  public skip(deltaS: number): void {
    if (this.activeDetour) {
      this.detourTimeS = clamp(this.detourTimeS + deltaS, 0, this.activeDetour.durationS);
      this.notify();
      return;
    }
    this.seek(this.mainTimeS + deltaS);
  }

  public seekToAct(actId: string, autoPlay = false): void {
    const act = this.timeline.acts.find((a) => a.id === actId);
    if (!act) return;
    if (this.userOverrides.mode !== undefined) {
      const next = { ...this.userOverrides };
      delete next.mode;
      this.userOverrides = next;
    }
    this.seek(act.startS + 0.01);
    this.cameraOverride = false;
    if (autoPlay) {
      this.isPlaying = true;
      this.notify();
    }
  }

  public enterDetour(detourId: string): boolean {
    const detour = this.timeline.detours[detourId];
    if (!detour) return false;

    if (!this.activeDetour) {
      const evalMain = evaluateMainTimeline(this.timeline, this.mainTimeS);
      this.detourStack.push({
        mainTimeS: this.mainTimeS,
        wasPlaying: this.isPlaying,
        actId: evalMain.activeAct?.id ?? this.timeline.acts[0]?.id ?? 'act1_stop_printing_homes',
      });
    }

    this.activeDetour = detour;
    this.detourTimeS = 0;
    this.detourPostEndElapsedS = 0;
    this.cameraOverride = false;
    this.isSandbox = false;
    this.isPlaying = true;
    this.emittedTriggerKeys.clear();
    this.notify();
    return true;
  }

  public returnFromDetour(resumeOverride?: boolean): boolean {
    if (!this.activeDetour) return false;
    const saved = this.detourStack.pop();
    this.activeDetour = null;
    this.detourTimeS = 0;
    this.detourPostEndElapsedS = 0;
    this.cameraOverride = false;
    this.emittedTriggerKeys.clear();

    if (saved) {
      this.mainTimeS = clamp(saved.mainTimeS, 0, this.timeline.totalDurationS);
      this.isPlaying = resumeOverride !== undefined ? resumeOverride : saved.wasPlaying;
    } else if (resumeOverride !== undefined) {
      this.isPlaying = resumeOverride;
    }
    this.notify();
    return true;
  }

  public setUserCameraOverride(active: boolean): void {
    if (this.cameraOverride === active) return;
    this.cameraOverride = active;
    this.notify();
  }

  public setUserOverride(patch: Partial<UserOverrides>): void {
    const next: UserOverrides = { ...this.userOverrides, ...patch };
    if (patch.room_build_stage !== undefined) {
      const levels = levelsForBuildStage(patch.room_build_stage);
      next.home_level_basement = levels.home_level_basement;
      next.home_level_ground = levels.home_level_ground;
      next.home_level_second = levels.home_level_second;
    }
    this.userOverrides = next;
    this.notify();
  }

  public clearUserOverrides(): void {
    this.userOverrides = {};
    this.cameraOverride = false;
    this.notify();
  }

  public enterSandbox(): void {
    this.activeDetour = null;
    this.detourStack = [];
    this.isPlaying = false;
    this.isEnded = false;
    this.isSandbox = true;
    this.cameraOverride = true;
    this.notify();
  }

  public exitSandbox(): void {
    this.isSandbox = false;
    this.cameraOverride = false;
    this.notify();
  }

  public tick(dtS: number, audioClockS?: number | null): void {
    if (!this.isPlaying) return;

    if (this.activeDetour) {
      if (typeof audioClockS === 'number' && Number.isFinite(audioClockS) && audioClockS >= 0) {
        this.detourTimeS = Math.min(this.activeDetour.durationS, audioClockS);
      } else {
        this.detourTimeS = Math.min(this.activeDetour.durationS, this.detourTimeS + dtS);
      }

      if (this.detourTimeS >= this.activeDetour.durationS - 0.02) {
        this.detourPostEndElapsedS += dtS;
        if (this.detourPostEndElapsedS >= this.detourAutoReturnDelayS) {
          this.returnFromDetour();
          return;
        }
      }
      this.notify(true);
      return;
    }

    const before = evaluateMainTimeline(this.timeline, this.mainTimeS);
    if (
      typeof audioClockS === 'number' &&
      Number.isFinite(audioClockS) &&
      audioClockS >= 0 &&
      before.activeBeat &&
      this.mainTimeS >= before.activeBeat.startS
    ) {
      const synced = before.activeBeat.startS + audioClockS;
      if (synced >= this.mainTimeS && synced <= before.activeBeat.endS + 0.05) {
        this.mainTimeS = Math.min(this.timeline.totalDurationS, synced);
      } else {
        this.mainTimeS = Math.min(this.timeline.totalDurationS, this.mainTimeS + dtS);
      }
    } else {
      this.mainTimeS = Math.min(this.timeline.totalDurationS, this.mainTimeS + dtS);
    }

    if (this.mainTimeS >= this.timeline.totalDurationS - 0.01) {
      this.mainTimeS = this.timeline.totalDurationS;
      this.isPlaying = false;
      this.isEnded = true;
    }

    this.notify(true);
  }

  private computeSnapshot(emitEvents = false): DirectorSnapshot {
    const mainEval = evaluateMainTimeline(this.timeline, this.mainTimeS);

    let camera = mainEval.camera;
    let sceneState = mainEval.sceneState;
    let activeClipId = mainEval.activeBeat?.id ?? null;
    let activeClipLocalTimeS = mainEval.localTimeS;
    let activeClipAudioUrl = mainEval.activeBeat?.audioUrl ?? null;
    let activeSpeaker: SpeakerId = mainEval.activeBeat?.speaker ?? 'narrator';
    let captionText = mainEval.activeBeat?.text ?? '';
    let wordTimings = mainEval.activeBeat?.wordTimings ?? [];
    let activeWordIndex = mainEval.activeWordIndex;
    let rmsLevel = this.isPlaying ? mainEval.rmsLevel : 0;
    let rmsBars = this.isPlaying ? mainEval.rmsBars : new Array(16).fill(0.06);
    let firedTriggerWords = mainEval.firedWords;
    let eventsToEmit: WordTriggerEvent[] = [];

    if (this.activeDetour) {
      const d = this.activeDetour;
      const dLocal = clamp(this.detourTimeS, 0, d.durationS);
      const introBlend = clamp(dLocal / 0.85, 0, 1);
      camera = interpolateCamera(mainEval.camera, d.camera, introBlend);
      const baseDetourState = interpolateSceneState(mainEval.sceneState, d.sceneState, introBlend);
      const trig = evaluateWordTriggers(baseDetourState, d.wordTriggers, d.wordTimings, dLocal);

      sceneState = trig.state;
      activeClipId = d.id;
      activeClipLocalTimeS = dLocal;
      activeClipAudioUrl = d.audioUrl;
      activeSpeaker = d.speaker;
      captionText = d.text;
      wordTimings = d.wordTimings;
      activeWordIndex = findActiveWordIndex(d.wordTimings, dLocal);
      const rms = sampleRmsBars(d.rmsEnvelope, dLocal, d.rmsFps);
      rmsLevel = this.isPlaying ? rms.level : 0;
      rmsBars = this.isPlaying ? rms.bars : new Array(16).fill(0.06);
      firedTriggerWords = trig.firedWords;
      eventsToEmit = trig.triggered.map((t) => ({
        clipId: d.id,
        word: t.word,
        triggerTimeS: t.start,
        action: t.action,
      }));
    } else if (mainEval.activeBeat) {
      const clipId = mainEval.activeBeat.id;
      eventsToEmit = mainEval.triggeredEvents.map((t) => ({
        clipId,
        word: t.word,
        triggerTimeS: t.start,
        action: t.action,
      }));
    }

    if (emitEvents && eventsToEmit.length > 0) {
      for (const evt of eventsToEmit) {
        const key = `${evt.clipId}:${evt.word}:${evt.triggerTimeS.toFixed(2)}`;
        if (!this.emittedTriggerKeys.has(key)) {
          this.emittedTriggerKeys.add(key);
          for (const listener of this.wordTriggerListeners) {
            listener(evt);
          }
        }
      }
    }

    const effectiveSceneState: SceneState = {
      ...sceneState,
      mode: (this.userOverrides.mode ?? sceneState.mode) as SceneMode,
      explode: this.userOverrides.explode ?? sceneState.explode,
      cutaway: this.userOverrides.cutaway ?? sceneState.cutaway,
      print_progress: this.userOverrides.print_progress ?? sceneState.print_progress,
      chemistry: (this.userOverrides.chemistry ?? sceneState.chemistry) as ChemistryId,
      hotswap_lift: this.userOverrides.hotswap_lift ?? sceneState.hotswap_lift,
      patio_area_m2: this.userOverrides.patio_area_m2 ?? sceneState.patio_area_m2,
      home_level_second: this.userOverrides.home_level_second ?? sceneState.home_level_second,
      home_level_ground: this.userOverrides.home_level_ground ?? sceneState.home_level_ground,
      home_level_basement: this.userOverrides.home_level_basement ?? sceneState.home_level_basement,
      room_build_stage: (this.userOverrides.room_build_stage ?? sceneState.room_build_stage) as RoomBuildStage,
      home_peel: this.userOverrides.home_peel ?? sceneState.home_peel,
      home_swap_offset: this.userOverrides.home_swap_offset ?? sceneState.home_swap_offset,
      solar_pv_kw: this.userOverrides.solar_pv_kw ?? sceneState.solar_pv_kw,
      ground_pv_kw: this.userOverrides.ground_pv_kw ?? sceneState.ground_pv_kw,
      wind_turbine_kw: this.userOverrides.wind_turbine_kw ?? sceneState.wind_turbine_kw,
      carbon_temp_c: this.userOverrides.carbon_temp_c ?? sceneState.carbon_temp_c,
      thermal_core_mode: (this.userOverrides.thermal_core_mode ?? sceneState.thermal_core_mode) as ThermalCoreMode,
      pellet_burner_active: this.userOverrides.pellet_burner_active ?? sceneState.pellet_burner_active,
      season_mode: (this.userOverrides.season_mode ?? sceneState.season_mode) as SeasonHvacMode,
      diverter_mode: (this.userOverrides.diverter_mode ?? sceneState.diverter_mode) as DiverterMode,
      factory_charge_progress: this.userOverrides.factory_charge_progress ?? sceneState.factory_charge_progress,
      logistics_focus: (this.userOverrides.logistics_focus ?? sceneState.logistics_focus) as LogisticsFocusMode,
      plug_explode: this.userOverrides.plug_explode ?? sceneState.plug_explode,
      show_outlet_power: this.userOverrides.show_outlet_power ?? sceneState.show_outlet_power,
      dhw_demand_active: this.userOverrides.dhw_demand_active ?? sceneState.dhw_demand_active,
      thermal_room_xray: this.userOverrides.thermal_room_xray ?? sceneState.thermal_room_xray,
    };

    const activeHotspots = this.activeDetour ? [] : mainEval.activeAct?.hotspots ?? [];

    return {
      isPlaying: this.isPlaying,
      isEnded: this.isEnded,
      isSandbox: this.isSandbox,
      mainTimeS: this.mainTimeS,
      totalDurationS: this.timeline.totalDurationS,
      progress: this.timeline.totalDurationS > 0 ? this.mainTimeS / this.timeline.totalDurationS : 0,
      activeAct: mainEval.activeAct,
      activeBeat: mainEval.activeBeat,
      activeDetour: this.activeDetour,
      detourTimeS: this.detourTimeS,
      detourProgress:
        this.activeDetour && this.activeDetour.durationS > 0
          ? clamp(this.detourTimeS / this.activeDetour.durationS, 0, 1)
          : 0,
      detourStackDepth: this.detourStack.length,
      activeClipId,
      activeClipLocalTimeS,
      activeClipAudioUrl,
      activeSpeaker,
      captionText,
      wordTimings,
      activeWordIndex,
      rmsLevel,
      rmsBars,
      camera,
      sceneState,
      effectiveSceneState,
      cameraOverride: this.cameraOverride,
      userOverrides: { ...this.userOverrides },
      activeHotspots,
      firedTriggerWords,
    };
  }

  private notify(emitEvents = false): void {
    this.cachedSnapshot = this.computeSnapshot(emitEvents);
    for (const listener of this.listeners) {
      listener(this.cachedSnapshot);
    }
  }
}
