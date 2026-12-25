import React from 'react';
import { Compass, Download, FileCode2, Play, RotateCcw, Sparkles } from 'lucide-react';
import type { TileMetrics, Toolpath3DCP } from '../types/pitch';
import type { ScheduledDetour } from '../engine/DirectorTimeline';

export interface EndCardOverlayProps {
  metrics: TileMetrics;
  toolpath: Toolpath3DCP;
  detours: ScheduledDetour[];
  onEnterSandbox: () => void;
  onReplay: () => void;
  onOpenDetour: (detourId: string) => void;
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
}) => {
  const handleDownloadSpecs = () => {
    triggerDownload('hexcell_tile_metrics.json', JSON.stringify(metrics, null, 2));
  };

  const handleDownloadToolpath = () => {
    triggerDownload('hexcell_toolpath_3dcp.json', JSON.stringify(toolpath, null, 2));
  };

  const handleDownloadStlManifest = () => {
    const manifest = [
      '# HexCell Structural Battery LEGO Blocks & 3-Level Thermal Home — OpenSCAD Manifest',
      '',
      `Block Footprint: ${metrics.tile_flat_to_flat_mm} mm flat-to-flat × ${metrics.tile_height_mm} mm thick`,
      `Block Mass: ${metrics.tile_mass_kg} kg | Active Volume: ${metrics.active_volume_l} L | Compressive: ${metrics.compressive_strength_mpa} MPa`,
      `3DCP Factory Spec: Ø${metrics.nozzle_diameter_mm} mm nozzle | ${metrics.layer_height_mm} mm layer height | ${metrics.electrolyte_sep_t_mm} mm short-guard separator`,
      '',
      '## Local OpenSCAD Build Command',
      '```bash',
      'cd hexcell-structural-battery/scad && ./build.sh',
      '```',
      '',
      '## Exported Watertight STL Parts (`scad/exports/parts/`)',
      '- 4-Type Plug-Together Catalog: `block_type1_floor_roof.stl`, `block_type2_wall.stl`, `block_type2_wall_outlet.stl`, `block_type3_door_single.stl`, `block_type4_door_double.stl`, `block_plug_connectors.stl`',
      '- Block & Diverter: `tile_base_concrete.stl`, `tile_walls_concrete_beads.stl`, `tile_wear_cap.stl`, `tile_airflow_diverter.stl`',
      '- Electrochemistry: `tile_electrolyte_core.stl`, `tile_isolation_rings.stl`, `tile_cf_anode.stl`, `tile_cf_cathode.stl`',
      '- Interlock & Seal: `tile_epdm_gasket.stl`, `tile_busbar_pos.stl`, `tile_busbar_neg.stl`, `tile_bridge_clip.stl`',
      '- 3-Level Stacked LEGO Home (Basement, First Floor, Second Floor): `home_earth_cutaway.stl`, `home_level_underground.stl`, `home_level_ground.stl`, `home_level_upper.stl`, `home_swap_block.stl`, `home_outlet_blocks.stl`',
      '- Insulated Thermal Room & HVAC: `home_thermal_room_partition.stl`, `home_water_heater.stl`, `home_thermal_dampers.stl`, `home_carbon_vault.stl`, `home_carbon_blocks.stl`, `home_pellet_burner.stl`, `home_hvac_hot_air.stl`, `home_hvac_cooling.stl`',
      '- Roof Renewables & Logistics: `home_solar_array.stl`, `home_wind_mast.stl`, `home_wind_rotor.stl`, `shipping_pallet_stack.stl`',
      '- Desktop Prototyping: `formwork_mold_shell.stl`, `formwork_mold_jig.stl` (250×250 mm FDM printable)',
    ].join('\n');
    triggerDownload('hexcell_stl_fabrication_manifest.md', manifest, 'text/markdown');
  };

  return (
    <div
      data-testid="end-card-overlay"
      className="pointer-events-auto absolute inset-0 z-30 flex items-center justify-center bg-studio-950/75 backdrop-blur-md p-4"
    >
      <div className="w-full max-w-xl max-h-full overflow-y-auto rounded-3xl border border-slate-700/80 bg-studio-900/95 shadow-2xl shadow-black/70">
        <div className="px-6 pt-6 pb-4 border-b border-slate-800/80 bg-gradient-to-br from-sky-500/15 via-transparent to-amber-500/10">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-[11px] font-semibold text-emerald-300">
            <Sparkles className="w-3.5 h-3.5" /> Interactive Pitch Complete
          </div>
          <h2 className="mt-2.5 text-2xl font-bold tracking-tight text-white">
            HexCell LEGO Structural Battery &amp; Thermal Homes
          </h2>
          <p className="mt-1 text-sm text-slate-300">
            Factory-printed concrete+CF blocks, Basement superheated carbon storage, and zero-demolition swap-out — all open-source OpenSCAD.
          </p>
        </div>

        <div className="p-6 space-y-5">
          {/* Primary Actions */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <button
              type="button"
              onClick={onEnterSandbox}
              className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-sm shadow-lg shadow-sky-500/25 transition"
            >
              <Compass className="w-4 h-4" />
              Enter Free-Roam CAD Sandbox
            </button>
            <button
              type="button"
              onClick={onReplay}
              className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl border border-slate-700 bg-studio-850 hover:bg-studio-800 text-slate-100 font-semibold text-sm transition"
            >
              <RotateCcw className="w-4 h-4" />
              Replay Full Pitch
            </button>
          </div>

          {/* Engineer Q&A Jump (dynamically renders all 6 upgraded detours!) */}
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Jump to Materials &amp; Thermal Engineer Deep-Dives
            </div>
            <div className="flex flex-wrap gap-1.5">
              {detours.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => onOpenDetour(d.id)}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border border-slate-700/80 bg-studio-950/70 hover:border-emerald-400/60 hover:text-emerald-200 text-xs text-slate-300 transition"
                >
                  <Play className="w-3 h-3 text-emerald-400" />
                  {d.badge}: {d.title.split(' ').slice(0, 3).join(' ')}
                </button>
              ))}
            </div>
          </div>

          {/* Open-Source CAD & Spec Downloads */}
          <div className="rounded-2xl border border-slate-800 bg-studio-950/70 p-4">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
              Download Parametric CAD Specs &amp; Fabrication Manifest
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <button
                type="button"
                onClick={handleDownloadSpecs}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700/70 bg-studio-900 hover:border-sky-400/70 text-xs font-medium text-slate-200 transition"
              >
                <Download className="w-3.5 h-3.5 text-sky-400" />
                tile_metrics.json
              </button>
              <button
                type="button"
                onClick={handleDownloadToolpath}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700/70 bg-studio-900 hover:border-amber-400/70 text-xs font-medium text-slate-200 transition"
              >
                <Download className="w-3.5 h-3.5 text-amber-400" />
                toolpath_3dcp.json
              </button>
              <button
                type="button"
                onClick={handleDownloadStlManifest}
                className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-700/70 bg-studio-900 hover:border-emerald-400/70 text-xs font-medium text-slate-200 transition"
              >
                <FileCode2 className="w-3.5 h-3.5 text-emerald-400" />
                STL / SCAD Guide
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
