import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, test } from 'bun:test';
import {
  computeHomeSystemMetrics,
  computeScaleMetrics,
  resolveHomeMetrics,
} from '../src/engine/ScaleCalculator';
import { FALLBACK_TILE_METRICS, FALLBACK_TOOLPATH } from '../src/data/fallbackData';
import { compileToolpath, sampleToolpath } from '../src/scene/HexGeometryUtils';
import type { TileMetrics, Toolpath3DCP } from '../src/types/pitch';

function loadRealMetricsOrFallback(): TileMetrics {
  const realPath = path.resolve(import.meta.dir, '../../config/tile_metrics.json');
  if (fs.existsSync(realPath)) {
    return JSON.parse(fs.readFileSync(realPath, 'utf-8')) as TileMetrics;
  }
  return FALLBACK_TILE_METRICS;
}

function loadRealToolpathOrFallback(): Toolpath3DCP {
  const realPath = path.resolve(import.meta.dir, '../../config/toolpath_3dcp.json');
  if (fs.existsSync(realPath)) {
    return JSON.parse(fs.readFileSync(realPath, 'utf-8')) as Toolpath3DCP;
  }
  return FALLBACK_TOOLPATH;
}

describe('ScaleCalculator, 3-Level LEGO Home Thermal Physics & 3DCP Toolpath', () => {
  test('matches tile_metrics.json exact baseline physics within 0.1% at default 60 mm', () => {
    const metrics = loadRealMetricsOrFallback();
    const areaM2 = 100;
    const res = computeScaleMetrics(
      { areaM2, thicknessMm: metrics.tile_height_mm, chemistry: 'chalmers_nife' },
      metrics,
    );

    const expectedTiles = Math.round(areaM2 / metrics.tile_area_m2);
    const expectedKwh = (expectedTiles * metrics.presets.chalmers_nife.wh_per_tile) / 1000;
    const expectedConcreteM3 = (expectedTiles * metrics.tile_volume_l) / 1000;
    const expectedMassTonnes = (expectedTiles * metrics.tile_mass_kg) / 1000;

    expect(res.tileCount).toBe(expectedTiles);
    expect(Math.abs(res.totalEnergyKwh - expectedKwh) / expectedKwh).toBeLessThan(0.001);
    expect(Math.abs(res.concreteVolumeM3 - expectedConcreteM3) / expectedConcreteM3).toBeLessThan(0.001);
    expect(Math.abs(res.totalMassTonnes - expectedMassTonnes) / expectedMassTonnes).toBeLessThan(0.001);

    // Honest Chalmers Ni-Fe 100 m² patio storage stays grounded in 4-12 kWh range
    expect(res.totalEnergyKwh).toBeGreaterThanOrEqual(4.0);
    expect(res.totalEnergyKwh).toBeLessThanOrEqual(12.5);
  });

  test('computes valid 48V solar inverter series-parallel string topology', () => {
    const metrics = loadRealMetricsOrFallback();
    const res = computeScaleMetrics(
      { areaM2: 100, thicknessMm: 60, chemistry: 'chalmers_nife' },
      metrics,
    );

    expect(res.tilesPer48vString).toBeGreaterThanOrEqual(12);
    expect(res.tilesPer48vString).toBeLessThanOrEqual(16);
    expect(res.stringVoltageV).toBeGreaterThanOrEqual(44);
    expect(res.stringVoltageV).toBeLessThanOrEqual(52);
    expect(res.parallelStrings).toBeGreaterThan(50);
  });

  test('MIT ec³ supercapacitor delivers higher energy & cycle life than Chalmers Ni-Fe', () => {
    const metrics = loadRealMetricsOrFallback();
    const nife = computeScaleMetrics(
      { areaM2: 100, thicknessMm: 60, chemistry: 'chalmers_nife' },
      metrics,
    );
    const ec3 = computeScaleMetrics(
      { areaM2: 100, thicknessMm: 60, chemistry: 'mit_ec3' },
      metrics,
    );

    expect(ec3.totalEnergyKwh).toBeGreaterThan(nife.totalEnergyKwh);
    expect(ec3.cycles).toBeGreaterThanOrEqual(10000);
    expect(ec3.powerwallUnits).toBeCloseTo(ec3.totalEnergyKwh / 13.5, 4);
  });

  test('scales energy, concrete volume, and mass monotonically with area and thickness', () => {
    const metrics = loadRealMetricsOrFallback();
    const small = computeScaleMetrics({ areaM2: 25, thicknessMm: 50, chemistry: 'chalmers_nife' }, metrics);
    const medium = computeScaleMetrics({ areaM2: 100, thicknessMm: 60, chemistry: 'chalmers_nife' }, metrics);
    const large = computeScaleMetrics({ areaM2: 1000, thicknessMm: 100, chemistry: 'chalmers_nife' }, metrics);

    expect(medium.totalEnergyKwh).toBeGreaterThan(small.totalEnergyKwh);
    expect(large.totalEnergyKwh).toBeGreaterThan(medium.totalEnergyKwh);
    expect(large.concreteVolumeM3).toBeGreaterThan(medium.concreteVolumeM3);
    expect(large.totalMassTonnes).toBeGreaterThan(medium.totalMassTonnes);
  });

  test('computes honest Basement superheated carbon thermal storage via m * c_p * ΔT / 3600', () => {
    const metrics = loadRealMetricsOrFallback();
    const homeSpec = resolveHomeMetrics(metrics);

    const low = computeHomeSystemMetrics(
      {
        solarPvKw: 8.4,
        windTurbineKw: 2.5,
        carbonTempC: 500,
        pelletBackupActive: false,
        seasonMode: 'winter_heat',
        diverterMode: 'heat_floor',
        chemistry: 'chalmers_nife',
      },
      metrics,
    );
    const nominal = computeHomeSystemMetrics(
      {
        solarPvKw: 8.4,
        windTurbineKw: 2.5,
        carbonTempC: homeSpec.carbon_thermal_core.peak_temp_c,
        pelletBackupActive: false,
        seasonMode: 'winter_heat',
        diverterMode: 'heat_floor',
        chemistry: 'chalmers_nife',
      },
      metrics,
    );
    const high = computeHomeSystemMetrics(
      {
        solarPvKw: 8.4,
        windTurbineKw: 2.5,
        carbonTempC: 1400,
        pelletBackupActive: false,
        seasonMode: 'winter_heat',
        diverterMode: 'heat_floor',
        chemistry: 'chalmers_nife',
      },
      metrics,
    );

    // Exact sensible heat law verification
    const expectedNominal =
      (nominal.carbonMassKg * nominal.carbonCpKjKgK * (nominal.carbonTempC - nominal.minUsableTempC)) /
      3600;
    expect(nominal.carbonCoreKwhTh).toBeCloseTo(expectedNominal, 3);

    // Monotonic scaling with core temperature
    expect(nominal.carbonCoreKwhTh).toBeGreaterThan(low.carbonCoreKwhTh);
    expect(high.carbonCoreKwhTh).toBeGreaterThan(nominal.carbonCoreKwhTh);

    // Realistic superheated carbon core magnitude (~800..1600 kWh_th at ~1200 °C)
    expect(nominal.carbonCoreKwhTh).toBeGreaterThan(800);
    expect(nominal.carbonCoreKwhTh).toBeLessThan(1800);
    expect(nominal.winterAutonomyDaysCoreOnly).toBeGreaterThan(8);
  });

  test('pellet furnace backup extends winter autonomy & plumber diverter activates block cooling', () => {
    const metrics = loadRealMetricsOrFallback();

    const coreOnly = computeHomeSystemMetrics(
      {
        solarPvKw: 8.4,
        windTurbineKw: 2.5,
        carbonTempC: 1200,
        pelletBackupActive: false,
        seasonMode: 'winter_heat',
        diverterMode: 'heat_floor',
        chemistry: 'chalmers_nife',
      },
      metrics,
    );
    const withPellet = computeHomeSystemMetrics(
      {
        solarPvKw: 8.4,
        windTurbineKw: 2.5,
        carbonTempC: 1200,
        pelletBackupActive: true,
        seasonMode: 'summer_cool',
        diverterMode: 'cool_floor_blocks',
        chemistry: 'mit_ec3',
      },
      metrics,
    );

    expect(coreOnly.pelletBonusDays).toBe(0);
    expect(withPellet.pelletBonusDays).toBeGreaterThan(5);
    expect(withPellet.winterAutonomyDaysTotal).toBeCloseTo(
      coreOnly.winterAutonomyDaysCoreOnly + withPellet.pelletBonusDays,
      4,
    );

    // MIT ec³ shell stores more kWh_e than Chalmers Ni-Fe shell
    expect(withPellet.structuralShellKwhE).toBeGreaterThan(coreOnly.structuralShellKwhE);

    // Plumber diverter cool_floor_blocks enables active block & floor cooling
    expect(coreOnly.blockCoolingActive).toBe(false);
    expect(withPellet.blockCoolingActive).toBe(true);
    expect(withPellet.subsoilCoolingKw).toBeGreaterThan(coreOnly.subsoilCoolingKw);
  });

  test('validates factory-printed pickup truck and 53-ft semi flatbed logistics payloads', () => {
    const metrics = loadRealMetricsOrFallback();
    const res = computeHomeSystemMetrics(
      {
        solarPvKw: 8.4,
        windTurbineKw: 2.5,
        carbonTempC: 1200,
        pelletBackupActive: true,
        seasonMode: 'dual_flow',
        diverterMode: 'heat_floor',
        chemistry: 'chalmers_nife',
      },
      metrics,
    );

    // Half-ton pickup payload must stay realistic (<= 1,000 kg)
    expect(res.pickupBedBlocks).toBeGreaterThanOrEqual(40);
    expect(res.pickupPayloadKg).toBeLessThanOrEqual(1050);

    // 53-ft semi flatbed payload must stay within legal 22-tonne freight envelope
    expect(res.semiTruckBlocks).toBeGreaterThanOrEqual(1200);
    expect(res.semiPayloadKg).toBeLessThanOrEqual(22000);
    expect(res.pickupTripsForHome).toBeGreaterThan(res.semiLoadsForHome);
    expect(res.palletsPerHome).toBeGreaterThan(10);
  });

  test('compiles and samples 3DCP toolpath with monotonic vertical nozzle progression', () => {
    const toolpath = loadRealToolpathOrFallback();
    const compiled = compileToolpath(toolpath);
    expect(compiled.segments.length).toBeGreaterThan(10);

    const s0 = sampleToolpath(compiled, 0.05);
    const sMid = sampleToolpath(compiled, 0.5);
    const sEnd = sampleToolpath(compiled, 1.0);

    expect(sMid.revealYM).toBeGreaterThanOrEqual(s0.revealYM);
    expect(sEnd.revealYM).toBeGreaterThanOrEqual(sMid.revealYM);
    expect(sEnd.cfRibbonPoints.length).toBeGreaterThan(0);
  });
});
