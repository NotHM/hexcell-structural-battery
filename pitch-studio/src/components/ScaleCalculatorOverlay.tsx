import React from 'react';
import {
  BatteryCharging,
  Boxes,
  DollarSign,
  Droplets,
  Eye,
  Flame,
  Home,
  Layers,
  Lock,
  ShieldCheck,
  Snowflake,
  Sun,
  Truck,
  Unlock,
  Volume2,
  Wind,
  Wrench,
  X,
  Zap,
} from 'lucide-react';
import type {
  ChemistryId,
  DiverterMode,
  SeasonHvacMode,
  TileMetrics,
  UserOverrides,
} from '../types/pitch';
import {
  computeHomeSystemMetrics,
  computeScaleMetrics,
  computeThermalRoomMetrics,
} from '../engine/ScaleCalculator';

export type SimulatorTab = 'home' | 'patio';

export interface ScaleCalculatorOverlayProps {
  activeTab: SimulatorTab;
  onChangeTab: (tab: SimulatorTab) => void;
  // Patio/Plaza inputs
  areaM2: number;
  thicknessMm: number;
  chemistry: ChemistryId;
  // 3-Level LEGO Home + V3 Insulated Thermal Room inputs
  solarPvKw: number;
  windTurbineKw: number;
  carbonTempC: number;
  pelletBackupActive: boolean;
  seasonMode: SeasonHvacMode;
  diverterMode: DiverterMode;
  dhwDemandActive: boolean;
  thermalRoomXray: boolean;
  // Shared
  metrics: TileMetrics;
  availableDetourIds: string[];
  onChangeArea: (areaM2: number) => void;
  onChangeThickness: (thicknessMm: number) => void;
  onChangeChemistry: (chemistry: ChemistryId) => void;
  onSetOverride: (patch: Partial<UserOverrides>) => void;
  onPlayInsight?: (reactionId: string) => void;
  onClose?: () => void;
}

const AREA_PRESETS = [
  { label: '35 m²', sub: 'Backyard', value: 35 },
  { label: '100 m²', sub: 'Patio', value: 100 },
  { label: '400 m²', sub: 'Courtyard', value: 400 },
  { label: '1,000 m²', sub: 'Plaza', value: 1000 },
];

const CHEMISTRY_OPTIONS: Array<{ id: ChemistryId; short: string; tag: string }> = [
  { id: 'chalmers_nife', short: 'Chalmers Ni–Fe', tag: 'Rechargeable' },
  { id: 'mit_ec3', short: 'MIT ec³', tag: 'Supercap' },
  { id: 'interdigitated_3dcp', short: 'Interdigitated', tag: 'Low R_int' },
];

