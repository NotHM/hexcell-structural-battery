# HexCell — 4-Type Plug-Together Structural Battery Blocks, Built-In Outlets & Insulated Carbon-Thermal Home

**Live Interactive 3D Pitch Video:** https://nothm.github.io/hexcell-structural-battery/  
**1080p Broadcast Pitch Video (MP4 + SRT + 3MF):** [Release `v3.0.0`](https://github.com/NotHM/hexcell-structural-battery/releases/tag/v3.0.0)

> **Thesis:** Stop hauling giant 3D concrete gantries to job sites to print monolithic buildings that crack and cannot be repaired. Instead, **factory-print 4 standardized concrete + carbon-fiber structural battery block types** (including **specialized Built-In Household Outlet wall blocks**) that ship on a pickup truck or semi, plug together mechanically and electrically like LEGOs with zero wall chasing, allow **single-block swap-out**, and pair with a **partitioned `R-42` Basement Thermal Room** isolating a **1,200 °C carbon thermal battery, 80-gallon indirect water heater, and 91% pellet burner** for **winter-only floor heating** and **year-round on-demand hot water**.

![Four Standardized Plug-Together Block Types — Act 2](video/qa_frames/act2.png)

## Render & Interactive Pitch Gallery

| 4 Standardized Block Types (OpenSCAD) | Plug-Together Power & Outlet Assembly | Partitioned `R-42` Basement Thermal Room |
| :---: | :---: | :---: |
| ![4 Block Types](scad/renders/12_four_block_types_catalog.png) | ![Plug Together Assembly](scad/renders/13_plug_together_outlet_assembly.png) | ![Insulated Thermal Room](scad/renders/14_basement_insulated_thermal_room.png) |

| Three-Level Stacked LEGO Home | Pickup / Semi Freight Pallet (80 Blocks) | 1080p Pitch — Act 5 Thermal Room & DHW |
| :---: | :---: | :---: |
| ![3-Level LEGO Home](scad/renders/09_lego_home_3level_cutaway.png) | ![Shipping Pallet](scad/renders/11_pickup_pallet_logistics.png) | ![Act 5 Thermal Room HUD](video/qa_frames/act5.png) |

## Standardized 4-Type Plug-Together Block System (`scad/modules/block_catalog.scad`)

| Block Type | Dimensions & Mechanical Role | Integrated Electrical & Thermal Routing |
| :--- | :--- | :--- |
| **Type 1 — Floor & Roof Deck** | `300 × 60 mm` hex structural deck (`9.56 kg`, `38 MPa`, `1,183 kN`) with vertical LEGO bosses & EPDM weather seal | `4.5 mm` underside heating/cooling plenums + flush quarter-turn **plumber airflow diverter** + 6-face `48 V` poka-yoke busbars |
| **Type 2 — Wall Block & Built-In Outlet Block** | `580 × 280 × 350 mm` vertical-stacking wall block with side dovetail keys & LEGO bosses | Dual blind-mate plugs (`48 V SELV` DC + double-insulated `120 V AC` chase with **`24 mm` dielectric clearance**). **Outlet Block** embeds a flush NEMA dual-gang **120 V duplex + dual 100 W USB-C PD** faceplate |
| **Type 3 — Single Door Frame** | `914 × 2,080 mm` (`36"`) clear portal (`265.9 mm` continuous-CF tension lintel) | Jamb-lintel-jamb power bridges carry both `48 V DC` and `120 V AC` cleanly over the doorway; also serves as the **Basement Thermal Room insulated door** |
| **Type 4 — Double Door Frame** | `1,828 × 2,080 mm` (`72"`) wide-span portal (`360.6 mm` deep CF box-beam lintel) | Twin jamb electrical jumper bridges & weather-sealed threshold for First Floor patio/equipment access |

## Partitioned Basement Thermal Room & Honest Dual-Storage Specs (`config/tile_metrics.json`)

| Subsystem | Specification |
| :--- | :--- |
| **Separate `R-42` Basement Thermal Room** | `220 mm` composite concrete + rockwool partition wall + Type 3 insulated door isolating high-temp equipment from the cool Main Basement (`98 W` standby loss) |
| **Superheated Carbon Thermal Core** | `1.80 m³` (`3,200 kg`) graphite blocks heated to **`1,200 °C`** (`ΔT = 950 K`) by `8.4 kW` rooftop solar + `2.5 kW` wind → **`1,182 kWh_th`** (`~16.9` winter days) |
| **80-Gallon Indirect Water Heater (DHW)** | `300 L` stainless cutaway tank (`135 °F` tank / `120 °F` TMV, `~85` full recoveries/charge) heated **year-round on demand** strictly inside the Thermal Room (zero summer floor heat) |
| **Winter-Only Floor Heat Damper** | Locked **SEALED CLOSED (`0.0 kW` floor heat, `0.4%` leakage)** in Summer while `14.5 °C` earth-coupled cooling (`3.5 kW`) cools floors & blocks; opens **only in Winter** |
| **High-Efficiency Biomass Pellet Burner** | `15 kW_th` (`91%` eff., `180 kg` hopper, sealed direct-vent intake & flue) inside the Thermal Room backing up the Carbon Core, On-Demand Water Heater, and Winter Floors |
| **Structural Battery Shell (3 Floors)** | **Basement / First Floor / Second Floor** (`1,880` blocks): **`10.4 kWh_e`** (Chalmers Ni–Fe) or **`16.6 kWh_e`** (MIT `ec³`), `48 V` fireproof backup + First Floor single-block swap-out |
| **Pickup & Semi Logistics** | `1200 × 1000 mm` pallet carries **`80` blocks (`765 kg` net)** in a half-ton pickup bed, or **`1,920` blocks (`18.4 t`)** per 53-ft flatbed semi — zero on-site gantry |

## Verification & Quick Start

- **OpenSCAD CAD & Physics (`scad/`):** `221/221` pytest tests pass across **`52/52` watertight Manifold STLs** + `.3mf` (`./build.sh` & `pytest tests/test_scad_library.py -v`).
- **Interactive Web Pitch & Local AI Voices (`pitch-studio/`):** `20/20` Bun tests (`262` assertions) + `28/28` E2E checks across `30` local Apple Silicon `Kokoro-82M` `.m4a` clips (`-16.1 LUFS`), `8` Blender 5.3 Draco PBR `.glb` assets (`5.90 MiB`), Playwright `1280×720` visual verification, and `1920×1080` `30 fps` broadcast MP4 (`0.005 s` A/V sync).

```bash
# Run the interactive 3D pitch video locally
cd pitch-studio && bun install && bun run dev

# Rebuild and verify all 52 watertight OpenSCAD STLs
cd scad && ./build.sh && uv run --python 3.12 --with numpy --with trimesh --with pytest --with scipy pytest tests/test_scad_library.py -v
```
