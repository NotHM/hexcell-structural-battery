import React from 'react';
import {
  BatteryCharging,
  Boxes,
  Droplets,
  Eye,
  Flame,
  Home,
  Lock,
  ShieldCheck,
  Snowflake,
  Sun,
  TrainFront,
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
  ThermalCoreMode,
  TileMetrics,
  UserOverrides,
} from '../types/pitch';
import {
  computeHomeSystemMetrics,
  computeShelterSkuAMetrics,
  computeThermalRoomMetrics,
} from '../engine/ScaleCalculator';

export type SimulatorTab = 'shelter' | 'outpost';

export interface ScaleCalculatorOverlayProps {
  activeTab: SimulatorTab;
  onChangeTab: (tab: SimulatorTab) => void;
  // SKU A Shelter inputs
  cartridgeCount: number;
  onChangeCartridgeCount: (count: number) => void;
  chemistry: ChemistryId;
  // SKU A+B 3-Level Outpost inputs
  solarPvKw: number;
  groundPvKw: number;
  windTurbineKw: number;
  carbonTempC: number;
  thermalCoreMode: ThermalCoreMode;
  pelletBackupActive: boolean;
  seasonMode: SeasonHvacMode;
  diverterMode: DiverterMode;
  dhwDemandActive: boolean;
  thermalRoomXray: boolean;
  // Shared
  metrics: TileMetrics;
  availableDetourIds: string[];
  onChangeChemistry: (chemistry: ChemistryId) => void;
  onSetOverride: (patch: Partial<UserOverrides>) => void;
  onPlayInsight?: (reactionId: string) => void;
  onClose?: () => void;
}

const SHELTER_CHEMISTRY_OPTIONS: Array<{ id: ChemistryId; short: string; tag: string }> = [
  { id: 'hybrid_lfp', short: 'Hybrid LFP', tag: 'UL 9540A' },
  { id: 'chalmers_nife', short: 'Ni–Fe', tag: 'Aqueous' },
  { id: 'mit_ec3', short: 'MIT ec³', tag: 'Supercap' },
];