export const ScaleCalculatorOverlay: React.FC<ScaleCalculatorOverlayProps> = ({
  activeTab,
  onChangeTab,
  areaM2,
  thicknessMm,
  chemistry,
  solarPvKw,
  windTurbineKw,
  carbonTempC,
  pelletBackupActive,
  seasonMode,
  diverterMode,
  dhwDemandActive,
  thermalRoomXray,
  metrics,
  availableDetourIds,
  onChangeArea,
  onChangeThickness,
  onChangeChemistry,
  onSetOverride,
  onPlayInsight,
  onClose,
}) => {
  const patioResult = computeScaleMetrics({ areaM2, thicknessMm, chemistry }, metrics);
  const homeResult = computeHomeSystemMetrics(
    {
      solarPvKw,
      windTurbineKw,
      carbonTempC,
      pelletBackupActive,
      seasonMode,
      diverterMode,
      chemistry,
    },
    metrics,
  );
  const thermalRoom = computeThermalRoomMetrics(
    {
      carbonTempC,
      seasonMode,
      dhwDemandActive,
      pelletBackupActive,
    },
    metrics,
  );

  const powerwallBarPct = Math.min(100, patioResult.powerwallUnits * 50);

  const hasDetour = (id: string) => availableDetourIds.includes(id);

  const homeInsight =
    seasonMode === 'summer_cool' && dhwDemandActive && hasDetour('calc_dhw_summer')
      ? { id: 'calc_dhw_summer', label: 'Hear Summer DHW & Sealed Damper' }
      : chemistry === 'mit_ec3' && hasDetour('calc_mit_ec3')
        ? { id: 'calc_mit_ec3', label: 'Hear Engineer on MIT ec³ Shell' }
        : hasDetour('calc_home_winter')
          ? { id: 'calc_home_winter', label: 'Hear Basement Thermal Autonomy' }
          : hasDetour('detour_carbon_thermal')
            ? { id: 'detour_carbon_thermal', label: 'Hear R-42 Thermal Room Physics' }
            : null;

  const patioInsight =
    chemistry === 'mit_ec3' && hasDetour('calc_mit_ec3')
      ? { id: 'calc_mit_ec3', label: 'Hear Engineer on MIT ec³' }
      : areaM2 >= 450 && hasDetour('calc_plaza')
        ? { id: 'calc_plaza', label: 'Hear Plaza Scale Analysis' }
        : hasDetour('calc_patio')
          ? { id: 'calc_patio', label: 'Hear Patio Backup Breakdown' }
          : null;

  return (
    <aside
      data-testid="scale-calculator-overlay"
      className="pointer-events-auto w-[348px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-slate-700/80 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 text-slate-100"
    >
      {/* Header + 2-Tab Switcher (compact so full Tab 1 fits cleanly at 1280x720) */}
      <div className="px-3 py-1.5 border-b border-slate-800/80 bg-gradient-to-r from-sky-500/10 via-transparent to-amber-500/10 space-y-1">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-sky-400 truncate">
            {activeTab === 'home' ? (
              <Home className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            ) : (
              <BatteryCharging className="w-3.5 h-3.5 text-sky-400 shrink-0" />
            )}
            <span className="truncate">
              {activeTab === 'home' ? '3-Level LEGO Home Simulator' : 'Patio / Plaza Array Simulator'}
            </span>
          </div>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close simulator"
              className="p-0.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800/80 transition shrink-0"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        {/* 2 Clean Simulator Tabs */}
        <div className="grid grid-cols-2 gap-1 rounded-xl border border-slate-800 bg-studio-950/80 p-0.5 text-[11px]">
          <button
            type="button"
            data-testid="tab-home-simulator"
            onClick={() => onChangeTab('home')}
            className={`flex items-center justify-center gap-1.5 py-0.5 rounded-lg font-semibold transition ${
              activeTab === 'home'
                ? 'bg-amber-500/25 text-amber-200 border border-amber-400/50'
                : 'text-slate-400 hover:text-slate-200 border border-transparent'
            }`}
          >
            <Home className="w-3 h-3" />
            3-Level Home
          </button>
          <button
            type="button"
            data-testid="tab-patio-simulator"
            onClick={() => onChangeTab('patio')}
            className={`flex items-center justify-center gap-1.5 py-0.5 rounded-lg font-semibold transition ${
              activeTab === 'patio'
                ? 'bg-sky-500/25 text-sky-200 border border-sky-400/50'
                : 'text-slate-400 hover:text-slate-200 border border-transparent'
            }`}
          >
            <Boxes className="w-3 h-3" />
            Patio / Plaza
          </button>
        </div>
      </div>

      {activeTab === 'home' ? (
        <div className="p-2 space-y-1">
          {/* Hero Thermal + Shell Dual-Storage KPI Grid */}
          <div className="grid grid-cols-2 gap-1.5">
            <div className="rounded-lg border border-amber-500/35 bg-studio-950/85 px-2 py-1">
              <div className="flex items-center justify-between text-[9px] uppercase tracking-wider text-amber-300 leading-none">
                <span className="flex items-center gap-1">
                  <Flame className="w-2.5 h-2.5" /> Carbon Core
                </span>
                <span className="font-mono">{Math.round(homeResult.carbonTempC)} °C</span>
              </div>
              <div className="mt-0.5 flex items-baseline gap-1">
                <span className="text-sm font-bold font-mono text-white leading-none">
                  {Math.round(homeResult.carbonCoreKwhTh).toLocaleString()}
                </span>
                <span className="text-[9px] font-semibold text-amber-400">kWh_th</span>
                <span className="ml-auto text-[9px] text-slate-400 font-mono">
                  {homeResult.winterAutonomyDaysTotal.toFixed(1)}d
                </span>
              </div>
            </div>

            <div className="rounded-lg border border-sky-500/35 bg-studio-950/85 px-2 py-1">
              <div className="flex items-center justify-between text-[9px] uppercase tracking-wider text-sky-300 leading-none">
                <span className="flex items-center gap-1">
                  <Zap className="w-2.5 h-2.5" /> 48V Shell
                </span>
                <span className="font-mono">{homeResult.totalBlocks.toLocaleString()} blk</span>
              </div>
              <div className="mt-0.5 flex items-baseline gap-1">
                <span className="text-sm font-bold font-mono text-white leading-none">
                  {homeResult.structuralShellKwhE.toFixed(1)}
                </span>
                <span className="text-[9px] font-semibold text-emerald-400">kWh_e</span>
                <span className="ml-auto text-[9px] text-slate-400 font-mono">
                  {homeResult.subsoilCoolingKw.toFixed(1)} kW
                </span>
              </div>
            </div>
          </div>

          {/* V3 Partitioned Insulated Basement Thermal Room & Strict Demand-Only Gating Card */}
          <div
            data-testid="thermal-room-status-card"
            className="rounded-lg border border-slate-700/80 bg-studio-950/85 px-2 py-1 space-y-1"
          >
            {/* Live Winter-Only Floor Damper Status Badge */}
            <div className="flex items-center justify-between gap-1.5">
              <span className="text-[9px] uppercase tracking-wider text-slate-300 font-semibold whitespace-nowrap">
                Winter Floor Damper
              </span>
              <span
                data-testid="winter-floor-damper-badge"
                className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md border font-mono text-[9px] font-semibold whitespace-nowrap ${
                  thermalRoom.winterFloorDamperOpen
                    ? 'border-amber-400/60 bg-amber-500/20 text-amber-200'
                    : 'border-sky-400/60 bg-sky-500/20 text-sky-200'
                }`}
              >
                {thermalRoom.winterFloorDamperOpen ? (
                  <Unlock className="w-2.5 h-2.5 shrink-0" />
                ) : (
                  <Lock className="w-2.5 h-2.5 shrink-0" />
                )}
                {thermalRoom.winterFloorDamperLabel}
              </span>
            </div>

            {/* On-Demand Water Heater (DHW) & Thermal Room Partition X-Ray Toggles */}
            <div className="grid grid-cols-2 gap-1 text-[10px]">
              <button
                type="button"
                data-testid="dhw-demand-toggle"
                onClick={() => onSetOverride({ dhw_demand_active: !dhwDemandActive })}
                className={`flex items-center justify-center gap-1 py-0.5 px-1.5 rounded-md border font-semibold transition leading-tight ${
                  dhwDemandActive
                    ? 'border-rose-400/70 bg-rose-500/20 text-rose-200'
                    : 'border-slate-700 bg-studio-900/85 text-slate-300 hover:text-white'
                }`}
              >
                <Droplets className="w-3 h-3 shrink-0" />
                <span className="truncate">
                  {dhwDemandActive ? '80g DHW: ACTIVE' : 'Water Heater: OFF'}
                </span>
              </button>

              <button
                type="button"
                data-testid="thermal-room-xray-toggle"
                onClick={() => onSetOverride({ thermal_room_xray: !thermalRoomXray })}
                className={`flex items-center justify-center gap-1 py-0.5 px-1.5 rounded-md border font-semibold transition leading-tight ${
                  thermalRoomXray
                    ? 'border-sky-400/70 bg-sky-500/20 text-sky-200'
                    : 'border-slate-700 bg-studio-900/85 text-slate-300 hover:text-white'
                }`}
              >
                <Eye className="w-3 h-3 shrink-0" />
                <span className="truncate">
                  {thermalRoomXray ? 'R-42 X-Ray: ON' : 'R-42 Wall: SOLID'}
                </span>
              </button>
            </div>

            {/* Compact R-42 Standby Loss, Floor Output & DHW Source Telemetry */}
            <div className="flex items-center justify-between text-[9px] font-mono text-slate-400 leading-none">
              <span>R-{thermalRoom.partitionRValue}: {Math.round(thermalRoom.standbyLossW)} W</span>
              <span className={thermalRoom.floorHeatOutputKw === 0 ? 'text-sky-300' : 'text-amber-300'}>
                Floor: {thermalRoom.floorHeatOutputKw.toFixed(1)} kW
              </span>
              <span className={dhwDemandActive ? 'text-rose-300' : 'text-slate-500'}>
                {!dhwDemandActive
                  ? `${thermalRoom.dhwRecoveriesAvailable}× 80g`
                  : thermalRoom.dhwHeatSource === 'pellet_burner'
                    ? 'DHW: Pellet'
                    : 'DHW: Carbon'}
              </span>
            </div>
          </div>

          {/* Compact 2-Col Solar PV + Wind Sliders & Full-Width Carbon Core Temp Slider */}
          <div className="space-y-0.5">
            <div className="grid grid-cols-2 gap-2">
              <div>
                <div className="flex items-center justify-between text-[9px] leading-none mb-0.5">
                  <span className="text-slate-300 font-medium flex items-center gap-0.5 truncate">
                    <Sun className="w-2.5 h-2.5 text-amber-400 shrink-0" /> Solar PV
                  </span>
                  <span className="font-mono font-semibold text-amber-300">{solarPvKw.toFixed(1)} kW</span>
                </div>
                <input
                  type="range"
                  min={2}
                  max={16}
                  step={0.2}
                  value={solarPvKw}
                  onChange={(e) => onSetOverride({ solar_pv_kw: Number(e.target.value) })}
                  aria-label="Rooftop Solar PV kW"
                  className="w-full accent-amber-400 h-1 bg-slate-800 rounded-lg cursor-pointer block"
                />
              </div>

              <div>
                <div className="flex items-center justify-between text-[9px] leading-none mb-0.5">
                  <span className="text-slate-300 font-medium flex items-center gap-0.5 truncate">
                    <Wind className="w-2.5 h-2.5 text-sky-400 shrink-0" /> Wind
                  </span>
                  <span className="font-mono font-semibold text-sky-300">{windTurbineKw.toFixed(1)} kW</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={5}
                  step={0.1}
                  value={windTurbineKw}
                  onChange={(e) => onSetOverride({ wind_turbine_kw: Number(e.target.value) })}
                  aria-label="Rooftop Wind Turbine kW"
                  className="w-full accent-sky-400 h-1 bg-slate-800 rounded-lg cursor-pointer block"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between text-[9px] leading-none mb-0.5">
                <span className="text-slate-300 font-medium flex items-center gap-1">
                  <Flame className="w-2.5 h-2.5 text-orange-400" /> Basement Carbon Core Temp
                </span>
                <span className="font-mono font-semibold text-orange-300">
                  {Math.round(carbonTempC).toLocaleString()} °C
                  {thermalRoom.pelletAutoAssistActive ? ' (Pellet)' : ''}
                </span>
              </div>
              <input
                type="range"
                min={200}
                max={1400}
                step={25}
                value={Math.round(carbonTempC)}
                onChange={(e) => onSetOverride({ carbon_temp_c: Number(e.target.value) })}
                aria-label="Basement Carbon Core Temperature in Celsius"
                className="w-full accent-orange-400 h-1 bg-slate-800 rounded-lg cursor-pointer block"
              />
            </div>
          </div>

          {/* Pellet Burner Backup Toggle (compact single row) */}
          <div className="flex items-center justify-between rounded-lg border border-slate-800 bg-studio-950/75 px-2 py-0.5">
            <span className="text-[10px] font-semibold text-slate-200 flex items-center gap-1 truncate">
              <Flame className="w-3 h-3 text-rose-400 shrink-0" />
              Pellet {homeResult.pelletPowerKwTh.toFixed(0)} kW ({Math.round(homeResult.pelletEfficiency * 100)}%)
              <span className="text-[9px] font-mono font-normal text-slate-400">
                · {pelletBackupActive || thermalRoom.pelletAutoAssistActive ? `+${homeResult.pelletBonusDays.toFixed(0)}d` : '<300°C auto'}
              </span>
            </span>
            <button
              type="button"
              data-testid="pellet-backup-toggle"
              onClick={() => onSetOverride({ pellet_burner_active: !pelletBackupActive })}
              className={`px-2 py-0.5 rounded-md border text-[9px] font-semibold transition shrink-0 ${
                pelletBackupActive || thermalRoom.pelletAutoAssistActive
                  ? 'border-rose-400/70 bg-rose-500/25 text-rose-200'
                  : 'border-slate-700 bg-studio-900 text-slate-400 hover:text-slate-200'
              }`}
            >
              {pelletBackupActive ? 'ACTIVE' : thermalRoom.pelletAutoAssistActive ? 'AUTO' : 'OFF'}
            </button>
          </div>

          {/* Season Mode Toggle: Winter Heat / Summer Cool / Dual Flow */}
          <div>
            <div className="flex items-center justify-between text-[9px] text-slate-400 leading-none mb-0.5">
              <span>Basement · First · Second Floor HVAC</span>
              <span className="font-mono text-sky-300">Subsoil {homeResult.subsoilTempC} °C</span>
            </div>
            <div className="grid grid-cols-3 gap-1 text-[10px]">
              {(
                [
                  ['winter_heat', 'Winter Heat', 'season-mode-winter'],
                  ['summer_cool', 'Summer Cool', 'season-mode-summer'],
                  ['dual_flow', 'Dual Flow', 'season-mode-dual'],
                ] as Array<[SeasonHvacMode, string, string]>
              ).map(([mode, label, tid]) => (
                <button
                  key={mode}
                  type="button"
                  data-testid={tid}
                  onClick={() =>
                    onSetOverride({
                      season_mode: mode,
                      diverter_mode:
                        mode === 'winter_heat'
                          ? 'heat_floor'
                          : mode === 'summer_cool'
                            ? 'cool_floor_blocks'
                            : diverterMode,
                    })
                  }
                  className={`py-0.5 px-1 rounded-md border font-semibold transition ${
                    seasonMode === mode
                      ? mode === 'winter_heat'
                        ? 'border-amber-400/70 bg-amber-500/20 text-amber-200'
                        : mode === 'summer_cool'
                          ? 'border-sky-400/70 bg-sky-500/20 text-sky-200'
                          : 'border-emerald-400/70 bg-emerald-500/20 text-emerald-200'
                      : 'border-slate-800 bg-studio-950/65 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Plumber-Accessible Directional Airflow Diverter Toggle */}
          <div className="rounded-lg border border-slate-800 bg-studio-950/75 px-2 py-1 space-y-0.5">
            <div className="flex items-center justify-between text-[9px] leading-none">
              <span className="text-slate-200 font-semibold flex items-center gap-1">
                <Wrench className="w-2.5 h-2.5 text-sky-400" /> Plumber Airflow Diverter
              </span>
              <span className="font-mono text-emerald-300">
                {diverterMode === 'cool_floor_blocks'
                  ? '90° Cool'
                  : diverterMode === 'heat_floor'
                    ? '0° Heat'
                    : '45° Bypass'}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-1 text-[9px]">
              {(
                [
                  ['heat_floor', 'Heat Floor', 'plumber-diverter-heat'],
                  ['cool_floor_blocks', 'Cool Floor & Blocks', 'plumber-diverter-cool'],
                  ['bypass', 'Bypass', 'plumber-diverter-bypass'],
                ] as Array<[DiverterMode, string, string]>
              ).map(([mode, label, tid]) => (
                <button
                  key={mode}
                  type="button"
                  data-testid={tid}
                  onClick={() => onSetOverride({ diverter_mode: mode })}
                  className={`py-0.5 px-1 rounded-md border font-medium leading-tight transition ${
                    diverterMode === mode
                      ? mode === 'heat_floor'
                        ? 'border-amber-400/70 bg-amber-500/20 text-amber-200'
                        : mode === 'cool_floor_blocks'
                          ? 'border-sky-400/70 bg-sky-500/20 text-sky-200'
                          : 'border-emerald-400/70 bg-emerald-500/20 text-emerald-200'
                      : 'border-slate-800 bg-studio-900/80 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          {/* Compact Logistics Strip */}
          <div className="rounded-md bg-studio-950/75 border border-slate-800/80 px-2 py-0.5 flex items-center justify-between text-[9px] font-mono">
            <span className="flex items-center gap-1 text-amber-300">
              <Truck className="w-2.5 h-2.5 shrink-0" />
              Pickup: {homeResult.pickupBedBlocks} blk
            </span>
            <span className="text-slate-600">|</span>
            <span className="text-sky-300">Semi: {homeResult.semiTruckBlocks.toLocaleString()} blk</span>
            <span className="text-slate-600">|</span>
            <span className="text-emerald-300 flex items-center gap-0.5">
              <Snowflake className="w-2.5 h-2.5" /> 0 Gantry
            </span>
          </div>

          {onPlayInsight && homeInsight && (
            <button
              type="button"
              onClick={() => onPlayInsight(homeInsight.id)}
              className="w-full flex items-center justify-center gap-1.5 px-2 py-0.5 rounded-lg border border-emerald-400/50 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 text-[10px] font-medium transition"
            >
              <Volume2 className="w-3 h-3 text-emerald-400" />
              {homeInsight.label}
            </button>
          )}
        </div>
      ) : (
        <div className="p-3 space-y-2">
          {/* Hero Patio Energy Readout */}
          <div className="rounded-xl border border-slate-700/60 bg-studio-950/80 p-2.5">
            <div className="flex items-baseline justify-between">
              <span className="text-[10px] uppercase tracking-wider text-slate-400">
                Structural Energy Bank
              </span>
              <span className="text-[10px] font-mono text-emerald-400">
                {patioResult.whPerTile.toFixed(2)} Wh/block
              </span>
            </div>
            <div className="mt-0.5 flex items-baseline gap-1.5">
              <span className="text-2xl font-bold font-mono tracking-tight text-white">
                {patioResult.totalEnergyKwh < 10
                  ? patioResult.totalEnergyKwh.toFixed(2)
                  : patioResult.totalEnergyKwh.toFixed(1)}
              </span>
              <span className="text-xs font-semibold text-amber-400">kWh</span>
              <span className="ml-auto text-[11px] font-mono text-slate-300">
                {patioResult.powerwallUnits.toFixed(2)}× Powerwall
              </span>
            </div>

            <div className="mt-1.5">
              <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-sky-400 via-emerald-400 to-amber-400 transition-all duration-300"
                  style={{ width: `${Math.max(4, powerwallBarPct)}%` }}
                />
              </div>
              <div className="mt-0.5 flex justify-between text-[9px] text-slate-400">
                <span>0 kWh</span>
                <span>13.5 kWh (1× Home Pack)</span>
                <span>27+ kWh</span>
              </div>
            </div>
          </div>

          {/* Area Slider + Presets */}
          <div>
            <div className="flex items-center justify-between text-[11px] mb-1">
              <span className="text-slate-300 font-medium">Paved Surface Area</span>
              <span className="font-mono font-semibold text-sky-300">
                {Math.round(patioResult.areaM2).toLocaleString()} m²
              </span>
            </div>
            <input
              type="range"
              min={20}
              max={1000}
              step={5}
              value={Math.round(areaM2)}
              onChange={(e) => onChangeArea(Number(e.target.value))}
              aria-label="Patio area in square meters"
              className="w-full accent-sky-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
            />
            <div className="grid grid-cols-4 gap-1 mt-1.5">
              {AREA_PRESETS.map((p) => {
                const active = Math.abs(areaM2 - p.value) <= 5;
                return (
                  <button
                    key={p.value}
                    type="button"
                    onClick={() => onChangeArea(p.value)}
                    className={`px-1 py-0.5 rounded-lg border text-center transition ${
                      active
                        ? 'border-sky-400/80 bg-sky-500/20 text-sky-200'
                        : 'border-slate-800 bg-studio-950/60 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                    }`}
                  >
                    <div className="text-[10px] font-mono font-semibold leading-tight">{p.label}</div>
                    <div className="text-[9px] opacity-75 leading-tight">{p.sub}</div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Block Thickness Slider */}
          <div>
            <div className="flex items-center justify-between text-[11px] mb-0.5">
              <span className="text-slate-300 font-medium flex items-center gap-1">
                <Layers className="w-3 h-3 text-slate-400" /> Block Thickness
              </span>
              <span className="font-mono font-semibold text-amber-300">{thicknessMm} mm</span>
            </div>
            <input
              type="range"
              min={50}
              max={100}
              step={5}
              value={thicknessMm}
              onChange={(e) => onChangeThickness(Number(e.target.value))}
              aria-label="Block thickness in millimeters"
              className="w-full accent-amber-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
            />
          </div>

          {/* Chemistry Preset Selector */}
          <div>
            <div className="text-[11px] text-slate-300 font-medium mb-1">Chemistry Architecture</div>
            <div className="grid grid-cols-3 gap-1">
              {CHEMISTRY_OPTIONS.map((opt) => {
                const active = chemistry === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => onChangeChemistry(opt.id)}
                    className={`px-1.5 py-1 rounded-lg border text-left transition ${
                      active
                        ? 'border-emerald-400/80 bg-emerald-500/20 text-emerald-100'
                        : 'border-slate-800 bg-studio-950/60 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                    }`}
                  >
                    <div className="text-[10px] font-semibold truncate leading-tight">{opt.short}</div>
                    <div className="text-[9px] text-slate-400 leading-tight">{opt.tag}</div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Compact Telemetry Metrics Grid */}
          <div className="grid grid-cols-2 gap-1.5 text-[11px]">
            <div className="rounded-lg bg-studio-950/75 border border-slate-800/80 px-2 py-1.5">
              <div className="flex items-center gap-1 text-[9px] text-slate-400">
                <Boxes className="w-3 h-3 text-sky-400 shrink-0" /> Hex Blocks &amp; Mass
              </div>
              <div className="font-mono font-semibold text-white leading-tight mt-0.5">
                {patioResult.tileCount.toLocaleString()} blocks
              </div>
              <div className="text-[9px] font-mono text-slate-400 leading-tight">
                {patioResult.concreteVolumeM3.toFixed(1)} m³ · {patioResult.totalMassTonnes.toFixed(1)} t
              </div>
            </div>

            <div className="rounded-lg bg-studio-950/75 border border-slate-800/80 px-2 py-1.5">
              <div className="flex items-center gap-1 text-[9px] text-slate-400">
                <Zap className="w-3 h-3 text-amber-400 shrink-0" /> 48V Solar Topology
              </div>
              <div className="font-mono font-semibold text-white leading-tight mt-0.5">
                {patioResult.tilesPer48vString}S × {patioResult.parallelStrings}P
              </div>
              <div className="text-[9px] font-mono text-slate-400 leading-tight">
                {patioResult.stringVoltageV.toFixed(1)} V · {patioResult.peakPowerKw.toFixed(1)} kW pk
              </div>
            </div>

            <div className="rounded-lg bg-studio-950/75 border border-slate-800/80 px-2 py-1.5">
              <div className="flex items-center gap-1 text-[9px] text-slate-400">
                <ShieldCheck className="w-3 h-3 text-emerald-400 shrink-0" /> Structural &amp; Life
              </div>
              <div className="font-mono font-semibold text-white leading-tight mt-0.5">
                {patioResult.compressiveStrengthMpa} MPa
              </div>
              <div className="text-[9px] font-mono text-slate-400 leading-tight">
                {patioResult.cycles.toLocaleString()}+ cyc · 0% fire
              </div>
            </div>

            <div className="rounded-lg bg-studio-950/75 border border-slate-800/80 px-2 py-1.5">
              <div className="flex items-center gap-1 text-[9px] text-slate-400">
                <DollarSign className="w-3 h-3 text-amber-300 shrink-0" /> Dual-Use Est. Cost
              </div>
              <div className="font-mono font-semibold text-white leading-tight mt-0.5">
                ${Math.round(patioResult.estimatedCostUsd).toLocaleString()}
              </div>
              <div className="text-[9px] font-mono text-slate-400 leading-tight">
                Includes paving
              </div>
            </div>
          </div>

          {onPlayInsight && patioInsight && (
            <button
              type="button"
              onClick={() => onPlayInsight(patioInsight.id)}
              className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl border border-emerald-400/50 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 text-[11px] font-medium transition"
            >
              <Volume2 className="w-3.5 h-3.5 text-emerald-400" />
              {patioInsight.label}
            </button>
          )}
        </div>
      )}
    </aside>
  );
};
