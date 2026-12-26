import React from 'react';
import {
  Activity,
  ArrowLeft,
  Calculator,
  Compass,
  Factory,
  FileText,
  Grid2x2,
  Layers,
  Maximize2,
  Minimize2,
  Package,
  Pause,
  Play,
  PlugZap,
  Replace,
  RotateCcw,
  ShieldCheck,
  SkipBack,
  SkipForward,
  SlidersHorizontal,
  Sparkles,
  Subtitles,
  TrainFront,
  Truck,
  Video,
  Volume2,
  VolumeX,
  Wrench,
  Zap,
} from 'lucide-react';
import type {
  CatalogBlockNodeId,
  ChemistryId,
  DiverterMode,
  LayerInspectInfo,
  LogisticsFocusMode,
  ProjectedHotspot,
  RoomBuildStage,
  SceneMode,
  StoryScript,
  TileMetrics,
  Toolpath3DCP,
  UserOverrides,
} from '../types/pitch';
import type { CompiledTimeline, DirectorSnapshot } from '../engine/DirectorTimeline';
import { resolveLogisticsMetrics } from '../engine/ScaleCalculator';
import { FALLBACK_BLOCK_CATALOG_METRICS, FALLBACK_FACTORY_METRICS } from '../data/fallbackData';
import { HotspotOverlay } from './HotspotOverlay';
import { ScaleCalculatorOverlay, type SimulatorTab } from './ScaleCalculatorOverlay';
import { EndCardOverlay } from './EndCardOverlay';

export interface VideoPlayerHUDProps {
  script: StoryScript;
  timeline: CompiledTimeline;
  snapshot: DirectorSnapshot;
  metrics: TileMetrics;
  toolpath: Toolpath3DCP;
  projectedHotspots: ProjectedHotspot[];
  hoveredLayer: LayerInspectInfo | null;
  selectedCatalogBlock: CatalogBlockNodeId | null;
  captionsEnabled: boolean;
  muted: boolean;
  isFullscreen: boolean;
  drawerOpen: boolean;
  calculatorOpen: boolean;
  simulatorTab: SimulatorTab;
  cartridgeCount: number;
  audienceMode: 'investor' | 'explorer';
  onSelectCatalogBlock: (nodeId: CatalogBlockNodeId) => void;
  onTogglePlay: () => void;
  onSeek: (timeS: number) => void;
  onSkip: (deltaS: number) => void;
  onSelectAct: (actId: string) => void;
  onEnterDetour: (detourId: string) => void;
  onReturnFromDetour: () => void;
  onResumeAutoCamera: () => void;
  onToggleCaptions: () => void;
  onToggleMute: () => void;
  onToggleFullscreen: () => void;
  onToggleDrawer: () => void;
  onToggleCalculator: () => void;
  onOpenAudit: () => void;
  onOpenScriptDrawer: () => void;
  onChangeSimulatorTab: (tab: SimulatorTab) => void;
  onChangeCartridgeCount: (count: number) => void;
  onChangeAudienceMode: (mode: 'investor' | 'explorer') => void;
  onSetOverride: (patch: Partial<UserOverrides>, resetCamera?: boolean) => void;
  onClearOverrides: () => void;
  onEnterSandbox: () => void;
  onExitSandbox: () => void;
}

function formatTime(sec: number): string {
  const safe = Math.max(0, Math.floor(sec));
  const m = Math.floor(safe / 60);
  const s = safe % 60;
  return `${m}:${s.toString().padStart(2, '0')}`;
}

const QUICK_MODE_PILLS: Array<{
  id: SceneMode;
  label: string;
  patch: Partial<UserOverrides>;
}> = [
  {
    id: 'factory_line',
    label: 'Factory Line',
    patch: { mode: 'factory_line', factory_charge_progress: 0.9, explode: 0, cutaway: 0 },
  },
  {
    id: 'universal_logistics',
    label: 'Rail/Semi/Pickup',
    patch: { mode: 'universal_logistics', logistics_focus: 'flow', explode: 0, cutaway: 0 },
  },
  {
    id: 'block_catalog_plug',
    label: '4 Block Types',
    patch: { mode: 'block_catalog_plug', plug_explode: 0.45, show_outlet_power: true, explode: 0, cutaway: 0 },
  },
  {
    id: 'lego_home_3level',
    label: '3-Room Home',
    patch: { mode: 'lego_home_3level', room_build_stage: 'all', explode: 0, cutaway: 0 },
  },
  {
    id: 'basement_thermal_hvac',
    label: 'Thermal Room',
    patch: { mode: 'basement_thermal_hvac', thermal_room_xray: true, dhw_demand_active: true, explode: 0, cutaway: 0 },
  },
  {
    id: 'mold_kit',
    label: 'DIY Mold',
    patch: { mode: 'mold_kit', explode: 0.4, cutaway: 0 },
  },
];

const ROOM_BUILD_STEPS: Array<{ id: RoomBuildStage; label: string }> = [
  { id: 'basement', label: '1. Basement' },
  { id: 'ground', label: '2. Ground Floor' },
  { id: 'second', label: '3. Second Floor' },
  { id: 'all', label: 'All 3 Rooms' },
];

const LOGISTICS_FOCUS_OPTIONS: Array<{ id: LogisticsFocusMode; label: string }> = [
  { id: 'rail', label: 'Rail' },
  { id: 'semi', label: 'Semi' },
  { id: 'pickup', label: 'Pickup' },
  { id: 'flow', label: 'Intermodal Flow' },
];

const DETOUR_SHORT_LABELS: Record<string, string> = {
  detour_factory_vs_3dcp: 'Factory Scale',
  detour_universal_logistics: 'Rail · Semi · Pickup',
  detour_four_block_types: '4 Block Types',
  detour_outlet_wiring: 'NEC Art. 604',
  detour_thermal_room: 'Thermal Room',
  detour_shark_phd_audit: 'Audit Fixes',
};

function formatDetourPillLabel(id: string, badge: string, title: string): string {
  if (DETOUR_SHORT_LABELS[id]) return DETOUR_SHORT_LABELS[id];
  if (badge && badge.length <= 20) return badge;
  return title
    .split(/\s+/)
    .slice(0, 3)
    .join(' ')
    .replace(/[,:;.\-–—]+$/, '');
}

interface CatalogSpecCardData {
  nodeId: CatalogBlockNodeId;
  shortLabel: string;
  badge: string;
  title: string;
  dims: string;
  highlights: string;
  connectorSpec: string;
  accent: string;
}

