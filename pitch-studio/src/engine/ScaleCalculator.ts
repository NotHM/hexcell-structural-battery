import type {
  ChemistryId,
  DiverterMode,
  Home3LevelMetrics,
  HomeThermalRoomMetrics,
  SeasonHvacMode,
  SkuShipmentSpec,
  ThermalCoreMode,
  TileMetrics,
  UniversalLogisticsMetrics,
} from '../types/pitch';
import {
  FALLBACK_HOME_3LEVEL_METRICS,
  FALLBACK_THERMAL_ROOM_METRICS,
  FALLBACK_UNIVERSAL_LOGISTICS,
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
  whPerLiterActive: number;
  whPerLiterGross: number;
  tileVoltageV: number;
  totalEnergyKwh: number;
  powerwallUnits: number;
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

export interface ShelterSkuAInputs {
  cartridgeCount: number;
  chemistry: ChemistryId;
}

export interface ShelterSkuAResult {
  spec: SkuShipmentSpec;
  chemistry: ChemistryId;
  chemistryLabel: string;
  cartridgeCount: number;
  cartridgeUnitKwhE: number;
  totalCartridgeKwhE: number;
  whPerLActive: number;
  whPerLGross: number;
  rtePct: number;
  cycles: number;
  peakVoltageV: number;
  incrementalBatteryCostUsd: number;
  swapCostUsd: number;
  totalMassNetT: number;
  totalMassGrossT: number;
  totalPallets: number;
  semi53ftCount: number;
  iso40HcRailCount: number;
  maxPalletGrossKg: number;
  halfTonPickupRelayOk: boolean;
  freight500miSemiUsd: number;
  freight500miRailUsd: number;
}

export interface HomeSystemInputs {
  solarPvKw: number;
  groundPvKw?: number;
  windTurbineKw: number;
  carbonTempC: number;
  thermalCoreMode?: ThermalCoreMode;
  pelletBackupActive: boolean;
  seasonMode: SeasonHvacMode;
  diverterMode: DiverterMode;
  chemistry: ChemistryId;
}

export interface HomeSystemResult {
  // Thermal Core (m * c_p * ΔT / 3600)
  thermalCoreMode: ThermalCoreMode;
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
  flueZMaxMm: number;
  // Autonomy & Renewable Charging (honest 4.0 kW rooftop PV + optional ground mount)
  solarPvKw: number;
  groundPvKw: number;
  totalPvKw: number;
  windTurbineKw: number;
  dailyWinterLoadKwhTh: number;
  dailyRenewableThermalChargeKwh: number;
  winterAutonomyDaysCoreOnly: number;
  pelletBonusDays: number;
  winterAutonomyDaysTotal: number;
  // Structural Shell Electrochemical Battery (<= 60 V SELV)
  totalBlocks: number;
  chemistry: ChemistryId;
  chemistryLabel: string;
  whPerLActive: number;
  whPerLGross: number;
  structuralShellKwhE: number;
  tilesPer48vString: number;
  stringVoltageV: number;
  parallelStrings: number;
  // Closed-Loop Ground-Source Borehole Cooling & Plumber Diverter
  subsoilTempC: number;
  subsoilCoolingKw: number;
  boreholeDepthM: number;
  blockCoolingActive: boolean;
  floorConditioningLabel: string;
  // Honest Intermodal Logistics (Outpost SKU A + B: 37.53 t net / 38.85 t gross / 60 pallets / 2 semis)
  blockMassKg: number;
  totalHomeMassNetT: number;
  totalHomeMassTonnes: number; // gross tonnes
  pickupBedBlocks: number;
  pickupPayloadKg: number;
  pickupTripsForHome: number;
  semiTruckBlocks: number;
  semiPayloadKg: number;
  semiLoadsForHome: number;
  iso40HcRailCount: number;
  palletsPerHome: number;
  ptTieRodsCount: number;
  ptClampingKn: number;
}

const POWERWALL_KWH = 13.5;
const TARGET_SYSTEM_VOLTAGE_V = 48.0;
const BASE_PLUS_WEAR_CAP_MM = 22.0; // 10 mm hydrophobic base + 12 mm wear cap
const PELLET_LHV_KWH_PER_KG = 4.8; // Premium kiln-dried wood pellets (~4.8 kWh/kg)

export function resolveLogisticsMetrics(metrics: TileMetrics): UniversalLogisticsMetrics {
  return metrics.universal_logistics ?? FALLBACK_UNIVERSAL_LOGISTICS;
}

export function resolveHomeMetrics(metrics: TileMetrics): Home3LevelMetrics {
  return metrics.home_3level ?? FALLBACK_HOME_3LEVEL_METRICS;
}

export function resolveThermalRoomMetrics(metrics: TileMetrics): HomeThermalRoomMetrics {
  const home = resolveHomeMetrics(metrics);
  return {
    ...FALLBACK_THERMAL_ROOM_METRICS,
    ...(home.thermal_room ?? {}),
  };
}

/**
 * Computes SKU A Tactical FOB / Wildfire Telecom Shelter metrics (Tab 1 default in V4).
 * Zero combustion, zero 1,200 °C thermal room; ships cleanly on 1 semi or 1 40' ISO HC rail container.
 */
export function computeShelterSkuAMetrics(
  inputs: ShelterSkuAInputs,
  metrics: TileMetrics,
): ShelterSkuAResult {
  const logistics = resolveLogisticsMetrics(metrics);
  const compact = logistics.shelter_1story_33m2;
  const fallbackSpec = FALLBACK_UNIVERSAL_LOGISTICS.shelter_sku_a!;
  const spec: SkuShipmentSpec = logistics.shelter_sku_a ?? {
    ...fallbackSpec,
    total_pallets: compact?.pallets ?? fallbackSpec.total_pallets,
    net_mass_t: compact?.net_t ?? fallbackSpec.net_mass_t,
    gross_mass_t: compact?.gross_t ?? fallbackSpec.gross_mass_t,
    semi_53ft_count: compact?.semis ?? fallbackSpec.semi_53ft_count,
    iso40_hc_rail_count: compact?.rail_hc40 ?? fallbackSpec.iso40_hc_rail_count,
    max_pallet_gross_kg: logistics.max_pallet_gross_kg ?? fallbackSpec.max_pallet_gross_kg,
  };
  const cartridgeCount = Math.max(1, Math.min(40, Math.round(inputs.cartridgeCount)));
  const isHybrid = inputs.chemistry === 'hybrid_lfp' || (inputs.chemistry as string) === 'hybrid_cartridge';
  const preset =
    (isHybrid
      ? metrics.presets.hybrid_cartridge ?? metrics.presets.hybrid_lfp
      : metrics.presets[inputs.chemistry]) ??
    metrics.presets.hybrid_cartridge ??
    metrics.presets.hybrid_lfp ??
    metrics.presets.chalmers_nife ??
    Object.values(metrics.presets)[0];

  const cartridgeUnitKwhE =
    preset.cartridge_kwh_e ?? (isHybrid ? 1.5 : inputs.chemistry === 'mit_ec3' ? 0.024 : 0.015);
  const totalCartridgeKwhE = cartridgeCount * cartridgeUnitKwhE;

  const whPerLActive = preset.wh_per_l_active ?? preset.wh_per_l;
  const whPerLGross = preset.wh_per_l_gross ?? Number((whPerLActive * (metrics.active_volume_l / metrics.tile_volume_l)).toFixed(2));
  const rtePct = preset.rte_pct ?? (isHybrid ? 90 : inputs.chemistry === 'mit_ec3' ? 85 : 63);
  const peakVoltageV = isHybrid ? 56.0 : inputs.chemistry === 'mit_ec3' ? 43.2 : 56.1;

  const incrementalBatteryCostUsd = isHybrid
    ? totalCartridgeKwhE * (preset.cost_per_kwh_usd ?? 220)
    : cartridgeCount * (preset.cost_per_tile_usd ?? 14.8);

  const halfTonCap = logistics.pickup_halfton_cap_kg ?? logistics.half_ton_pickup_cap_kg ?? 750;
  const semiRate = logistics.freight_usd_per_blk_500mi_semi ?? logistics.freight_usd_per_block_500mi ?? 0.85;
  const railRate = logistics.freight_usd_per_blk_500mi_rail ?? 0.76;

  const freight500miSemiUsd = Math.round(spec.semi_53ft_count * 31 * 18 * semiRate);
  const freight500miRailUsd = Math.round(spec.iso40_hc_rail_count * 31 * 18 * railRate);

  return {
    spec,
    chemistry: inputs.chemistry,
    chemistryLabel: preset.label,
    cartridgeCount,
    cartridgeUnitKwhE,
    totalCartridgeKwhE,
    whPerLActive,
    whPerLGross,
    rtePct,
    cycles: preset.cycles,
    peakVoltageV,
    incrementalBatteryCostUsd,
    swapCostUsd: 150,
    totalMassNetT: spec.net_mass_t,
    totalMassGrossT: spec.gross_mass_t,
    totalPallets: spec.total_pallets,
    semi53ftCount: spec.semi_53ft_count,
    iso40HcRailCount: spec.iso40_hc_rail_count,
    maxPalletGrossKg: spec.max_pallet_gross_kg,
    halfTonPickupRelayOk: spec.max_pallet_gross_kg <= halfTonCap,
    freight500miSemiUsd,
    freight500miRailUsd,
  };
}

/**
 * CAD-synced Type 1A paver scale calculator (strictly on-grade applications; reports honest active-volume Wh/L).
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

  const baselineActiveH = Math.max(10, metrics.tile_height_mm - BASE_PLUS_WEAR_CAP_MM);
  const currentActiveH = Math.max(10, thicknessMm - BASE_PLUS_WEAR_CAP_MM);
  const activeThicknessRatio = currentActiveH / baselineActiveH;
  const totalThicknessRatio = thicknessMm / metrics.tile_height_mm;

  const whPerLiterActive = preset.wh_per_l_active ?? preset.wh_per_l;
  const activeVolRatio = metrics.active_volume_l / Math.max(0.1, metrics.tile_volume_l);
  const whPerLiterGross = preset.wh_per_l_gross ?? Number((whPerLiterActive * activeVolRatio).toFixed(3));

  // Strictly active-volume grounded energy per tile!
  const whPerTile = preset.wh_per_tile * activeThicknessRatio;
  const totalEnergyKwh = (tileCount * whPerTile) / 1000;
  const powerwallUnits = totalEnergyKwh / POWERWALL_KWH;

  const effectiveCellPackV = Math.max(1.2, preset.tile_v);
  const tilesPer48vString =
    inputs.chemistry === 'chalmers_nife'
      ? 11 // capped at 11S = 56.1 V peak (< 60 V SELV!)
      : inputs.chemistry === 'hybrid_lfp'
        ? 1
        : Math.max(1, Math.round(TARGET_SYSTEM_VOLTAGE_V / effectiveCellPackV));
  const stringVoltageV = Number((tilesPer48vString * effectiveCellPackV).toFixed(1));
  const parallelStrings = Math.max(1, Math.floor(tileCount / tilesPer48vString));
  const activeTilesInStrings = parallelStrings * tilesPer48vString;

  const concreteVolumeM3 = (tileCount * metrics.tile_volume_l * totalThicknessRatio) / 1000;
  const totalMassKg = tileCount * metrics.tile_mass_kg * totalThicknessRatio;
  const totalMassTonnes = totalMassKg / 1000;

  const costThicknessFactor = 0.6 + 0.4 * totalThicknessRatio;
  const estimatedCostUsd = tileCount * preset.cost_per_tile_usd * costThicknessFactor;
  const costPerKwhUsd = totalEnergyKwh > 0 ? estimatedCostUsd / totalEnergyKwh : 0;

  const tilePeakPowerW =
    preset.peak_power_w ?? (inputs.chemistry === 'mit_ec3' ? 14 : inputs.chemistry === 'interdigitated_3dcp' ? 1.38 : 4.8);
  const peakPowerKw = (tileCount * tilePeakPowerW * activeThicknessRatio) / 1000;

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
    whPerLiterActive,
    whPerLiterGross,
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
 * V4 Physics-grounded simulator for the 3-Level Outpost (SKU A + Optional SKU B Thermal Vault):
 * - Honest 4.0 kW rooftop PV (+ optional ground-mount PV) & 0.75 kW wind rating
 * - Hermetic N2-inerted 1,200 °C graphite vessel OR 750 °C air-stable MgO brick alt
 * - Honest mixed-BOM intermodal shipping (37.53 t net / 38.85 t gross / 60 pallets / 2 semis)
 * - 60 m closed-loop ground-source cooling borehole (3.5 kW continuous, radon-sealed)
 */
export function computeHomeSystemMetrics(
  inputs: HomeSystemInputs,
  metrics: TileMetrics,
): HomeSystemResult {
  const home = resolveHomeMetrics(metrics);
  const logistics = resolveLogisticsMetrics(metrics);
  const compactOutpost = logistics.outpost_3level_100m2;
  const fallbackOutpost = FALLBACK_UNIVERSAL_LOGISTICS.outpost_sku_ab!;
  const outpost: SkuShipmentSpec = logistics.outpost_sku_ab ?? {
    ...fallbackOutpost,
    total_pallets: compactOutpost?.pallets ?? fallbackOutpost.total_pallets,
    net_mass_t: compactOutpost?.net_t ?? fallbackOutpost.net_mass_t,
    gross_mass_t: compactOutpost?.gross_t ?? fallbackOutpost.gross_mass_t,
    semi_53ft_count: compactOutpost?.semis ?? fallbackOutpost.semi_53ft_count,
    iso40_hc_rail_count: compactOutpost?.rail_hc40 ?? fallbackOutpost.iso40_hc_rail_count,
    max_pallet_gross_kg: logistics.max_pallet_gross_kg ?? fallbackOutpost.max_pallet_gross_kg,
  };
  const core = home.carbon_thermal_core;
  const sources = home.charging_sources;
  const cooling = home.cooling_loop;

  const isHybridChem = inputs.chemistry === 'hybrid_lfp' || (inputs.chemistry as string) === 'hybrid_cartridge';
  const preset =
    (isHybridChem
      ? metrics.presets.hybrid_cartridge ?? metrics.presets.hybrid_lfp
      : metrics.presets[inputs.chemistry]) ??
    metrics.presets.hybrid_cartridge ??
    metrics.presets.hybrid_lfp ??
    metrics.presets.chalmers_nife ??
    Object.values(metrics.presets)[0];

  const thermalCoreMode: ThermalCoreMode = inputs.thermalCoreMode ?? 'n2_graphite';
  const solarPvKw = Math.max(0, Math.min(8, inputs.solarPvKw));
  const groundPvKw = Math.max(0, Math.min(16, inputs.groundPvKw ?? 0));
  const totalPvKw = solarPvKw + groundPvKw;
  const windTurbineKw = Math.max(0, Math.min(5, inputs.windTurbineKw));
  const minUsableTempC = core.min_usable_temp_c ?? 250;
  const peakRefTempC =
    thermalCoreMode === 'mgo_brick'
      ? core.mgo_alt_temp_c ?? 750
      : Math.max(minUsableTempC + 100, core.peak_temp_c ?? 1200);
  const carbonTempC = Math.max(minUsableTempC, Math.min(1400, inputs.carbonTempC));

  const carbonVolumeM3 = thermalCoreMode === 'mgo_brick' ? 1.29 : core.volume_m3 ?? 1.8;
  const carbonCpKjKgK =
    thermalCoreMode === 'mgo_brick' ? 1.18 : core.cp_kj_kg_k ?? core.cp_kj_per_kg_k ?? 1.4;
  const refDeltaT = Math.max(100, peakRefTempC - minUsableTempC);
  const refCapKwh =
    thermalCoreMode === 'mgo_brick'
      ? core.mgo_alt_capacity_kwh_th ?? core.capacity_kwh_th
      : core.capacity_kwh_th;
  const carbonMassKg =
    thermalCoreMode === 'mgo_brick'
      ? 3797
      : core.mass_kg ?? (refCapKwh > 0 ? (refCapKwh * 3600) / (carbonCpKjKgK * refDeltaT) : 3200);

  const deltaTK = Math.max(0, carbonTempC - minUsableTempC);
  const carbonCoreKwhTh = (carbonMassKg * carbonCpKjKgK * deltaTK) / 3600;

  const pelletPowerKwTh = sources.pellet_burner_kw_th ?? 15.0;
  const pelletEfficiency = sources.efficiency ?? sources.pellet_efficiency ?? 0.91;
  const pelletHopperKg = sources.hopper_kg ?? sources.pellet_hopper_kg ?? 180;
  const pelletHopperKwhTh = pelletHopperKg * PELLET_LHV_KWH_PER_KG * pelletEfficiency;
  const flueZMaxMm = sources.pellet_flue_z_max_mm ?? sources.flue_z_max_mm ?? 6300;

  const dailyWinterLoadKwhTh =
    core.daily_winter_load_kwh_th ??
    (core.days_winter_autonomy > 0 ? core.capacity_kwh_th / core.days_winter_autonomy : 70);

  const dailyRenewableThermalChargeKwh = (totalPvKw * 2.4 + windTurbineKw * 5.2) * 0.65;

  const winterAutonomyDaysCoreOnly =
    dailyWinterLoadKwhTh > 0 ? carbonCoreKwhTh / dailyWinterLoadKwhTh : 0;
  const pelletBonusDays =
    inputs.pelletBackupActive && dailyWinterLoadKwhTh > 0
      ? pelletHopperKwhTh / dailyWinterLoadKwhTh
      : 0;
  const winterAutonomyDaysTotal = winterAutonomyDaysCoreOnly + pelletBonusDays;

  // Honest energy accounting from active volumes / drop-in cartridges
  const totalBlocks = home.total_blocks ?? outpost.total_pallets * 20;
  const whPerLActive = preset.wh_per_l_active ?? preset.wh_per_l;
  const whPerLGross =
    preset.wh_per_l_gross ??
    Number((whPerLActive * (metrics.active_volume_l / Math.max(0.1, metrics.tile_volume_l))).toFixed(2));
  const structuralShellKwhE =
    inputs.chemistry === 'hybrid_lfp'
      ? 10 * (preset.cartridge_kwh_e ?? 1.5) // 10× 1.5 kWh_e baseline cartridges = 15.0 kWh_e
      : (481 * (preset.cartridge_kwh_e ?? (preset.wh_per_tile / 1000)));
  const tilesPer48vString =
    inputs.chemistry === 'hybrid_lfp'
      ? 1
      : inputs.chemistry === 'chalmers_nife'
        ? 11 // 11S = 56.1 V peak (< 60 V SELV!)
        : Math.max(1, Math.round(TARGET_SYSTEM_VOLTAGE_V / Math.max(1.2, preset.tile_v)));
  const stringVoltageV = Number(
    (inputs.chemistry === 'hybrid_lfp' ? 51.2 : tilesPer48vString * preset.tile_v).toFixed(1),
  );
  const parallelStrings =
    inputs.chemistry === 'hybrid_lfp' ? 10 : Math.max(1, Math.floor(481 / tilesPer48vString));

  // Closed-loop 60 m borehole ground-source cooling (radon-sealed)
  const subsoilTempC = cooling.subsoil_temp_c ?? 14.5;
  const boreholeDepthM = cooling.borehole_depth_m ?? 60;
  const baseCoolingKw = cooling.cooling_capacity_kw ?? 3.5;
  const blockCoolingActive =
    inputs.diverterMode === 'cool_floor_blocks' ||
    (inputs.seasonMode === 'summer_cool' && inputs.diverterMode !== 'bypass');
  const subsoilCoolingKw =
    inputs.diverterMode === 'cool_floor_blocks'
      ? Number((baseCoolingKw * 1.0).toFixed(2))
      : baseCoolingKw;

  const floorConditioningLabel =
    inputs.diverterMode === 'heat_floor'
      ? 'Underfloor Heating Active'
      : inputs.diverterMode === 'cool_floor_blocks'
        ? '115 mm Chase Cooling Active'
        : 'Direct Bypass';

  // Honest V4 mixed-BOM intermodal freight (derived strictly from universal_logistics!)
  const wallSku = logistics.skus?.find((s) => s.sku === 'type2_wall');
  const blockMassKg = wallSku?.piece_mass_kg ?? metrics.block_catalog?.type2_wall?.mass_kg ?? home.block_mass_kg ?? 35.1;
  const totalHomeMassNetT = outpost.net_mass_t;
  const totalHomeMassTonnes = outpost.gross_mass_t;
  const pickupBedBlocks = wallSku?.blocks_per_pallet ?? home.pickup_bed_blocks ?? 18;
  const pickupPayloadKg = wallSku?.pallet_gross_kg ?? home.pickup_bed_mass_kg ?? 654;
  const palletsPerHome = outpost.total_pallets;
  const pickupTripsForHome = palletsPerHome; // 1 pallet per half-ton pickup trip!
  const semiTruckBlocks = wallSku?.semi_53ft_pallets
    ? wallSku.semi_53ft_pallets * wallSku.blocks_per_pallet
    : (logistics.semi_53ft_pallets ?? 31) * pickupBedBlocks;
  const semiCapT = logistics.semi_53ft_payload_cap_t ?? logistics.semi_53ft_cap_t ?? 20.4;
  const semiPayloadKg = Math.round(semiCapT * 1000);
  const semiLoadsForHome = outpost.semi_53ft_count;
  const iso40HcRailCount = outpost.iso40_hc_rail_count;

  const rem = metrics.remediation_physics;

  return {
    thermalCoreMode,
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
    flueZMaxMm,
    solarPvKw,
    groundPvKw,
    totalPvKw,
    windTurbineKw,
    dailyWinterLoadKwhTh,
    dailyRenewableThermalChargeKwh,
    winterAutonomyDaysCoreOnly,
    pelletBonusDays,
    winterAutonomyDaysTotal,
    totalBlocks,
    chemistry: inputs.chemistry,
    chemistryLabel: preset.label,
    whPerLActive,
    whPerLGross,
    structuralShellKwhE,
    tilesPer48vString,
    stringVoltageV,
    parallelStrings,
    subsoilTempC,
    subsoilCoolingKw,
    boreholeDepthM,
    blockCoolingActive,
    floorConditioningLabel,
    blockMassKg,
    totalHomeMassNetT,
    totalHomeMassTonnes,
    pickupBedBlocks,
    pickupPayloadKg,
    pickupTripsForHome,
    semiTruckBlocks,
    semiPayloadKg,
    semiLoadsForHome,
    iso40HcRailCount,
    palletsPerHome,
    ptTieRodsCount: rem?.seismic_pt_rods ?? home.pt_tie_rods_count ?? 12,
    ptClampingKn: rem?.seismic_clamp_force_kn ?? home.pt_clamping_kn ?? 969.6,
  };
}

export interface ThermalRoomInputs {
  carbonTempC: number;
  thermalCoreMode?: ThermalCoreMode;
  seasonMode: SeasonHvacMode;
  dhwDemandActive: boolean;
  pelletBackupActive: boolean;
}

export type DhwHeatSource = 'standby' | 'carbon_core' | 'pellet_burner';

export interface ThermalRoomResult {
  thermalCoreMode: ThermalCoreMode;
  vaultRValue: number;
  partitionRValue: number;
  partitionThicknessMm: number;
  // V4 honest two-stage thermal accounting (never hides vault self-discharge!)
  vaultStandbyLossW: number;
  vaultSelfDischargePctPerDay: number;
  habitableZoneHeatLeakW: number;
  summerDamperLeakageW: number;
  standbyLossW: number; // equals habitableZoneHeatLeakW (explicitly paired with vaultStandbyLossW!)
  dhwTankGal: number;
  dhwTankL: number;
  dhwSetpointF: number;
  dhwTmvOutputF: number;
  dhwRecoveryKwhTh: number;
  dhwRecoveryWinterKwhTh: number;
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

/**
 * V4 Honest Two-Stage Thermal Room Physics (docs/V4_REMEDIATION_SPEC.md §7.2):
 * - Stage 1 (Vault Self-Discharge): 909 W (1.84%/day @ 1,200 °C N2-graphite, R-114 silica)
 *   OR 568 W (1.15%/day @ 750 °C air-stable MgO, R-103 silica).
 * - Stage 2 (Habitable House Leak): 77.0 W across 6-sided R-42 room held <= 40 °C by DHW preheat + summer vent!
 * - Summer Damper Leakage: 27–60 W (honestly reported, never 0.0 W).
 * - DHW: 140 °F (60 °C ASHRAE 188) tempered to 120 °F via TMV (13.6 kWh_th summer / 16.5 kWh_th winter).
 */
export function computeThermalRoomMetrics(
  inputs: ThermalRoomInputs,
  metrics: TileMetrics,
): ThermalRoomResult {
  const home = resolveHomeMetrics(metrics);
  const tr = resolveThermalRoomMetrics(metrics);
  const core = home.carbon_thermal_core;
  const sources = home.charging_sources;

  const thermalCoreMode: ThermalCoreMode = inputs.thermalCoreMode ?? 'n2_graphite';
  const vaultRValue = thermalCoreMode === 'mgo_brick' ? 103 : tr.vault_r_value ?? 114;
  const partitionRValue = tr.partition_r_value ?? tr.R_value_imperial ?? 42;
  const partitionThicknessMm = tr.partition_wall_t_mm ?? tr.partition_thickness_mm ?? 280;

  const refVaultLossW =
    thermalCoreMode === 'mgo_brick'
      ? metrics.remediation_physics?.mgo_alt_standby_loss_w ?? tr.mgo_vault_standby_loss_w ?? 568
      : metrics.remediation_physics?.vault_standby_loss_w ?? tr.vault_standby_loss_w ?? 909;
  const refSelfDisPct =
    thermalCoreMode === 'mgo_brick'
      ? metrics.remediation_physics?.mgo_alt_self_discharge_pct_day ?? tr.mgo_self_discharge_pct_per_day ?? 1.15
      : metrics.remediation_physics?.vault_self_discharge_pct_day ?? tr.vault_self_discharge_pct_day ?? tr.vault_self_discharge_pct_per_day ?? 1.84;
  const habitableZoneHeatLeakW = metrics.remediation_physics?.habitable_zone_heat_leak_w ?? tr.habitable_zone_heat_leak_w ?? 77.0;
  const summerDamperLeakageW = metrics.remediation_physics?.summer_damper_leakage_w ?? tr.summer_damper_leakage_w ?? 44;

  const dhwTankGal = tr.dhw_tank_gal ?? 80;
  const dhwTankL = tr.dhw_tank_l ?? 300;
  const dhwSetpointF = tr.dhw_setpoint_f ?? 140;
  const dhwTmvOutputF = tr.dhw_tmv_output_f ?? 120;
  const dhwRecoveryKwhTh = tr.dhw_recovery_kwh_th ?? 13.6;
  const dhwRecoveryWinterKwhTh = tr.dhw_recovery_winter_kwh_th ?? 16.5;
  const winterFloorDamperLeakagePct = tr.winter_floor_damper_leakage_pct ?? 0.4;
  const pelletCoHeatTargets = tr.pellet_co_heat_targets ?? [
    'n2_graphite_hx',
    'dhw_on_demand',
    'winter_floor_plenum',
  ];

  const minUsableTempC = core.min_usable_temp_c ?? 250;
  const peakRefTempC =
    thermalCoreMode === 'mgo_brick' ? 750 : Math.max(minUsableTempC + 100, core.peak_temp_c ?? 1200);
  const carbonTempC = Math.max(40, Math.min(1400, inputs.carbonTempC));

  const tempRatio = Math.max(0.05, (carbonTempC - 40) / Math.max(100, peakRefTempC - 40));
  const vaultStandbyLossW = Number((refVaultLossW * tempRatio).toFixed(0));
  const vaultSelfDischargePctPerDay = Number((refSelfDisPct * tempRatio).toFixed(2));

  const carbonCp = thermalCoreMode === 'mgo_brick' ? 1.18 : core.cp_kj_kg_k ?? core.cp_kj_per_kg_k ?? 1.4;
  const carbonMassKg = thermalCoreMode === 'mgo_brick' ? 3797 : core.mass_kg ?? 3200;
  const usableKwhTh = (carbonMassKg * carbonCp * Math.max(0, carbonTempC - minUsableTempC)) / 3600;
  const activeRecoveryKwh = inputs.seasonMode === 'winter_heat' ? dhwRecoveryWinterKwhTh : dhwRecoveryKwhTh;
  const dhwRecoveriesAvailable =
    activeRecoveryKwh > 0 ? Math.max(0, Math.floor(usableKwhTh / activeRecoveryKwh)) : 0;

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

  const isSummer = inputs.seasonMode === 'summer_cool';
  const winterFloorDamperOpen = !isSummer;
  const winterFloorDamperLabel = isSummer
    ? 'SEALED CLOSED (0% Active)'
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
    thermalCoreMode,
    vaultRValue,
    partitionRValue,
    partitionThicknessMm,
    vaultStandbyLossW,
    vaultSelfDischargePctPerDay,
    habitableZoneHeatLeakW,
    summerDamperLeakageW: isSummer ? summerDamperLeakageW : 0,
    standbyLossW: habitableZoneHeatLeakW,
    dhwTankGal,
    dhwTankL,
    dhwSetpointF,
    dhwTmvOutputF,
    dhwRecoveryKwhTh,
    dhwRecoveryWinterKwhTh,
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
