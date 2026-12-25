import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, test } from 'bun:test';
import {
  computeHomeSystemMetrics,
  computeScaleMetrics,
  computeShelterSkuAMetrics,
  computeThermalRoomMetrics,
} from '../src/engine/ScaleCalculator';
import { FALLBACK_TILE_METRICS, FALLBACK_TOOLPATH } from '../src/data/fallbackData';
import { compileToolpath, sampleToolpath } from '../src/scene/HexGeometryUtils';
import type { TileMetrics } from '../src/types/pitch';

function loadV4Metrics(): TileMetrics {
  const realPath = path.resolve(import.meta.dir, '../../config/tile_metrics.json');
  if (fs.existsSync(realPath)) {
    const parsed = JSON.parse(fs.readFileSync(realPath, 'utf-8')) as TileMetrics;
    if (parsed.factory_manufacturing && parsed.universal_logistics) return parsed;
  }
  return FALLBACK_TILE_METRICS;
}

describe('ScaleCalculator & V4 Honest Physics', () => {
  test('SKU A Tactical / Telecom Shelter fits 1 semi / 1 40-ft ISO HC rail at 19.12 t / 31 pallets', () => {
    const metrics = loadV4Metrics();
    const shelter = computeShelterSkuAMetrics(
      { cartridgeCount: 14, chemistry: 'hybrid_lfp' },
      metrics,
    );

    expect(shelter.totalMassNetT).toBeCloseTo(18.44, 1);
    expect(shelter.totalMassGrossT).toBeCloseTo(19.12, 1);
    expect(shelter.totalPallets).toBe(31);
    expect(shelter.semi53ftCount).toBe(1);
    expect(shelter.iso40HcRailCount).toBe(1);
    expect(shelter.maxPalletGrossKg).toBeLessThanOrEqual(712);
    expect(shelter.halfTonPickupRelayOk).toBe(true);
    expect(shelter.totalCartridgeKwhE).toBeCloseTo(21.0, 1);
    expect(shelter.peakVoltageV).toBeLessThan(60.0);
    expect(shelter.swapCostUsd).toBeLessThanOrEqual(150);
  });

  test('3-Level Outpost (SKU A+B) ships cleanly on 2 semis at 38.85 t gross / 60 pallets w/ honest 4.0 kW PV', () => {
    const metrics = loadV4Metrics();
    const outpost = computeHomeSystemMetrics(
      {
        solarPvKw: 4.0,
        groundPvKw: 0,
        windTurbineKw: 0.75,
        carbonTempC: 1200,
        thermalCoreMode: 'n2_graphite',
        pelletBackupActive: true,
        seasonMode: 'winter_heat',
        diverterMode: 'heat_floor',
        chemistry: 'hybrid_lfp',
      },
      metrics,
    );

    expect(outpost.totalHomeMassNetT).toBeCloseTo(37.53, 1);
    expect(outpost.totalHomeMassTonnes).toBeCloseTo(38.85, 1);
    expect(outpost.palletsPerHome).toBe(60);
    expect(outpost.semiLoadsForHome).toBe(2);
    expect(outpost.solarPvKw).toBeLessThanOrEqual(4.0);
    expect(outpost.flueZMaxMm).toBeGreaterThanOrEqual(6300);
    expect(outpost.boreholeDepthM).toBeGreaterThanOrEqual(60);
    expect(outpost.ptTieRodsCount).toBe(12);
    expect(outpost.ptClampingKn).toBeGreaterThanOrEqual(900);
    expect(outpost.carbonCoreKwhTh).toBeGreaterThan(1100);
  });

  test('honest two-stage thermal standby reports BOTH 909 W vault (568 W MgO) AND 77 W habitable leak', () => {
    const metrics = loadV4Metrics();

    const n2Summer = computeThermalRoomMetrics(
      {
        carbonTempC: 1200,
        thermalCoreMode: 'n2_graphite',
        seasonMode: 'summer_cool',
        dhwDemandActive: true,
        pelletBackupActive: false,
      },
      metrics,
    );
    expect(n2Summer.vaultStandbyLossW).toBeCloseTo(909, -1);
    expect(n2Summer.vaultSelfDischargePctPerDay).toBeCloseTo(1.84, 1);
    expect(n2Summer.habitableZoneHeatLeakW).toBeCloseTo(77.0, 0);
    expect(n2Summer.summerDamperLeakageW).toBeGreaterThan(0);
    expect(n2Summer.dhwSetpointF).toBe(140);
    expect(n2Summer.winterFloorDamperOpen).toBe(false);
    expect(n2Summer.floorHeatOutputKw).toBe(0);

    const mgoSummer = computeThermalRoomMetrics(
      {
        carbonTempC: 750,
        thermalCoreMode: 'mgo_brick',
        seasonMode: 'summer_cool',
        dhwDemandActive: true,
        pelletBackupActive: false,
      },
      metrics,
    );
    expect(mgoSummer.vaultStandbyLossW).toBeCloseTo(568, -1);
    expect(mgoSummer.vaultSelfDischargePctPerDay).toBeCloseTo(1.15, 1);
    expect(mgoSummer.habitableZoneHeatLeakW).toBeCloseTo(77.0, 0);
  });

  test('honest active-volume Wh/L never inflates Ni-Fe paver above 2.3 Wh', () => {
    const metrics = loadV4Metrics();
    const res = computeScaleMetrics(
      { areaM2: 100, thicknessMm: 60, chemistry: 'chalmers_nife' },
      metrics,
    );
    expect(res.whPerTile).toBeCloseTo(2.29, 1);
    expect(res.whPerLiterActive).toBeCloseTo(1.25, 2);
    expect(res.whPerLiterGross).toBeLessThan(res.whPerLiterActive);
    expect(res.stringVoltageV).toBeLessThan(60.0);
  });

  test('factory_manufacturing and universal_logistics fallback metrics match V4 remediation spec', () => {
    expect(FALLBACK_TILE_METRICS.factory_manufacturing?.blocks_per_hr).toBe(240);
    expect(FALLBACK_TILE_METRICS.factory_manufacturing?.takt_time_s).toBe(15.0);
    expect(FALLBACK_TILE_METRICS.factory_manufacturing?.conversion_cost_usd_per_block).toBeCloseTo(2.02, 2);
    expect(FALLBACK_TILE_METRICS.universal_logistics?.max_pallet_gross_kg).toBeLessThanOrEqual(712);
    expect(FALLBACK_TILE_METRICS.home_3level?.level_names).toEqual([
      'Basement',
      'Ground Floor',
      'Second Floor',
    ]);
  });

  test('compiles and samples R&D 3DCP toolpath cleanly', () => {
    const compiled = compileToolpath(FALLBACK_TOOLPATH);
    expect(compiled.segments.length).toBeGreaterThan(10);
    const s0 = sampleToolpath(compiled, 0.05);
    const s1 = sampleToolpath(compiled, 1.0);
    expect(s1.revealYM).toBeGreaterThanOrEqual(s0.revealYM);
  });
});
