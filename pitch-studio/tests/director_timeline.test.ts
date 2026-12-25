import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, test } from 'bun:test';
import {
  buildTimeline,
  cubicEaseInOut,
  DirectorController,
  evaluateMainTimeline,
  interpolateCamera,
  interpolateSceneState,
  DEFAULT_SCENE_STATE,
  normalizePatch,
  type WordTriggerEvent,
} from '../src/engine/DirectorTimeline';
import { FALLBACK_STORY_SCRIPT } from '../src/data/fallbackData';
import type { AudioManifest, StoryScript } from '../src/types/pitch';

function loadRealScriptOrFallback(): StoryScript {
  const realPath = path.resolve(import.meta.dir, '../../config/story_script.json');
  if (fs.existsSync(realPath)) {
    return JSON.parse(fs.readFileSync(realPath, 'utf-8')) as StoryScript;
  }
  return FALLBACK_STORY_SCRIPT;
}

function loadRealManifestOrNull(): AudioManifest | null {
  const realPath = path.resolve(import.meta.dir, '../public/audio/audio_manifest.json');
  if (fs.existsSync(realPath)) {
    return JSON.parse(fs.readFileSync(realPath, 'utf-8')) as AudioManifest;
  }
  return null;
}

const V3_DETOUR_IDS = [
  'detour_four_block_types',
  'detour_outlet_wiring',
  'detour_why_not_gantry',
  'detour_carbon_thermal',
  'detour_pellet_hvac',
  'detour_hotswap',
  'detour_chemistry',
] as const;

const V3_CALC_IDS = ['calc_home_winter', 'calc_dhw_summer', 'calc_patio'] as const;