export const ScaleCalculatorOverlay: React.FC<ScaleCalculatorOverlayProps> = ({
  activeTab,
  onChangeTab,
  cartridgeCount,
  onChangeCartridgeCount,
  chemistry,
  solarPvKw,
  groundPvKw,
  windTurbineKw,
  carbonTempC,
  thermalCoreMode,
  pelletBackupActive,
  seasonMode,
  diverterMode,
  dhwDemandActive,
  thermalRoomXray,
  metrics,
  availableDetourIds,
  onChangeChemistry,
  onSetOverride,
  onPlayInsight,
  onClose,
}) => {
  const shelterResult = computeShelterSkuAMetrics(
    { cartridgeCount, chemistry },
    metrics,
  );
  const homeResult = computeHomeSystemMetrics(
    {
      solarPvKw,
      groundPvKw,
      windTurbineKw,
      carbonTempC,
      thermalCoreMode,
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
      thermalCoreMode,
      seasonMode,
      dhwDemandActive,
      pelletBackupActive,
    },
    metrics,
  );

  const hasDetour = (id: string) => availableDetourIds.includes(id);

  const shelterInsight = hasDetour('calc_shelter_sku_a')
    ? { id: 'calc_shelter_sku_a', label: 'Hear SKU A Shelter Logistics' }
    : hasDetour('detour_universal_logistics')
      ? { id: 'detour_universal_logistics', label: 'Hear Rail / Semi / Pickup Math' }
      : null;

  const outpostInsight =
    seasonMode === 'summer_cool' && dhwDemandActive && hasDetour('calc_dhw_summer')
      ? { id: 'calc_dhw_summer', label: 'Hear Summer Damper & 140°F DHW' }
      : hasDetour('calc_outpost_sku_b')
        ? { id: 'calc_outpost_sku_b', label: 'Hear 2-Semi Outpost (SKU A+B)' }
        : hasDetour('calc_outpost_winter')
          ? { id: 'calc_outpost_winter', label: 'Hear Honest 909 W vs 77 W Math' }
          : hasDetour('detour_thermal_room')
            ? { id: 'detour_thermal_room', label: 'Hear Two-Stage R-42 Thermal Room' }
            : null;

  return (
    <aside
      data-testid="scale-calculator-overlay"
      className="pointer-events-auto w-[356px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-slate-700/80 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 text-slate-100"
    >
      {/* Header + 2-Tab Switcher: Tab 1 = Shelter (SKU A), Tab 2 = 3-Level Outpost (A+B) */}
      <div className="px-3 py-1.5 border-b border-slate-800/80 bg-gradient-to-r from-emerald-500/15 via-transparent to-amber-500/15 space-y-1">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-emerald-300 truncate">
            {activeTab === 'shelter' ? (
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
            ) : (
              <Home className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            )}
            <span className="truncate">
              {activeTab === 'shelter'
                ? 'SKU A — Tactical / Telecom Shelter'
                : 'SKU A+B — 3-Level Outpost'}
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

        <div className="grid grid-cols-2 gap-1 rounded-xl border border-slate-800 bg-studio-950/80 p-0.5 text-[10px]">
          <button
            type="button"
            data-testid="tab-shelter-simulator"
            onClick={() => onChangeTab('shelter')}
            className={`flex items-center justify-center gap-1 py-1 px-1 rounded-lg font-semibold transition whitespace-nowrap ${
              activeTab === 'shelter'
                ? 'bg-emerald-500/25 text-emerald-100 border border-emerald-400/50'
                : 'text-slate-400 hover:text-slate-200 border border-transparent'
            }`}
          >
            <ShieldCheck className="w-3 h-3 shrink-0" />
            Shelter (SKU A)
          </button>
          <button
            type="button"
            data-testid="tab-outpost-simulator"
            onClick={() => onChangeTab('outpost')}
            className={`flex items-center justify-center gap-1 py-1 px-1 rounded-lg font-semibold transition whitespace-nowrap ${
              activeTab === 'outpost'
                ? 'bg-amber-500/25 text-amber-100 border border-amber-400/50'
                : 'text-slate-400 hover:text-slate-200 border border-transparent'
            }`}
          >
            <Home className="w-3 h-3 shrink-0" />
            3-Level Outpost (A+B)
          </button>
        </div>
      </div>

      {activeTab === 'shelter' ? (
        <div className="p-2.5 space-y-1.5">
          {/* Hero KPI Grid: Energy & Intermodal Shipment */}
          <div className="grid grid-cols-2 gap-1.5">
            <div className="rounded-lg border border-emerald-500/35 bg-studio-950/85 px-2 py-1.5">
              <div className="flex items-center justify-between text-[9px] uppercase tracking-wider text-emerald-300 leading-none">
                <span className="flex items-center gap-1">
                  <BatteryCharging className="w-2.5 h-2.5" /> Drop-In Bank
                </span>
                <span className="font-mono">{shelterResult.rtePct}% RTE</span>
              </div>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-base font-bold font-mono text-white leading-none">
                  {shelterResult.totalCartridgeKwhE >= 1
                    ? shelterResult.totalCartridgeKwhE.toFixed(1)
                    : shelterResult.totalCartridgeKwhE.toFixed(2)}
                </span>
                <span className="text-[10px] font-semibold text-emerald-400">kWh_e</span>
              </div>
              <div className="text-[9px] font-mono text-slate-400 mt-0.5">
                {shelterResult.peakVoltageV.toFixed(1)} V pk (&lt;60 V SELV)
              </div>
            </div>

            <div className="rounded-lg border border-sky-500/35 bg-studio-950/85 px-2 py-1.5">
              <div className="flex items-center justify-between text-[9px] uppercase tracking-wider text-sky-300 leading-none">
                <span className="flex items-center gap-1">
                  <Boxes className="w-2.5 h-2.5" /> 1-Story Shell
                </span>
                <span className="font-mono">{shelterResult.spec.footprint_m2} m²</span>
              </div>
              <div className="mt-1 flex items-baseline gap-1">
                <span className="text-base font-bold font-mono text-white leading-none">
                  {shelterResult.totalMassGrossT.toFixed(2)}
                </span>
                <span className="text-[10px] font-semibold text-sky-400">t gross</span>
              </div>
              <div className="text-[9px] font-mono text-slate-400 mt-0.5">
                {shelterResult.totalPallets} pallets · &le;{shelterResult.maxPalletGrossKg} kg
              </div>
            </div>
          </div>

          {/* Cartridge Slider */}
          <div className="rounded-lg border border-slate-800 bg-studio-950/80 px-2.5 py-1.5">
            <div className="flex items-center justify-between text-[10px] mb-1">
              <span className="text-slate-200 font-medium flex items-center gap-1">
                <Zap className="w-3 h-3 text-amber-400" /> Slide-In Sealed Cartridges
              </span>
              <span className="font-mono font-semibold text-emerald-300">
                {shelterResult.cartridgeCount}× {shelterResult.cartridgeUnitKwhE >= 1 ? `${shelterResult.cartridgeUnitKwhE} kWh_e` : `${Math.round(shelterResult.cartridgeUnitKwhE * 1000)} Wh`}
              </span>
            </div>
            <input
              type="range"
              min={4}
              max={24}
              step={1}
              value={cartridgeCount}
              onChange={(e) => onChangeCartridgeCount(Number(e.target.value))}
              aria-label="Number of slide-in energy cartridges"
              className="w-full accent-emerald-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
            />
            <div className="mt-1 flex justify-between text-[9px] font-mono text-slate-400">
              <span>Zero combustion</span>
              <span>Tool-free swap &le;${shelterResult.swapCostUsd}</span>
            </div>
          </div>

          {/* Chemistry Selector + Honest Active vs Gross Wh/L */}
          <div>
            <div className="flex items-center justify-between text-[10px] text-slate-300 font-medium mb-1">
              <span>Cartridge Chemistry</span>
              <span className="font-mono text-[9px] text-amber-300">
                Active {shelterResult.whPerLActive} · Gross {shelterResult.whPerLGross} Wh/L
              </span>
            </div>
            <div className="grid grid-cols-3 gap-1">
              {SHELTER_CHEMISTRY_OPTIONS.map((opt) => {
                const active = chemistry === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    data-testid={`shelter-chem-${opt.id}`}
                    onClick={() => onChangeChemistry(opt.id)}
                    className={`px-1.5 py-1 rounded-lg border text-left transition ${
                      active
                        ? 'border-emerald-400/80 bg-emerald-500/20 text-emerald-100'
                        : 'border-slate-800 bg-studio-950/75 text-slate-400 hover:border-slate-700 hover:text-slate-200'
                    }`}
                  >
                    <div className="text-[10px] font-semibold truncate leading-tight">{opt.short}</div>
                    <div className="text-[9px] opacity-80 leading-tight">{opt.tag}</div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Intermodal Logistics Proof Grid */}
          <div className="grid grid-cols-2 gap-1.5 text-[10px] font-mono">
            <div className="rounded-lg border border-slate-800 bg-studio-950/80 px-2 py-1.5">
              <div className="flex items-center gap-1 text-[9px] text-sky-300">
                <TrainFront className="w-3 h-3 shrink-0" /> 40&apos; ISO HC Rail
              </div>
              <div className="text-xs font-bold text-white mt-0.5">
                {shelterResult.iso40HcRailCount} container
              </div>
              <div className="text-[9px] text-slate-400">
                500 mi: ~${shelterResult.freight500miRailUsd}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-studio-950/80 px-2 py-1.5">
              <div className="flex items-center gap-1 text-[9px] text-amber-300">
                <Truck className="w-3 h-3 shrink-0" /> 53&apos; Semi Flatbed
              </div>
              <div className="text-xs font-bold text-white mt-0.5">
                {shelterResult.semi53ftCount} semi ({shelterResult.totalPallets}/32 spots)
              </div>
              <div className="text-[9px] text-slate-400">
                500 mi: ~${shelterResult.freight500miSemiUsd}
              </div>
            </div>
          </div>

          {/* BOM & Cost Summary */}
          <div className="rounded-lg border border-slate-800/90 bg-studio-950/80 px-2.5 py-1.5 text-[10px] space-y-0.5">
            <div className="flex items-center justify-between text-slate-200 font-semibold">
              <span>Incremental Cartridge BOM</span>
              <span className="font-mono text-emerald-300">
                ${Math.round(shelterResult.incrementalBatteryCostUsd).toLocaleString()}
              </span>
            </div>
            <div className="text-[9px] text-slate-400 leading-snug">
              {shelterResult.spec.bom_summary}
            </div>
            <div className="text-[9px] text-emerald-300 font-mono pt-0.5">
              Half-ton pickup last-mile: {shelterResult.halfTonPickupRelayOk ? 'PASS (<=712 kg)' : 'CHECK'} · Zero gantry
            </div>
          </div>

          {onPlayInsight && shelterInsight && (
            <button
              type="button"
              onClick={() => onPlayInsight(shelterInsight.id)}
              className="w-full flex items-center justify-center gap-1.5 px-2.5 py-1 rounded-lg border border-emerald-400/50 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 text-[10px] font-medium transition"
            >
              <Volume2 className="w-3 h-3 text-emerald-400" />
              {shelterInsight.label}
            </button>
          )}
        </div>
      ) : (
        <div className="p-2 space-y-1">
          {/* Hero Thermal + Shell Dual-Storage KPI Grid */}
          <div className="grid grid-cols-2 gap-1.5">
            <div className="rounded-lg border border-amber-500/35 bg-studio-950/85 px-2 py-1">
              <div className="flex items-center justify-between text-[9px] uppercase tracking-wider text-amber-300 leading-none">
                <span className="flex items-center gap-1">
                  <Flame className="w-2.5 h-2.5" />
                  {thermalCoreMode === 'mgo_brick' ? 'MgO Core' : 'N2 Graphite'}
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
                  <Zap className="w-2.5 h-2.5" /> SELV Bank
                </span>
                <span className="font-mono">{homeResult.stringVoltageV} V</span>
              </div>
              <div className="mt-0.5 flex items-baseline gap-1">
                <span className="text-sm font-bold font-mono text-white leading-none">
                  {homeResult.structuralShellKwhE >= 1
                    ? homeResult.structuralShellKwhE.toFixed(1)
                    : homeResult.structuralShellKwhE.toFixed(2)}
                </span>
                <span className="text-[9px] font-semibold text-emerald-400">kWh_e</span>
                <span className="ml-auto text-[9px] text-slate-400 font-mono">
                  {homeResult.boreholeDepthM}m loop
                </span>
              </div>
            </div>
          </div>

          {/* Core Mode Switcher: 1,200 °C N2-Graphite vs 750 °C Air-Stable MgO */}
          <div className="grid grid-cols-2 gap-1 text-[9px] font-mono">
            <button
              type="button"
              data-testid="core-mode-n2"
              onClick={() => onSetOverride({ thermal_core_mode: 'n2_graphite', carbon_temp_c: 1200 })}
              className={`py-0.5 px-1.5 rounded-md border font-semibold transition ${
                thermalCoreMode === 'n2_graphite'
                  ? 'border-orange-400/75 bg-orange-500/20 text-orange-200'
                  : 'border-slate-800 bg-studio-950/75 text-slate-400 hover:text-white'
              }`}
            >
              1,200°C N2 Canister
            </button>
            <button
              type="button"
              data-testid="core-mode-mgo"
              onClick={() => onSetOverride({ thermal_core_mode: 'mgo_brick', carbon_temp_c: 750 })}
              className={`py-0.5 px-1.5 rounded-md border font-semibold transition ${
                thermalCoreMode === 'mgo_brick'
                  ? 'border-emerald-400/75 bg-emerald-500/20 text-emerald-200'
                  : 'border-slate-800 bg-studio-950/75 text-slate-400 hover:text-white'
              }`}
            >
              750°C MgO Brick Alt
            </button>
          </div>

          {/* V4 Honest Two-Stage Thermal Room Status Card (BOTH Vault Self-Discharge AND Habitable House Leak!) */}
          <div
            data-testid="thermal-room-status-card"
            className="rounded-lg border border-slate-700/80 bg-studio-950/85 px-2 py-1 space-y-1"
          >
            <div className="grid grid-cols-2 gap-1 text-[9px] font-mono">
              <div className="rounded bg-studio-900/90 border border-orange-500/30 px-1.5 py-0.5">
                <div className="text-orange-300 leading-none">Vault Self-Disch.</div>
                <div data-testid="vault-standby-loss-readout" className="text-[11px] font-bold text-white leading-tight">
                  {thermalRoom.vaultStandbyLossW} W <span className="text-[9px] font-normal text-orange-200">({thermalRoom.vaultSelfDischargePctPerDay}%/d)</span>
                </div>
              </div>
              <div className="rounded bg-studio-900/90 border border-emerald-500/30 px-1.5 py-0.5">
                <div className="text-emerald-300 leading-none">Habitable Leak</div>
                <div data-testid="habitable-leak-readout" className="text-[11px] font-bold text-white leading-tight">
                  {thermalRoom.habitableZoneHeatLeakW} W <span className="text-[9px] font-normal text-emerald-200">(6-side R-{thermalRoom.partitionRValue})</span>
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between gap-1">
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
                  {dhwDemandActive ? `140°F DHW: ON` : '140°F DHW: OFF'}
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

            <div className="flex items-center justify-between text-[9px] font-mono text-slate-400 leading-none">
              <span>{thermalRoom.dhwTankGal}g · {thermalRoom.dhwRecoveriesAvailable}× rec</span>
              <span className={thermalRoom.summerDamperLeakageW > 0 ? 'text-sky-300' : 'text-amber-300'}>
                {thermalRoom.summerDamperLeakageW > 0
                  ? `Damp leak: ${thermalRoom.summerDamperLeakageW} W`
                  : `Floor: ${thermalRoom.floorHeatOutputKw.toFixed(1)} kW`}
              </span>
              <span className="text-emerald-300">R-{thermalRoom.vaultRValue} vault</span>
            </div>
          </div>

          {/* Honest 4.0 kW Rooftop PV + Optional Ground PV + 0.75 kW Wind Sliders */}
          <div className="space-y-1 pt-0.5">
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <div className="flex items-center justify-between text-[9px] leading-tight mb-0.5">
                  <span className="text-slate-300 font-medium flex items-center gap-0.5 truncate">
                    <Sun className="w-2.5 h-2.5 text-amber-400 shrink-0" /> Roof PV (max 4.0)
                  </span>
                  <span className="font-mono font-semibold text-amber-300 shrink-0">{solarPvKw.toFixed(1)} kW</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={4.0}
                  step={0.4}
                  value={Math.min(4.0, solarPvKw)}
                  onChange={(e) => onSetOverride({ solar_pv_kw: Number(e.target.value) })}
                  aria-label="Rooftop Solar PV kW (honest 4.0 kW roof limit)"
                  className="w-full accent-amber-400 h-3.5 bg-transparent rounded-lg cursor-pointer block"
                />
              </div>

              <div>
                <div className="flex items-center justify-between text-[9px] leading-tight mb-0.5">
                  <span className="text-slate-300 font-medium flex items-center gap-0.5 truncate">
                    <Wind className="w-2.5 h-2.5 text-sky-400 shrink-0" /> Wind (rated)
                  </span>
                  <span className="font-mono font-semibold text-sky-300 shrink-0">{windTurbineKw.toFixed(2)} kW</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={2.5}
                  step={0.25}
                  value={windTurbineKw}
                  onChange={(e) => onSetOverride({ wind_turbine_kw: Number(e.target.value) })}
                  aria-label="Wind Turbine kW"
                  className="w-full accent-sky-400 h-3.5 bg-transparent rounded-lg cursor-pointer block"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <div className="flex items-center justify-between text-[9px] leading-tight mb-0.5">
                  <span className="text-slate-300 font-medium truncate">+ Ground PV</span>
                  <span className="font-mono text-amber-200 shrink-0">{groundPvKw.toFixed(1)} kW</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={8.0}
                  step={0.4}
                  value={groundPvKw}
                  onChange={(e) => onSetOverride({ ground_pv_kw: Number(e.target.value) })}
                  aria-label="Optional Ground-Mount Solar PV kW"
                  className="w-full accent-amber-300 h-3.5 bg-transparent rounded-lg cursor-pointer block"
                />
              </div>
              <div>
                <div className="flex items-center justify-between text-[9px] leading-tight mb-0.5">
                  <span className="text-slate-300 font-medium truncate">Core Temp</span>
                  <span className="font-mono text-orange-300 shrink-0">{Math.round(carbonTempC)} °C</span>
                </div>
                <input
                  type="range"
                  min={250}
                  max={1350}
                  step={25}
                  value={Math.round(carbonTempC)}
                  onChange={(e) => onSetOverride({ carbon_temp_c: Number(e.target.value) })}
                  aria-label="Thermal Core Temperature in Celsius"
                  className="w-full accent-orange-400 h-3.5 bg-transparent rounded-lg cursor-pointer block"
                />
              </div>
            </div>
          </div>

          {/* Season Mode Toggle: Exact Floor Names */}
          <div>
            <div className="flex items-center justify-between text-[9px] text-slate-400 leading-none mb-0.5">
              <span>Basement · Ground · Second Floor</span>
              <span className="font-mono text-sky-300">60 m Loop · {homeResult.subsoilTempC} °C</span>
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

          {/* Plumber Airflow Diverter */}
          <div className="rounded-lg border border-slate-800 bg-studio-950/75 px-2 py-1 space-y-0.5">
            <div className="flex items-center justify-between text-[9px] leading-none">
              <span className="text-slate-200 font-semibold flex items-center gap-1">
                <Wrench className="w-2.5 h-2.5 text-sky-400" /> Plumber Diverter (115 mm Chase)
              </span>
              <span className="font-mono text-emerald-300">
                {diverterMode === 'cool_floor_blocks'
                  ? 'Cool'
                  : diverterMode === 'heat_floor'
                    ? 'Heat'
                    : 'Bypass'}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-1 text-[9px]">
              {(
                [
                  ['heat_floor', 'Heat Floor', 'plumber-diverter-heat'],
                  ['cool_floor_blocks', 'Cool Chases', 'plumber-diverter-cool'],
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

          {/* Honest Outpost Mixed-BOM Logistics Strip */}
          <div className="rounded-md bg-studio-950/75 border border-slate-800/80 px-2 py-0.5 flex items-center justify-between text-[9px] font-mono">
            <span className="flex items-center gap-1 text-amber-300">
              <Truck className="w-2.5 h-2.5 shrink-0" />
              {homeResult.semiLoadsForHome} semis ({homeResult.totalHomeMassTonnes.toFixed(1)} t)
            </span>
            <span className="text-slate-600">|</span>
            <span className="text-sky-300">{homeResult.palletsPerHome} pal</span>
            <span className="text-slate-600">|</span>
            <span className="text-emerald-300 flex items-center gap-0.5">
              <Snowflake className="w-2.5 h-2.5" /> Flue {(homeResult.flueZMaxMm / 1000).toFixed(1)}m
            </span>
          </div>

          {onPlayInsight && outpostInsight && (
            <button
              type="button"
              onClick={() => onPlayInsight(outpostInsight.id)}
              className="w-full flex items-center justify-center gap-1.5 px-2 py-0.5 rounded-lg border border-emerald-400/50 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 text-[10px] font-medium transition"
            >
              <Volume2 className="w-3 h-3 text-emerald-400" />
              {outpostInsight.label}
            </button>
          )}
        </div>
      )}
    </aside>
  );
};