function getCatalogSpecCards(metrics: TileMetrics): CatalogSpecCardData[] {
  const cat = {
    ...FALLBACK_BLOCK_CATALOG_METRICS,
    ...(metrics.block_catalog ?? {}),
  };
  const acDcClear = cat.ac_dc_clearance_mm ?? cat.outlet_ac_dc_clearance_mm ?? 24;
  const t1 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type1_floor_roof, ...(cat.type1_floor_roof ?? {}) };
  const t2 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type2_wall, ...(cat.type2_wall ?? {}) };
  const t2o = { ...FALLBACK_BLOCK_CATALOG_METRICS.type2_wall_outlet, ...(cat.type2_wall_outlet ?? {}) };
  const t3 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type3_door_single, ...(cat.type3_door_single ?? {}) };
  const t4 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type4_door_double, ...(cat.type4_door_double ?? {}) };

  return [
    {
      nodeId: 'cat_floor_block',
      shortLabel: 'Type 1A/1B: Deck',
      badge: 'TYPE 1A/1B · FLOOR / ROOF',
      title: t1.label ?? 'Type 1A Paver & 1B PT Cassette',
      dims: `1A: 60 mm (9.6 kg) · 1B: 580×480×160 mm (43.1 kg)`,
      highlights: `1B spans 5.44 m (Δ_LL = L/905, FS = 1.51) · 16/pal = 712 kg`,
      connectorSpec: t1.connector_spec ?? 'Ø22 mm PT ducts · 115 mm open utility chases',
      accent: 'text-sky-300',
    },
    {
      nodeId: 'cat_wall_block',
      shortLabel: 'Type 2: Hollow Wall',
      badge: 'TYPE 2 · HOLLOW-CORE WALL',
      title: t2.label ?? 'Hollow-Core Structural Wall Block',
      dims: `${t2.width_mm ?? 580} × ${t2.depth_mm ?? 280} × ${t2.height_mm ?? 350} mm · ${(t2.mass_kg ?? 35.1).toFixed(1)} kg`,
      highlights: `67.6% hollow · Ø28 mm M20 Duplex PT ducts · 1.5 kWh_e cartridge`,
      connectorSpec: t2.connector_spec ?? '969.6 kN seismic clamping · 50-yr concrete decoupled from battery',
      accent: 'text-slate-200',
    },
    {
      nodeId: 'cat_outlet_block',
      shortLabel: 'Type 2-O: NEC 604 Outlet',
      badge: 'TYPE 2-O · NEC ART. 604 OUTLET',
      title: t2o.label ?? 'Front-Accessible Outlet Wall Block',
      dims: `${t2o.width_mm ?? 580} × ${t2o.depth_mm ?? 280} × ${t2o.height_mm ?? 350} mm`,
      highlights: `Snap-cover steel raceway · >= ${acDcClear} mm steel AC/DC barrier · 100 W USB-C`,
      connectorSpec: t2o.connector_spec ?? 'Zero buried AC splices · AFCI/GFCI & exterior E-stop',
      accent: 'text-emerald-300',
    },
    {
      nodeId: 'cat_door_single',
      shortLabel: 'Type 3: KD Single',
      badge: 'TYPE 3 · KD SINGLE DOOR (6 PCS)',
      title: t3.label ?? 'KD Bolted Single Door Kit',
      dims: `${t3.clear_w_mm ?? 914}×${t3.clear_h_mm ?? 2080} mm · ${(t3.mass_kg ?? 295).toFixed(0)} kg (max 74 kg/pc)`,
      highlights: `4 mm steel jamb stiffeners · HSS lintel w/ 25 mm fire cover`,
      connectorSpec: t3.connector_spec ?? '1 pallet (317 kg gross, zero overhang)',
      accent: 'text-sky-300',
    },
    {
      nodeId: 'cat_door_double',
      shortLabel: 'Type 4: KD Double',
      badge: 'TYPE 4 · KD DOUBLE DOOR (8 PCS)',
      title: t4.label ?? 'KD Bolted Double Door Kit',
      dims: `${t4.clear_w_mm ?? 1828}×${t4.clear_h_mm ?? 2080} mm · ${(t4.mass_kg ?? 450).toFixed(0)} kg (max 76 kg/pc)`,
      highlights: `Spliced HSS 200×100×6.3 lintel (φMn = 69.9 kNm)`,
      connectorSpec: t4.connector_spec ?? '1 pallet (472 kg gross, zero overhang)',
      accent: 'text-amber-300',
    },
  ];
}

