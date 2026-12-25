# HexCell — Structural Battery LEGO Blocks, 3-Floor Carbon-Heated Home & Interactive AI Pitch

**Live Interactive 3D Pitch Video:** https://nothm.github.io/hexcell-structural-battery/  
**1080p Broadcast Pitch Video (MP4 + SRT):** [Release `v2.0.0`](https://github.com/NotHM/hexcell-structural-battery/releases/tag/v2.0.0)

> **Thesis:** Stop hauling giant 3D concrete gantries to job sites to print monolithic buildings that crack and cannot be repaired. Instead, **factory-print standardized hexagonal concrete + carbon-fiber structural battery LEGO blocks** that ship on a half-ton pickup or flatbed semi, stack underground and above ground like LEGOs, include **plumber-accessible directional airflow diverters**, allow **single-block swap-out**, and pair with a **Basement 1,200 °C superheated carbon thermal battery + pellet burner + earth-coupled cooling loop**.

![Three-Level Stacked HexCell LEGO Home Cutaway](scad/renders/09_lego_home_3level_cutaway.png)

## Render & Interactive Pitch Gallery

| Basement Carbon Thermal & HVAC Core | Pickup / Semi Freight Pallet (80 Blocks) | Dual-Nozzle 3DCP + Carbon Fiber Printhead |
| :---: | :---: | :---: |
| ![Basement Carbon Thermal Core](scad/renders/10_basement_carbon_thermal_hvac.png) | ![Shipping Pallet](scad/renders/11_pickup_pallet_logistics.png) | ![3DCP Printhead](scad/renders/05_3dcp_print_midway.png) |

| 120° Block Cutaway (3DCP Beads + CF Layers) | 1080p Broadcast Pitch — Act 5 Thermal Core |
| :---: | :---: |
| ![Block Cutaway](scad/renders/02_cutaway_wedge.png) | ![Act 5 Thermal Core HUD](video/qa_frames/act5.png) |

## Honest Engineering Specs (Single Source of Truth: `config/tile_metrics.json`)

| Subsystem | Specification |
| :--- | :--- |
| **Standardized Hex LEGO Block** | `300 mm` flat-to-flat × `60 mm` thick (`4.412 L`, `9.56 kg`, `38 MPa` concrete, `1,183 kN` rated load), vertical LEGO stacking bosses + 6-face poka-yoke busbars + EPDM weather seal |
| **Electrochemical Shell Presets** | **Chalmers Ni–Fe** (`3.6 V`, `5.5 Wh/block`, `10.4 kWh_e` across 3-floor home shell) · **MIT `ec³` Supercap** (`4.5 V`, `8.8 Wh/block`, `16.6 kWh_e`) · **3DCP Interdigitated** (`7.0 Wh/block`) |
| **Plumber Airflow Diverter** | Flush quarter-turn brass wrench valve (`tile_airflow_diverter.stl`) + `4.5 mm` underfloor plenums + `Ø6.4 mm` through-block cooling risers (`Heat Floor` / `Cool Floor & Blocks` / `Bypass`) |
| **Pickup & Semi Freight Logistics** | `1200 × 1000 mm` pallet holds **`80` blocks (`765 kg` net)** for a half-ton pickup bed, or **`1,920` blocks (`18.4 t`)** on a 53-ft flatbed semi — one full 3-floor home per truckload |
| **3-Level Stacked Home** | **Basement** (`-2.7..0 m`, underground thermal vault), **First Floor** (`0..2.7 m`, single-block wall swap-out), **Second Floor** (`2.7..5.5 m`, `8.4 kW` solar PV + `2.5 kW` wind turbine) |
| **Basement Superheated Carbon Core** | `1.80 m³` (`3,200 kg`) graphite blocks heated to **`1,200 °C`** (`ΔT = 950 K`) → **`1,182 kWh_th`** (`~16.9` days winter hot-air autonomy), backed by a **`15 kW_th` (`91%`) pellet burner** (`180 kg` hopper) |
| **Earth-Coupled Cooling Loop** | `14.5 °C` buried subsoil intake tubes + bypass blower delivering **`3.5 kW`** passive summer cooling to floors and battery blocks |

## Repository Structure

```text
hexcell-structural-battery/
├── config/
│   ├── tile_metrics.json            # Single-source geometry, structural, thermal & electrochemical JSON
│   ├── toolpath_3dcp.json           # Exact 26-pass, 2,698-waypoint 3DCP concrete + CF print path
│   └── story_script.json            # 6-act interactive pitch timeline + 6 Q&A detours + 3 calc reactions
├── scad/                            # Standalone OpenSCAD 2026 Manifold library (170/170 tests pass)
│   ├── hexcell.scad                 # Public reusable API (`use <hexcell.scad>`)
│   ├── main.scad                    # OpenSCAD Customizer (12 view modes)
│   ├── export_parts.scad            # Deterministic 41-STL per-material & assembly exporter
│   ├── lib/                         # params, hex_math, extrusion_3dcp, physics
│   ├── modules/                     # tile_shell, electrode_stack, interlock_busbar, curb_bms, formwork_mold,
│   │                                # printer_gantry_prop, shipping_pallet, lego_home_3level
│   ├── exports/                     # 41 watertight Manifold binary .stl meshes + colored .3mf
│   ├── renders/                     # 11 verification PNG renders
│   ├── scripts/                     # verify_scad.py, export_toolpath.py
│   └── tests/                       # 170 pytest watertightness, clearance, assert & thermal checks
├── pitch-studio/                    # Interactive 3D WebGL Pitch App (Bun + Vite + React 19 + Three.js)
│   ├── src/                         # DirectorTimeline, AudioSyncPlayer, HexCellStage, LegoHomeStage, HUD, Simulator
│   ├── public/models/               # 7 Blender 5.3 Draco PBR .glb assets (4.27 MiB total)
│   ├── public/audio/                # 28 local Apple Silicon Kokoro-82M .m4a clips + Whisper word timings
│   ├── pipeline/                    # generate_voices.py (mlx-audio), scad_to_glb.py, render_linear_mp4.py
│   └── tests/                       # Bun unit tests (18/18) + Playwright/ffprobe E2E verifier (27/27)
├── video/
│   ├── captions.srt                 # 39-cue broadcast subtitle track
│   └── qa_frames/                   # 6 verified 1080p Blender EEVEE AgX act keyframes
└── .github/workflows/
    └── deploy-pages.yml             # Automated Bun build + test + GitHub Pages deployment
```

## Quick Start

### 1. Run the Interactive 3D Pitch Video Locally
```bash
cd pitch-studio
bun install
bun run dev
```

### 2. Rebuild & Verify the OpenSCAD Library
Requires OpenSCAD `2026+` (Manifold backend) and `uv`:
```bash
cd scad
./build.sh
uv run --python 3.12 --with numpy --with trimesh --with pytest --with scipy pytest tests/test_scad_library.py -v
```

### 3. Regenerate Local AI Voices, Blender PBR GLBs & 1080p MP4 (Apple Silicon)
```bash
# Local Kokoro-82M MLX multi-voice narration + mlx-whisper word timestamps
cd pitch-studio/pipeline
uv run --python 3.12 python generate_voices.py --verify

# Headless Blender 5.3 SCAD -> Draco PBR GLBs
/Applications/Blender.app/Contents/MacOS/Blender --background --python scad_to_glb.py -- --verify

# Full 1920x1080 30 fps broadcast pitch MP4
uv run --python 3.12 python render_linear_mp4.py --verify
```
