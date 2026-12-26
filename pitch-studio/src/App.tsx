import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  FALLBACK_STORY_SCRIPT,
  FALLBACK_TILE_METRICS,
  FALLBACK_TOOLPATH,
} from './data/fallbackData';
import type {
  AudioManifest,
  CatalogBlockNodeId,
  LayerInspectInfo,
  ProjectedHotspot,
  StoryScript,
  TileMetrics,
  Toolpath3DCP,
  UserOverrides,
} from './types/pitch';
import { DirectorController, type DirectorSnapshot } from './engine/DirectorTimeline';
import { AudioSyncPlayer } from './engine/AudioSyncPlayer';
import { HexCellStage } from './scene/HexCellStage';
import { VideoPlayerHUD } from './components/VideoPlayerHUD';
import { SharkAuditModal } from './components/SharkAuditModal';
import { SceneScriptDrawer } from './components/SceneScriptDrawer';
import type { SimulatorTab } from './components/ScaleCalculatorOverlay';

async function fetchJsonOrNull<T>(url: string): Promise<T | null> {
  try {
    const res = await fetch(url, { cache: 'no-cache' });
    if (!res.ok) return null;
    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export const App: React.FC = () => {
  const [script, setScript] = useState<StoryScript>(FALLBACK_STORY_SCRIPT);
  const [metrics, setMetrics] = useState<TileMetrics>(FALLBACK_TILE_METRICS);
  const [toolpath, setToolpath] = useState<Toolpath3DCP>(FALLBACK_TOOLPATH);

  const controllerRef = useRef<DirectorController | null>(null);
  if (!controllerRef.current) {
    controllerRef.current = new DirectorController(FALLBACK_STORY_SCRIPT, null);
  }
  const controller = controllerRef.current;

  const audioPlayerRef = useRef<AudioSyncPlayer | null>(null);
  if (!audioPlayerRef.current) {
    audioPlayerRef.current = new AudioSyncPlayer();
  }
  const audioPlayer = audioPlayerRef.current;

  const [snapshot, setSnapshot] = useState<DirectorSnapshot>(() => controller.getSnapshot());
  const [projectedHotspots, setProjectedHotspots] = useState<ProjectedHotspot[]>([]);
  const [hoveredLayer, setHoveredLayer] = useState<LayerInspectInfo | null>(null);
  const [selectedCatalogBlock, setSelectedCatalogBlock] =
    useState<CatalogBlockNodeId | null>('cat_outlet_block');

  const [captionsEnabled, setCaptionsEnabled] = useState(true);
  const [muted, setMuted] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [calculatorOpen, setCalculatorOpen] = useState(false);
  const [auditOpen, setAuditOpen] = useState(false);
  const [scriptDrawerOpen, setScriptDrawerOpen] = useState(false);
  const [simulatorTab, setSimulatorTab] = useState<SimulatorTab>('shelter');
  const [cartridgeCount, setCartridgeCount] = useState(14);
  const [audienceMode, setAudienceMode] = useState<'investor' | 'explorer'>('investor');

  const rootContainerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const unsubscribe = controller.subscribe((next) => {
      setSnapshot(next);
    });
    return () => {
      unsubscribe();
    };
  }, [controller]);

  // Keep simulator tab aligned with active 3D mode (Tab 1 = Shelter SKU A, Tab 2 = 3-Level Outpost A+B)
  useEffect(() => {
    const mode = snapshot.effectiveSceneState.mode;
    if (mode === 'lego_home_3level' || mode === 'basement_thermal_hvac') {
      setSimulatorTab('outpost');
    } else if (mode === 'universal_logistics' || mode === 'factory_line') {
      setSimulatorTab('shelter');
    }
  }, [snapshot.effectiveSceneState.mode]);

  // Load V4 static JSON assets (preferring v4.x over older cached v3.x files)
  useEffect(() => {
    let active = true;
    Promise.all([
      fetchJsonOrNull<StoryScript>('./data/story_script.json'),
      fetchJsonOrNull<TileMetrics>('./data/tile_metrics.json'),
      fetchJsonOrNull<Toolpath3DCP>('./data/toolpath_3dcp.json'),
      fetchJsonOrNull<AudioManifest>('./audio/audio_manifest.json'),
    ]).then(([loadedScript, loadedMetrics, loadedToolpath, loadedManifest]) => {
      if (!active) return;

      const isV4Script = Boolean(loadedScript?.version?.startsWith('4.'));
      const finalScript = isV4Script && loadedScript ? loadedScript : FALLBACK_STORY_SCRIPT;
      setScript(finalScript);

      const isV4Metrics = Boolean(
        loadedMetrics?.factory_manufacturing && loadedMetrics?.universal_logistics,
      );
      if (loadedMetrics && isV4Metrics) {
        setMetrics(loadedMetrics);
      } else if (loadedMetrics) {
        // Merge compatible fields while preserving V4 factory/logistics/two-stage thermal defaults
        setMetrics({
          ...FALLBACK_TILE_METRICS,
          ...loadedMetrics,
          presets: {
            ...FALLBACK_TILE_METRICS.presets,
            ...(loadedMetrics.presets ?? {}),
          },
          factory_manufacturing:
            loadedMetrics.factory_manufacturing ?? FALLBACK_TILE_METRICS.factory_manufacturing,
          universal_logistics:
            loadedMetrics.universal_logistics ?? FALLBACK_TILE_METRICS.universal_logistics,
          home_3level: {
            ...FALLBACK_TILE_METRICS.home_3level!,
            ...(loadedMetrics.home_3level ?? {}),
            thermal_room: {
              ...FALLBACK_TILE_METRICS.home_3level!.thermal_room,
              ...(loadedMetrics.home_3level?.thermal_room ?? {}),
            },
          },
        });
      }

      if (loadedToolpath) setToolpath(loadedToolpath);

      controller.updateSources(finalScript, isV4Script ? loadedManifest : null);

      const params = new URLSearchParams(window.location.search);
      const actParam = params.get('act');
      const tParam = params.get('t');
      const detourParam = params.get('detour');
      const modeParam = params.get('mode');
      const sandboxParam = params.get('sandbox');

      if (actParam) {
        controller.seekToAct(actParam, false);
      } else if (tParam !== null && !Number.isNaN(Number(tParam))) {
        controller.seek(Number(tParam));
      }
      if (detourParam) {
        controller.enterDetour(detourParam);
      }
      if (modeParam === 'shelter') {
        setCalculatorOpen(true);
        setSimulatorTab('shelter');
        controller.setUserOverride({ mode: 'universal_logistics', logistics_focus: 'semi' });
      } else if (modeParam === 'outpost' || modeParam === 'home') {
        setCalculatorOpen(true);
        setSimulatorTab('outpost');
        controller.setUserOverride({ mode: 'lego_home_3level', room_build_stage: 'all' });
      } else if (modeParam === 'factory') {
        controller.setUserOverride({ mode: 'factory_line' });
      } else if (modeParam === 'logistics') {
        controller.setUserOverride({ mode: 'universal_logistics', logistics_focus: 'flow' });
      } else if (modeParam === 'catalog') {
        controller.setUserOverride({
          mode: 'block_catalog_plug',
          plug_explode: 0.45,
          show_outlet_power: true,
        });
      }
      if (sandboxParam === '1') {
        setDrawerOpen(true);
        controller.enterSandbox();
      }
    });

    return () => {
      active = false;
    };
  }, [controller]);

  // Expose lightweight controller API on window for deterministic Playwright E2E QA
  useEffect(() => {
    (window as unknown as Record<string, unknown>).__HEXCELL_DIRECTOR__ = {
      seek: (s: number) => controller.seek(s),
      seekToAct: (id: string) => controller.seekToAct(id, false),
      enterDetour: (id: string) => controller.enterDetour(id),
      getSnapshot: () => controller.getSnapshot(),
      setOverride: (patch: Partial<UserOverrides>) => controller.setUserOverride(patch),
      clearOverrides: () => controller.clearUserOverrides(),
      setSimulatorTab: (tab: SimulatorTab) => setSimulatorTab(tab),
      setCalculatorOpen: (open: boolean) => setCalculatorOpen(open),
      setAuditOpen: (open: boolean) => setAuditOpen(open),
      setDrawerOpen: (open: boolean) => setDrawerOpen(open),
      setScriptDrawerOpen: (open: boolean) => setScriptDrawerOpen(open),
      setSelectedCatalogBlock: (nodeId: CatalogBlockNodeId | null) =>
        setSelectedCatalogBlock(nodeId),
    };
  }, [controller]);

  useEffect(() => {
    let rafId = 0;
    let lastTs = performance.now();

    const frame = (now: number) => {
      const dtS = Math.min(0.1, Math.max(0, (now - lastTs) / 1000));
      lastTs = now;

      const cur = controller.getSnapshot();
      const shouldPlayAudio =
        cur.isPlaying &&
        Boolean(cur.activeClipId) &&
        (cur.activeDetour !== null ||
          (cur.activeBeat !== null && cur.mainTimeS >= cur.activeBeat.startS - 0.02));

      audioPlayer.sync(
        cur.activeClipId,
        cur.activeClipAudioUrl,
        cur.activeClipLocalTimeS,
        shouldPlayAudio,
      );

      if (!cur.activeDetour && cur.activeBeat) {
        const beats = controller.getTimeline().beats;
        const idx = beats.findIndex((b) => b.id === cur.activeBeat?.id);
        if (idx >= 0 && idx + 1 < beats.length) {
          audioPlayer.preload(beats[idx + 1].audioUrl);
        }
      }

      if (cur.isPlaying) {
        const audioClock = audioPlayer.getAuthoritativeClock(cur.activeClipId);
        controller.tick(dtS, audioClock);
      }

      rafId = requestAnimationFrame(frame);
    };

    rafId = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(rafId);
      audioPlayer.dispose();
    };
  }, [controller, audioPlayer]);

  useEffect(() => {
    audioPlayer.setMuted(muted);
  }, [audioPlayer, muted]);

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const handleToggleFullscreen = useCallback(() => {
    if (!document.fullscreenElement) {
      rootContainerRef.current?.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName?.toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

      if (e.code === 'Space') {
        e.preventDefault();
        controller.togglePlay();
      } else if (e.code === 'ArrowLeft') {
        e.preventDefault();
        controller.skip(-10);
      } else if (e.code === 'ArrowRight') {
        e.preventDefault();
        controller.skip(10);
      } else if (e.key.toLowerCase() === 'c') {
        setDrawerOpen((prev) => !prev);
      } else if (e.key.toLowerCase() === 'm') {
        setMuted((prev) => !prev);
      } else if (e.key.toLowerCase() === 'f') {
        handleToggleFullscreen();
      } else if (e.code === 'Escape') {
        if (scriptDrawerOpen) setScriptDrawerOpen(false);
        else if (auditOpen) setAuditOpen(false);
        else controller.returnFromDetour();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [controller, handleToggleFullscreen, auditOpen, scriptDrawerOpen]);

  const handleUserCameraStart = useCallback(() => {
    controller.setUserCameraOverride(true);
  }, [controller]);

  const handleTogglePlay = useCallback(() => {
    controller.togglePlay();
  }, [controller]);

  const handleSeek = useCallback((timeS: number) => {
    controller.seek(timeS);
  }, [controller]);

  const handleSkip = useCallback((deltaS: number) => {
    controller.skip(deltaS);
  }, [controller]);

  const handleSelectAct = useCallback((actId: string) => {
    controller.seekToAct(actId, snapshot.isPlaying);
  }, [controller, snapshot.isPlaying]);

  const handleEnterDetour = useCallback((detourId: string) => {
    controller.enterDetour(detourId);
  }, [controller]);

  const handleReturnFromDetour = useCallback(() => {
    controller.returnFromDetour();
  }, [controller]);

  const handleResumeAutoCamera = useCallback(() => {
    controller.setUserCameraOverride(false);
  }, [controller]);

  const handleSetOverride = useCallback((patch: Partial<UserOverrides>, resetCamera = false) => {
    if (resetCamera) controller.setUserCameraOverride(false);
    controller.setUserOverride(patch);
  }, [controller]);

  const handleClearOverrides = useCallback(() => {
    controller.clearUserOverrides();
  }, [controller]);

  const handleChangeSimulatorTab = useCallback((tab: SimulatorTab) => {
    setSimulatorTab(tab);
    controller.setUserCameraOverride(false);
    if (tab === 'shelter') {
      controller.setUserOverride({ mode: 'universal_logistics', logistics_focus: 'semi' });
    } else {
      const curMode = controller.getSnapshot().effectiveSceneState.mode;
      if (curMode !== 'lego_home_3level' && curMode !== 'basement_thermal_hvac') {
        controller.setUserOverride({ mode: 'lego_home_3level', room_build_stage: 'all' });
      }
    }
  }, [controller]);

  const handleToggleCalculator = useCallback(() => {
    setCalculatorOpen((prev) => !prev);
  }, []);

  const handleEnterSandbox = useCallback(() => {
    setDrawerOpen(true);
    controller.enterSandbox();
  }, [controller]);

  const handleExitSandbox = useCallback(() => {
    controller.exitSandbox();
  }, [controller]);

  const isAct5 =
    snapshot.activeAct?.id === 'act5_modular_rooms' ||
    snapshot.activeAct?.index === 4;
  const rightDrawerOpen =
    !snapshot.isEnded &&
    (calculatorOpen || snapshot.effectiveSceneState.mode === 'basement_thermal_hvac' || isAct5);
  const leftDrawerOpen =
    !snapshot.isEnded &&
    (drawerOpen ||
      snapshot.effectiveSceneState.mode === 'factory_line' ||
      snapshot.effectiveSceneState.mode === 'universal_logistics' ||
      snapshot.effectiveSceneState.mode === 'block_catalog_plug');

  return (
    <main
      ref={rootContainerRef}
      className="relative w-screen h-screen overflow-hidden bg-[#070A10] text-slate-100"
    >
      <HexCellStage
        cameraPose={snapshot.camera}
        nativeMode={snapshot.sceneState.mode}
        sceneState={snapshot.effectiveSceneState}
        cameraOverride={snapshot.cameraOverride}
        leftDrawerOpen={leftDrawerOpen}
        rightDrawerOpen={rightDrawerOpen}
        metrics={metrics}
        toolpath={toolpath}
        thicknessMm={metrics.tile_height_mm || 60}
        hotspots={snapshot.activeHotspots}
        selectedCatalogBlock={selectedCatalogBlock}
        onSelectCatalogBlock={setSelectedCatalogBlock}
        onUserCameraStart={handleUserCameraStart}
        onHoverLayer={setHoveredLayer}
        onProjectHotspots={setProjectedHotspots}
      />

      <VideoPlayerHUD
        script={script}
        timeline={controller.getTimeline()}
        snapshot={snapshot}
        metrics={metrics}
        toolpath={toolpath}
        projectedHotspots={projectedHotspots}
        hoveredLayer={hoveredLayer}
        selectedCatalogBlock={selectedCatalogBlock}
        captionsEnabled={captionsEnabled}
        muted={muted}
        isFullscreen={isFullscreen}
        drawerOpen={drawerOpen}
        calculatorOpen={calculatorOpen}
        simulatorTab={simulatorTab}
        cartridgeCount={cartridgeCount}
        audienceMode={audienceMode}
        onSelectCatalogBlock={setSelectedCatalogBlock}
        onTogglePlay={handleTogglePlay}
        onSeek={handleSeek}
        onSkip={handleSkip}
        onSelectAct={handleSelectAct}
        onEnterDetour={handleEnterDetour}
        onReturnFromDetour={handleReturnFromDetour}
        onResumeAutoCamera={handleResumeAutoCamera}
        onToggleCaptions={() => setCaptionsEnabled((v) => !v)}
        onToggleMute={() => setMuted((v) => !v)}
        onToggleFullscreen={handleToggleFullscreen}
        onToggleDrawer={() => setDrawerOpen((v) => !v)}
        onToggleCalculator={handleToggleCalculator}
        onOpenAudit={() => setAuditOpen(true)}
        onOpenScriptDrawer={() => setScriptDrawerOpen(true)}
        onChangeSimulatorTab={handleChangeSimulatorTab}
        onChangeCartridgeCount={setCartridgeCount}
        onChangeAudienceMode={setAudienceMode}
        onSetOverride={handleSetOverride}
        onClearOverrides={handleClearOverrides}
        onEnterSandbox={handleEnterSandbox}
        onExitSandbox={handleExitSandbox}
      />

      <SharkAuditModal open={auditOpen} onClose={() => setAuditOpen(false)} />
      <SceneScriptDrawer
        open={scriptDrawerOpen}
        activeActId={snapshot.activeAct?.id ?? null}
        activeBeatId={snapshot.activeBeat?.id ?? null}
        activeDetourId={snapshot.activeDetour?.id ?? null}
        onClose={() => setScriptDrawerOpen(false)}
      />
    </main>
  );
};

export default App;
