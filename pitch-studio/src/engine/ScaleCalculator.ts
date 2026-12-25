import type {
  ChemistryId,
  DiverterMode,
  Home3LevelMetrics,
  HomeThermalRoomMetrics,
  SeasonHvacMode,
  TileMetrics,
} from '../types/pitch';
import {
  FALLBACK_HOME_3LEVEL_METRICS,
  FALLBACK_THERMAL_ROOM_METRICS,
} from '../data/fallbackData';

export interface ScaleCalcInputs {
  areaM2: number;
  thicknessMm: number;
  chemistry: ChemistryId;
}

export interface ScaleCalcResult {
  areaM2: number;
  thicknessMm: number;
  chemistry: ChemistryId;
  chemistryLabel: string;
  tileCount: number;
  tileAreaM2: number;
  whPerTile: number;
  whPerLiter: number;
  tileVoltageV: number;
  totalEnergyKwh: number;
  powerwallUnits: number; // Relative to 13.5 kWh residential Li-ion wall pack
  tilesPer48vString: number;
  stringVoltageV: number;
  parallelStrings: number;
  activeTilesInStrings: number;
  concreteVolumeM3: number;
  totalMassKg: number;
  totalMassTonnes: number;
  estimatedCostUsd: number;
  costPerKwhUsd: number;
  cycles: number;
  compressiveStrengthMpa: number;
  maxLoadKnPerTile: number;
  peakPowerKw: number;
  gridCols: number;
  gridRows: number;
}

export interface HomeSystemInputs {
  solarPvKw: number;
  windTurbineKw: number;
  carbonTempC: number;
  pelletBackupActive: boolean;
  seasonMode: SeasonHvacMode;
  diverterMode: DiverterMode;
  chemistry: ChemistryId;
}

export interface HomeSystemResult {
  // Superheated Carbon Thermal Battery Core (m * c_p * ΔT / 3600)
  carbonVolumeM3: number;
  carbonMassKg: number;
  carbonCpKjKgK: number;
  minUsableTempC: number;
  carbonTempC: number;
  deltaTK: number;
  carbonCoreKwhTh: number;
  // Biomass Pellet Furnace Backup
  pelletBackupActive: boolean;
  pelletPowerKwTh: number;
  pelletEfficiency: number;
  pelletHopperKg: number;
  pelletHopperKwhTh: number;
  // Autonomy & Renewable Charging
  solarPvKw: number;
  windTurbineKw: number;
  dailyWinterLoadKwhTh: number;
  dailyRenewableThermalChargeKwh: number;
  winterAutonomyDaysCoreOnly: number;
  pelletBonusDays: number;
  winterAutonomyDaysTotal: number;
  // Structural Shell Electrochemical Battery (48V)
  totalBlocks: number;
  chemistry: ChemistryId;
  chemistryLabel: string;
  structuralShellKwhE: number;
  tilesPer48vString: number;
  stringVoltageV: number;
  parallelStrings: number;
  // Underground Earth-Coupled Cooling & Plumber Diverter
  subsoilTempC: number;
  subsoilCoolingKw: number;
  blockCoolingActive: boolean;
  floorConditioningLabel: string;
  // Shipping & Logistics (Pickup vs Semi vs No On-Site Gantry)
  blockMassKg: number;
  totalHomeMassTonnes: number;
  pickupBedBlocks: number;
  pickupPayloadKg: number;
  pickupTripsForHome: number;
  semiTruckBlocks: number;
  semiPayloadKg: number;
  semiLoadsForHome: number;
  palletsPerHome: number;
}

const POWERWALL_KWH = 13.5;
const TARGET_SYSTEM_VOLTAGE_V = 48.0;
const BASE_PLUS_WEAR_CAP_MM = 22.0; // 10 mm hydrophobic base + 12 mm wear cap (Plan 1)
const PELLET_LHV_KWH_PER_KG = 4.8; // Premium kiln-dried wood pellets (~4.8 kWh/kg)
const BLOCKS_PER_PALLET = 60; // Standard 1200x1000 mm freight pallet (~585 kg)

