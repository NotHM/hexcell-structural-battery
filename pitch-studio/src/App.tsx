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
  const [simulatorTab, setSimulatorTab] = useState<SimulatorTab>('home');
  const [audienceMode, setAudienceMode] = useState<'investor' | 'explorer'>('investor');
  const [thicknessMm, setThicknessMm] = useState(60);

  const rootContainerRef = useRef<HTMLDivElement>(null);

  // Subscribe to DirectorController snapshots
  useEffect(() => {
    const unsubscribe = controller.subscribe((next) => {
      setSnapshot(next);
    });
    return () => {
      unsubscribe();
    };
  }, [controller]);

  // Keep simulator tab aligned with active 3D mode (Tab 1 = 3-Level Home in Act 4/5 & home modes, Tab 2 = Patio/Plaza in patio_calculator)
  useEffect(() => {
    const mode = snapshot.effectiveSceneState.mode;
    if (mode === 'patio_calculator') {
      setSimulatorTab('patio');
    } else if (
      mode === 'lego_home_3level' ||
      mode === 'basement_thermal_hvac' ||
      snapshot.activeAct?.index === 3 ||
      snapshot.activeAct?.index === 4
    ) {
      setSimulatorTab('home');
    }
  }, [snapshot.effectiveSceneState.mode, snapshot.activeAct?.index]);

  // Load real static JSON assets (story_script, tile_metrics, toolpath_3dcp, audio_manifest)
  useEffect(() => {
    let active = true;
    Promise.all([
      fetchJsonOrNull<StoryScript>('./data/story_script.json'),
      fetchJsonOrNull<TileMetrics>('./data/tile_metrics.json'),
      fetchJsonOrNull<Toolpath3DCP>('./data/toolpath_3dcp.json'),
      fetchJsonOrNull<AudioManifest>('./audio/audio_manifest.json'),
    ]).then(([loadedScript, loadedMetrics, loadedToolpath, loadedManifest]) => {
      if (!active) return;
      const finalScript = loadedScript ?? FALLBACK_STORY_SCRIPT;
      if (loadedScript) setScript(loadedScript);
      if (loadedMetrics) {
        setMetrics(loadedMetrics);
        setThicknessMm(loadedMetrics.tile_height_mm || 60);
      }
      if (loadedToolpath) setToolpath(loadedToolpath);

      controller.updateSources(finalScript, loadedManifest);

      // Apply deep-link URL query parameters (?act=..., ?t=..., ?detour=..., ?sandbox=1, ?mode=calculator|home)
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
      if (modeParam === 'calculator') {
        setCalculatorOpen(true);
        setSimulatorTab('patio');
        controller.setUserOverride({ mode: 'patio_calculator', patio_area_m2: 100 });
      } else if (modeParam === 'home') {
        setCalculatorOpen(true);
        setSimulatorTab('home');
        controller.setUserOverride({ mode: 'lego_home_3level' });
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

  // Expose lightweight controller API on window for deterministic QA / headless frame export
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
      setDrawerOpen: (open: boolean) => setDrawerOpen(open),
      setSelectedCatalogBlock: (nodeId: CatalogBlockNodeId | null) =>
        setSelectedCatalogBlock(nodeId),
    };
  }, [controller]);

  // Authoritative playback animation loop syncing HTMLAudioElement & DirectorController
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

  // Sync mute state
  useEffect(() => {
    audioPlayer.setMuted(muted);
  }, [audioPlayer, muted]);

  // Track fullscreen state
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

  // Cinema keyboard shortcuts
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
        controller.returnFromDetour();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [controller, handleToggleFullscreen]);

  const handleUserCameraStart = useCallback(() => {
    controller.setUserCameraOverride(true);
  }, [controller]);

  const handleTogglePlay = useCallback(() => {
    controller.togglePlay();
  }, [controller]);

  const handleSeek = useCallback(
    (timeS: number) => {
      controller.seek(timeS);
    },
    [controller],
  );

  const handleSkip = useCallback(
    (deltaS: number) => {
      controller.skip(deltaS);
    },
    [controller],
  );

  const handleSelectAct = useCallback(
    (actId: string) => {
      controller.seekToAct(actId, snapshot.isPlaying);
    },
    [controller, snapshot.isPlaying],
  );

  const handleEnterDetour = useCallback(
    (detourId: string) => {
      controller.enterDetour(detourId);
    },
    [controller],
  );

  const handleReturnFromDetour = useCallback(() => {
    controller.returnFromDetour();
  }, [controller]);

  const handleResumeAutoCamera = useCallback(() => {
    controller.setUserCameraOverride(false);
  }, [controller]);

  const handleSetOverride = useCallback(
    (patch: Partial<UserOverrides>, resetCamera = false) => {
      if (resetCamera) {
        controller.setUserCameraOverride(false);
      }
      controller.setUserOverride(patch);
    },
    [controller],
  );

  const handleClearOverrides = useCallback(() => {
    controller.clearUserOverrides();
    setThicknessMm(metrics.tile_height_mm || 60);
  }, [controller, metrics.tile_height_mm]);

  const handleChangeSimulatorTab = useCallback(
    (tab: SimulatorTab) => {
      setSimulatorTab(tab);
      controller.setUserCameraOverride(false);
      if (tab === 'patio') {
        controller.setUserOverride({ mode: 'patio_calculator' });
      } else {
        const curMode = controller.getSnapshot().effectiveSceneState.mode;
        if (curMode !== 'lego_home_3level' && curMode !== 'basement_thermal_hvac') {
          controller.setUserOverride({ mode: 'lego_home_3level' });
        }
      }
    },
    [controller],
  );

  const handleToggleCalculator = useCallback(() => {
    setCalculatorOpen((prev) => {
      const next = !prev;
      if (next) {
        const curMode = controller.getSnapshot().effectiveSceneState.mode;
        if (curMode === 'patio_calculator') {
          setSimulatorTab('patio');
        } else {
          setSimulatorTab('home');
          if (curMode !== 'lego_home_3level' && curMode !== 'basement_thermal_hvac') {
            controller.setUserCameraOverride(false);
            controller.setUserOverride({ mode: 'lego_home_3level' });
          }
        }
      } else {
        const ovMode = controller.getSnapshot().userOverrides.mode;
        if (ovMode === 'patio_calculator' || ovMode === 'lego_home_3level') {
          controller.clearUserOverrides();
        }
      }
      return next;
    });
  }, [controller]);

  const handleEnterSandbox = useCallback(() => {
    setDrawerOpen(true);
    controller.enterSandbox();
  }, [controller]);

  const handleExitSandbox = useCallback(() => {
    controller.exitSandbox();
  }, [controller]);

  const isAct5 =
    snapshot.activeAct?.id === 'act5_thermal_room' ||
    snapshot.activeAct?.id === 'act5_carbon_thermal' ||
    snapshot.activeAct?.id === 'act5_honest_physics' ||
    snapshot.activeAct?.index === 4;
  const rightDrawerOpen =
    !snapshot.isEnded &&
    (calculatorOpen || snapshot.effectiveSceneState.mode === 'patio_calculator' || isAct5);
  const leftDrawerOpen =
    !snapshot.isEnded &&
    (drawerOpen ||
      snapshot.effectiveSceneState.mode === 'shipping_pallet' ||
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
        thicknessMm={thicknessMm}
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
        audienceMode={audienceMode}
        thicknessMm={thicknessMm}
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
        onChangeSimulatorTab={handleChangeSimulatorTab}
        onChangeAudienceMode={setAudienceMode}
        onSetOverride={handleSetOverride}
        onClearOverrides={handleClearOverrides}
        onChangeThickness={setThicknessMm}
        onEnterSandbox={handleEnterSandbox}
        onExitSandbox={handleExitSandbox}
      />
    </main>
  );
};

export default App;
