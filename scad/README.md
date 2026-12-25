# HexCell-SCAD — Factory-Printed Structural Battery LEGO Blocks & 3-Level Thermal Home

A zero-dependency, **OpenSCAD 2026+ Manifold** parametric CAD library for **factory-printed standardized hexagonal concrete + carbon-fiber structural battery LEGO blocks**, **pickup/semi freight pallet logistics**, and a **3-level stacked off-grid LEGO home** (Basement, First Floor, Second Floor) with an underground **1,200 °C Superheated Carbon Thermal Battery**, **91%-efficient Biomass Pellet Furnace**, **Earth-Coupled Cooling Loop**, and **Plumber-Accessible Directional Airflow Diverter**.

## Core Architectural Thesis
- **Factory-Printed LEGO Blocks (No On-Site Monolithic Gantry)**: Instead of hauling massive 3D concrete printing gantries onto construction sites to print non-repairable monolithic walls, HexCell factory-prints standardized **`300 mm` flat-to-flat × `60 mm`** hexagonal concrete + continuous carbon-fiber structural battery blocks (`~9.6 kg/block`, `~4.4 L`).
- **Pickup & Semi Freight Transport (`modules/shipping_pallet.scad`)**:
  - **1 Standard `1200 × 1000 mm` Freight Pallet** carries `80` nested HexCell blocks (`~770 kg` blocks / `~792 kg` gross) — drops directly into a standard **half-ton pickup bed**.
  - **24 Pallets (`1,920` blocks, `~18.5 tonnes`)** ride on **one 53-ft flatbed semi truck** — enough blocks to build an entire 3-level stacked home (`1,880` blocks)!
- **Vertical & Horizontal LEGO Interlocking + Zero-Demolition Swap-Out (`modules/tile_shell.scad`, `modules/interlock_busbar.scad`)**:
  - Alternating horizontal poka-yoke twin dovetail shear tongues/sockets + IP67 dual-ring EPDM weather gaskets + recessed 316L stainless edge busbars.
  - **6 Top/Bottom Vertical LEGO Alignment Bosses & Sockets** (`+1.8 mm` beveled studs / `3.0 mm` mating sockets) for clean multi-story vertical stacking underground and above ground.
  - **6 Recessed Corner Jack / Pry Swap-Out Notches** so any aged or damaged structural battery block can be extracted and swapped individually years later without demolition.
- **Plumber-Accessible Directional Airflow Diverter & Underfloor/Block Cooling Channels (`tile_airflow_diverter.stl`)**:
  - Underside `4.5 mm` radial & concentric **underfloor thermal plenum channels** link upward through **3 ported vertical corner cooling risers** (`Ø6.4 mm`) inside the concrete piers.
  - A central **plumber-accessible quarter-turn rotary airflow diverter** (flush wrench-keyed brass manifold cap + 3-vane internal baffle rotor) allows a plumber or HVAC tech to redirect hot or cool airflow between **(a) heating/cooling the flooring underneath** and **(b) actively cooling the structural battery blocks themselves**.

## 3-Level Stacked LEGO Home & Underground Utility Core (`modules/lego_home_3level.scad`)
Modeled at full realistic architectural scale (`6,200 mm` flat-to-flat hex footprint = `33.29 m²/level`, `~100 m²` across 3 levels, `Z = 0` at ground plane):
1. **Basement (`Z = -2700 .. -5 mm`, Earth-Sheltered Bunker)**:
   - Reinforced earth-sheltered stacked hex concrete bunker shell + cutaway stratified soil retaining collar (`home_earth_cutaway.stl`, `home_level_underground.stl`).
   - **Superheated Carbon Thermal Battery Vault (`home_carbon_vault.stl`, `home_carbon_blocks.stl`)**: Thick `220 mm` refractory + rockwool chamber holding `1.80 m³` (`3,200 kg`) of slotted graphite/carbon blocks heated to `1,200 °C` via electric resistance elements → **`~1,182 kWh_th`** usable thermal storage (`ΔT = 950 K`, `c_p = 1.40 kJ/(kg·K)` → `~16.9 days` winter off-grid autonomy!).
   - **High-Efficiency Biomass Pellet Furnace (`home_pellet_burner.stl`)**: `15 kW_th` (`91%` efficiency, `180 kg` gravity hopper, screw auger, insulated flue riser) coupled directly into the thermal vault when solar and wind go dark.
   - **Earth-Coupled Cooling Loop (`home_hvac_cooling.stl`) & Hot-Air Plenums (`home_hvac_hot_air.stl`)**: Twin buried `14.5 °C` subsoil earth-tubes (`3.5 kW` cooling capacity), bypass blower, plumber-accessible quarter-turn ceiling diverter valves, underfloor plenums, vertical supply risers, and through-block wall cooling headers!
