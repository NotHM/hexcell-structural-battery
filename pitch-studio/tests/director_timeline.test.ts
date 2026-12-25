import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, test } from 'bun:test';
import {
  buildTimeline,
  cubicEaseInOut,
  DirectorController,
  interpolateCamera,
  interpolateSceneState,
  DEFAULT_SCENE_STATE,
  levelsForBuildStage,
  normalizePatch,
} from '../src/engine/DirectorTimeline';
import { FALLBACK_STORY_SCRIPT } from '../src/data/fallbackData';
import type { AudioManifest, StoryScript } from '../src/types/pitch';

function loadRealV4ScriptOrFallback(): StoryScript {
  const realPath = path.resolve(import.meta.dir, '../../config/story_script.json');
  if (fs.existsSync(realPath)) {
    const parsed = JSON.parse(fs.readFileSync(realPath, 'utf-8')) as StoryScript;
    if (parsed.version?.startsWith('4.')) return parsed;
  }
  return FALLBACK_STORY_SCRIPT;
}

function loadRealManifestIfV4(script: StoryScript): AudioManifest | null {
  if (!script.version?.startsWith('4.')) return null;
  const realPath = path.resolve(import.meta.dir, '../public/audio/audio_manifest.json');
  if (fs.existsSync(realPath)) {
    const manifest = JSON.parse(fs.readFileSync(realPath, 'utf-8')) as AudioManifest;
    const hasAct1 = Boolean(manifest.clips?.['a1_b1']);
    const matchesOrder = manifest.acts?.[0]?.id === 'act1_stop_printing_homes';
    if (hasAct1 && matchesOrder) return manifest;
  }
  return null;
}

const V4_ACT_IDS = [
  'act1_stop_printing_homes',
  'act2_factory_stack_charge',
  'act3_universal_logistics',
  'act4_four_types_plug',
  'act5_modular_rooms',
  'act6_hardened_pitch',
] as const;

const V4_DETOUR_IDS = [
  'detour_factory_vs_3dcp',
  'detour_universal_logistics',
  'detour_four_block_types',
  'detour_outlet_wiring',
  'detour_thermal_room',
  'detour_shark_phd_audit',
] as const;