/**
 * CAD-synced structural battery patio/plaza scale calculator.
 * At baseline tile thickness (metrics.tile_height_mm, default 60 mm), every metric
 * reproduces config/tile_metrics.json with 0.000% drift.
 */
export function computeScaleMetrics(
  inputs: ScaleCalcInputs,
  metrics: TileMetrics,
): ScaleCalcResult {
  const areaM2 = Math.max(1, Math.min(5000, inputs.areaM2));
  const thicknessMm = Math.max(40, Math.min(150, inputs.thicknessMm));
  const preset =
    metrics.presets[inputs.chemistry] ??
    metrics.presets.chalmers_nife ??
    Object.values(metrics.presets)[0];

  const tileAreaM2 = metrics.tile_area_m2;
  const tileCount = Math.max(1, Math.round(areaM2 / tileAreaM2));

  // Scale active electrochemical cavity cleanly with tile thickness, preserving
  // exact 1.0x parity at metrics.tile_height_mm (60 mm).
  const baselineActiveH = Math.max(10, metrics.tile_height_mm - BASE_PLUS_WEAR_CAP_MM);
  const currentActiveH = Math.max(10, thicknessMm - BASE_PLUS_WEAR_CAP_MM);
  const activeThicknessRatio = currentActiveH / baselineActiveH;
  const totalThicknessRatio = thicknessMm / metrics.tile_height_mm;

  const whPerTile = preset.wh_per_tile * activeThicknessRatio;
  const totalEnergyKwh = (tileCount * whPerTile) / 1000;
  const powerwallUnits = totalEnergyKwh / POWERWALL_KWH;

  const tilesPer48vString = Math.max(1, Math.round(TARGET_SYSTEM_VOLTAGE_V / preset.tile_v));
  const stringVoltageV = Number((tilesPer48vString * preset.tile_v).toFixed(1));
  const parallelStrings = Math.max(1, Math.floor(tileCount / tilesPer48vString));
  const activeTilesInStrings = parallelStrings * tilesPer48vString;

  const concreteVolumeM3 = (tileCount * metrics.tile_volume_l * totalThicknessRatio) / 1000;
  const totalMassKg = tileCount * metrics.tile_mass_kg * totalThicknessRatio;
  const totalMassTonnes = totalMassKg / 1000;

  // Material + electrode scaling factor equals exactly 1.0 at baseline thickness
  const costThicknessFactor = 0.6 + 0.4 * totalThicknessRatio;
  const estimatedCostUsd = tileCount * preset.cost_per_tile_usd * costThicknessFactor;
  const costPerKwhUsd = totalEnergyKwh > 0 ? estimatedCostUsd / totalEnergyKwh : 0;

  const tilePeakPowerW =
    preset.peak_power_w ?? (inputs.chemistry === 'mit_ec3' ? 65 : inputs.chemistry === 'interdigitated_3dcp' ? 36 : 18);
  const peakPowerKw = (tileCount * tilePeakPowerW * activeThicknessRatio) / 1000;

  // Rectangular aspect ~1.45:1 for architectural patio/plaza visual layout
  const gridCols = Math.max(3, Math.round(Math.sqrt(tileCount * 1.45)));
  const gridRows = Math.max(2, Math.ceil(tileCount / gridCols));

  return {
    areaM2,
    thicknessMm,
    chemistry: inputs.chemistry,
    chemistryLabel: preset.label,
    tileCount,
    tileAreaM2,
    whPerTile,
    whPerLiter: preset.wh_per_l,
    tileVoltageV: preset.tile_v,
    totalEnergyKwh,
    powerwallUnits,
    tilesPer48vString,
    stringVoltageV,
    parallelStrings,
    activeTilesInStrings,
    concreteVolumeM3,
    totalMassKg,
    totalMassTonnes,
    estimatedCostUsd,
    costPerKwhUsd,
    cycles: preset.cycles,
    compressiveStrengthMpa: metrics.compressive_strength_mpa,
    maxLoadKnPerTile: metrics.max_load_kn,
    peakPowerKw,
    gridCols,
    gridRows,
  };
}

