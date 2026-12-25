import React from 'react';
import { Compass, Download, FileCode2, Play, RotateCcw, ShieldCheck, Sparkles } from 'lucide-react';
import type { TileMetrics, Toolpath3DCP } from '../types/pitch';
import type { ScheduledDetour } from '../engine/DirectorTimeline';

export interface EndCardOverlayProps {
  metrics: TileMetrics;
  toolpath: Toolpath3DCP;
  detours: ScheduledDetour[];
  onEnterSandbox: () => void;
  onReplay: () => void;
  onOpenDetour: (detourId: string) => void;
  onOpenAudit: () => void;
}

function triggerDownload(filename: string, content: string, mime = 'application/json') {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const EndCardOverlay: React.FC<EndCardOverlayProps> = ({
  metrics,
  toolpath,
  detours,
  onEnterSandbox,
  onReplay,
  onOpenDetour,
  onOpenAudit,
}) => {
  const handleDownloadSpecs = () => {
    triggerDownload('hexcell_v4_tile_metrics.json', JSON.stringify(metrics, null, 2));
  };

  const handleDownloadToolpath = () => {
    triggerDownload('hexcell_toolpath_3dcp_rnd.json', JSON.stringify(toolpath, null, 2));
  };

  const handleDownloadStlManifest = () => {
    const manifest = [
      '# HexCell V4 — Automated Precast Energy Blocks & Intermodal Outpost Manifest',
      '',
      'Factory Mass-Mfg: 240 blocks/hr/line · 15.0 s takt · $2.02/blk conversion · 80-slot pogo-pin formation rack',
      'Universal Pallet: 1,200 × 1,000 × 144 mm (22 kg tare, <= 712 kg gross, zero overhang)',
      'SKU A Shelter (1-story 33.3 m²): 19.12 t gross · 31 pallets · 1 semi / 1 40-ft ISO HC rail',
      'SKU A+B Outpost (3-level 100 m²): 38.85 t gross · 60 pallets · 2 semis / 2 40-ft ISO HC rail',
      '',
      '## Floor Naming (Exact)',
      '- Basement (waterproofed + optional SKU B Thermal Vault: 909 W vault / 77 W habitable leak)',
      '- Ground Floor (280 mm hollow walls, KD Type 4 door, shored swap pockets)',
      '- Second Floor (160 mm Type 1B deck, honest 4.0 kW rooftop PV)',
    ].join('\n');
    triggerDownload('hexcell_v4_manifest.md', manifest, 'text/markdown');
  };

  return (
    <div
      data-testid="end-card-overlay"
      className="pointer-events-auto absolute inset-0 z-30 flex items-center justify-center bg-studio-950/75 backdrop-blur-md p-4"
    >
      <div className="w-full max-w-xl max-h-full overflow-y-auto rounded-3xl border border-slate-700/80 bg-studio-900/95 shadow-2xl shadow-black/70">
        <div className="px-6 pt-5 pb-4 border-b border-slate-800/80 bg-gradient-to-br from-emerald-500/15 via-transparent to-amber-500/15">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/25 text-[11px] font-semibold text-emerald-300">
            <Sparkles className="w-3.5 h-3.5" /> HexCell V4 Interactive Pitch Complete
          </div>
          <h2 className="mt-2 text-2xl font-bold tracking-tight text-white">
            Factory-Precast Blocks for Hardened Microgrids
          </h2>
          <p className="mt-1 text-sm text-slate-300">
            240 blk/hr precast lines · Universal Rail/Semi/Pickup pallets · Defense FOB, Wildfire Telecom &amp; Arctic Outposts.
          </p>
        </div>

        <div className="p-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <button
              type="button"
              onClick={onEnterSandbox}
              className="flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-xs shadow-lg shadow-sky-500/25 transition"
            >
              <Compass className="w-4 h-4 shrink-0" />
              CAD Sandbox
            </button>
            <button
              type="button"
              onClick={onOpenAudit}
              className="flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl border border-emerald-400/60 bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-200 font-semibold text-xs transition"
            >
              <ShieldCheck className="w-4 h-4 shrink-0" />
              Shark &amp; PhD Fixes
            </button>
            <button
              type="button"
              onClick={onReplay}
              className="flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl border border-slate-700 bg-studio-850 hover:bg-studio-800 text-slate-100 font-semibold text-xs transition"
            >
              <RotateCcw className="w-4 h-4 shrink-0" />
              Replay Pitch
            </button>
          </div>

          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Jump to Engineering Deep-Dives
            </div>
            <div className="flex flex-wrap gap-1.5">
              {detours.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => onOpenDetour(d.id)}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-700/80 bg-studio-950/75 hover:border-emerald-400/60 hover:text-emerald-200 text-xs text-slate-300 transition"
                >
                  <Play className="w-3 h-3 text-emerald-400" />
                  {d.badge}
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-studio-950/75 p-3.5">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Open Reference Specs &amp; Manifest (LICENSE Separated)
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <button
                type="button"
                onClick={handleDownloadSpecs}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700/75 bg-studio-900 hover:border-sky-400/75 text-xs font-medium text-slate-200 transition"
              >
                <Download className="w-3.5 h-3.5 text-sky-400" />
                tile_metrics.json
              </button>
              <button
                type="button"
                onClick={handleDownloadToolpath}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700/75 bg-studio-900 hover:border-amber-400/75 text-xs font-medium text-slate-200 transition"
              >
                <Download className="w-3.5 h-3.5 text-amber-400" />
                R&amp;D Toolpath
              </button>
              <button
                type="button"
                onClick={handleDownloadStlManifest}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700/75 bg-studio-900 hover:border-emerald-400/75 text-xs font-medium text-slate-200 transition"
              >
                <FileCode2 className="w-3.5 h-3.5 text-emerald-400" />
                V4 Manifest
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