describe('DirectorTimeline (HexCell V4 Reordered 6-Act Flow)', () => {
  test('cubicEaseInOut and interpolateCamera satisfy smooth boundary invariants', () => {
    expect(cubicEaseInOut(0)).toBe(0);
    expect(cubicEaseInOut(0.5)).toBeCloseTo(0.5, 6);
    expect(cubicEaseInOut(1)).toBe(1);
    const a = { pos: [0, 0, 0] as [number, number, number], target: [0, 0, 0] as [number, number, number], fov: 30 };
    const b = { pos: [2, 4, 6] as [number, number, number], target: [1, 1, 1] as [number, number, number], fov: 50 };
    const mid = interpolateCamera(a, b, 0.5);
    expect(mid.pos).toEqual([1, 2, 3]);
    expect(mid.fov).toBeCloseTo(40, 5);
  });

  test('compiles V4 6 acts in exact reordered sequence with 6 V4 detours', () => {
    const script = loadRealV4ScriptOrFallback();
    const manifest = loadRealManifestIfV4(script);
    const compiled = buildTimeline(script, manifest);

    expect(compiled.acts.map((a) => a.id)).toEqual([...V4_ACT_IDS]);
    expect(compiled.detourList.length).toBe(6);
    for (const id of V4_DETOUR_IDS) {
      expect(compiled.detours[id]).toBeDefined();
    }

    const modes = new Set(compiled.beats.map((b) => b.sceneState.mode));
    expect(modes.has('factory_line')).toBe(true);
    expect(modes.has('universal_logistics')).toBe(true);
    expect(modes.has('block_catalog_plug')).toBe(true);
    expect(modes.has('basement_thermal_hvac')).toBe(true);
    expect(modes.has('lego_home_3level')).toBe(true);

    for (let i = 1; i < compiled.acts.length; i++) {
      expect(compiled.acts[i].startS).toBeGreaterThanOrEqual(compiled.acts[i - 1].endS);
    }
  });

  test('V4 fallback script contains zero forbidden V3 claims or stale floor labels', () => {
    const raw = JSON.stringify(FALLBACK_STORY_SCRIPT);
    expect(raw).not.toContain('First Floor');
    expect(raw).not.toContain('Level -1');
    expect(raw).not.toContain('Level 0');
    expect(raw).not.toContain('Level +1');
    expect(raw).not.toContain('8.4 kW');
    expect(raw).not.toContain('98 W');
    expect(raw).not.toContain('under 100 watts');
    expect(raw).toContain('Ground Floor');
    expect(raw).toContain('Second Floor');
    expect(raw).toContain('Basement');
  });

  test('levelsForBuildStage toggles Basement -> Ground Floor -> Second Floor cleanly', () => {
    expect(levelsForBuildStage('basement')).toEqual({
      home_level_basement: true,
      home_level_ground: false,
      home_level_second: false,
    });
    expect(levelsForBuildStage('ground')).toEqual({
      home_level_basement: true,
      home_level_ground: true,
      home_level_second: false,
    });
    expect(levelsForBuildStage('second')).toEqual({
      home_level_basement: true,
      home_level_ground: true,
      home_level_second: true,
    });
    expect(levelsForBuildStage('all')).toEqual({
      home_level_basement: true,
      home_level_ground: true,
      home_level_second: true,
    });
  });

  test('DirectorController supports factory_line, universal_logistics, room_build_stage & thermal_core_mode overrides', () => {
    const ctrl = new DirectorController(FALLBACK_STORY_SCRIPT, null);
    ctrl.setUserOverride({
      mode: 'universal_logistics',
      logistics_focus: 'rail',
      factory_charge_progress: 0.92,
      room_build_stage: 'ground',
      thermal_core_mode: 'mgo_brick',
      carbon_temp_c: 750,
      solar_pv_kw: 4.0,
      ground_pv_kw: 4.4,
    });
    const snap = ctrl.getSnapshot();
    expect(snap.effectiveSceneState.mode).toBe('universal_logistics');
    expect(snap.effectiveSceneState.logistics_focus).toBe('rail');
    expect(snap.effectiveSceneState.factory_charge_progress).toBeCloseTo(0.92, 4);
    expect(snap.effectiveSceneState.room_build_stage).toBe('ground');
    expect(snap.effectiveSceneState.home_level_basement).toBe(true);
    expect(snap.effectiveSceneState.home_level_ground).toBe(true);
    expect(snap.effectiveSceneState.home_level_second).toBe(false);
    expect(snap.effectiveSceneState.thermal_core_mode).toBe('mgo_brick');
    expect(snap.effectiveSceneState.solar_pv_kw).toBe(4.0);
    expect(snap.effectiveSceneState.ground_pv_kw).toBe(4.4);
  });

  test('detour stack saves and restores main timeline state cleanly', () => {
    const ctrl = new DirectorController(FALLBACK_STORY_SCRIPT, null);
    const act3 = ctrl.getTimeline().acts[2];
    expect(act3.id).toBe('act3_universal_logistics');
    ctrl.seekToAct(act3.id, true);
    expect(ctrl.getSnapshot().effectiveSceneState.mode).toBe('universal_logistics');

    expect(ctrl.enterDetour('detour_shark_phd_audit')).toBe(true);
    expect(ctrl.getSnapshot().activeDetour?.id).toBe('detour_shark_phd_audit');
    expect(ctrl.returnFromDetour()).toBe(true);
    expect(ctrl.getSnapshot().activeAct?.id).toBe('act3_universal_logistics');
    expect(ctrl.getSnapshot().isPlaying).toBe(true);
  });

  test('normalizePatch & interpolateSceneState handle V4 fields accurately', () => {
    const p = normalizePatch({
      mode: 'factory_line',
      factoryChargeProgress: 0.77,
      logisticsFocus: 'pickup',
      roomBuildStage: 'basement',
      thermalCoreMode: 'mgo_brick',
    });
    expect(p.mode).toBe('factory_line');
    expect(p.factory_charge_progress).toBeCloseTo(0.77, 5);
    expect(p.logistics_focus).toBe('pickup');
    expect(p.room_build_stage).toBe('basement');
    expect(p.home_level_ground).toBe(false);
    expect(p.home_level_second).toBe(false);

    const a = { ...DEFAULT_SCENE_STATE, factory_charge_progress: 0.2 };
    const b = { ...DEFAULT_SCENE_STATE, factory_charge_progress: 1.0 };
    expect(interpolateSceneState(a, b, 0.5).factory_charge_progress).toBeCloseTo(0.6, 5);
  });
});