export const VideoPlayerHUD: React.FC<VideoPlayerHUDProps> = ({
  script,
  timeline,
  snapshot,
  metrics,
  toolpath,
  projectedHotspots,
  hoveredLayer,
  selectedCatalogBlock,
  captionsEnabled,
  muted,
  isFullscreen,
  drawerOpen,
  calculatorOpen,
  simulatorTab,
  cartridgeCount,
  audienceMode,
  onSelectCatalogBlock,
  onTogglePlay,
  onSeek,
  onSkip,
  onSelectAct,
  onEnterDetour,
  onReturnFromDetour,
  onResumeAutoCamera,
  onToggleCaptions,
  onToggleMute,
  onToggleFullscreen,
  onToggleDrawer,
  onToggleCalculator,
  onOpenAudit,
  onOpenScriptDrawer,
  onChangeSimulatorTab,
  onChangeCartridgeCount,
  onChangeAudienceMode,
  onSetOverride,
  onClearOverrides,
  onEnterSandbox,
  onExitSandbox,
}) => {
  const activeVoice = script.voices[snapshot.activeSpeaker] ?? {
    label: 'Lead Narrator',
    role: 'HexCell V4 Pitch',
    color: '#56B4E9',
  };
  const speakerColor = activeVoice.color ?? '#56B4E9';
  const eff = snapshot.effectiveSceneState;

  const factory = { ...FALLBACK_FACTORY_METRICS, ...(metrics.factory_manufacturing ?? {}) };
  const fBlocksPerHr = factory.blocks_per_hr_per_line ?? factory.blocks_per_hr ?? 240;
  const fConvCost = factory.conversion_cost_per_block_usd ?? factory.conversion_cost_usd_per_block ?? 2.02;
  const fKitHours = factory.kit_hours_1880_blocks ?? factory.hours_per_1880_kit ?? 7.83;
  const fRackSlots = factory.pogo_rack_slots ?? factory.charge_rack_slots ?? 80;
  const fRackKw = factory.precharge_power_kw_ac ?? factory.charge_rack_power_kw ?? 3.26;
  const fEisSweepS = factory.eis_rapid_sweep_s ?? 18;
  const fSteamTempC = factory.steam_cure_temp_c ?? 62;
  const fKilnM2 = factory.kiln_footprint_m2 ?? 29;
  const logistics = resolveLogisticsMetrics(metrics);
  const railDoorMm = logistics.rail_iso40_hc_door_h_mm ?? logistics.iso40_hc_door_mm ?? 2585;
  const railCapT = logistics.rail_iso40_payload_cap_t ?? logistics.iso40_hc_rail_cap_t ?? 26.5;
  const semiCapT = logistics.semi_53ft_payload_cap_t ?? logistics.semi_53ft_cap_t ?? 20.4;
  const halfTonCapKg = logistics.pickup_halfton_cap_kg ?? logistics.half_ton_pickup_cap_kg ?? 750;
  const shelterRailCount = logistics.shelter_1story_33m2?.rail_hc40 ?? logistics.shelter_sku_a?.iso40_hc_rail_count ?? 1;
  const shelterGrossT = logistics.shelter_1story_33m2?.gross_t ?? logistics.shelter_sku_a?.gross_mass_t ?? 19.12;
  const outpostGrossT = logistics.outpost_3level_100m2?.gross_t ?? logistics.outpost_sku_ab?.gross_mass_t ?? 38.85;

  const isAct5 =
    snapshot.activeAct?.id === 'act5_modular_rooms' ||
    snapshot.activeAct?.index === 4;

  const showCalculator =
    calculatorOpen ||
    eff.mode === 'basement_thermal_hvac' ||
    isAct5;

  const hasOverrides = Object.keys(snapshot.userOverrides).length > 0;
  const availableDetourIds = Object.keys(timeline.detours);

  const catalogCards = getCatalogSpecCards(metrics);
  const activeCatalogCard =
    catalogCards.find(
      (c) =>
        c.nodeId === selectedCatalogBlock ||
        (selectedCatalogBlock === 'cat_roof_block' && c.nodeId === 'cat_floor_block') ||
        (selectedCatalogBlock === 'cat_plug_connectors' && c.nodeId === 'cat_outlet_block'),
    ) ?? catalogCards[2];

  const isSwapOutActive = eff.home_swap_offset > 0.4 || eff.hotswap_lift > 0.4;
  const isPlugExploded = eff.plug_explode > 0.35;

  const handleTriggerBlockSwapOut = () => {
    onSetOverride(
      {
        mode: 'lego_home_3level',
        room_build_stage: 'all',
        home_level_ground: true,
        home_swap_offset: eff.home_swap_offset > 0.4 ? 0 : 1,
      },
      eff.mode !== 'lego_home_3level' && eff.mode !== 'basement_thermal_hvac',
    );
  };

  // Strictly single-row top 6 detours at 1280px
  const quickBarDetours = timeline.detourList.slice(0, 6);

  return (
    <div className="pointer-events-none fixed inset-0 z-20 flex flex-col justify-between select-none">
      {/* Subtle cinema top & bottom gradient scrims */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-studio-950/85 via-studio-950/35 to-transparent" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-48 bg-gradient-to-t from-studio-950/95 via-studio-950/55 to-transparent" />

      {/* 3D Floating Hotspots & Hover Layer Tooltip */}
      {!snapshot.isEnded && (
        <HotspotOverlay
          hotspots={projectedHotspots}
          hoveredLayer={hoveredLayer}
          onSelectDetour={onEnterDetour}
        />
      )}

      {/* TOP BAR (strictly single-row at 1280px) */}
      <header className="relative z-20 flex items-center justify-between gap-2 px-4 py-2 sm:px-5">
        <div className="pointer-events-auto flex items-center gap-2 min-w-0">
          {/* HexCell V4 Brand Badge */}
          <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl border border-slate-700/75 bg-studio-900/85 backdrop-blur-md whitespace-nowrap shrink-0">
            <svg viewBox="0 0 24 24" className="w-4 h-4 text-amber-400 shrink-0" fill="none">
              <polygon
                points="12,2 21,7 21,17 12,22 3,17 3,7"
                stroke="currentColor"
                strokeWidth="2"
                fill="rgba(230,159,0,0.16)"
              />
              <circle cx="12" cy="12" r="3" fill="#56B4E9" />
            </svg>
            <div className="flex items-baseline gap-1.5 leading-none">
              <span className="text-xs font-bold tracking-wide text-white">HEXCELL</span>
              <span className="text-[10px] font-mono text-emerald-300">V4</span>
            </div>
          </div>

          {/* Current Act / Mode Indicator */}
          {snapshot.isSandbox ? (
            <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl border border-emerald-400/40 bg-emerald-500/15 backdrop-blur-md whitespace-nowrap shrink-0">
              <Compass className="w-3.5 h-3.5 text-emerald-300" />
              <span className="text-xs font-semibold text-emerald-200">Free-Roam CAD</span>
              <button
                type="button"
                onClick={onExitSandbox}
                className="ml-1 text-[11px] underline text-emerald-300 hover:text-white"
              >
                Back to Film
              </button>
            </div>
          ) : snapshot.activeAct ? (
            <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-slate-800/80 bg-studio-900/80 backdrop-blur-md max-w-[230px] xl:max-w-[260px] min-w-0">
              <span className="font-mono text-[11px] font-semibold text-sky-400 shrink-0 whitespace-nowrap">
                ACT 0{snapshot.activeAct.index + 1}/0{timeline.acts.length}
              </span>
              <span className="text-slate-600 shrink-0">·</span>
              <span className="text-xs font-medium text-slate-200 truncate">
                {snapshot.activeAct.title}
              </span>
            </div>
          ) : null}

          {/* Honest V4 KPI Strip */}
          {audienceMode === 'investor' && (
            <div className="hidden xl:flex items-center gap-2 px-2.5 py-1.5 rounded-xl border border-slate-800/80 bg-studio-900/80 backdrop-blur-md text-[10px] font-mono text-slate-300 whitespace-nowrap shrink-0">
              <span className="text-amber-300">{fBlocksPerHr} blk/hr</span>
              <span className="text-slate-600">|</span>
              <span className="text-emerald-300">&le;{logistics.max_pallet_gross_kg} kg/pal</span>
              <span className="text-slate-600">|</span>
              <span className="text-sky-300">909 W / 77 W</span>
            </div>
          )}
        </div>

        {/* Right Action Pills (Single Row) */}
        <div className="pointer-events-auto flex items-center gap-1.5 shrink-0 whitespace-nowrap">
          {snapshot.cameraOverride && !snapshot.isSandbox && (
            <button
              type="button"
              data-testid="resume-auto-camera-btn"
              onClick={onResumeAutoCamera}
              className="flex items-center gap-1 px-2 py-1.5 rounded-full border border-amber-400/60 bg-amber-500/20 hover:bg-amber-500/30 text-amber-200 text-[11px] font-semibold backdrop-blur-md shadow-lg transition whitespace-nowrap shrink-0"
            >
              <Video className="w-3 h-3 shrink-0" />
              Resume Camera
            </button>
          )}

          {/* Sleek Shark & PhD Audit Button */}
          <button
            type="button"
            data-testid="shark-audit-btn"
            onClick={onOpenAudit}
            className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-emerald-400/60 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 text-xs font-semibold backdrop-blur-md transition whitespace-nowrap shrink-0"
          >
            <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">Shark &amp; PhD Audit</span>
          </button>

          {/* Audience Lens Toggle */}
          <div className="hidden lg:flex items-center rounded-xl border border-slate-800 bg-studio-900/85 p-0.5 backdrop-blur-md text-[11px] shrink-0">
            <button
              type="button"
              onClick={() => onChangeAudienceMode('investor')}
              className={`px-2 py-1 rounded-lg font-medium transition whitespace-nowrap ${
                audienceMode === 'investor'
                  ? 'bg-sky-500/25 text-sky-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Investor
            </button>
            <button
              type="button"
              onClick={() => onChangeAudienceMode('explorer')}
              className={`px-2 py-1 rounded-lg font-medium transition whitespace-nowrap ${
                audienceMode === 'explorer'
                  ? 'bg-sky-500/25 text-sky-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Explorer
            </button>
          </div>

          {/* Live SKU A / SKU A+B Simulator Toggle */}
          <button
            type="button"
            data-testid="simulator-toggle-btn"
            onClick={onToggleCalculator}
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium backdrop-blur-md transition whitespace-nowrap shrink-0 ${
              showCalculator
                ? 'border-sky-400/75 bg-sky-500/25 text-sky-100'
                : 'border-slate-700/75 bg-studio-900/85 text-slate-300 hover:text-white'
            }`}
          >
            <Calculator className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">Simulator</span>
          </button>

          {/* CAD Controls Drawer Toggle */}
          <button
            type="button"
            data-testid="cad-drawer-toggle"
            onClick={onToggleDrawer}
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium backdrop-blur-md transition whitespace-nowrap shrink-0 ${
              drawerOpen
                ? 'border-amber-400/75 bg-amber-500/25 text-amber-100'
                : 'border-slate-700/75 bg-studio-900/85 text-slate-300 hover:text-white'
            }`}
          >
            <SlidersHorizontal className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">CAD Controls</span>
          </button>
        </div>
      </header>

      {/* INTERACTIVE MODE SWITCHER STRIPS (Zero Overlap, Compact Single Pill Row) */}
      {!snapshot.isEnded && !snapshot.activeDetour && eff.mode === 'universal_logistics' && (
        <div className="pointer-events-auto relative z-20 mx-auto mt-0.5 flex items-center gap-1 rounded-full border border-slate-700/80 bg-studio-900/90 p-1 backdrop-blur-md shadow-lg">
          {LOGISTICS_FOCUS_OPTIONS.map((opt) => {
            const active = eff.logistics_focus === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                data-testid={`logistics-focus-${opt.id}`}
                onClick={() => onSetOverride({ logistics_focus: opt.id }, true)}
                className={`px-3 py-1 rounded-full text-[11px] font-semibold transition whitespace-nowrap ${
                  active
                    ? opt.id === 'rail'
                      ? 'bg-sky-500/25 text-sky-100 border border-sky-400/70'
                      : opt.id === 'semi'
                        ? 'bg-amber-500/25 text-amber-100 border border-amber-400/70'
                        : opt.id === 'pickup'
                          ? 'bg-emerald-500/25 text-emerald-100 border border-emerald-400/70'
                          : 'bg-slate-700/90 text-white border border-slate-500'
                    : 'text-slate-300 hover:text-white border border-transparent'
                }`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      )}

      {!snapshot.isEnded &&
        !snapshot.activeDetour &&
        (eff.mode === 'lego_home_3level' || eff.mode === 'basement_thermal_hvac') && (
          <div
            data-testid="room-build-stepper"
            className="pointer-events-auto relative z-20 mx-auto mt-0.5 flex items-center gap-1 rounded-full border border-slate-700/80 bg-studio-900/90 p-1 backdrop-blur-md shadow-lg"
          >
            {ROOM_BUILD_STEPS.map((step) => {
              const active = eff.room_build_stage === step.id;
              return (
                <button
                  key={step.id}
                  type="button"
                  data-testid={`room-step-${step.id}`}
                  onClick={() =>
                    onSetOverride(
                      {
                        mode: step.id === 'basement' ? 'basement_thermal_hvac' : 'lego_home_3level',
                        room_build_stage: step.id,
                      },
                      false,
                    )
                  }
                  className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition whitespace-nowrap ${
                    active
                      ? 'bg-amber-500/25 text-amber-100 border border-amber-400/70'
                      : 'text-slate-300 hover:text-white border border-transparent'
                  }`}
                >
                  {step.label}
                </button>
              );
            })}
          </div>
        )}

      {/* ACTIVE INTERACTIVE DETOUR BANNER */}
      {snapshot.activeDetour && (
        <div className="pointer-events-auto relative z-20 mx-auto mt-1 max-w-xl w-[calc(100%-2rem)]">
          <div
            data-testid="active-detour-banner"
            className="rounded-2xl border border-emerald-400/50 bg-studio-900/95 backdrop-blur-xl px-4 py-2 shadow-2xl shadow-black/60 flex items-center justify-between gap-3"
          >
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-[11px] font-semibold text-emerald-300">
                <Sparkles className="w-3.5 h-3.5 shrink-0" />
                <span>{snapshot.activeDetour.badge}</span>
                <span className="text-slate-500">·</span>
                <span className="text-slate-300 truncate">{activeVoice.label}</span>
              </div>
              <div className="text-sm font-semibold text-white truncate">
                {snapshot.activeDetour.title}
              </div>
              <div className="mt-1 h-1 w-full rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-emerald-400 transition-all duration-100"
                  style={{ width: `${(snapshot.detourProgress * 100).toFixed(1)}%` }}
                />
              </div>
            </div>
            <button
              type="button"
              data-testid="return-to-pitch-btn"
              onClick={onReturnFromDetour}
              className="shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold text-xs transition"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Return to Pitch
            </button>
          </div>
        </div>
      )}

      {/* MIDDLE INTERACTIVE PANELS */}
      <div className="relative z-20 flex-1 flex items-center justify-between px-4 sm:px-6 py-1.5 min-h-0 overflow-hidden">
        <div className="flex flex-col justify-center max-h-full">
          {drawerOpen ? (
            <aside
              data-testid="cad-controls-drawer"
              className="pointer-events-auto w-[308px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-slate-700/80 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 p-3 space-y-2.5 text-xs"
            >
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <span className="font-semibold text-white flex items-center gap-1.5">
                  <Wrench className="w-3.5 h-3.5 text-amber-400" />
                  CAD Controls (V4)
                </span>
                {hasOverrides && (
                  <button
                    type="button"
                    onClick={onClearOverrides}
                    className="inline-flex items-center gap-1 text-[11px] text-sky-400 hover:text-sky-200"
                  >
                    <RotateCcw className="w-3 h-3" /> Reset
                  </button>
                )}
              </div>

              {/* 6 Quick V4 Scene Mode Pills */}
              <div>
                <div className="text-slate-400 text-[10px] uppercase tracking-wider mb-1">
                  3D Assembly View
                </div>
                <div className="grid grid-cols-2 gap-1">
                  {QUICK_MODE_PILLS.map((pill) => {
                    const active = eff.mode === pill.id;
                    return (
                      <button
                        key={pill.id}
                        type="button"
                        data-testid={`mode-pill-${pill.id}`}
                        onClick={() => onSetOverride(pill.patch, true)}
                        className={`px-2 py-1.5 rounded-lg border text-[11px] font-medium transition ${
                          active
                            ? 'border-amber-400/75 bg-amber-500/20 text-amber-100'
                            : 'border-slate-800 bg-studio-950/75 text-slate-300 hover:text-white hover:border-slate-700'
                        }`}
                      >
                        {pill.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Modular Room Build Stepper & Floor Visibility (EXACT names: Basement / Ground Floor / Second Floor) */}
              <div className="rounded-xl border border-slate-800 bg-studio-950/75 p-2 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] uppercase tracking-wider text-sky-300 font-semibold flex items-center gap-1">
                    <Layers className="w-3 h-3" /> Room Build &amp; Visibility
                  </span>
                  <span className="font-mono text-[10px] text-slate-400">
                    Peel {Math.round(eff.home_peel * 100)}%
                  </span>
                </div>
                <div className="flex flex-col gap-1 text-[11px]">
                  <label className="flex items-center justify-between px-2 py-1 rounded-lg border border-slate-800 bg-studio-900/85 cursor-pointer hover:border-slate-700">
                    <span className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        data-testid="level-toggle-second"
                        checked={eff.home_level_second}
                        onChange={(e) => onSetOverride({ home_level_second: e.target.checked })}
                        className="accent-sky-400 rounded"
                      />
                      <span className="font-medium text-slate-100 whitespace-nowrap">Second Floor</span>
                    </span>
                    <span className="text-[9px] font-mono text-sky-300 whitespace-nowrap">4.0 kW PV</span>
                  </label>
                  <label className="flex items-center justify-between px-2 py-1 rounded-lg border border-slate-800 bg-studio-900/85 cursor-pointer hover:border-slate-700">
                    <span className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        data-testid="level-toggle-ground"
                        checked={eff.home_level_ground}
                        onChange={(e) => onSetOverride({ home_level_ground: e.target.checked })}
                        className="accent-sky-400 rounded"
                      />
                      <span className="font-medium text-slate-100 whitespace-nowrap">Ground Floor</span>
                    </span>
                    <span className="text-[9px] font-mono text-amber-300 whitespace-nowrap">Shored Swap</span>
                  </label>
                  <label className="flex items-center justify-between px-2 py-1 rounded-lg border border-slate-800 bg-studio-900/85 cursor-pointer hover:border-slate-700">
                    <span className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        data-testid="level-toggle-basement"
                        checked={eff.home_level_basement}
                        onChange={(e) => onSetOverride({ home_level_basement: e.target.checked })}
                        className="accent-amber-400 rounded"
                      />
                      <span className="font-medium text-slate-100 whitespace-nowrap">Basement</span>
                    </span>
                    <span className="text-[9px] font-mono text-orange-300 whitespace-nowrap">SKU B Vault</span>
                  </label>
                </div>

                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.02}
                  value={eff.home_peel}
                  onChange={(e) =>
                    onSetOverride({
                      mode: eff.mode === 'basement_thermal_hvac' ? 'basement_thermal_hvac' : 'lego_home_3level',
                      home_peel: Number(e.target.value),
                    })
                  }
                  aria-label="Vertical Floor Peel Separation"
                  className="w-full accent-sky-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                />

                <button
                  type="button"
                  data-testid="trigger-swap-block-btn"
                  onClick={handleTriggerBlockSwapOut}
                  className={`w-full flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-lg border font-semibold text-[11px] transition ${
                    isSwapOutActive
                      ? 'border-amber-400/80 bg-amber-500/25 text-amber-200'
                      : 'border-slate-700/80 bg-studio-900 hover:border-amber-400/60 text-slate-200'
                  }`}
                >
                  <Replace className="w-3.5 h-3.5 text-amber-400" />
                  {isSwapOutActive ? 'Reset Shored Swap Bay' : 'Demo 0 kN Shored Swap'}
                </button>
              </div>

              {/* Plug-Together Explode & Outlet Power */}
              {eff.mode === 'block_catalog_plug' && (
                <div className="rounded-xl border border-emerald-400/40 bg-studio-950/80 p-2 space-y-1.5">
                  <div className="flex items-center justify-between text-[10px]">
                    <span className="font-semibold text-emerald-300 flex items-center gap-1">
                      <PlugZap className="w-3.5 h-3.5" /> NEC Art. 604 Joints
                    </span>
                    <span className="font-mono text-amber-300">
                      {Math.round(eff.plug_explode * 100)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.02}
                    value={eff.plug_explode}
                    onChange={(e) => onSetOverride({ plug_explode: Number(e.target.value) })}
                    aria-label="Plug-Together Snap Explode"
                    className="w-full accent-emerald-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                  />
                  <div className="grid grid-cols-2 gap-1 text-[10px]">
                    <button
                      type="button"
                      data-testid="plug-explode-toggle"
                      onClick={() => onSetOverride({ plug_explode: isPlugExploded ? 0 : 1 })}
                      className="px-2 py-1 rounded-lg border border-amber-400/60 bg-amber-500/20 text-amber-200 font-semibold"
                    >
                      {isPlugExploded ? 'Snap Together' : 'Explode Joints'}
                    </button>
                    <button
                      type="button"
                      data-testid="outlet-power-toggle"
                      onClick={() => onSetOverride({ show_outlet_power: !eff.show_outlet_power })}
                      className={`px-2 py-1 rounded-lg border font-semibold ${
                        eff.show_outlet_power
                          ? 'border-emerald-400/75 bg-emerald-500/20 text-emerald-200'
                          : 'border-slate-700 bg-studio-900 text-slate-400'
                      }`}
                    >
                      {eff.show_outlet_power ? 'Trace: ON' : 'Trace: OFF'}
                    </button>
                  </div>
                </div>
              )}

              {/* Chemistry Preset */}
              <div>
                <div className="text-slate-400 text-[10px] uppercase tracking-wider mb-1">
                  Cartridge Chemistry
                </div>
                <div className="grid grid-cols-3 gap-1 text-[10px]">
                  {(
                    [
                      ['hybrid_lfp', 'Hybrid LFP'],
                      ['chalmers_nife', 'Ni–Fe'],
                      ['mit_ec3', 'MIT ec³'],
                    ] as Array<[ChemistryId, string]>
                  ).map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => onSetOverride({ chemistry: id })}
                      className={`px-1.5 py-1 rounded-lg border font-medium transition ${
                        eff.chemistry === id
                          ? 'border-emerald-400/75 bg-emerald-500/20 text-emerald-200'
                          : 'border-slate-800 bg-studio-950/75 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Plumber Diverter */}
              <div className="grid grid-cols-3 gap-1 text-[10px]">
                {(
                  [
                    ['heat_floor', 'Heat Floor'],
                    ['cool_floor_blocks', 'Cool Chases'],
                    ['bypass', 'Bypass'],
                  ] as Array<[DiverterMode, string]>
                ).map(([mode, label]) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => onSetOverride({ diverter_mode: mode })}
                    className={`px-1 py-1 rounded-lg border font-medium transition ${
                      eff.diverter_mode === mode
                        ? 'border-sky-400/75 bg-sky-500/20 text-sky-200'
                        : 'border-slate-800 bg-studio-950/75 text-slate-400'
                    }`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <div className="grid grid-cols-2 gap-1.5">
                <button
                  type="button"
                  data-testid="open-script-drawer-btn"
                  onClick={onOpenScriptDrawer}
                  className="px-2 py-1.5 rounded-lg border border-sky-400/60 bg-sky-500/15 hover:bg-sky-500/25 text-sky-200 font-medium transition flex items-center justify-center gap-1"
                >
                  <FileText className="w-3.5 h-3.5" />
                  Script (.md)
                </button>
                <button
                  type="button"
                  onClick={onEnterSandbox}
                  className="px-2 py-1.5 rounded-lg border border-slate-700/80 bg-studio-950/80 hover:border-emerald-400/60 text-slate-200 font-medium transition"
                >
                  CAD Sandbox
                </button>
              </div>
            </aside>
          ) : eff.mode === 'factory_line' && !snapshot.isEnded ? (
            /* V4 Factory Press, Stack & 80-Slot Pre-Charge Rack Telemetry Card */
            <aside
              data-testid="factory-line-card"
              className="pointer-events-auto w-[296px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-amber-400/40 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 p-3 space-y-2 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-amber-300 font-semibold uppercase tracking-wider text-[10px]">
                  <Factory className="w-3.5 h-3.5 shrink-0" />
                  Automated Precast Line
                </span>
                <span className="font-mono text-[10px] text-emerald-300">
                  {factory.takt_time_s.toFixed(1)} s takt
                </span>
              </div>

              {/* Inline Rapid-EIS QC Badge */}
              <div
                data-testid="eis-qc-badge"
                className="rounded-xl border border-emerald-400/60 bg-emerald-500/15 px-2.5 py-1.5 flex items-center justify-between gap-2 text-[10px] font-mono text-emerald-200"
              >
                <span className="flex items-center gap-1.5 font-semibold truncate">
                  <Activity className="w-3.5 h-3.5 shrink-0 text-emerald-400" />
                  Rapid-EIS QC: {fEisSweepS} s · PASS
                </span>
                <span className="w-2 h-2 rounded-full bg-emerald-400 shrink-0" />
              </div>

              <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px]">
                <div className="rounded-lg border border-slate-800 bg-studio-950/85 p-2">
                  <div className="text-slate-400 text-[9px]">Throughput</div>
                  <div className="text-sm font-bold text-white">{fBlocksPerHr} blk/hr</div>
                  <div className="text-[9px] text-amber-300">{fKitHours} h / kit</div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-studio-950/85 p-2">
                  <div className="text-slate-400 text-[9px]">Conversion Cost</div>
                  <div className="text-sm font-bold text-emerald-300">${fConvCost.toFixed(2)}/blk</div>
                  <div className="text-[9px] text-slate-400">vs $21–$37 3DCP</div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-studio-950/85 p-2">
                  <div className="text-slate-400 text-[9px]">Steam Cure Kiln</div>
                  <div className="text-xs font-bold text-white">{factory.steam_cure_hours} hr @ {fSteamTempC} °C</div>
                  <div className="text-[9px] text-sky-300">{fKilnM2} m² footprint</div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-studio-950/85 p-2">
                  <div className="text-slate-400 text-[9px]">Pre-Charge Rack</div>
                  <div className="text-xs font-bold text-white">{fRackSlots}-slot pogo-pin</div>
                  <div className="text-[9px] text-emerald-300">{fRackKw} kW · &lt;60 V SELV</div>
                </div>
              </div>

              <div className="text-[10px] text-slate-300 leading-snug border-t border-slate-800 pt-1.5">
                6-axis robots stack hollow shells onto universal pallets and insert sealed cartridges. 3DCP reserved for R&amp;D molds.
              </div>
            </aside>
          ) : eff.mode === 'universal_logistics' && !snapshot.isEnded ? (
            /* V4 Universal Intermodal Rail / Semi / Pickup Metrics Card */
            <aside
              data-testid="universal-logistics-card"
              className="pointer-events-auto w-[304px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-sky-400/40 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 p-3 space-y-2 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-sky-300 font-semibold uppercase tracking-wider text-[10px]">
                  <Truck className="w-3.5 h-3.5 shrink-0" />
                  Universal Intermodal Pallet
                </span>
                <span className="font-mono text-[10px] text-emerald-300">0 Overhang</span>
              </div>

              <div className="text-[10px] font-mono text-slate-300 bg-studio-950/85 border border-slate-800 rounded-lg px-2 py-1.5 flex items-center justify-between">
                <span>{logistics.pallet_dims_mm[0]}×{logistics.pallet_dims_mm[1]} mm</span>
                <span className="text-amber-300">&le;{logistics.max_pallet_gross_kg} kg gross</span>
                <span className="text-emerald-300">0 Gantry</span>
              </div>

              <div className="space-y-1.5 font-mono text-[10px]">
                <div className={`rounded-lg border p-2 ${eff.logistics_focus === 'rail' ? 'border-sky-400/75 bg-sky-500/15' : 'border-slate-800 bg-studio-950/85'}`}>
                  <div className="flex items-center justify-between text-sky-300 font-semibold">
                    <span className="flex items-center gap-1"><TrainFront className="w-3 h-3" /> 40&apos; ISO HC Rail</span>
                    <span>{railDoorMm} mm door</span>
                  </div>
                  <div className="text-slate-200 mt-0.5">
                    {railCapT} t rail · 1 shelter ({shelterRailCount} car)
                  </div>
                </div>

                <div className={`rounded-lg border p-2 ${eff.logistics_focus === 'semi' ? 'border-amber-400/75 bg-amber-500/15' : 'border-slate-800 bg-studio-950/85'}`}>
                  <div className="flex items-center justify-between text-amber-300 font-semibold">
                    <span className="flex items-center gap-1"><Truck className="w-3 h-3" /> 53&apos; Flatbed Semi</span>
                    <span>&le;{semiCapT} t · {logistics.semi_53ft_floor_spots} spots</span>
                  </div>
                  <div className="text-slate-200 mt-0.5">
                    1 shelter ({shelterGrossT} t) / 2 outpost ({outpostGrossT} t)
                  </div>
                </div>

                <div className={`rounded-lg border p-2 ${eff.logistics_focus === 'pickup' ? 'border-emerald-400/75 bg-emerald-500/15' : 'border-slate-800 bg-studio-950/85'}`}>
                  <div className="flex items-center justify-between text-emerald-300 font-semibold">
                    <span className="flex items-center gap-1"><Package className="w-3 h-3" /> Half-Ton Pickup</span>
                    <span>&le;{halfTonCapKg} kg cap</span>
                  </div>
                  <div className="text-slate-200 mt-0.5">
                    Any single pallet (&le;{logistics.max_pallet_gross_kg} kg) rides last-mile
                  </div>
                </div>
              </div>
            </aside>
          ) : eff.mode === 'block_catalog_plug' && !snapshot.isEnded ? (
            <aside
              data-testid="block-catalog-card"
              className="pointer-events-auto w-[308px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-emerald-400/40 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 p-3 space-y-2 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-emerald-300 font-semibold uppercase tracking-wider text-[10px]">
                  <Grid2x2 className="w-3.5 h-3.5 shrink-0" />
                  V4 4-Type Plug-Together Kit
                </span>
                <span className="font-mono text-[10px] text-amber-300">
                  {Math.round(eff.plug_explode * 100)}% {isPlugExploded ? 'Exploded' : 'Snapped'}
                </span>
              </div>

              <div
                data-testid="outlet-status-badge"
                className="rounded-xl border border-emerald-400/60 bg-emerald-500/15 px-2.5 py-1.5 flex items-center justify-between gap-2 text-[10px] font-mono text-emerald-200"
              >
                <span className="flex items-center gap-1.5 truncate font-semibold">
                  <Zap className="w-3.5 h-3.5 shrink-0 text-amber-300" />
                  NEC Art. 604 · &ge;24 mm Steel Divider
                </span>
                <span className={`w-2 h-2 rounded-full shrink-0 ${eff.show_outlet_power ? 'bg-emerald-400' : 'bg-slate-600'}`} />
              </div>

              <div className="space-y-1">
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.02}
                  value={eff.plug_explode}
                  onChange={(e) => onSetOverride({ plug_explode: Number(e.target.value) })}
                  aria-label="Plug-Together Joint Explode"
                  className="w-full accent-emerald-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                />
                <div className="grid grid-cols-2 gap-1 text-[10px]">
                  <button
                    type="button"
                    data-testid="plug-explode-toggle"
                    onClick={() => onSetOverride({ plug_explode: isPlugExploded ? 0 : 1 })}
                    className="px-2 py-1 rounded-lg border border-amber-400/60 bg-amber-500/20 text-amber-200 font-semibold"
                  >
                    {isPlugExploded ? 'Snap Together' : 'Explode Joints'}
                  </button>
                  <button
                    type="button"
                    data-testid="outlet-power-toggle"
                    onClick={() => onSetOverride({ show_outlet_power: !eff.show_outlet_power })}
                    className={`px-2 py-1 rounded-lg border font-semibold ${
                      eff.show_outlet_power
                        ? 'border-emerald-400/75 bg-emerald-500/20 text-emerald-200'
                        : 'border-slate-700 bg-studio-950/80 text-slate-300'
                    }`}
                  >
                    {eff.show_outlet_power ? 'Hide Trace' : 'Power Trace'}
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-1 text-[10px]">
                {catalogCards.map((card, idx) => {
                  const selected = activeCatalogCard.nodeId === card.nodeId;
                  return (
                    <button
                      key={card.nodeId}
                      type="button"
                      data-testid={`catalog-select-${card.nodeId}`}
                      onClick={() => onSelectCatalogBlock(card.nodeId)}
                      className={`px-2 py-1 rounded-lg border text-left font-medium transition truncate ${
                        idx === 2 ? 'col-span-2' : ''
                      } ${
                        selected
                          ? 'border-sky-400/75 bg-sky-500/20 text-white'
                          : 'border-slate-800 bg-studio-950/75 text-slate-300 hover:border-slate-700 hover:text-white'
                      }`}
                    >
                      {card.shortLabel}
                    </button>
                  );
                })}
              </div>

              <div
                data-testid="catalog-spec-readout"
                className="rounded-xl border border-slate-800 bg-studio-950/85 p-2 space-y-1"
              >
                <div className={`text-[9px] font-mono font-semibold uppercase tracking-wider ${activeCatalogCard.accent}`}>
                  {activeCatalogCard.badge}
                </div>
                <div className="text-[11px] font-semibold text-white leading-tight">
                  {activeCatalogCard.title}
                </div>
                <div className="text-[10px] font-mono text-sky-300 leading-tight">
                  {activeCatalogCard.dims}
                </div>
                <div className="text-[10px] text-slate-300 leading-snug">
                  {activeCatalogCard.highlights}
                </div>
                <div className="text-[9px] text-emerald-300 leading-snug border-t border-slate-800 pt-1">
                  {activeCatalogCard.connectorSpec}
                </div>
              </div>
            </aside>
          ) : null}
        </div>

        {/* Right: 2-Tab V4 Simulator (Tab 1: Shelter SKU A · Tab 2: 3-Level Outpost A+B) */}
        <div className="flex flex-col justify-center max-h-full">
          {showCalculator && !snapshot.isEnded && (
            <ScaleCalculatorOverlay
              activeTab={simulatorTab}
              onChangeTab={onChangeSimulatorTab}
              cartridgeCount={cartridgeCount}
              onChangeCartridgeCount={onChangeCartridgeCount}
              chemistry={eff.chemistry}
              solarPvKw={eff.solar_pv_kw}
              groundPvKw={eff.ground_pv_kw}
              windTurbineKw={eff.wind_turbine_kw}
              carbonTempC={eff.carbon_temp_c}
              thermalCoreMode={eff.thermal_core_mode}
              pelletBackupActive={eff.pellet_burner_active}
              seasonMode={eff.season_mode}
              diverterMode={eff.diverter_mode}
              dhwDemandActive={eff.dhw_demand_active}
              thermalRoomXray={eff.thermal_room_xray}
              metrics={metrics}
              availableDetourIds={availableDetourIds}
              onChangeChemistry={(chem) => onSetOverride({ chemistry: chem })}
              onSetOverride={(patch) => onSetOverride(patch, false)}
              onPlayInsight={onEnterDetour}
              onClose={calculatorOpen ? onToggleCalculator : undefined}
            />
          )}
        </div>
      </div>

      {/* BOTTOM CHROME: Single-Row 6 Q&A Pills + Speaker + Captions + Transport */}
      <footer className="relative z-20 px-4 pb-2 sm:px-5 sm:pb-2.5 space-y-1">
        {!snapshot.isEnded && !snapshot.activeDetour && (
          <div className="pointer-events-auto flex items-center justify-center gap-1.5 flex-nowrap overflow-x-auto">
            {quickBarDetours.map((detour) => (
              <button
                key={detour.id}
                type="button"
                data-testid={`detour-pill-${detour.id}`}
                onClick={() => onEnterDetour(detour.id)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-slate-700/75 bg-studio-900/85 hover:border-emerald-400/75 hover:bg-emerald-500/15 text-[11px] font-medium text-slate-300 hover:text-emerald-100 backdrop-blur-md transition whitespace-nowrap shrink-0"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                {formatDetourPillLabel(detour.id, detour.badge, detour.title)}
              </button>
            ))}
          </div>
        )}

        {captionsEnabled && !snapshot.isSandbox && !snapshot.isEnded && snapshot.captionText && (
          <div className="mx-auto max-w-3xl flex flex-col items-center gap-1">
            <div className="inline-flex items-center gap-2 px-3 py-0.5 rounded-full border border-slate-700/75 bg-studio-950/85 backdrop-blur-md">
              <span className="w-2 h-2 rounded-full" style={{ backgroundColor: speakerColor }} />
              <span className="text-[11px] font-semibold text-white">{activeVoice.label}</span>
              <span className="text-[10px] text-slate-400 hidden sm:inline">
                {activeVoice.role} · Kokoro AI
              </span>
              <div className="flex items-end gap-[2px] h-3 pl-1" aria-hidden="true">
                {snapshot.rmsBars.map((bar, idx) => (
                  <span
                    key={idx}
                    className="w-[2px] rounded-full transition-all duration-75"
                    style={{
                      height: `${Math.max(18, Math.round(bar * 100))}%`,
                      backgroundColor: speakerColor,
                      opacity: snapshot.isPlaying ? 0.5 + bar * 0.5 : 0.3,
                    }}
                  />
                ))}
              </div>
            </div>

            <div
              data-testid="karaoke-captions"
              className="rounded-xl border border-slate-800/80 bg-studio-950/85 backdrop-blur-md px-3.5 py-1.5 text-center text-xs sm:text-sm leading-snug shadow-xl"
            >
              {snapshot.wordTimings.length > 0 ? (
                snapshot.wordTimings.map((wt, idx) => {
                  const isCurrent = idx === snapshot.activeWordIndex;
                  const isSpoken = idx < snapshot.activeWordIndex;
                  return (
                    <span
                      key={`${wt.word}-${idx}`}
                      className={`inline-block mr-1 transition-colors duration-100 ${
                        isCurrent
                          ? 'text-amber-300 font-semibold'
                          : isSpoken
                            ? 'text-slate-100'
                            : 'text-slate-400'
                      }`}
                    >
                      {wt.word}
                    </span>
                  );
                })
              ) : (
                <span className="text-slate-100">{snapshot.captionText}</span>
              )}
            </div>
          </div>
        )}

        {/* Cinema Transport Bar with 6-Chapter Timeline */}
        <div className="pointer-events-auto mx-auto max-w-5xl rounded-2xl border border-slate-700/80 bg-studio-900/90 backdrop-blur-xl px-3.5 py-2 shadow-2xl shadow-black/75">
          <div className="mb-1.5">
            <div className="flex items-center gap-1 w-full h-4 group">
              {timeline.acts.map((act) => {
                const widthPct = (act.durationS / Math.max(1, timeline.totalDurationS)) * 100;
                const actFill =
                  snapshot.mainTimeS <= act.startS
                    ? 0
                    : snapshot.mainTimeS >= act.endS
                      ? 100
                      : ((snapshot.mainTimeS - act.startS) / Math.max(0.1, act.durationS)) * 100;
                const isActive = snapshot.activeAct?.id === act.id;
                const hasHotspots = act.hotspots.length > 0;

                return (
                  <div
                    key={act.id}
                    style={{ width: `${widthPct}%` }}
                    className="relative h-full flex items-center cursor-pointer"
                    title={`Act ${act.index + 1}: ${act.title}`}
                    onClick={(e) => {
                      const rect = e.currentTarget.getBoundingClientRect();
                      const localFrac = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
                      onSeek(act.startS + localFrac * act.durationS);
                    }}
                  >
                    <div
                      className={`w-full rounded-full overflow-hidden transition-all ${
                        isActive ? 'h-2 bg-slate-700/90' : 'h-1.5 bg-slate-800 group-hover:h-2'
                      }`}
                    >
                      <div
                        className="h-full bg-gradient-to-r from-sky-400 to-amber-400 rounded-full"
                        style={{ width: `${actFill}%` }}
                      />
                    </div>
                    {hasHotspots && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onEnterDetour(act.hotspots[0].detour_id ?? act.hotspots[0].id);
                        }}
                        title={`Interactive Detour: ${act.hotspots[0].label}`}
                        className="absolute right-1 top-1/2 -translate-y-1/2 w-2 h-2 rotate-45 bg-emerald-400 border border-studio-950 hover:scale-125 transition"
                      />
                    )}
                  </div>
                );
              })}
            </div>

            <div className="hidden md:flex items-center justify-between gap-1 mt-0.5 text-[10px] text-slate-400">
              {timeline.acts.map((act) => {
                const isActive = snapshot.activeAct?.id === act.id;
                return (
                  <button
                    key={act.id}
                    type="button"
                    data-act-index={act.index}
                    data-act={act.id}
                    data-testid={`act-${act.index + 1}`}
                    onClick={() => onSelectAct(act.id)}
                    className={`truncate transition px-1 rounded ${
                      isActive ? 'text-sky-300 font-semibold' : 'hover:text-slate-200'
                    }`}
                  >
                    {act.index + 1}. {act.title.split(' ').slice(0, 3).join(' ').replace(/[,:;—–\-\s]+$/, '')}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                data-testid="play-pause-btn"
                onClick={onTogglePlay}
                aria-label={snapshot.isPlaying ? 'Pause pitch' : 'Play pitch'}
                className="flex items-center justify-center w-8 h-8 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 shadow-md shadow-sky-500/25 transition"
              >
                {snapshot.isPlaying ? (
                  <Pause className="w-4 h-4 fill-current" />
                ) : (
                  <Play className="w-4 h-4 fill-current ml-0.5" />
                )}
              </button>

              <button
                type="button"
                onClick={() => onSkip(-10)}
                aria-label="Rewind 10 seconds"
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
              >
                <SkipBack className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => onSkip(10)}
                aria-label="Forward 10 seconds"
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
              >
                <SkipForward className="w-4 h-4" />
              </button>

              <div className="ml-1 font-mono text-xs text-slate-300 tabular-nums">
                <span className="text-white font-semibold">{formatTime(snapshot.mainTimeS)}</span>
                <span className="text-slate-500 mx-1">/</span>
                <span>{formatTime(snapshot.totalDurationS)}</span>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={onToggleCaptions}
                aria-label="Toggle captions"
                className={`p-1.5 rounded-lg transition ${
                  captionsEnabled
                    ? 'text-amber-300 bg-amber-500/15'
                    : 'text-slate-400 hover:text-white hover:bg-slate-800/80'
                }`}
              >
                <Subtitles className="w-4 h-4" />
              </button>

              <button
                type="button"
                onClick={onToggleMute}
                aria-label={muted ? 'Unmute audio' : 'Mute audio'}
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
              >
                {muted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4" />}
              </button>

              <button
                type="button"
                onClick={onToggleFullscreen}
                aria-label={isFullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
                className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
              >
                {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
              </button>
            </div>
          </div>
        </div>
      </footer>

      {/* ACT 6 END-CARD */}
      {snapshot.isEnded && !snapshot.isSandbox && (
        <EndCardOverlay
          metrics={metrics}
          toolpath={toolpath}
          detours={timeline.detourList}
          onEnterSandbox={onEnterSandbox}
          onReplay={() => {
            onSeek(0);
            onTogglePlay();
          }}
          onOpenDetour={onEnterDetour}
          onOpenAudit={onOpenAudit}
        />
      )}
    </div>
  );
};