/**
 * Resolves the active Home3LevelMetrics from tile_metrics.json with grounded fallback.
 */
export function resolveHomeMetrics(metrics: TileMetrics): Home3LevelMetrics {
  return metrics.home_3level ?? FALLBACK_HOME_3LEVEL_METRICS;
}

/**
 * Physics-grounded simulator for the 3-Level Stacked LEGO Home:
 * - Basement Superheated Carbon Thermal Core: E_th = m * c_p * ΔT / 3600
 * - High-efficiency Biomass Pellet Furnace backup: E_pellet = m_hopper * LHV * η
 * - Rooftop Solar PV + Wind Turbine winter thermal recharge
 * - Structural Concrete+CF Shell 48V electrochemical energy bank
 * - Underground Earth-Coupled Cooling Loop + Plumber Directional Airflow Diverter
 * - Factory-printed block shipping logistics (Pickup vs Semi Flatbed)
 */
export function computeHomeSystemMetrics(
  inputs: HomeSystemInputs,
  metrics: TileMetrics,
): HomeSystemResult {
  const home = resolveHomeMetrics(metrics);
  const core = home.carbon_thermal_core;
  const sources = home.charging_sources;
  const cooling = home.cooling_loop;

  const preset =
    metrics.presets[inputs.chemistry] ??
    metrics.presets.chalmers_nife ??
    Object.values(metrics.presets)[0];

  const solarPvKw = Math.max(0, Math.min(24, inputs.solarPvKw));
  const windTurbineKw = Math.max(0, Math.min(10, inputs.windTurbineKw));
  const minUsableTempC = core.min_usable_temp_c ?? 250;
  const peakRefTempC = Math.max(minUsableTempC + 100, core.peak_temp_c ?? 1200);
  const carbonTempC = Math.max(minUsableTempC, Math.min(1600, inputs.carbonTempC));

  const carbonVolumeM3 = core.volume_m3 ?? 1.8;
  const carbonCpKjKgK = core.cp_kj_kg_k ?? core.cp_kj_per_kg_k ?? 1.4;
  // Derive effective carbon mass so that at peak_temp_c it matches tile_metrics.json
  // while preserving exact sensible heat law E = m * c_p * ΔT / 3600!
  const refDeltaT = peakRefTempC - minUsableTempC;
  const carbonMassKg =
    core.mass_kg ??
    (core.capacity_kwh_th > 0 && refDeltaT > 0
      ? (core.capacity_kwh_th * 3600) / (carbonCpKjKgK * refDeltaT)
      : carbonVolumeM3 * (core.graphite_density_kg_m3 ?? core.density_kg_m3 ?? 1778));

  const deltaTK = Math.max(0, carbonTempC - minUsableTempC);
  const carbonCoreKwhTh = (carbonMassKg * carbonCpKjKgK * deltaTK) / 3600;

  const pelletPowerKwTh = sources.pellet_burner_kw_th ?? 15.0;
  const pelletEfficiency = sources.efficiency ?? sources.pellet_efficiency ?? 0.91;
  const pelletHopperKg = sources.hopper_kg ?? sources.pellet_hopper_kg ?? 180;
  const pelletHopperKwhTh = pelletHopperKg * PELLET_LHV_KWH_PER_KG * pelletEfficiency;

  const dailyWinterLoadKwhTh =
    core.daily_winter_load_kwh_th ??
    (core.days_winter_autonomy > 0 ? core.capacity_kwh_th / core.days_winter_autonomy : 70);

  // Conservative winter surplus energy routed to carbon core resistance elements
  const dailyRenewableThermalChargeKwh = (solarPvKw * 2.4 + windTurbineKw * 5.2) * 0.65;

  const winterAutonomyDaysCoreOnly =
    dailyWinterLoadKwhTh > 0 ? carbonCoreKwhTh / dailyWinterLoadKwhTh : 0;
  const pelletBonusDays =
    inputs.pelletBackupActive && dailyWinterLoadKwhTh > 0
      ? pelletHopperKwhTh / dailyWinterLoadKwhTh
      : 0;
  const winterAutonomyDaysTotal = winterAutonomyDaysCoreOnly + pelletBonusDays;

  // Structural shell electrochemical storage (48V bus)
  const totalBlocks = home.total_blocks ?? 1860;
  const structuralShellKwhE = (totalBlocks * preset.wh_per_tile) / 1000;
  const tilesPer48vString = Math.max(1, Math.round(TARGET_SYSTEM_VOLTAGE_V / preset.tile_v));
  const stringVoltageV = Number((tilesPer48vString * preset.tile_v).toFixed(1));
  const parallelStrings = Math.max(1, Math.floor(totalBlocks / tilesPer48vString));

  // Underground earth-coupled cooling + plumber directional airflow diverter
  const subsoilTempC = cooling.subsoil_temp_c ?? 14.5;
  const baseCoolingKw = cooling.cooling_capacity_kw ?? 3.5;
  const blockCoolingActive =
    inputs.diverterMode === 'cool_floor_blocks' ||
    (inputs.seasonMode === 'summer_cool' && inputs.diverterMode !== 'bypass');
  const subsoilCoolingKw =
    inputs.diverterMode === 'cool_floor_blocks'
      ? Number((baseCoolingKw * 1.12).toFixed(2))
      : baseCoolingKw;

  const floorConditioningLabel =
    inputs.diverterMode === 'heat_floor'
      ? 'Underfloor Heating Active'
      : inputs.diverterMode === 'cool_floor_blocks'
        ? 'Cooling Floor & Battery Blocks'
        : 'Direct Duct Bypass';

  // Factory shipping & logistics (Pickup truck vs 53-ft Semi Flatbed)
  const blockMassKg = home.block_mass_kg ?? metrics.tile_mass_kg;
  const totalHomeMassTonnes = (totalBlocks * blockMassKg) / 1000;
  const pickupBedBlocks = home.pickup_bed_blocks ?? 80;
  const pickupPayloadKg = Math.round(
    home.pickup_bed_mass_kg ?? home.pickup_payload_kg ?? pickupBedBlocks * blockMassKg,
  );
  const pickupTripsForHome = Math.max(1, Math.ceil(totalBlocks / Math.max(1, pickupBedBlocks)));
  const semiTruckBlocks = home.semi_truck_blocks ?? 1920;
  const semiPayloadKg = Math.round(
    home.semi_truck_mass_kg ?? home.semi_payload_kg ?? semiTruckBlocks * blockMassKg,
  );
  const semiLoadsForHome = Number((totalBlocks / Math.max(1, semiTruckBlocks)).toFixed(2));
  const palletBlocks = home.pallet_blocks ?? BLOCKS_PER_PALLET;
  const palletsPerHome = Math.max(1, Math.ceil(totalBlocks / Math.max(1, palletBlocks)));

  return {
    carbonVolumeM3,
    carbonMassKg,
    carbonCpKjKgK,
    minUsableTempC,
    carbonTempC,
    deltaTK,
    carbonCoreKwhTh,
    pelletBackupActive: inputs.pelletBackupActive,
    pelletPowerKwTh,
    pelletEfficiency,
    pelletHopperKg,
    pelletHopperKwhTh,
    solarPvKw,
    windTurbineKw,
    dailyWinterLoadKwhTh,
    dailyRenewableThermalChargeKwh,
    winterAutonomyDaysCoreOnly,
    pelletBonusDays,
    winterAutonomyDaysTotal,
    totalBlocks,
    chemistry: inputs.chemistry,
    chemistryLabel: preset.label,
    structuralShellKwhE,
    tilesPer48vString,
    stringVoltageV,
    parallelStrings,
    subsoilTempC,
    subsoilCoolingKw,
    blockCoolingActive,
    floorConditioningLabel,
    blockMassKg,
    totalHomeMassTonnes,
    pickupBedBlocks,
    pickupPayloadKg,
    pickupTripsForHome,
    semiTruckBlocks,
    semiPayloadKg,
    semiLoadsForHome,
    palletsPerHome,
  };
}

