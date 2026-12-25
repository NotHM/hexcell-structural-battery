import React from 'react';
import {
  ArrowLeft,
  Calculator,
  Compass,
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
  SkipBack,
  SkipForward,
  SlidersHorizontal,
  Sparkles,
  Subtitles,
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
  ProjectedHotspot,
  SceneMode,
  StoryScript,
  TileMetrics,
  Toolpath3DCP,
  UserOverrides,
} from '../types/pitch';
import type { CompiledTimeline, DirectorSnapshot } from '../engine/DirectorTimeline';
import { computeHomeSystemMetrics } from '../engine/ScaleCalculator';
import { FALLBACK_BLOCK_CATALOG_METRICS } from '../data/fallbackData';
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
  audienceMode: 'investor' | 'explorer';
  thicknessMm: number;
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
  onChangeSimulatorTab: (tab: SimulatorTab) => void;
  onChangeAudienceMode: (mode: 'investor' | 'explorer') => void;
  onSetOverride: (patch: Partial<UserOverrides>, resetCamera?: boolean) => void;
  onClearOverrides: () => void;
  onChangeThickness: (mm: number) => void;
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
  fullWidth?: boolean;
  patch: Partial<UserOverrides>;
}> = [
  {
    id: 'block_catalog_plug',
    label: '4 Block Types & Plug-Together Wiring',
    fullWidth: true,
    patch: { mode: 'block_catalog_plug', plug_explode: 0.45, show_outlet_power: true, explode: 0, cutaway: 0 },
  },
  {
    id: 'lego_home_3level',
    label: '3-Level Home',
    patch: { mode: 'lego_home_3level', explode: 0, cutaway: 0 },
  },
  {
    id: 'basement_thermal_hvac',
    label: 'Thermal Room',
    patch: { mode: 'basement_thermal_hvac', explode: 0, cutaway: 0 },
  },
  {
    id: 'shipping_pallet',
    label: 'Shipping Pallet',
    patch: { mode: 'shipping_pallet', explode: 0, cutaway: 0 },
  },
  {
    id: 'printing_3dcp',
    label: '3DCP Printer',
    patch: { mode: 'printing_3dcp', print_progress: 0.65, explode: 0, cutaway: 0 },
  },
  {
    id: 'single_tile',
    label: 'Block Cutaway',
    patch: { mode: 'single_tile', explode: 0.6, cutaway: 0.5 },
  },
  {
    id: 'mold_kit',
    label: 'DIY Mold',
    patch: { mode: 'mold_kit', explode: 0.4, cutaway: 0 },
  },
];

const DETOUR_SHORT_LABELS: Record<string, string> = {
  detour_four_block_types: '4 Block Types',
  detour_outlet_wiring: 'Wall Outlets',
  detour_why_not_gantry: 'Factory vs. Gantry',
  detour_carbon_thermal: 'Thermal Room',
  detour_pellet_hvac: 'Winter, DHW & Pellet',
  detour_hotswap: 'Swap-Out & Mold',
  detour_chemistry: 'Ni–Fe vs. MIT ec³',
  detour_diy_mold: 'DIY FDM Mold',
};