describe('DirectorTimeline (V3 4-Type Block Catalog & Thermal Room)', () => {
  test('cubicEaseInOut satisfies smooth boundary & midpoint invariants', () => {
    expect(cubicEaseInOut(0)).toBe(0);
    expect(cubicEaseInOut(0.5)).toBeCloseTo(0.5, 6);
    expect(cubicEaseInOut(1)).toBe(1);
    expect(cubicEaseInOut(-0.4)).toBe(0);
    expect(cubicEaseInOut(1.6)).toBe(1);
    expect(cubicEaseInOut(0.25)).toBeLessThan(0.25);
    expect(cubicEaseInOut(0.75)).toBeGreaterThan(0.75);
  });

  test('interpolateCamera blends position, target, and fov smoothly', () => {
    const a = { pos: [0, 0, 0] as [number, number, number], target: [0, 0, 0] as [number, number, number], fov: 30 };
    const b = { pos: [2, 4, 6] as [number, number, number], target: [1, 1, 1] as [number, number, number], fov: 50 };
    const mid = interpolateCamera(a, b, 0.5);
    expect(mid.pos).toEqual([1, 2, 3]);
    expect(mid.target).toEqual([0.5, 0.5, 0.5]);
    expect(mid.fov).toBeCloseTo(40, 5);
  });

  test('compiles V3 6-act fallback script with block_catalog_plug, 7 detours & 3 calculator insights', () => {
    const compiled = buildTimeline(FALLBACK_STORY_SCRIPT, null);
    expect(compiled.acts.length).toBe(6);
    expect(compiled.detourList.length).toBe(7);

    for (const id of V3_DETOUR_IDS) {
      expect(compiled.detours[id]).toBeDefined();
      expect(compiled.detours[id].speaker).toBe('engineer');
    }
    for (const id of V3_CALC_IDS) {
      expect(compiled.detours[id]).toBeDefined();
      expect(compiled.detours[id].isReaction).toBe(true);
    }

    // Verify all V3 scene modes appear across the 6 acts
    const modes = new Set(compiled.beats.map((b) => b.sceneState.mode));
    expect(modes.has('shipping_pallet')).toBe(true);
    expect(modes.has('block_catalog_plug')).toBe(true);
    expect(modes.has('lego_home_3level')).toBe(true);
    expect(modes.has('basement_thermal_hvac')).toBe(true);
  });

  test('compiles active story_script.json with strictly monotonic 6-act schedule', () => {
    const script = loadRealScriptOrFallback();
    const manifest = loadRealManifestOrNull();
    const compiled = buildTimeline(script, manifest);

    expect(compiled.acts.length).toBe(6);
    expect(compiled.totalDurationS).toBeGreaterThan(10);
    expect(compiled.detourList.length).toBeGreaterThanOrEqual(6);

    if (script.version?.startsWith('3.')) {
      expect(compiled.detourList.length).toBe(7);
      for (const id of V3_DETOUR_IDS) {
        expect(compiled.detours[id]).toBeDefined();
      }
      for (const id of V3_CALC_IDS) {
        expect(compiled.detours[id]).toBeDefined();
      }
      const modes = new Set(compiled.beats.map((b) => b.sceneState.mode));
      expect(modes.has('block_catalog_plug')).toBe(true);
    }

    for (let i = 1; i < compiled.acts.length; i++) {
      expect(compiled.acts[i].startS).toBeGreaterThanOrEqual(compiled.acts[i - 1].endS);
    }
  });

  test('fires word-trigger events in real time when crossing trigger words', () => {
    const script = loadRealScriptOrFallback();
    const manifest = loadRealManifestOrNull();
    const ctrl = new DirectorController(script, manifest);
    const fired: WordTriggerEvent[] = [];
    ctrl.onWordTrigger((evt) => fired.push(evt));

    ctrl.play();
    const firstTriggeredBeat =
      ctrl.getTimeline().beats.find((b) => b.wordTriggers.length > 0) ?? ctrl.getTimeline().beats[0];
    ctrl.seek(firstTriggeredBeat.startS);
    ctrl.play();

    const steps = Math.ceil((firstTriggeredBeat.durationS + 0.5) / 0.1);
    for (let i = 0; i < steps; i++) {
      ctrl.tick(0.1);
    }

    expect(fired.length).toBeGreaterThan(0);
    expect(fired[0].clipId).toBe(firstTriggeredBeat.id);
  });

  test('detour stack saves (act, time, playState) and restores cleanly on return', () => {
    const script = loadRealScriptOrFallback();
    const manifest = loadRealManifestOrNull();
    const ctrl = new DirectorController(script, manifest);

    const act2 = ctrl.getTimeline().acts[1];
    const resumeTargetS = act2.startS + 1.25;
    ctrl.seek(resumeTargetS);
    ctrl.play();

    expect(ctrl.getSnapshot().activeAct?.id).toBe(act2.id);
    const targetDetourId = ctrl.getTimeline().detourList[0]?.id ?? 'detour_chemistry';
    expect(ctrl.enterDetour(targetDetourId)).toBe(true);

    const inDetour = ctrl.getSnapshot();
    expect(inDetour.activeDetour?.id).toBe(targetDetourId);
    expect(inDetour.activeSpeaker).toBe('engineer');
    expect(inDetour.detourStackDepth).toBe(1);

    ctrl.tick(1.5);
    expect(ctrl.getSnapshot().detourTimeS).toBeCloseTo(1.5, 2);

    expect(ctrl.returnFromDetour()).toBe(true);
    const afterReturn = ctrl.getSnapshot();
    expect(afterReturn.activeDetour).toBeNull();
    expect(afterReturn.detourStackDepth).toBe(0);
    expect(afterReturn.activeAct?.id).toBe(act2.id);
    expect(afterReturn.mainTimeS).toBeCloseTo(resumeTargetS, 3);
    expect(afterReturn.isPlaying).toBe(true);
  });

  test('supports V3 block_catalog_plug, plug_explode, show_outlet_power, dhw_demand_active, and thermal_room_xray overrides', () => {
    const ctrl = new DirectorController(FALLBACK_STORY_SCRIPT, null);

    ctrl.setUserCameraOverride(true);
    expect(ctrl.getSnapshot().cameraOverride).toBe(true);

    ctrl.setUserOverride({
      mode: 'block_catalog_plug',
      plug_explode: 0.75,
      show_outlet_power: false,
      home_level_second: false,
      home_level_first: true,
      home_level_basement: true,
      home_peel: 0.65,
      home_swap_offset: 1.0,
      solar_pv_kw: 12.0,
      wind_turbine_kw: 4.2,
      carbon_temp_c: 1350,
      pellet_burner_active: false,
      season_mode: 'summer_cool',
      diverter_mode: 'cool_floor_blocks',
      dhw_demand_active: true,
      thermal_room_xray: true,
      chemistry: 'mit_ec3',
    });

    const snap = ctrl.getSnapshot();
    expect(snap.effectiveSceneState.mode).toBe('block_catalog_plug');
    expect(snap.effectiveSceneState.plug_explode).toBeCloseTo(0.75, 5);
    expect(snap.effectiveSceneState.show_outlet_power).toBe(false);
    expect(snap.effectiveSceneState.dhw_demand_active).toBe(true);
    expect(snap.effectiveSceneState.thermal_room_xray).toBe(true);
    expect(snap.effectiveSceneState.home_level_second).toBe(false);
    expect(snap.effectiveSceneState.home_level_first).toBe(true);
    expect(snap.effectiveSceneState.home_level_basement).toBe(true);
    expect(snap.effectiveSceneState.home_peel).toBeCloseTo(0.65, 5);
    expect(snap.effectiveSceneState.home_swap_offset).toBeCloseTo(1.0, 5);
    expect(snap.effectiveSceneState.solar_pv_kw).toBeCloseTo(12.0, 5);
    expect(snap.effectiveSceneState.wind_turbine_kw).toBeCloseTo(4.2, 5);
    expect(snap.effectiveSceneState.carbon_temp_c).toBe(1350);
    expect(snap.effectiveSceneState.pellet_burner_active).toBe(false);
    expect(snap.effectiveSceneState.season_mode).toBe('summer_cool');
    expect(snap.effectiveSceneState.diverter_mode).toBe('cool_floor_blocks');
    expect(snap.effectiveSceneState.chemistry).toBe('mit_ec3');

    ctrl.clearUserOverrides();
    expect(ctrl.getSnapshot().cameraOverride).toBe(false);
    expect(Object.keys(ctrl.getSnapshot().userOverrides).length).toBe(0);
  });

  test('normalizePatch & interpolateSceneState handle V3 plug_explode, dhw_demand_active & thermal_room_xray cleanly', () => {
    const normalized = normalizePatch({
      mode: 'block_catalog_plug',
      plugExplode: 0.85,
      outlet_power: true,
      dhw_active: true,
      partition_xray: true,
      swap_offset: 0.9,
      thermal_temp_c: 1150,
      pellet_active: true,
      hvac_mode: 'summer',
      airflow_diverter: 'cool_blocks',
      show_upper: false,
      level_peel: 0.5,
    });
    expect(normalized.mode).toBe('block_catalog_plug');
    expect(normalized.plug_explode).toBeCloseTo(0.85, 5);
    expect(normalized.show_outlet_power).toBe(true);
    expect(normalized.dhw_demand_active).toBe(true);
    expect(normalized.thermal_room_xray).toBe(true);
    expect(normalized.home_swap_offset).toBe(0.9);
    expect(normalized.carbon_temp_c).toBe(1150);
    expect(normalized.pellet_burner_active).toBe(true);
    expect(normalized.season_mode).toBe('summer_cool');
    expect(normalized.diverter_mode).toBe('cool_floor_blocks');
    expect(normalized.home_level_second).toBe(false);
    expect(normalized.home_peel).toBe(0.5);

    const a = { ...DEFAULT_SCENE_STATE, plug_explode: 1.0, dhw_demand_active: false, thermal_room_xray: false };
    const b = { ...DEFAULT_SCENE_STATE, plug_explode: 0.0, dhw_demand_active: true, thermal_room_xray: true };
    const mid = interpolateSceneState(a, b, 0.5);
    expect(mid.plug_explode).toBeCloseTo(0.5, 5);
    expect(mid.dhw_demand_active).toBe(true);
    expect(mid.thermal_room_xray).toBe(true);
  });

  test('evaluateMainTimeline interpolates print_progress continuously in Act 3', () => {
    const script = loadRealScriptOrFallback();
    const compiled = buildTimeline(script, null);
    const act3 = compiled.acts.find((a) => a.id === 'act3_printing') ?? compiled.acts[2];
    expect(act3).toBeDefined();
    if (!act3) return;

    const firstPrintBeat = compiled.beats.find(
      (b) => b.actId === act3.id && b.sceneState.mode === 'printing_3dcp',
    );
    expect(firstPrintBeat).toBeDefined();
    if (!firstPrintBeat) return;

    const early = evaluateMainTimeline(compiled, firstPrintBeat.startS + 0.2);
    const late = evaluateMainTimeline(
      compiled,
      firstPrintBeat.startS + Math.max(0.5, firstPrintBeat.durationS * 0.8),
    );
    expect(early.sceneState.mode).toBe('printing_3dcp');
    expect(late.sceneState.print_progress).toBeGreaterThan(early.sceneState.print_progress);
  });

  test('seekToAct immediately switches scene mode at act boundaries (no stale prior act mode)', () => {
    const script = loadRealScriptOrFallback();
    const manifest = loadRealManifestOrNull();
    const ctrl = new DirectorController(script, manifest);

    const act2 = ctrl.getTimeline().acts[1];
    ctrl.seekToAct(act2.id, false);
    const snap2 = ctrl.getSnapshot();
    expect(snap2.activeAct?.id).toBe(act2.id);
    if (script.version?.startsWith('3.')) {
      expect(snap2.effectiveSceneState.mode).toBe('block_catalog_plug');
    }

    const act5 = ctrl.getTimeline().acts[4];
    ctrl.seekToAct(act5.id, false);
    const snap5 = ctrl.getSnapshot();
    expect(snap5.activeAct?.id).toBe(act5.id);
    expect(snap5.effectiveSceneState.mode).toBe('basement_thermal_hvac');
  });

  test('binds real audio_manifest.json clips, word_timings, and rms_envelope cleanly when present', () => {
    const script = loadRealScriptOrFallback();
    const manifest = loadRealManifestOrNull();
    if (!manifest) return;

    const compiled = buildTimeline(script, manifest);
    expect(compiled.beats.length).toBeGreaterThanOrEqual(12);
    expect(compiled.totalDurationS).toBeCloseTo(manifest.total_duration_s, 1);

    for (const beat of compiled.beats) {
      expect(beat.audioUrl).toBe(`./audio/clips/${beat.id}.m4a`);
      expect(beat.wordTimings.length).toBeGreaterThan(3);
      expect(beat.rmsEnvelope.length).toBeGreaterThan(10);
    }

    const expectedExtraIds = [
      ...(script.detours ?? []).map((d) => d.id),
      ...(script.calculator_reactions ?? []).map((r) => r.id),
    ];
    for (const detourId of expectedExtraIds) {
      const d = compiled.detours[detourId];
      expect(d).toBeDefined();
      expect(d.audioUrl).toBe(`./audio/clips/${detourId}.m4a`);
      expect(d.wordTimings.length).toBeGreaterThan(3);
      expect(d.rmsEnvelope.length).toBeGreaterThan(10);
    }
  });
});