export interface ThermalRoomInputs {
  carbonTempC: number;
  seasonMode: SeasonHvacMode;
  dhwDemandActive: boolean;
  pelletBackupActive: boolean;
}

export type DhwHeatSource = 'standby' | 'carbon_core' | 'pellet_burner';

export interface ThermalRoomResult {
  partitionRValue: number;
  partitionThicknessMm: number;
  standbyLossW: number;
  dhwTankGal: number;
  dhwTankL: number;
  dhwSetpointF: number;
  dhwTmvOutputF: number;
  dhwRecoveryKwhTh: number;
  dhwRecoveriesAvailable: number;
  dhwDemandActive: boolean;
  dhwHeatTransferKw: number;
  dhwHeatSource: DhwHeatSource;
  pelletAutoAssistActive: boolean;
  winterFloorDamperOpen: boolean;
  winterFloorDamperLabel: string;
  winterFloorDamperLeakagePct: number;
  floorHeatOutputKw: number;
  floorHeatGatedZeroInSummer: boolean;
  pelletCoHeatTargets: string[];
}

export function resolveThermalRoomMetrics(metrics: TileMetrics): HomeThermalRoomMetrics {
  const home = resolveHomeMetrics(metrics);
  return {
    ...FALLBACK_THERMAL_ROOM_METRICS,
    ...(home.thermal_room ?? {}),
  };
}