2. **First Floor (`Z = 0 .. 2695 mm`, Ground Living Level)**:
   - Stacked LEGO structural battery hex walls (`home_level_ground.stl`), exposed underfloor airflow slab channels, glazed mullions, 48V BMS distribution bus, and an animated **First Floor Swap-Out Wall Block (`home_swap_block.stl`)**!
3. **Second Floor & Renewable Roof Crown (`Z = 2700 .. 8020 mm`)**:
   - Upper stacked LEGO living level (`home_level_upper.stl`), `8.4 kW` south-tilted **Rooftop Solar PV Array (`home_solar_array.stl`)**, and `2.5 kW` **Rooftop Wind Turbine (`home_wind_mast.stl`, `home_wind_rotor.stl`)** feeding surplus renewable electricity directly down to charge the structural battery shell (`10.4–16.6 kWh_e`) and superheat the basement carbon thermal core!

## Honest Dual-Storage Benchmarks (`config/tile_metrics.json`)
| Subsystem | Storage Medium | Capacity | Role |
| :--- | :--- | :---: | :--- |
| **3-Level Structural Shell (1,880 blocks)** | Chalmers Ni–Fe / MIT `ec³` Cement-CF | `10.4 – 16.6 kWh_e` | Fireproof 48V structural electrical backup |
| **Basement Carbon Thermal Core** | `3,200 kg` (`1.80 m³`) Graphite @ `1,200 °C` | **`~1,182 kWh_th`** | Multi-week off-grid hot-air & underfloor heating |
| **Biomass Pellet Backup** | `180 kg` Hopper (`91%` eff.) | `15.0 kW_th` | Extended winter resiliency when solar+wind lull |
| **Earth-Coupled Cooling Loop** | Buried `14.5 °C` Subsoil Earth-Tubes | `3.5 kW_cool` | Summer floor cooling & active battery-block cooling |

## Library Usage
```openscad
use <hexcell.scad>

// Full 3-Level Stacked LEGO Home with First Floor Swap-Out Block slid out 480 mm
hexcell_lego_home_3level(swap_offset = 480, rotor_angle = 18);

// Underground Basement Carbon Thermal Core + Pellet Furnace + Plumber HVAC Diverters
hexcell_basement_thermal_hvac();

// Standardized Pickup / Semi Freight Pallet (80 banded HexCell LEGO blocks)
hexcell_shipping_pallet();

// Single cutaway hero LEGO block with plumber-accessible rotary airflow diverter
hexcell_tile(chemistry = "chalmers_nife", render_beads = true, cutaway = "wedge_120");
```

## Build Pipeline
```bash
chmod +x build.sh
./build.sh
```
Generates:
- `exports/parts/*.stl` — **34 watertight per-material binary STLs** (19 canonical tile/mold/BMS/nozzle parts + `tile_airflow_diverter.stl` + 13 3-level home parts + `shipping_pallet_stack.stl`)
- `exports/assemblies/*` — **8 canonical assemblies** (`hex_tile_assembled.stl`, `hex_tile_cutaway_wedge.stl`, `hex_tile_cutaway.3mf`, `hex_array_7tile.stl`, `formwork_mold_plate.stl`, `demo_cutaway_plate.stl`, `lego_home_3level_assembled.stl`, `shipping_pallet_assembled.stl`)
- `renders/01_hero_assembled.png` .. `11_pickup_pallet_logistics.png` — **11 QA contact renders**
- `../config/tile_metrics.json` & `../config/toolpath_3dcp.json` — Single-source-of-truth tile, 3-level home thermal, logistics, wind hub, and 3DCP nozzle configs