function formatDetourPillLabel(id: string, badge: string, title: string): string {
  if (DETOUR_SHORT_LABELS[id]) return DETOUR_SHORT_LABELS[id];
  if (badge && badge.length <= 22) return badge;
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
  const acDcClear = cat.ac_dc_clearance_mm ?? cat.outlet_ac_dc_clearance_mm ?? 18;
  const t1 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type1_floor_roof, ...(cat.type1_floor_roof ?? {}) };
  const t2 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type2_wall, ...(cat.type2_wall ?? {}) };
  const t2o = { ...FALLBACK_BLOCK_CATALOG_METRICS.type2_wall_outlet, ...(cat.type2_wall_outlet ?? {}) };
  const t3 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type3_door_single, ...(cat.type3_door_single ?? {}) };
  const t4 = { ...FALLBACK_BLOCK_CATALOG_METRICS.type4_door_double, ...(cat.type4_door_double ?? {}) };

  return [
    {
      nodeId: 'cat_floor_block',
      shortLabel: 'Type 1: Floor/Roof',
      badge: 'TYPE 1 · FLOOR / ROOF',
      title: t1.label ?? 'Floor & Roof Deck Block',
      dims: `${t1.width_mm ?? 300} × ${t1.height_mm ?? 60} mm · ${(t1.mass_kg ?? 9.56).toFixed(1)} kg`,
      highlights: `${(t1.max_load_kn ?? 1183).toFixed(0)} kN · 4.5 mm HVAC plenum · Quarter-turn diverter`,
      connectorSpec:
        t1.connectors ?? t1.connector_spec ?? 'Vertical LEGO bosses + EPDM seal + 48V DC bus feed',
      accent: 'text-sky-300',
    },
    {
      nodeId: 'cat_wall_block',
      shortLabel: 'Type 2: Wall',
      badge: 'TYPE 2 · WALL BLOCK',
      title: t2.label ?? 'Structural Wall Block',
      dims: `${t2.width_mm ?? 580} × ${t2.depth_mm ?? 280} × ${t2.height_mm ?? 350} mm`,
      highlights: `${(t2.mass_kg ?? 84.3).toFixed(1)} kg · ${(t2.max_load_kn ?? 1679).toFixed(0)} kN · Dovetail shear keys`,
      connectorSpec:
        t2.connectors ??
        `Dual isolated 48V SELV DC + 120V AC chase (${acDcClear} mm dielectric barrier)`,
      accent: 'text-slate-200',
    },
    {
      nodeId: 'cat_outlet_block',
      shortLabel: 'Type 2-O: Outlet',
      badge: 'TYPE 2-O · BUILT-IN OUTLET',
      title: t2o.label ?? 'Built-In Outlet Wall Block',
      dims: `${t2o.width_mm ?? 580} × ${t2o.depth_mm ?? 280} × ${t2o.height_mm ?? 350} mm`,
      highlights: `Flush 120V GFCI duplex + dual 100W USB-C PD · ${acDcClear} mm AC/DC separation`,
      connectorSpec:
        t2o.connectors ?? 'Snaps straight into wall circuit — zero concrete chasing or field Romex',
      accent: 'text-emerald-300',
    },
    {
      nodeId: 'cat_door_single',
      shortLabel: 'Type 3: Single Door',
      badge: 'TYPE 3 · SINGLE DOOR',
      title: t3.label ?? 'Single Door Frame Assembly',
      dims: `${t3.clear_width_mm ?? t3.clear_w_mm ?? 914} × ${t3.clear_height_mm ?? t3.clear_h_mm ?? 2080} mm clear (36")`,
      highlights: `CF tension lintel (${t3.lintel_height_mm ?? t3.lintel_h_mm ?? 265} mm) · Thermal Room & landing portal`,
      connectorSpec:
        t3.connectors ??
        'Jamb-to-lintel-to-jamb bridge carries 48V DC & 120V AC cleanly over doorway',
      accent: 'text-sky-300',
    },
    {
      nodeId: 'cat_door_double',
      shortLabel: 'Type 4: Double Door',
      badge: 'TYPE 4 · DOUBLE DOOR',
      title: t4.label ?? 'Double Door Frame Assembly',
      dims: `${t4.clear_width_mm ?? t4.clear_w_mm ?? 1828} × ${t4.clear_height_mm ?? t4.clear_h_mm ?? 2080} mm clear (72")`,
      highlights: `Deep CF box-beam lintel (${t4.lintel_height_mm ?? t4.lintel_h_mm ?? 360} mm) · Patio/garage portal`,
      connectorSpec:
        t4.connectors ??
        'Twin jamb-to-lintel electrical bridges keep wall outlets powered across wide spans',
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
  audienceMode,
  thicknessMm,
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
  onChangeSimulatorTab,
  onChangeAudienceMode,
  onSetOverride,
  onClearOverrides,
  onChangeThickness,
  onEnterSandbox,
  onExitSandbox,
}) => {
  const activeVoice = script.voices[snapshot.activeSpeaker] ?? {
    label: 'Lead Narrator',
    role: 'HexCell Pitch',
    color: '#56B4E9',
  };
  const speakerColor = activeVoice.color ?? '#56B4E9';
  const eff = snapshot.effectiveSceneState;
  const activePreset = metrics.presets[eff.chemistry] ?? metrics.presets.chalmers_nife;

  const isAct5 =
    snapshot.activeAct?.id === 'act5_thermal_room' ||
    snapshot.activeAct?.id === 'act5_carbon_thermal' ||
    snapshot.activeAct?.id === 'act5_honest_physics' ||
    snapshot.activeAct?.index === 4;

  const showCalculator =
    calculatorOpen || eff.mode === 'patio_calculator' || isAct5;

  const hasOverrides = Object.keys(snapshot.userOverrides).length > 0;
  const availableDetourIds = Object.keys(timeline.detours);

  const homeLogistics = computeHomeSystemMetrics(
    {
      solarPvKw: eff.solar_pv_kw,
      windTurbineKw: eff.wind_turbine_kw,
      carbonTempC: eff.carbon_temp_c,
      pelletBackupActive: eff.pellet_burner_active,
      seasonMode: eff.season_mode,
      diverterMode: eff.diverter_mode,
      chemistry: eff.chemistry,
    },
    metrics,
  );

  const catalogCards = getCatalogSpecCards(metrics);
  const activeCatalogCard =
    catalogCards.find(
      (c) =>
        c.nodeId === selectedCatalogBlock ||
        (selectedCatalogBlock === 'cat_roof_block' && c.nodeId === 'cat_floor_block') ||
        (selectedCatalogBlock === 'cat_plug_connectors' && c.nodeId === 'cat_outlet_block'),
    ) ?? catalogCards[2]; // Default to Type 2-O Built-In Outlet Block

  const isSwapOutActive = eff.home_swap_offset > 0.4 || eff.hotswap_lift > 0.4;
  const isPlugExploded = eff.plug_explode > 0.35;

  const handleTriggerBlockSwapOut = () => {
    if (eff.mode === 'array_7tile' || eff.mode === 'hotswap_array') {
      onSetOverride(
        {
          mode: 'hotswap_array',
          hotswap_lift: eff.hotswap_lift > 0.4 ? 0 : 1,
        },
        false,
      );
    } else {
      onSetOverride(
        {
          mode: 'lego_home_3level',
          home_level_first: true,
          home_swap_offset: eff.home_swap_offset > 0.4 ? 0 : 1,
        },
        eff.mode !== 'lego_home_3level' && eff.mode !== 'basement_thermal_hvac',
      );
    }
  };

  // Top 6 detours strictly rendered on a single compact row at 1280px (7th+ remain accessible via 3D hotspots & EndCard)
  const quickBarDetours = timeline.detourList.slice(0, 6);

  return (
    <div className="pointer-events-none fixed inset-0 z-20 flex flex-col justify-between select-none">
      {/* Subtle cinema top & bottom gradient scrims for guaranteed HUD legibility */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-28 bg-gradient-to-b from-studio-950/85 via-studio-950/35 to-transparent" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-52 bg-gradient-to-t from-studio-950/95 via-studio-950/55 to-transparent" />

      {/* 3D Floating Hotspots & Hover Layer Tooltip */}
      {!snapshot.isEnded && (
        <HotspotOverlay
          hotspots={projectedHotspots}
          hoveredLayer={hoveredLayer}
          onSelectDetour={onEnterDetour}
        />
      )}

      {/* TOP BAR (strictly single-row at 1280px) */}
      <header className="relative z-20 flex items-center justify-between gap-2 px-4 py-2.5 sm:px-5">
        <div className="pointer-events-auto flex items-center gap-2 min-w-0">
          {/* HexCell Brand Badge */}
          <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-xl border border-slate-700/70 bg-studio-900/80 backdrop-blur-md whitespace-nowrap shrink-0">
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
              <span className="text-[10px] text-slate-400 hidden lg:inline">
                4-Type LEGO Battery
              </span>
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
            <div className="hidden md:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-slate-800/80 bg-studio-900/75 backdrop-blur-md max-w-[230px] xl:max-w-[260px] min-w-0">
              <span className="font-mono text-[11px] font-semibold text-sky-400 shrink-0 whitespace-nowrap">
                ACT 0{snapshot.activeAct.index + 1}/0{timeline.acts.length}
              </span>
              <span className="text-slate-600 shrink-0">·</span>
              <span className="text-xs font-medium text-slate-200 truncate">
                {snapshot.activeAct.title}
              </span>
            </div>
          ) : null}

          {/* Honest Telemetry Pill */}
          {audienceMode === 'investor' && (
            <div className="hidden xl:flex items-center gap-2 px-2.5 py-1.5 rounded-xl border border-slate-800/80 bg-studio-900/75 backdrop-blur-md text-[11px] font-mono text-slate-300 whitespace-nowrap shrink-0">
              <span className="text-amber-300">
                {Math.round(homeLogistics.carbonCoreKwhTh).toLocaleString()} kWh_th
              </span>
              <span className="text-slate-600">|</span>
              <span className="text-emerald-300">{activePreset.wh_per_tile.toFixed(1)} Wh/blk</span>
              <span className="text-slate-600">|</span>
              <span className="text-sky-300">{metrics.compressive_strength_mpa} MPa</span>
            </div>
          )}
        </div>

        {/* Right Action Pills */}
        <div className="pointer-events-auto flex items-center gap-1.5 shrink-0 whitespace-nowrap">
          {/* Resume Auto-Camera Pill */}
          {snapshot.cameraOverride && !snapshot.isSandbox && (
            <button
              type="button"
              data-testid="resume-auto-camera-btn"
              onClick={onResumeAutoCamera}
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-full border border-amber-400/60 bg-amber-500/20 hover:bg-amber-500/30 text-amber-200 text-xs font-semibold backdrop-blur-md shadow-lg transition whitespace-nowrap shrink-0"
            >
              <Video className="w-3.5 h-3.5 shrink-0" />
              Resume Camera
            </button>
          )}

          {/* Audience Lens Toggle */}
          <div className="hidden sm:flex items-center rounded-xl border border-slate-800 bg-studio-900/80 p-0.5 backdrop-blur-md text-[11px] shrink-0">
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

          {/* Live Home & Patio Simulator Toggle */}
          <button
            type="button"
            data-testid="simulator-toggle-btn"
            onClick={onToggleCalculator}
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-medium backdrop-blur-md transition whitespace-nowrap shrink-0 ${
              showCalculator
                ? 'border-sky-400/70 bg-sky-500/20 text-sky-200'
                : 'border-slate-700/70 bg-studio-900/80 text-slate-300 hover:text-white'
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
                ? 'border-amber-400/70 bg-amber-500/20 text-amber-200'
                : 'border-slate-700/70 bg-studio-900/80 text-slate-300 hover:text-white'
            }`}
          >
            <SlidersHorizontal className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">CAD Controls</span>
          </button>
        </div>
      </header>

      {/* ACTIVE INTERACTIVE DETOUR BANNER */}
      {snapshot.activeDetour && (
        <div className="pointer-events-auto relative z-20 mx-auto mt-1 max-w-xl w-[calc(100%-2rem)]">
          <div
            data-testid="active-detour-banner"
            className="rounded-2xl border border-emerald-400/50 bg-studio-900/95 backdrop-blur-xl px-4 py-2.5 shadow-2xl shadow-black/60 flex items-center justify-between gap-3"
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
              <div className="mt-1.5 h-1 w-full rounded-full bg-slate-800 overflow-hidden">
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

      {/* MIDDLE INTERACTIVE PANELS (Left: CAD Controls / Block Catalog Card / Shipping Card · Right: 2-Tab Simulator) */}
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
                  Interactive CAD Controls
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

              {/* 7 Quick Scene Mode Pills (V3 Hero: 4 Block Types & Plug-Together Wiring) */}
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
                          pill.fullWidth ? 'col-span-2 flex items-center justify-center gap-1.5' : ''
                        } ${
                          active
                            ? 'border-amber-400/70 bg-amber-500/20 text-amber-200'
                            : 'border-slate-800 bg-studio-950/75 text-slate-300 hover:text-white hover:border-slate-700'
                        }`}
                      >
                        {pill.id === 'block_catalog_plug' && <Grid2x2 className="w-3.5 h-3.5 text-emerald-400" />}
                        {pill.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* V3 Plug-Together Snap / Explode & Live Outlet Power Controls (when Block Catalog active) */}
              {eff.mode === 'block_catalog_plug' && (
                <div className="rounded-xl border border-emerald-400/40 bg-studio-950/80 p-2 space-y-1.5">
                  <div className="flex items-center justify-between text-[10px]">
                    <span className="font-semibold text-emerald-300 flex items-center gap-1">
                      <PlugZap className="w-3.5 h-3.5" /> Plug-Together Joints
                    </span>
                    <span className="font-mono text-amber-300">
                      {Math.round(eff.plug_explode * 100)}% {isPlugExploded ? 'Open' : 'Snapped'}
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
                      className="px-2 py-1 rounded-lg border border-amber-400/60 bg-amber-500/20 text-amber-200 font-semibold transition hover:bg-amber-500/30"
                    >
                      {isPlugExploded ? 'Snap Together' : 'Explode Joints'}
                    </button>
                    <button
                      type="button"
                      data-testid="outlet-power-toggle"
                      onClick={() => onSetOverride({ show_outlet_power: !eff.show_outlet_power })}
                      className={`px-2 py-1 rounded-lg border font-semibold transition ${
                        eff.show_outlet_power
                          ? 'border-emerald-400/70 bg-emerald-500/20 text-emerald-200'
                          : 'border-slate-700 bg-studio-900 text-slate-400'
                      }`}
                    >
                      {eff.show_outlet_power ? 'Power Trace: ON' : 'Power Trace: OFF'}
                    </button>
                  </div>
                </div>
              )}

              {/* 3-Level Floor Visibility & Peel Checkboxes (EXACT untruncated labels: Second Floor / First Floor / Basement) */}
              <div className="rounded-xl border border-slate-800 bg-studio-950/70 p-2 space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] uppercase tracking-wider text-sky-300 font-semibold flex items-center gap-1">
                    <Layers className="w-3 h-3" /> Floor Visibility &amp; Peel
                  </span>
                  <span className="font-mono text-[10px] text-slate-400">
                    {Math.round(eff.home_peel * 100)}%
                  </span>
                </div>
                <div className="flex flex-col gap-1 text-[11px]">
                  <label className="flex items-center justify-between px-2 py-1 rounded-lg border border-slate-800 bg-studio-900/85 cursor-pointer hover:border-slate-700">
                    <span className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        data-testid="level-toggle-second"
                        checked={eff.home_level_second}
                        onChange={(e) =>
                          onSetOverride({
                            home_level_second: e.target.checked,
                          })
                        }
                        className="accent-sky-400 rounded"
                      />
                      <span className="font-medium text-slate-100 whitespace-nowrap">Second Floor</span>
                    </span>
                    <span className="text-[9px] font-mono text-sky-300 whitespace-nowrap">Solar + Wind</span>
                  </label>
                  <label className="flex items-center justify-between px-2 py-1 rounded-lg border border-slate-800 bg-studio-900/85 cursor-pointer hover:border-slate-700">
                    <span className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        data-testid="level-toggle-first"
                        checked={eff.home_level_first}
                        onChange={(e) =>
                          onSetOverride({
                            home_level_first: e.target.checked,
                          })
                        }
                        className="accent-sky-400 rounded"
                      />
                      <span className="font-medium text-slate-100 whitespace-nowrap">First Floor</span>
                    </span>
                    <span className="text-[9px] font-mono text-amber-300 whitespace-nowrap">Outlets + Swap</span>
                  </label>
                  <label className="flex items-center justify-between px-2 py-1 rounded-lg border border-slate-800 bg-studio-900/85 cursor-pointer hover:border-slate-700">
                    <span className="flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        data-testid="level-toggle-basement"
                        checked={eff.home_level_basement}
                        onChange={(e) =>
                          onSetOverride({
                            home_level_basement: e.target.checked,
                          })
                        }
                        className="accent-amber-400 rounded"
                      />
                      <span className="font-medium text-slate-100 whitespace-nowrap">Basement</span>
                    </span>
                    <span className="text-[9px] font-mono text-orange-300 whitespace-nowrap">R-42 Thermal Room</span>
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
                      mode:
                        eff.mode === 'basement_thermal_hvac'
                          ? 'basement_thermal_hvac'
                          : 'lego_home_3level',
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
                  {isSwapOutActive ? 'Slide Wall Block Back In' : 'Trigger Block Swap-Out'}
                </button>
              </div>

              {/* Plumber Airflow Diverter Valve Control */}
              <div className="rounded-xl border border-slate-800 bg-studio-950/70 p-2 space-y-1">
                <div className="flex items-center justify-between text-[10px]">
                  <span className="text-slate-300 font-semibold">Plumber Airflow Diverter</span>
                  <span className="font-mono text-sky-300">
                    {eff.diverter_mode === 'heat_floor'
                      ? 'Heat Floor'
                      : eff.diverter_mode === 'cool_floor_blocks'
                        ? 'Cool Blocks'
                        : 'Bypass'}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-1 text-[10px]">
                  {(
                    [
                      ['heat_floor', 'Heat Floor'],
                      ['cool_floor_blocks', 'Cool Floor & Blocks'],
                      ['bypass', 'Bypass'],
                    ] as Array<[DiverterMode, string]>
                  ).map(([mode, label]) => (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => onSetOverride({ diverter_mode: mode })}
                      className={`px-1.5 py-1 rounded-lg border font-medium leading-tight transition ${
                        eff.diverter_mode === mode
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

              {/* Block Cutaway & Explode Sliders */}
              <div className="space-y-1.5">
                <div>
                  <div className="flex justify-between mb-0.5 text-[11px]">
                    <span className="text-slate-300">Block Layer Explode</span>
                    <span className="font-mono text-sky-300">{Math.round(eff.explode * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={eff.explode}
                    onChange={(e) =>
                      onSetOverride(
                        {
                          mode: eff.mode === 'mold_kit' ? 'mold_kit' : 'single_tile',
                          explode: Number(e.target.value),
                        },
                        eff.mode !== 'single_tile' && eff.mode !== 'mold_kit',
                      )
                    }
                    aria-label="Block Layer Explode"
                    className="w-full accent-sky-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between mb-0.5 text-[11px]">
                    <span className="text-slate-300">GPU Cutaway Plane</span>
                    <span className="font-mono text-amber-300">{Math.round(eff.cutaway * 100)}%</span>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={1}
                    step={0.01}
                    value={eff.cutaway}
                    onChange={(e) =>
                      onSetOverride(
                        { mode: 'single_tile', cutaway: Number(e.target.value) },
                        eff.mode !== 'single_tile',
                      )
                    }
                    aria-label="GPU Cutaway Plane"
                    className="w-full accent-amber-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                  />
                </div>

                <div>
                  <div className="flex justify-between mb-0.5 text-[11px]">
                    <span className="text-slate-300">3DCP Print Progress</span>
                    <span className="font-mono text-emerald-300">
                      {Math.round(eff.print_progress * 100)}%
                    </span>
                  </div>
                  <input
                    type="range"
                    min={0.02}
                    max={1}
                    step={0.01}
                    value={eff.print_progress}
                    onChange={(e) =>
                      onSetOverride(
                        {
                          mode: 'printing_3dcp',
                          print_progress: Number(e.target.value),
                          explode: 0,
                          cutaway: 0,
                        },
                        eff.mode !== 'printing_3dcp',
                      )
                    }
                    aria-label="3DCP Print Progress"
                    className="w-full accent-emerald-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
                  />
                </div>
              </div>

              {/* Chemistry Preset */}
              <div>
                <div className="text-slate-400 text-[10px] uppercase tracking-wider mb-1">
                  Shell Chemistry Preset
                </div>
                <div className="grid grid-cols-3 gap-1">
                  {(
                    [
                      ['chalmers_nife', 'Ni–Fe'],
                      ['mit_ec3', 'MIT ec³'],
                      ['interdigitated_3dcp', 'Interdig.'],
                    ] as Array<[ChemistryId, string]>
                  ).map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => onSetOverride({ chemistry: id })}
                      className={`px-2 py-1 rounded-lg border font-medium transition ${
                        eff.chemistry === id
                          ? 'border-emerald-400/70 bg-emerald-500/20 text-emerald-200'
                          : 'border-slate-800 bg-studio-950/70 text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Free-Roam Sandbox Shortcut */}
              <div className="pt-1 border-t border-slate-800">
                <button
                  type="button"
                  onClick={onEnterSandbox}
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-700/80 bg-studio-950/80 hover:border-emerald-400/60 text-slate-200 font-medium transition"
                >
                  Enter Free-Roam CAD Sandbox
                </button>
              </div>
            </aside>
          ) : eff.mode === 'block_catalog_plug' && !snapshot.isEnded ? (
            /* V3 Interactive 4-Type Plug-Together Block Catalog & Built-In Outlet Spec Card */
            <aside
              data-testid="block-catalog-card"
              className="pointer-events-auto w-[304px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-emerald-400/40 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 p-3 space-y-2 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5 text-emerald-300 font-semibold uppercase tracking-wider text-[10px]">
                  <Grid2x2 className="w-3.5 h-3.5 shrink-0" />
                  4-Type Plug-Together Kit
                </span>
                <span className="font-mono text-[10px] text-amber-300">
                  {Math.round(eff.plug_explode * 100)}% {isPlugExploded ? 'Exploded' : 'Snapped'}
                </span>
              </div>

              {/* Live Outlet Block Status Badge */}
              <div
                data-testid="outlet-status-badge"
                className={`rounded-xl border px-2.5 py-1.5 flex items-center justify-between gap-2 text-[10px] font-mono ${
                  eff.show_outlet_power
                    ? 'border-emerald-400/60 bg-emerald-500/15 text-emerald-200'
                    : 'border-slate-700 bg-studio-950/80 text-slate-400'
                }`}
              >
                <span className="flex items-center gap-1.5 truncate">
                  <Zap
                    className={`w-3.5 h-3.5 shrink-0 ${
                      eff.show_outlet_power ? 'text-amber-300' : 'text-slate-500'
                    }`}
                  />
                  <span className="truncate font-semibold">
                    {eff.show_outlet_power ? '120 V AC Ready · 100 W USB-C PD' : 'Outlet Trace Paused'}
                  </span>
                </span>
                <span
                  className={`w-2 h-2 rounded-full shrink-0 ${
                    eff.show_outlet_power ? 'bg-emerald-400' : 'bg-slate-600'
                  }`}
                />
              </div>

              {/* Plug-Together Snap / Explode Slider + Toggle Buttons */}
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
                    className="px-2 py-1 rounded-lg border border-amber-400/60 bg-amber-500/20 hover:bg-amber-500/30 text-amber-200 font-semibold transition"
                  >
                    {isPlugExploded ? 'Snap Together' : 'Explode Joints'}
                  </button>
                  <button
                    type="button"
                    data-testid="outlet-power-toggle"
                    onClick={() => onSetOverride({ show_outlet_power: !eff.show_outlet_power })}
                    className={`px-2 py-1 rounded-lg border font-semibold transition ${
                      eff.show_outlet_power
                        ? 'border-emerald-400/70 bg-emerald-500/20 text-emerald-200'
                        : 'border-slate-700 bg-studio-950/80 text-slate-300'
                    }`}
                  >
                    {eff.show_outlet_power ? 'Hide Power Trace' : 'Live Power Trace'}
                  </button>
                </div>
              </div>

              {/* Clickable 4 Block Type + Outlet Block Selector Chips */}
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
                          ? 'border-sky-400/70 bg-sky-500/20 text-white'
                          : 'border-slate-800 bg-studio-950/75 text-slate-300 hover:border-slate-700 hover:text-white'
                      }`}
                    >
                      {card.shortLabel}
                    </button>
                  );
                })}
              </div>

              {/* Active Selected Block Type Spec Readout */}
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
          ) : eff.mode === 'shipping_pallet' && !snapshot.isEnded ? (
            /* Crisp Logistics Spec Overlay when showcasing Factory Shipping Pallet */
            <aside
              data-testid="shipping-logistics-card"
              className="pointer-events-auto w-[285px] max-w-[calc(100vw-2rem)] max-h-full overflow-y-auto rounded-2xl border border-amber-400/40 bg-studio-900/90 backdrop-blur-xl shadow-2xl shadow-black/60 p-3.5 space-y-2 text-xs"
            >
              <div className="flex items-center gap-2 text-amber-300 font-semibold uppercase tracking-wider text-[11px]">
                <Truck className="w-4 h-4 shrink-0" />
                Factory Pallet Logistics
              </div>
              <p className="text-[11px] text-slate-300 leading-snug">
                Standardized factory-printed concrete+CF LEGO blocks ship on standard{' '}
                <span className="font-mono text-white">1200×1000 mm</span> pallets — zero giant on-site 3DCP gantry crane.
              </p>
              <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px]">
                <div className="rounded-lg border border-slate-800 bg-studio-950/80 p-2">
                  <div className="text-slate-400 flex items-center gap-1">
                    <Package className="w-3 h-3 text-amber-400" /> Half-Ton Pickup
                  </div>
                  <div className="text-sm font-bold text-white mt-0.5">
                    {homeLogistics.pickupBedBlocks} blocks
                  </div>
                  <div className="text-[9px] text-emerald-300">
                    ~{homeLogistics.pickupPayloadKg.toLocaleString()} kg payload
                  </div>
                </div>
                <div className="rounded-lg border border-slate-800 bg-studio-950/80 p-2">
                  <div className="text-slate-400 flex items-center gap-1">
                    <Truck className="w-3 h-3 text-sky-400" /> 53-ft Flatbed
                  </div>
                  <div className="text-sm font-bold text-white mt-0.5">
                    {homeLogistics.semiTruckBlocks.toLocaleString()} blks
                  </div>
                  <div className="text-[9px] text-sky-300">
                    ~{(homeLogistics.semiPayloadKg / 1000).toFixed(1)} t · 1 full home
                  </div>
                </div>
              </div>
              <div className="text-[10px] text-emerald-300 font-medium border-t border-slate-800 pt-1.5">
                4 Block Types · Stack Basement, First &amp; Second Floor · Single-block swap-out
              </div>
            </aside>
          ) : null}
        </div>

        {/* Right: 2-Tab Interactive Simulator (Tab 1: 3-Level Home + Thermal Room · Tab 2: Patio/Plaza) */}
        <div className="flex flex-col justify-center max-h-full">
          {showCalculator && !snapshot.isEnded && (
            <ScaleCalculatorOverlay
              activeTab={simulatorTab}
              onChangeTab={onChangeSimulatorTab}
              areaM2={eff.patio_area_m2}
              thicknessMm={thicknessMm}
              chemistry={eff.chemistry}
              solarPvKw={eff.solar_pv_kw}
              windTurbineKw={eff.wind_turbine_kw}
              carbonTempC={eff.carbon_temp_c}
              pelletBackupActive={eff.pellet_burner_active}
              seasonMode={eff.season_mode}
              diverterMode={eff.diverter_mode}
              dhwDemandActive={eff.dhw_demand_active}
              thermalRoomXray={eff.thermal_room_xray}
              metrics={metrics}
              availableDetourIds={availableDetourIds}
              onChangeArea={(area) => onSetOverride({ mode: 'patio_calculator', patio_area_m2: area })}
              onChangeThickness={onChangeThickness}
              onChangeChemistry={(chem) => onSetOverride({ chemistry: chem })}
              onSetOverride={(patch) => onSetOverride(patch, false)}
              onPlayInsight={onEnterDetour}
              onClose={calculatorOpen ? onToggleCalculator : undefined}
            />
          )}
        </div>
      </div>

      {/* BOTTOM CHROME: Single-Row 6 Q&A Detour Pills + Speaker Waveform + Karaoke Captions + Transport Bar */}
      <footer className="relative z-20 px-4 pb-2.5 sm:px-5 sm:pb-3 space-y-1.5">
        {/* Interactive AI Engineer Q&A Detour Quick Bar (strictly top 6 pills on 1 single row at 1280px!) */}
        {!snapshot.isEnded && !snapshot.activeDetour && (
          <div className="pointer-events-auto flex items-center justify-center gap-1.5 flex-nowrap overflow-x-auto">
            {quickBarDetours.map((detour) => (
              <button
                key={detour.id}
                type="button"
                data-testid={`detour-pill-${detour.id}`}
                onClick={() => onEnterDetour(detour.id)}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-slate-700/70 bg-studio-900/80 hover:border-emerald-400/70 hover:bg-emerald-500/15 text-[11px] font-medium text-slate-300 hover:text-emerald-100 backdrop-blur-md transition whitespace-nowrap shrink-0"
              >
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 shrink-0" />
                {formatDetourPillLabel(detour.id, detour.badge, detour.title)}
              </button>
            ))}
          </div>
        )}

        {/* Active AI Speaker Badge + Audio-Reactive RMS Waveform + Karaoke Captions */}
        {captionsEnabled && !snapshot.isSandbox && !snapshot.isEnded && snapshot.captionText && (
          <div className="mx-auto max-w-3xl flex flex-col items-center gap-1.5">
            <div className="inline-flex items-center gap-2.5 px-3 py-1 rounded-full border border-slate-700/70 bg-studio-950/85 backdrop-blur-md">
              <span
                className="w-2 h-2 rounded-full"
                style={{ backgroundColor: speakerColor }}
              />
              <span className="text-[11px] font-semibold text-white">{activeVoice.label}</span>
              <span className="text-[10px] text-slate-400 hidden sm:inline">
                {activeVoice.role} · Kokoro AI
              </span>
              <div className="flex items-end gap-[2px] h-3.5 pl-1" aria-hidden="true">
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

            {/* Karaoke-Highlighted Captions */}
            <div
              data-testid="karaoke-captions"
              className="rounded-xl border border-slate-800/80 bg-studio-950/85 backdrop-blur-md px-4 py-2 text-center text-sm sm:text-[15px] leading-relaxed shadow-xl"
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
                          ? 'text-amber-300 font-semibold scale-[1.05]'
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

        {/* Cinema Transport Bar with 6-Chapter Segmented Timeline */}
        <div className="pointer-events-auto mx-auto max-w-5xl rounded-2xl border border-slate-700/80 bg-studio-900/90 backdrop-blur-xl px-3.5 py-2.5 shadow-2xl shadow-black/70">
          <div className="mb-2">
            <div className="flex items-center gap-1 w-full h-5 group">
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
                        className="absolute right-1.5 top-1/2 -translate-y-1/2 w-2.5 h-2.5 rotate-45 bg-emerald-400 border border-studio-950 hover:scale-125 transition shadow"
                      />
                    )}
                  </div>
                );
              })}
            </div>

            {/* Chapter Quick Labels */}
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
                    {act.index + 1}. {act.title.split(' ').slice(0, 3).join(' ')}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Controls Row */}
          <div className="flex items-center justify-between gap-3">
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                data-testid="play-pause-btn"
                onClick={onTogglePlay}
                aria-label={snapshot.isPlaying ? 'Pause pitch' : 'Play pitch'}
                className="flex items-center justify-center w-9 h-9 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 shadow-md shadow-sky-500/25 transition"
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
                className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
              >
                <SkipBack className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => onSkip(10)}
                aria-label="Forward 10 seconds"
                className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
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
                className={`p-2 rounded-lg transition ${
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
                className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
              >
                {muted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4" />}
              </button>

              <button
                type="button"
                onClick={onToggleFullscreen}
                aria-label={isFullscreen ? 'Exit fullscreen' : 'Enter fullscreen'}
                className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800/80 transition"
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
        />
      )}
    </div>
  );
};