/**
 * Physics model for the V3 Partitioned Insulated Basement Thermal Room:
 * - R-42 composite structural + rockwool partition standby loss (< 120 W at 1,200 °C)
 * - 80-gal (300 L) Indirect Domestic Water Heater recoveries per Carbon Battery charge
 * - Automatic Pellet Burner assist whenever Carbon Core drops below 300 °C
 * - Strict Winter-Only Floor Heat Gating: 0 kW floor heat in summer_cool mode!
 */
export function computeThermalRoomMetrics(
  inputs: ThermalRoomInputs,
  metrics: TileMetrics,
): ThermalRoomResult {
  const home = resolveHomeMetrics(metrics);
  const tr = resolveThermalRoomMetrics(metrics);
  const core = home.carbon_thermal_core;
  const sources = home.charging_sources;

  const partitionRValue = tr.partition_r_value ?? tr.R_value_imperial ?? 42;
  const partitionThicknessMm = tr.partition_wall_t_mm ?? tr.partition_thickness_mm ?? 220;
  const refStandbyLossW = tr.standby_loss_w ?? 98;
  const dhwTankGal = tr.dhw_tank_gal ?? 80;
  const dhwTankL = tr.dhw_tank_l ?? 300;
  const dhwSetpointF = tr.dhw_setpoint_f ?? 135;
  const dhwTmvOutputF = tr.dhw_tmv_output_f ?? 120;
  const dhwRecoveryKwhTh = tr.dhw_recovery_kwh_th ?? 13.8;
  const winterFloorDamperLeakagePct = tr.winter_floor_damper_leakage_pct ?? 0.4;
  const pelletCoHeatTargets = tr.pellet_co_heat_targets ?? [
    'carbon_core',
    'dhw_on_demand',
    'winter_floor_plenum',
  ];

  const minUsableTempC = core.min_usable_temp_c ?? 250;
  const peakRefTempC = Math.max(minUsableTempC + 100, core.peak_temp_c ?? 1200);
  const carbonTempC = Math.max(20, Math.min(1600, inputs.carbonTempC));

  // Sensible heat capacity at current core temperature
  const carbonCp = core.cp_kj_kg_k ?? core.cp_kj_per_kg_k ?? 1.4;
  const refDeltaT = peakRefTempC - minUsableTempC;
  const carbonMassKg =
    core.mass_kg ??
    (core.capacity_kwh_th > 0 && refDeltaT > 0
      ? (core.capacity_kwh_th * 3600) / (carbonCp * refDeltaT)
      : (core.volume_m3 ?? 1.8) * (core.graphite_density_kg_m3 ?? core.density_kg_m3 ?? 1778));
  const usableKwhTh = (carbonMassKg * carbonCp * Math.max(0, carbonTempC - minUsableTempC)) / 3600;

  // Conductive standby loss across R-42 partition scales linearly with (T_core - 20 °C), < 120 W at 1200 °C
  const tempRatio = Math.max(0.05, (carbonTempC - 20) / Math.max(100, peakRefTempC - 20));
  const standbyLossW = Number((refStandbyLossW * tempRatio).toFixed(1));

  // Full 80-gal hot-water recoveries available from current Carbon Core thermal charge
  const dhwRecoveriesAvailable =
    dhwRecoveryKwhTh > 0 ? Math.max(0, Math.floor(usableKwhTh / dhwRecoveryKwhTh)) : 0;

  // Automatic Pellet Burner assist whenever carbon core falls below 300 °C
  const pelletPowerKwTh = sources.pellet_burner_kw_th ?? 15.0;
  const pelletEfficiency = sources.efficiency ?? sources.pellet_efficiency ?? 0.91;
  const pelletAutoAssistActive = carbonTempC < 300;

  const dhwHeatSource: DhwHeatSource = !inputs.dhwDemandActive
    ? 'standby'
    : pelletAutoAssistActive
      ? 'pellet_burner'
      : 'carbon_core';

  const dhwHeatTransferKw = !inputs.dhwDemandActive
    ? 0
    : dhwHeatSource === 'pellet_burner'
      ? Number((pelletPowerKwTh * pelletEfficiency).toFixed(2))
      : 14.5;

  // STRICT WINTER-ONLY FLOOR HEAT GATING: zero floor heat delivered in summer_cool mode!
  const isSummer = inputs.seasonMode === 'summer_cool';
  const winterFloorDamperOpen = !isSummer;
  const winterFloorDamperLabel = isSummer
    ? 'SEALED CLOSED (0% Floor Heat)'
    : 'OPEN (Radiant Floor Heat)';

  let floorHeatOutputKw = 0;
  if (winterFloorDamperOpen) {
    if (carbonTempC >= 300) {
      floorHeatOutputKw = inputs.seasonMode === 'winter_heat' ? 6.8 : 4.2;
    } else if (inputs.pelletBackupActive || pelletAutoAssistActive) {
      floorHeatOutputKw = Number((Math.min(8.5, pelletPowerKwTh * pelletEfficiency * 0.6)).toFixed(2));
    } else if (carbonTempC > minUsableTempC) {
      floorHeatOutputKw = 2.4;
    }
  }

  return {
    partitionRValue,
    partitionThicknessMm,
    standbyLossW,
    dhwTankGal,
    dhwTankL,
    dhwSetpointF,
    dhwTmvOutputF,
    dhwRecoveryKwhTh,
    dhwRecoveriesAvailable,
    dhwDemandActive: inputs.dhwDemandActive,
    dhwHeatTransferKw,
    dhwHeatSource,
    pelletAutoAssistActive,
    winterFloorDamperOpen,
    winterFloorDamperLabel,
    winterFloorDamperLeakagePct,
    floorHeatOutputKw,
    floorHeatGatedZeroInSummer: isSummer && floorHeatOutputKw === 0,
    pelletCoHeatTargets,
  };
}
