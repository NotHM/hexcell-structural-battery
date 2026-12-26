# HexCell V4 — Mass-Manufactured Structural Battery Blocks, Universal Intermodal Logistics & Modular Rooms

**Live Interactive 3D Pitch Video:** https://nothm.github.io/hexcell-structural-battery/  
**1080p Broadcast Pitch Video (MP4 + SRT + 3MF + Logistics STL):** [Release `v4.0.0`](https://github.com/NotHM/hexcell-structural-battery/releases/tag/v4.0.0)  
**Adversarial Shark Tank & PhD Audit:** [`docs/SHARK_TANK_AND_PHD_CRITIQUE.md`](docs/SHARK_TANK_AND_PHD_CRITIQUE.md) · [`docs/V4_REMEDIATION_SPEC.md`](docs/V4_REMEDIATION_SPEC.md)

> **Thesis (Reordered V4 Flow):** Stop hauling giant 3D concrete gantries to job sites to print monolithic buildings. Instead: **(1) Mass-manufacture standardized structural energy blocks** in automated **`240 blk/hr` precast factories** (`6–8 hr` steam cure, robotic hermetic cartridge insertion, `80`-slot pogo-pin pre-charging & rapid-EIS QC) → **(2) Ship on ONE universal `1,200×1,000 mm` pallet (`≤ 712 kg` gross)** across **40-ft ISO High-Cube Rail, 53-ft Flatbed Semis, and Half-Ton Pickups** → **(3) Snap together 4 standardized block types** (incl. **Built-In `NEC Art. 604` Outlet Wall Blocks** & **knock-down flat-pack door kits `< 80 kg/piece`**) → **(4) Build modular rooms (`Basement` → `Ground Floor` → `Second Floor`)** with an optional **$\text{N}_2$-inerted `1,200 °C` Carbon Thermal Vault**, **`140 °F` 80-gal on-demand DHW**, and **above-roof `NFPA 211` pellet backup**.

![Universal Intermodal Logistics — Rail, Semi & Pickup](video/qa_frames/act3.png)

## V4 Showcase Gallery

| Automated Factory Press & 80-Slot Pre-Charge Rack | Universal Rail · Semi · Pickup Logistics | Modular Rooms (`Basement` · `Ground` · `Second`) |
| :---: | :---: | :---: |
| ![Factory Line](scad/renders/15_factory_mass_mfg_charge.png) | ![Universal Logistics](scad/renders/16_universal_logistics_rail_semi_pickup.png) | ![Modular Rooms Exploded](scad/renders/17_modular_rooms_exploded.png) |

| 4 Standardized Block Types + `NEC Art. 604` Outlets | Plug-Together `40 mm` AC/DC Separated Assembly | Basement `R-42` Thermal Room + `N₂` Carbon Canister |
| :---: | :---: | :---: |
| ![4 Block Types](scad/renders/12_four_block_types_catalog.png) | ![Plug Together Assembly](scad/renders/13_plug_together_outlet_assembly.png) | ![Basement Thermal Room](scad/renders/14_basement_insulated_thermal_room.png) |

## Verified V4 Engineering & Intermodal Specs (`config/tile_metrics.json` v4.0.0)

| Subsystem | Verified Specification (`trimesh` & Physics Checked) |
| :--- | :--- |
| **Automated Factory Line** | `240 blocks/hr/line` (`15.0 s` takt), **`$2.02/blk` conversion**, `6–8 hr` steam cure, `7,560`-ch Ni–Fe / `960`-ch hybrid pre-charge racks (`< 60 V` SELV), `18 s` rapid-EIS QC. *(3DCP reserved strictly for R&D molds.)* |
| **Universal `1,200×1,000 mm` Pallet** | Zero overhang, **`≤ 712 kg` gross/pallet** (fits **half-ton pickups**). **`1` semi or `1` 40-ft ISO HC rail car** = complete `33.3 m²` `SKU A` shelter (`19.12 t`, `31` pallets). **`2` semis** = full `100 m²` 3-level outpost (`38.85 t` gross, `60` pallets). |
| **Type 1A / 1B (Floors & Roofs)** | **Type 1A:** `300×60 mm` on-grade paver (`9.56 kg`, `70`/pal = `691 kg`). **Type 1B:** `580×480×160 mm` PT ribbed spanning cassette (`42.1–43.1 kg`, `5.44 m` span, `16`/pal = `712 kg`). |
| **Type 2 / 2-O (Walls & Outlets)** | Hollow-core sand-lightweight `580×280×350 mm` (**`34.2–35.1 kg`** shell, `Ø28 mm` `M20` Duplex PT seismic tie-rod ducts, slide-in hermetic energy cartridges) + **front-accessible `NEC Art. 604` snap-cover steel raceway** (**`40.0 mm`** verified AC/DC separation, `120 V` duplex + `100 W` shared USB-C PD). |
| **Type 3 / 4 (Knock-Down Doors)** | **Type 3 Single (`914×2,080`):** `6`-pc bolted KD kit (`292–295 kg`, max `74 kg/pc`, `≤ 1,160 mm`, encased `HSS 150×100×6.3`). **Type 4 Double (`1,828×2,080`):** `8`-pc bolted KD kit (`449–450 kg`, max `76 kg/pc`, spliced `HSS 200×100×6.3`). |
| **SKU A vs. SKU B Thermal Room** | Waterproofed **Basement** (`450 mm` anti-flotation heel) housing optional **SKU B**: hermetic **$\text{N}_2$-inerted `1.80 m³` carbon canister (`1,200 °C`, `1,182 kWh_th`)** + external HX, honest **`R-110` vault (`909 W` / `1.84%/d`) + 6-sided `R-42` room (`77 W` habitable leak)**, **`140 °F` 80-gal DHW**, **above-roof `NFPA 211` pellet flue (`Z = 6,480 mm`)** + fire-separated hopper, **`60 m` closed-loop glycol cooling**, and honest **`4.0 kW` roof PV / `0.75 kW` wind**. |
| **Beachhead Markets & IP Split** | Defense FOB energy shelters, wildfire-zone telecom/municipal vaults, remote Arctic off-grid outposts — **regional precast plant licensing** + proprietary `UL 9540A` / `MIL-STD-810` certified cartridge/connector IP (see [`LICENSE`](LICENSE)). |

## Edit Any Scene in Markdown (`scenes/`)

Every spoken line for the local Apple Silicon **Kokoro-82M** AI voice pipeline lives in plain Markdown at the repo root:

- [`scenes/_meta.md`](scenes/_meta.md) — Voice speeds, pause timings, and the pronunciation lexicon table.
- `scenes/01_stop_printing_homes.md` … `scenes/06_hardened_pitch.md` — Main 6-act video scenes (loaded in numeric filename order).
- `scenes/detours/01_*.md` … `06_*.md` & `scenes/reactions/01_*.md` … `03_*.md` — Interactive Q&A detours and live Simulator reactions.
- Open **CAD Controls → Script (.md)** inside the web player to inspect the active scene's Markdown with live beat highlighting.

```bash
./sync_scenes.sh            # Compile scenes/ -> config/story_script.json + re-voice only edited beats + verify
./sync_scenes.sh --watch    # Live watch mode: re-voice automatically when you save any .md file
./sync_scenes.sh --check    # Drift guard (also checked by pytest and verify_e2e.py)
./sync_scenes.sh --strict   # Fail if an edit drops a <!-- cue: word -> ... --> trigger
```

## Verification & Quick Start

- **OpenSCAD (`scad/`):** **`256 / 256` pytest PASS** across **`60 / 60` watertight Manifold STLs** + `.3mf` (`19/19` view modes `0` warnings, `40.000 mm` `.3mf` `cKDTree` AC/DC clearance).
- **Web App & Local AI Pitch (`pitch-studio/`):** **`13 / 13` Bun tests** + **`32 / 32` E2E checks** (`29` Kokoro-82M `.m4a` clips `-16.1 LUFS`, `10` Blender 5.3 Draco PBR `.glb` assets `6.09 MiB`, `4` Playwright `1280×720` captures, `1920×1080` `30 fps` MP4 `205.73 s`, `0.016 s` A/V drift, `-16.0 LUFS`).

```bash
# Run the interactive 3D pitch video locally
cd pitch-studio && bun install && bun run dev

# Rebuild and verify all 60 watertight OpenSCAD STLs
cd scad && ./build.sh && uv run --python 3.12 --with numpy --with trimesh --with pytest --with scipy pytest tests/test_scad_library.py -v
```
