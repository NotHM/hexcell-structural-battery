import React from 'react';
import { Sparkles, ChevronRight, Layers } from 'lucide-react';
import type { LayerInspectInfo, ProjectedHotspot } from '../types/pitch';

export interface HotspotOverlayProps {
  hotspots: ProjectedHotspot[];
  hoveredLayer: LayerInspectInfo | null;
  onSelectDetour: (detourId: string) => void;
}

export const HotspotOverlay: React.FC<HotspotOverlayProps> = ({
  hotspots,
  hoveredLayer,
  onSelectDetour,
}) => {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden z-10">
      {/* Floating 3D-Anchored Interactive Detour Pills */}
      {hotspots.map((h) => {
        if (!h.visible) return null;
        return (
          <button
            key={`${h.id}-${h.anchorNode}`}
            type="button"
            onClick={() => onSelectDetour(h.id)}
            style={{
              left: `${(h.x * 100).toFixed(2)}%`,
              top: `${(h.y * 100).toFixed(2)}%`,
            }}
            className="pointer-events-auto group absolute -translate-x-1/2 -translate-y-1/2 flex items-center gap-2 pl-2.5 pr-3 py-1.5 rounded-full border border-sky-400/50 bg-studio-950/85 hover:bg-sky-500/25 hover:border-sky-300 backdrop-blur-md shadow-lg shadow-black/50 transition-all duration-200 hover:scale-105"
          >
            <span className="relative flex h-2.5 w-2.5">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-amber-400" />
            </span>
            <Sparkles className="w-3 h-3 text-sky-300 shrink-0" />
            <span className="text-[11px] font-medium text-slate-100 whitespace-nowrap max-w-[240px] truncate">
              {h.label}
            </span>
            <ChevronRight className="w-3 h-3 text-slate-400 group-hover:text-white group-hover:translate-x-0.5 transition" />
          </button>
        );
      })}

      {/* Live 3D Layer Hover Inspection Card */}
      {hoveredLayer && (
        <div className="absolute top-16 left-4 max-w-xs rounded-xl border border-slate-700/80 bg-studio-950/90 backdrop-blur-lg p-3 shadow-xl shadow-black/50 transition-opacity">
          <div className="flex items-center gap-2">
            <span
              className="w-2.5 h-2.5 rounded-full shrink-0"
              style={{ backgroundColor: hoveredLayer.color }}
            />
            <span className="text-xs font-semibold text-white">{hoveredLayer.title}</span>
          </div>
          <div className="mt-1 flex items-center gap-1.5 text-[11px] text-sky-300 font-medium">
            <Layers className="w-3 h-3" />
            {hoveredLayer.subtitle}
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-300">{hoveredLayer.spec}</p>
        </div>
      )}
    </div>
  );
};
