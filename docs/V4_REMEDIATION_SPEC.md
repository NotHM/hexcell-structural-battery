# HexCell V4 Engineering, Manufacturing, Logistics & Narrative Remediation Spec

**Specification ID:** `HEXCELL-V4-REMEDIATION-SPEC-2026-05`  
**Target Swarm:** Plan 5 — HexCell V4 Reorder & Mass-Manufacturing Swarm (`scad-v4`, `voice-v4`, `asset-v4`, `app-v4`, `audit-v4`)  
**Companion Forensic Audit:** [SHARK_TANK_AND_PHD_CRITIQUE.md](file:///Users/h/Desktop/PROJECTS/Engineering/hexcell-structural-battery/docs/SHARK_TANK_AND_PHD_CRITIQUE.md)  
**Compliance Mandate:** Every **`P0`** (`17`) and **`P1`** (`11`) defect identified in the Plan 4 Adversarial Audit MUST be closed deterministically against the exact parameters, equations, tolerances, and automated CI assertions specified below before V4 sign-off.

---

## 1. Single Source of Truth, Dimensional Unification & SKU Split

### 1.1 Architectural SKU Separation (Eliminating "Kitchen-Sink Startup" Syndrome)
V4 MUST cleanly decouple the product catalog into two modular, independently certifiable SKUs:
- **SKU A — HexCell Modular Structural Energy Shell (Core Product):** The 4 standardized factory-precast structural battery block types (`Type 1A/1B`, `Type 2 / 2-O`, `Type 3 KD`, `Type 4 KD`), slide-in hermetically sealed energy cartridges, front-accessible `NEC Art. 604` wiring raceway, and post-tensioned seismic tie-rod hardware. Ships via rail, semi, or pickup; zero combustion, zero `1,200 °C` thermal hardware required.
- **SKU B — Optional Isolated Thermal Vault Module (Cold-Climate / Off-Grid Add-On):** Hermetically welded $\text{N}_2$-inerted carbon thermal battery canister (or `750 °C` air-stable `MgO` refractory brick ETS option) + indirect refractory heat exchanger + 80-gal `140 °F` DHW + optional code-vented biomass pellet backup inside a true **6-sided `R-42`** utility room. Explicitly marketed as an optional cold-climate add-on, never bundled into every SKU A shelter quote.

### 1.2 Global Dimensional Unification & Zero-Drift Rule (`params.scad` → `tile_metrics.json` → `pitch-studio/`)
Eliminate every cross-module dimensional and fallback mismatch caught in Plan 4 (`F-23`, `F-26`):
- **Unified Wall Module:** `WALL_BLOCK_W = 580.0 mm`, `WALL_BLOCK_T = 280.0 mm`, `WALL_BLOCK_H = 350.0 mm` across **`block_catalog.scad`**, **`lego_home_3level.scad`** (`HOME_WALL_T = 280.0 mm`, NOT `320 mm`!), and **`home_swap_block`** (`HOME_SWAP_BLOCK_H = 350.0 mm`, `HOME_SWAP_BLOCK_D = 280.0 mm`, NOT `380 × 320 mm`!).
- **Unified Spanning Deck Depth:** `HOME_SLAB_T = 160.0 mm` matching **Type 1B Ribbed Structural Spanning Cassette** (`TYPE1B_CASSETTE_H = 160.0 mm`) across all above-grade floors & roof (`0.0 mm` bait-and-switch between catalog and home!).
- **Zero Phantom Mass Multipliers:** Delete all hardcoded `0.68`, `0.78`, `0.76` fill-factor guesses in `scad/lib/physics.scad`. Exported `config/tile_metrics.json` masses MUST match `trimesh`-measured STL volumes × real material densities to **`±3.0%`** (enforced by pytest!).
- **Single-Source Code Hygiene:**
  - Remove duplicated `block_catalog_layout_mm` key in `config/tile_metrics.json` (retain one canonical key).
  - Sync `pitch-studio/src/data/fallbackData.ts` and `ScaleCalculator.ts` (`BLOCKS_PER_PALLET` unified per SKU type, zero hardcoded `60` or `1860` fallbacks, zero stale `44.8 / 168 / 248 kg` or `18 mm` clearance strings).
  - Add a proper root `LICENSE` file separating open-source viewer/docs/reference outer-envelope geometry from proprietary cartridge chemistry, connector IP, and manufacturing process trade secrets.

---

## 2. Type 1 Floor & Roof Structural Spec (60 mm Paver vs. 160 mm Spanning Cassette)

Closes **`F-05`** (`60 mm` slab clear-span collapse & `220 mm` CAD bait-and-switch). V4 explicitly splits Type 1 into two geometrically and structurally honest sub-types:

| Parameter | **Type 1A — On-Grade Paver / Composite Topping** (`block_type1a_paver.stl`) | **Type 1B — Post-Tensioned Ribbed Spanning Cassette** (`block_type1b_cassette.stl`) |
| :--- | :--- | :--- |
| **Permitted Structural Role** | **Strictly on-grade** (Basement slab topping, patio, walkway, or composite wear layer over structural deck). **NEVER clear-spanning.** | **Clear-spanning floor & roof deck** across `5.44–5.56 m` residential/shelter spans (`IRC R301.5` `1.92 kPa` / `40 psf` LL + `1.44 kPa` snow). |
| **Dimensions (`W × D × H`)** | `300 mm` flat-to-flat hex × `60.0 mm` | **`580 × 480 × 160.0 mm`** modular T-ribbed cassette (aligns 1:1 with `580 mm` wall grid and packs `2 × 2 = 1,160 × 960 mm` flush inside `1,200 × 1,000 mm` pallets with zero overhang!) |
| **Cross-Section Geometry** | `10 mm` base + `38 mm` sealed active cavity + `12 mm` wear cap | **`45 mm` top flange** + **`2 × 55 mm wide × 115 mm deep` structural ribs** @ `290 mm` c/c (`41.8%` solid fill; underside `115 mm` open HVAC/utility chases replace unbuildable `4.5 mm` slits!) |
| **Span Continuity Hardware** | Lateral dovetail shear keys (grade-supported) | **Continuous `Ø22 mm` longitudinal PT ducts** cast through each rib center (`d_eff = 135 mm`) threaded wall-to-wall with **1× `Ø12.7 mm` (`0.5"`) 7-wire `1,860 MPa` steel or CF prestressing strand per rib** (`A_s = 98.7 mm² > 34.3 mm²` req.), post-tensioned after dry-assembly + epoxy shear keys! |
| **Verified Bending / Deflection (`L = 5.44 m`)** | *(Prohibited from spanning)* | `DL = 1.52 kPa`, `w_u = 4.90 kPa`, `M_u = 18.11 kNm/m` (`5.25 kNm/rib`), **`Δ_LL = 6.01 mm` (`L/905 << L/360 = 15.1 mm`)**, **`Δ_tot = 10.78 mm` (`L/505 << L/240 = 22.7 mm`)**. |
| **Verified Shear (`ACI 318-19`)** | — | `b_w = 190 mm/m`, `d = 135 mm`: `V_u = 13.32 kN/m < φV_c = 20.12 kN/m` (**`FS_shear = 1.51`**) + min welded-wire rib shear mesh. |
| **Unit Mass (`trimesh`-matched)** | **`9.56 kg`** (`4.41 L`) | **`43.1 kg`** (`18.58 L` @ `2.32 kg/L` normal-weight 38 MPa concrete — 2-person / mini-lift ergonomic!). |
| **Pallet Packing (`1,200 × 1,000 mm`)** | `70` tiles/pallet (`7` layers × `10`) = **`691 kg` gross** (`≤ 750 kg` half-ton pickup!) | **`16` cassettes/pallet** (`4` layers × `4`, `784 mm` tall) = **`712 kg` gross** (`≤ 750 kg` half-ton pickup; `3`-high = `2,352 mm < 2,585 mm` 40' HC rail door!). |

> [!IMPORTANT]
> **Why `580 × 480 × 160 mm` Beats `580 × 580 × 160 mm`:** Keeping the spanning cassette width at `580 mm` locks 1:1 onto the `580 mm` Type 2 wall course grid while trimming length along the rib direction to `480 mm` allows a clean **`2 × 2` (`1,160 × 960 mm`) zero-overhang fit** on universal `1,200 × 1,000 mm` pallets and lowers individual cassette weight from `52.1 kg` to **`43.1 kg`**, with identical `160 mm` ribbed section (`DL = 1.52 kPa`, `Δ_LL = 6.01 mm`, `FS_shear = 1.51`)!

---

## 3. Type 2 Hollow-Core Structural Wall Block & Seismic Post-Tensioning Spec

Closes **`F-06`**, **`F-07`**, **`F-23`** (`118.5 kg` solid wall STL, dry-stack seismic sliding/overturning in SDC C–E, `320 vs 280 mm` mismatch).

### 3.1 True Hollow-Core Wall Block Geometry (`block_type2_wall.stl` & `block_type2_wall_outlet.stl`)
Model the **actual vertical hollow cores** in `block_catalog.scad` (NO fake `0.68` multiplier!):
- **Outer Envelope:** `WALL_BLOCK_W = 580.0 mm`, `WALL_BLOCK_T = 280.0 mm`, `WALL_BLOCK_H = 350.0 mm` (`56.84 L` gross).
- **Concrete Mix:** `38 MPa` (`5,500 psi`) **ACI 318 Structural Sand-Lightweight Concrete** (`ρ = 1,950 kg/m³`, expanded shale/clay aggregate — standard precast masonry mix). *(Normal-weight `2,250 kg/m³` alt uses `24 mm` face shells / `26 mm` webs → `15.65 L` = `35.2 kg`.)*
- **Shell & Core Dimensions (Sand-Lightweight Baseline):**
  - Front & rear face shells: **`28.0 mm`** thick.
  - Left end web, center web, right end web: **`30.0 mm`** thick each.
  - Twin vertical through-cores: **`2 × (245 × 224 × 350 mm)`** = `38.42 L` void (**`67.6%` hollow**).
  - Twin **`Ø28.0 mm`** vertical post-tensioned tie-rod ducts molded inside the `30 mm` webs (widened locally to `52 mm` boss cylinders around ducts for `12 mm` concrete cover).
  - Front lower recessed dado channel (`580 × 32 × 95 mm` on interior `-Y` face) for the snap-cover `NEC Art. 604` wiring raceway (§5).
- **Verified Mass & Bearing Capacity:**
  - Actual STL solid concrete volume = **`17.99 L`** (`31.7%` solid fill).
  - **Empty Shell Mass = `35.1 kg` (`77.4 lbs`)** — cleanly inside the **`32–38 kg` two-person ergonomic window** (`3.4×` lighter than V3's `118.5 kg` STL!).
  - **Slide-In Cartridge Payload:** Each twin cavity accepts either (a) a **removable `6-sided` hermetically sealed battery cartridge** (`~8–12 kg` inserted *after* wall stacking so crew only ever lifts `35.1 kg` shells!) or (b) mineral-wool rigid thermal insulation (`R-15` per cavity).
  - **Axial Compressive Bearing Load (`38 MPa`, `SF = 2.5`):** Net bearing area `51,400 mm²` → **`781–800 kN/block`** (`>20×` 3-story residential wall gravity demand).

### 3.2 Code-Compliant Seismic & Wind Post-Tensioning Spec (`TMS 402/602` & `ASCE 7-22`)
- **Vertical PT Tie-Rod Grid:** **12× continuous `Ø28 mm` vertical ducts** per building footprint (`6` hex corners + `6` mid-faces), extending from anchor plates embedded in the foundation slab/footing continuously through all courses up to the roof ring-beam!
- **Rod & Prestress Specification:** **`M20` Duplex 2205 stainless steel threaded rods** (`A_s = 245 mm²`, `f_y = 550 MPa`), tensioned to `60%` yield = **`80.8 kN/rod`** (`316L` alt: `66.2 kN/rod`).
- **Total Vertical Clamping Force:** `12 × 80.8 kN =` **`969.6 kN`** (or `794 kN` for 316L).
- **Verified SDC D–E Stability:** Combined with above-grade V4 hollow structure dead weight (`W_V4 ≈ 368 kN`), total clamped compression `N_tot = 1,338 kN` → frictional shear capacity `μ N_tot = 0.60 × 1,338 = 803 kN` + grouted shear keys **clears ASCE 7 SDC E base shear and overturning with `FS > 1.5`**, and eliminates out-of-plane top-course sliding (`ASCE 7 §12.11.1`).
- **Diaphragm & Bond Beams:** Cast/grout a continuous **`160 mm` reinforced concrete ring-beam collar** at each slab elevation mechanically doweling Type 1B cassettes to the PT wall rods.

---

## 4. Type 3 & Type 4 Knock-Down Bolted Door Frame Kits (`< 90 kg/piece`, Zero Pallet Overhang)

Closes **`F-06`**, **`F-09`**, **`F-20`**, and `phd-mfg-logistics`'s pallet-overhang P0. Replace monolithic `516 kg` and `1,117 kg` STLs with **bolted multi-piece knock-down kits** where **every individual sub-component weighs `< 80 kg` AND measures `≤ 1,160 mm`** (zero overhang on a `1,200 × 1,000 mm` pallet!):

### 4.1 Type 3 — Knock-Down Single Door Frame Kit (`914 × 2,080 mm` clear, `1,160 × 2,475 × 280 mm` outer)
| Sub-Component | Qty | Dimensions (`mm`) | Construction & Code Fix | Mass / Piece | Total |
| :--- | :---: | :---: | :--- | :---: | :---: |
| **Half-Height Hollow Jamb Segment** (`3A-J`) | `4` | `123 × 280 × 1,040` | Hollow sand-lightweight concrete bonded to **internal `4 mm` galvanized steel C-channel stiffener** + `Ø28 mm` PT duct (resolves V3's `H/b = 16.9` unreinforced slenderness!) + bolted mid-height splice plate (`4× M12`) | **`46.0 kg`** | `184.0 kg` |
| **Composite Lintel Header** (`3A-L`) | `1` | `1,160 × 280 × 265` | Hollow precast concrete shell over **`HSS 150×100×6.3` A500 Gr C steel/CF box core** with **`≥ 25 mm` fireproof concrete cover** (fixes `0 mm` CF fire exposure!) | **`74.0 kg`** | `74.0 kg` |
| **Thermal-Break Threshold Sill** (`3A-S`) | `1` | `1,160 × 280 × 50` | Precast concrete sill with dual EPDM thermal-break strips & bottom PT anchor pockets | **`37.0 kg`** | `37.0 kg` |
| **TYPE 3 KIT TOTAL** | **`6 pcs`** *(4 assemblies)* | **Max len: `1,160 mm`** | **Fits flat on `1×` `1,200×1,000 mm` pallet (`317 kg` gross w/ pallet!) — zero overhang, zero crane** | **Max `74.0 kg`** | **`295.0 kg`** |

### 4.2 Type 4 — Knock-Down Wide-Span Double Door Frame Kit (`1,828 × 2,080 mm` clear, `2,320 × 2,475 × 280 mm` outer)
| Sub-Component | Qty | Dimensions (`mm`) | Construction & Code Fix | Mass / Piece | Total |
| :--- | :---: | :---: | :--- | :---: | :---: |
| **Half-Height Hollow Jamb Segment** (`4A-J`) | `4` | `246 × 280 × 1,040` | Hollow sand-lightweight concrete (`36%` fill) with twin `Ø28 mm` vertical PT tie-rod ducts & bolted mid-height splice plate (`4× M16`) | **`58.0 kg`** | `232.0 kg` |
| **Spliced Composite Box-Header Half** (`4A-L`) | `2` | `1,160 × 280 × 360` | **`HSS 200×100×6.3` A500 Gr C steel box beam** encased in `≥ 25 mm` fireproof precast concrete cladding; field-bolted at mid-span via **`8× M16 Gr 10.9` moment end-plates**. Verified: **`φM_n = 69.9 kNm >> M_u = 18.3 kNm`**, **`φV_n > 280 kN >> V_u = 37.5 kN`**, **`w_serv = 1.55 mm` (`L/1,180`)**! Eliminates V3's `162 mm` web shear failure & `0 mm` fire-cover flaw! | **`76.0 kg`** | `152.0 kg` |
| **Split Thermal-Break Threshold Sill** (`4A-S`) | `2` | `1,160 × 280 × 45` | Two bolted-alignment precast threshold sill halves with continuous EPDM sweep gasket | **`33.0 kg`** | `66.0 kg` |
| **TYPE 4 KIT TOTAL** | **`8 pcs`** *(4 assemblies)* | **Max len: `1,160 mm`** | **Fits flat on `1×` `1,200×1,000 mm` pallet (`472 kg` gross w/ pallet!) — `2.4×` lighter than V3 `1,117 kg` STL, rides in any half-ton pickup!** | **Max `76.0 kg`** | **`450.0 kg`** |

---

## 5. Front-Accessible NEC 300.15 / 314.29 / Art. 604 Raceway & True SELV Spec

Closes **`F-03`** and **`F-18`** (buried `120 V AC` splices, `6 mm / 8 mm / 14 mm` AC/DC clearance breaches, `66.3 V` Ni–Fe SELV breach, unvented `200 W` USB-C box heat, missing `AFCI`/`UL 9540`/`NEC 706.15`, IBEW union friction).

1. **Zero Buried Inaccessible `120 V AC` Splices (`NEC 300.15`, `314.29`, `Art. 604`):**
   - **Remove** all internal masonry-buried `120 V AC` blind-mate plugs (`_blind_mate_power_plug` AC half) and uncovered door-trough jumpers from `block_catalog.scad`.
   - Route ALL `120 V AC` branch circuits strictly inside a **front-accessible, snap-cover UL-listed two-compartment steel dado/baseboard raceway (`NEC Art. 604` relocatable manufactured wiring system)** seated flush into the interior `-Y` `32 × 95 mm` block reveal (`Z = 120–215 mm` dado height + vertical door trim cover molding around Type 3 & Type 4 frames!).
   - Every connector, tap, and door-lintel jumper is **100% tool-accessible from the room face** by popping the snap-on steel trim cover — zero structural removal required!
2. **Strict `≥ 24.0 mm` Solid Grounded Steel AC/DC Isolation Everywhere (`NEC 300.3(C)(1)`, `725.136(A)`):**
   - Replace `6 mm / 8 mm` parallel door rails and `14 mm` polycarbonate outlet divider with a **continuous grounded steel partition** separating the upper `120 V AC` compartment from the lower `48 V SELV DC` compartment by **`≥ 24.0 mm` center-to-center AND `≥ 24.0 mm` clear creepage/air gap EVERYWHERE** (including inside `block_type2_wall_outlet` dual-gang box and across Type 3/4 door jamb-lintel covers!).
   - Add an automated `pytest` 3D minimum-distance assertion (`scipy.spatial.cKDTree`) verifying **`min_dist(ac_mesh, dc_mesh) >= 24.0 mm`** across all exported STLs (`0` silent assert bypasses!).
3. **True `< 60 V DC` SELV Peak Charge Limit (`NEC Art. 725` Class 2):**
   - Cap alkaline Ni–Fe series strings at **`10S` (`36.0 V` nominal / `51.0 V` peak charge @ `1.70 V/cell`)** or **`11S` (`39.6 V` nominal / `56.1 V` peak charge `< 60.0 V DC`)** — NEVER `13S` (`66.3 V`).
   - Cap MIT `ec³` aqueous strings at **`11S` (`39.6 V` nominal @ `3.6 V`/3-cell tray, `≤ 43.2 V` peak)** (§6.2).
4. **Outlet Box Thermal Derating, `AFCI/GFCI` & ESS Listing (`NEC 210.12`, `706.15`, `UL 9540 / 9540A`, `NFPA 855`):**
   - Derate embedded USB-C PD in recessed concrete dual-gang boxes to **`100 W` shared total** (`65 W + 35 W` or single `100 W` GaN module bonded to an anodized aluminum back-box heat spreader; `≤ 8 W` dissipation).
   - Mandate **dual-function `AFCI/GFCI` breakers (`NEC 210.12 / 210.8`)** at the load center, an **exterior `NEC 706.15` rapid-shutdown E-stop disconnect**, and **`UL 9540 / 9540A`** certification of the slide-in battery cartridge SKU (isolated from habitable bedrooms per `NFPA 855` / `IRC R328`, starting in non-residential utility/defense shelters).
   - **Trade-Friendly Scope:** Ship blocks with **empty factory raceway channels + pre-labeled `NEC Art. 604` UL-listed plug whips** so licensed IBEW electricians snap, test, and sign off final `120 V AC` branch energization cleanly.

---

## 6. Honest Electrochemistry, Hermetic Cartridge & Power/RTE Spec

Closes **`F-10`**, **`F-11`**, **`F-12`**, and **`F-25`** (`2.41×` active-volume inflation, `1S3P` CAD wiring short, pore dry-out/carbonation, H₂ LEL hazard, `1.50 V` water splitting, `0.42 Ω` sag & `6.8-yr` life mismatch).

### 6.1 Active-Volume Energy Accounting (`physics.scad` & `tile_metrics.json`)
- **Mandatory Formula Fix:** Change `hexcell_preset_wh_per_tile()` in `scad/lib/physics.scad` to compute strictly from **`active_volume_l`** (NEVER gross `tile_volume_l`), and report **all three metrics explicitly** in `config/tile_metrics.json`: `wh_per_l_active`, `wh_per_l_gross`, and `wh_per_kg_gross`.

| Chemistry Track | Active `Wh/L` (Literature-Grounded) | Type 1A Paver (`1.83 L` act / `9.56 kg`) | Type 2 V4 Slide-In Cartridge (`12.0 L` act inside `35.1 kg` shell) | Cell Voltage & Topology | Honest AC-to-AC RTE & Cycle Life |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Chalmers Ni–Fe (V4 Honest Baseline)** | **`0.80 Wh/L`** *(Zhang & Tang 2021)* to **`1.25 Wh/L`** *(enhanced)* | **`1.47–2.29 Wh`** (`0.15–0.24 Wh/kg`) | **`9.6–15.0 Wh`** (`12.0 L` sealed cartridge) | **`1.2 V` (`1S3P`)** OR **`3.6 V` (`3` hermetic HDPE bipolar trays, `<0.1 mA` shunt)** | **`58–68%` RTE** (`0.78–0.80` CE); `2,500` cyc (`6.8 yr` @ `1/d` → cartridge swap!) |
| **MIT `ec³` Supercap (Aqueous KCl Clamped)** | **`0.22 Wh/L`** *(PNAS 2023 baseline)* / **`2.0 Wh/L`** *(next-gen lab target — explicitly labeled!)* | **`0.40 Wh`** *(baseline)* / **`3.66 Wh`** *(lab target)* | **`2.64 Wh`** *(base)* / **`24.0 Wh`** *(lab target)* | **`≤ 1.20 V/cell`** aqueous KCl (`≤ 3.6 V` / 3-tray) — *OR* **`1.5–2.0 V/cell`** **only w/ water-in-salt / ionic-liquid electrolyte**! | **`82–88%` RTE**; `12,000+` cyc (`>30 yr` transient buffer) |
| **V4 Commercial Hybrid Slide-In Cartridge *(Recommended Beachhead SKU A)*** | **`240–280 Wh/L`** (`UL 9540A` solid-state / LiFePO₄ / Na-ion fire-barrier cartridge in concrete shell) | *(Optional cement-supercap surge buffer)* | **`1.50 kWh_e` per active cartridge** (`~11 kg`, drop-in to 10–20 wall blocks = **`15–30 kWh_e`/shelter** @ **`$180–$260/kWh_e`** incremental!) | **`3.2 V / 12.8 V` module** → `48 V` (`51.2 V` nom / `56.0 V` peak `< 60 V` SELV) | **`88–92%` RTE**; `4,000–6,000` cyc (`11–16 yr`); tool-free front swap **`≤ $150/event`**! |

> [!TIP]
> **Strategic V4 Architecture Win (Decoupling 50-Yr Concrete from 7–15 Yr Electrochemistry):** Placing the active chemistry inside a **6-sided hermetically sealed aluminized-polymer / HDPE vapor-and-CO₂-barrier cartridge** that slides into the `245 × 224 mm` hollow Type 2 wall cavities solves **FIVE P0 flaws in one move**: (1) cuts pore-water dry-out `>1,000×` and halts atmospheric `CO₂` carbonation, (2) eliminates monolithic bipolar shunt burn (`< 0.1 mA`), (3) decouples the `50-yr` precast concrete shell from `7–15 yr` battery wear (dropping warranty swap cost from `$1,200` to `≤ $150` and PV@6% reserve to `≤ 5%` of revenue), (4) allows honest presentation of **pure structural cement (`Ni–Fe` / `MIT ec³`)** for ultra-low-cost fireproof buffering alongside **hybrid slide-in `Na-ion` / `UL 9540A LFP` cartridges** inside the same fireproof concrete bunker cavity where full `15–30 kWh_e` shelter capacity is required, and (5) keeps field lifting mass at **`35.1 kg`** (empty shell)!

### 6.2 Gas Management, CAD Wiring & Realistic Power Rating
- **Fix `electrode_stack.scad`:** Either (a) honestly set `tile_v = 1.2 V` (`1S3P`) matching the parallel collector risers, OR (b) model **3 discrete hermetically walled HDPE bipolar cell trays** bonded by conductive Ti/carbon bipolar foils (`tile_v = 3.6 V`) with **zero shared ionic path** across trays.
- **Hydrogen Safety (Ni–Fe):** Every aqueous Ni–Fe cartridge MUST include a **Pt/Pd catalytic H₂/O₂ recombination vent cap** (recombining `>95%` of electrolysis gas back to liquid water) plus a piped micro-vent header routed to exterior air (`< 0.1%` indoor H₂ max — `40×` below `4%` LEL).
- **Drop `V² / 4R` Peak-Power Marketing:** Publish **continuous inverter-limited pack power at `≤ 10%` voltage sag** (`≤ 4.8 kW` continuous for a full `10S/11S` Ni–Fe structural array, NOT `14.4 kW` at 50% heat dissipation!).

---

## 7. Thermal Room Overhaul (SKU B): Inert Canister, Honest `R-110 + R-42` Math, Pellet Safety & Closed-Loop Cooling

Closes **`F-01`**, **`F-02`**, **`F-04`**, **`F-17`**, **`F-19`**, **`F-23`**, and **`F-24`**.

### 7.1 Zero Bare Graphite in Air — Hermetic Inert Canister + External Closed-Loop HX
- **Primary V4 Spec (`1,200 °C` Carbon Core):** Enclose the **`1.80 m³` net (`3,200 kg`)** synthetic graphite brick stack (upgrading `home_carbon_blocks.stl` from `1.139 m³` to exact **`1.80 m³`** net graphite inside a compact **`Ø1,460 × 1,460 mm`** cylindrical pressure vessel, `74%` brick fill, `A_in = 10.05 m²`, storing **`1,182 kWh_th`** @ conservative `c_p = 1.40` or **`1,452 kWh_th`** @ NIST `c_p = 1.72`) inside a **hermetically welded `310SS` / SiC canister pressurized to `105 kPa` dry $\text{N}_2$ (`< 50 ppm O₂`)**.
- **Indirect Closed-Loop Heat Exchanger:** Extract heat strictly via **external closed-loop `310SS` / Inconel 600 refractory air heat-exchanger tubes** welded/radiatively coupled to the outside of the inert canister (mixing hot loop air with bypass return air to cap downstream stainless ductwork at **`≤ 350 °C`** — zero galvanized zinc!). Add dual hardwired **CO (`UL 2034`), $\text{O}_2$-ingress pressure transducer, and `1,250 °C` redundant high-limit safety interlocks** that de-energize heaters and trip isolation dampers.
- **Residential Low-Risk Alt Spec (`750 °C` Air-Stable Ceramic ETS):** Substitute **air-stable Magnesite (`MgO`) / SiC refractory bricks** (`ρ = 2,950 kg/m³`, `c_p = 1.18 kJ/kg·K`, `1.29 m³` net / `3,797 kg` inside a `1.20 m` cube @ `75%` packing → **`1,182 kWh_th`** across `ΔT = 500–950 K` depending on setpoint; zero oxidation, zero CO, proven residential ETS class).

### 7.2 Honest Two-Stage `R-110 + R-42` Standby Loss (Replaces Unverified `98 W`!)
DELETE the physically impossible `standby_loss_w: 98` vault claim everywhere (`tile_metrics.json`, `ScaleCalculator.ts`, `story_script.json`, `README.md`). Replace with **explicit two-stage thermal accounting**:

| Thermal Stage / Configuration | Insulation Spec | Exact 3D Thermal Resistance | **Total Vault Self-Discharge (`W` & `%/day`)** | Thermal Room Equilibrium Control | **Residual Leak Into Habitable House (`W`)** |
| :--- | :--- | :---: | :---: | :--- | :---: |
| **V4 Baseline (`1,200 °C` $\text{N}_2$-Graphite Canister)** | **Stage 1:** `500 mm` microporous fumed silica (`Microtherm`/`Promalight`, `k_avg = 0.025 W/m·K`, flat **`R-114`**) around `Ø1.46 × 1.46 m` canister (`OD = 2.46 m`, `S_3D = 31.3 m`)<br>**Stage 2:** True **6-sided `R-42`** room (`280–300 mm` mineral wool on partition, **ceiling slab**, outer walls + foam-glass plinth, `R_SI = 7.40`) | `R_vault = 1.276 K/W` (`S_3D = 31.3 m`)<br>`UA_habitable = 28.5 m² / 7.40 = 3.85 W/K` | **`909 W`** (`21.8 kWh/d` = **`1.84%/day`** at `1,200 °C` → `40 °C` room; unvented passive = `831 W`, `T_room = 139 °C`) | **DHW Preheat Jacket (`300–500 W` year-round sink) + Thermostatic Summer Outdoor Exhaust Damper (`330–530 W` summer reject)** holding **`T_room ≤ 40 °C`**! | **`77.0 W`** (`28.5 m² × 20 K / 7.40` — **`< 80 W` into Main Basement + 1st Floor!**) |
| **V4 Low-Risk Alt (`750 °C` Air-Stable `MgO` Core)** | **Stage 1:** `400 mm` microporous silica (`k_avg = 0.022`, flat **`R-103`**; `S_3D = 36.4 m`)<br>**Stage 2:** Same true 6-sided `R-42` room | `R_vault = 1.250 K/W` | **`568 W`** (`13.6 kWh/d` = **`1.15%/day`** at `750 °C` → `40 °C` room) | Same DHW preheat + summer trickle vent holding **`T_room ≤ 40 °C`** (`491 W` excess captured/vented) | **`77.0 W`** (`< 80 W` into habitable house!) |

- **Mandatory `ScaleCalculator.ts` & UI Telemetry:** Display **BOTH** metrics clearly — never hide vault self-discharge behind the room wall:
  - `vault_standby_loss_w`: **`909 W`** (`1.84%/d` @ `1,200 °C`) / **`568 W`** (`1.15%/d` @ `750 °C`)
  - `habitable_zone_heat_leak_w`: **`77.0 W`** (at `T_room = 40 °C`, `6-sided R-42`)
  - `summer_damper_leakage_w`: **`27–60 W`** (explicitly added to cooling load; never pretend `0.0 W`!)

### 7.3 Code-Compliant Pellet Burner, Fire Barrier & Above-Roof Venting (`NFPA 211`, `UL 1482`, `ASTM E1509`)
- **Above-Roof Flue (`P0` Fix):** Extend the double-wall `UL 103HT` Class-A / `UL 641` Type-L stainless flue continuously through a `2-in` clearance firestop chase **strictly above the roofline to `Z ≥ 6,300 mm`** (satisfying NFPA 211 3-2-10 rule: `≥ 900 mm` above roof penetration!). Route the sealed outdoor combustion-air intake **above grade (`Z ≥ +450 mm`)** with backdraft damper & `ASHRAE 62.2` depressurization interlock.
- **Pellet Hopper Fire Separation (`P0` Fix):** Relocate the `180 kg` combustible wood pellet hopper behind a **1-hour fire-rated concrete/gypsum baffle (`≥ 914 mm` clearance from furnace & vault)** inside a space maintained **`≤ 40 °C`** (zero dust/off-gassing ignition risk). Enforce **`≥ 914 mm` (`36"`)** front firebox & sealed ash-vac cleanout clearance (`lego_home_3level.scad`).
- **DHW Code Upgrades (`P1` Fix):** Raise tank storage setpoint to **`140 °F (60 °C)`** (`ASHRAE 188` *Legionella* control, tempered to `120 °F` via TMV); correct `dhw_recovery_kwh_th` to **`13.6 kWh_th` summer (`ΔT = 38.9 K`) / `16.5 kWh_th` winter (`ΔT = 47.2 K`, `72` recoveries)**; add `IPC 504.6` floor drain pan + piped T&P discharge + `IPC 502.3` twin seismic straps; maintain **`≥ 300 mm`** clearance between vault and tank.

### 7.4 Closed-Loop Ground-Source Cooling (Replacing Undersized Earth-Air Tubes & `Ø6.4 mm` Risers)
- **Delete** the `5.28 m` open earth-air tubes (`0.04–0.11 kW` actual) and `Ø6.4 mm` supersonic block-cooling micro-holes (`60–90 m/s`!).
- **Specify a Radon-Sealed, Dehumidified Closed-Loop Ground-Source Hydronic Loop:**
  - **Ground Heat Exchanger:** `1× 60 m` vertical HDPE U-tube closed-loop glycol borehole (`58 W/m` rejection → true **`3.5 kW` continuous cooling**, zero soil thermal saturation, zero radon ingress, zero buried water condensation!).
  - **Indoor Distribution:** Hydronic chilled-water fan-coil with **active dew-point sensor (`T_supply ≥ T_dp + 2 °C` on radiant slabs) + trapped condensate drain** (eliminating `99.5 L/12h` buried mold & *Legionella*). If convective cooling is routed through Type 1B ribbed cassettes, use the **`115 mm` deep underside rib channels** (`A > 0.04 m²/channel`, air velocity `< 2.5 m/s`, `ΔP < 15 Pa`) — never `Ø6.4 mm` holes!

### 7.5 Honest Rooftop Solar PV & Wind Sizing (Closing Neon Catches #1 & #2)
- **Solar PV (`lego_home_3level.scad`):** A `33.29 m²` hex roof realistically fits **`16–18 m²`** of tilted panels (`10` standard `1.75 m²` `400 W` panels = **`4.0 kW` peak** — NOT `8.4 kW`, which requires `38.2 m² >` entire roof!). Update `tile_metrics.json` to **`solar_pv_kw: 4.0`** (rooftop only) and explicitly offer an optional **`+4.4 kW` ground-mount / carport PV array** if sizing `8.4 kW` in the simulator!
- **Wind Turbine:** Either **(a) re-rate** the `D = 1.84 m` rooftop turbine honestly to **`0.75 kW` @ `11 m/s`** (`~70–150 W` avg residential rooftop) on an **isolated structural mast**, OR **(b) delete rooftop wind entirely** from the baseline shelter and specify an optional **free-standing `12 m` guyed mast with `D = 3.5 m` rotor (`2.5 kW` @ `10.5 m/s`)** for high-wind Arctic/FOB outposts!

---

## 8. Shored Load-Bearing Swap-Out & Waterproofed Basement Spec

Closes **`F-08`**, **`F-09`**, and **`F-20`**.

### 8.1 Ground Floor Load-Bearing Swap-Out Shoring System (`home_swap_block.stl` & `block_type2_wall.stl`)
Never claim a load-bearing Ground Floor wall block slides out under `18–36 kN` dead/live load! V4 integrates a deterministic **4-step zero-load swap protocol** directly in CAD:
1. **Integrated Shoring Jack Pockets:** Cast twin **`75 × 75 mm` galvanized steel-lined shoring beam pockets** into the adjacent left/right wall piers directly above every designated serviceable wall bay (rated `40 kN` per pair).
2. **Steel/CF Load-Transfer Header Collar:** Seat a **`580 × 280 × 50 mm` steel/CF distribution collar** directly above the swap block spanning onto the adjacent shoring needle beams, offloading `100%` of the `15–36 kN` upper-story gravity load (`0.0 kN` bearing on the swap block!).
3. **Removable Horizontal Stainless Shear Pins:** Replace fixed `16 mm` vertical concrete LEGO bosses on serviceable swap blocks with **two pull-out `Ø16 mm` stainless steel horizontal shear lock pins** accessible from the interior face — eliminating the `16 mm` vertical jacking lock!
4. **Two-Tier Serviceability:**
   - *Routine Battery Replacement (95% of events):* Pop interior raceway/access trim and slide out ONLY the **`~11 kg` sealed battery cartridge** without shoring the wall at all (`≤ $150/event`!).
   - *Structural Shell Damage Replacement (e.g., vehicle/blast impact):* Insert twin portable hydraulic needle jacks into the `75 × 75 mm` shoring pockets, lift `2 mm` to unload the header (`0 kN`), pull the `2` horizontal shear pins, and slide out the **`35.1 kg`** hollow concrete block cleanly.

### 8.2 Monolithic Waterproofed Basement & Flotation Resistance (`FS_float ≥ 1.25`)
- **Mandate Waterproofed Structural Basement Envelope:** For below-grade Basements exposed to `27–43 kPa` soil + groundwater pressure, specify **cast-in-place or fully grouted reinforced concrete basement walls** wrapped in **continuous exterior bentonite/bitumen waterproofing membrane + perimeter French drain + dual sump pump**.
- **Anti-Flotation Footing Heel:** Extend a **`450 mm` perimeter concrete footing toe/heel** around the Basement slab (`33.3 m² → 44.5 m²` soil-ballast shelf holding `~240 kN` earth overburden) so `FS_float = (W_dead + W_soil) / F_buoyancy ≥ 1.25` even with lightweight V4 hollow walls under full `2.7 m` groundwater head!
- **Dry-Zone Battery Placement:** Deploy HexCell structural battery blocks strictly **above grade** (Ground Floor & Second Floor) or as **dry interior liner modules** inside the waterproofed Basement shell.

---

## 9. Automated Factory Mass-Manufacturing, Pre-Charge Rack & Unified Intermodal Rail / Semi / Pickup Spec

Closes **`F-13`**, **`F-14`**, **`F-15`**, **`F-21`**, and **`F-22`**.

### 9.1 Automated Precast Mass-Manufacturing Line (Replacing Slow 3DCP)
Relegate 3DCP strictly to **R&D prototyping, complex architectural molds, and custom tooling** (fixing `export_toolpath.py`'s `z = 12.5 mm` electrolyte/anode Z-collision!). Baseline V4 mass production on **automated vibro-compaction / slip-form precast + robotic cartridge/connector insertion**:

| Factory Subsystem | V4 Engineering Specification | Verified Performance / Cost |
| :--- | :--- | :--- |
| **Primary Molding Press** | Automated multi-cavity vibro-compaction precast block press (`240 blocks/hr/line`, **`15.0 s` takt time**) + 6-axis robotic connector/duct insertion | `$6.0M` line CapEx; **`$2.02/block` conversion** (vs. `$21–$37` 3DCP); **`7.83 hr` per `1,880`-block kit** (`511 kits/yr/line`, 2-shift 250 d); `3` lines (`$18M`) = `1,000+` kits/yr vs. `$125M–$220M` 3DCP! |
| **Concrete & Steam Curing** | `3.47 t/hr` (`55.5 t/day`, ~4 ready-mix trucks/d) automated batching → **`6–8 hr` accelerated steam-cure kiln** (`60–65 °C`, `95%` RH) | WIP = `1,440–1,920` blocks (`42` mixed pallets, **`~29 m²`** kiln footprint vs. `504` pallets / `333 m²` for 7-day ambient cure!). |
| **Pre-Charging & Formation Racks** | Modular **`80`-slot pogo-pin palletized formation racks** (`3`-cycle Ni–Fe activation = `31.5 h` or `1`-cycle LFP/Na-ion `4 h`) | Electrical draw = **`3.26 kW AC`** (`4.3 A` @ 480V 3φ); Ni–Fe channel count = **`7,560` channels (`95` racks, `~63 m²`/line)**; hybrid cartridge line = **`960` channels (`12` racks, `~10 m²`)**. Ships pre-charged at safe **`<60 V` SELV / DOT non-hazmat** (for aqueous chemistries). |
| **Inline EIS & QC Inspection** | Automated OCV + hi-pot (`500 V` AC/DC insulation verify) + **rapid multi-sine EIS (`10 kHz → 1 Hz`, `18 s`)** + `1%` statistical full-sweep EIS (`600 s`) | **`2` parallel rapid-EIS stations** (`6` stations if `0.1 Hz` mid-band `90 s`) sustain `15.0 s` takt with `100%` serialized QR QC pass/fail tracking. |

### 9.2 Unified Universal Pallet & Intermodal Rail / Semi / Pickup Matrix
Every V4 SKU packs with **ZERO overhang** on the universal **`1,200 × 1,000 × 144 mm` (`22 kg` tare)** 4-way forklift pallet, capped at **`≤ 712 kg` gross** so **ANY single pallet rides legally inside a standard half-ton pickup truck** (`~750–850 kg` payload with driver/straps margin!):

| V4 Block SKU | Piece Dims (`mm`) & Mass | Pallet Layout (`1,200 × 1,000 mm`) | Pallet Height (`mm`) | Pallet Gross (`kg`, incl. `22 kg` tare) | **Half-Ton Pickup** (`≤750–850 kg`) | **1-Ton Pickup** (`≤1,800 kg`) | **53-ft Flatbed Semi** (`≤20.4 t`, `32` spots) | **40-ft ISO High-Cube Rail** (`2,585 mm` door, `26.5 t` rail / `20.0 t` dray) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Type 1A Paver** | `300×60` · `9.56 kg` | `7` lyr × `10` = **`70` blk** | `578` | **`691 kg`** | `1` pal (`70` blk) | `2` pal (`140` blk) | `29` pal (`2,030` blk, `20.0 t`) | `38` pal rail (`2,660` blk, `26.3 t`) / `28` dray |
| **Type 1B Deck Cassette** | `580×480×160` · `43.1 kg` | `4` lyr × `4` = **`16` blk** | `784` | **`712 kg`** | `1` pal (`16` blk) | `2` pal (`32` blk) | `28` pal (`448` blk, `19.9 t`) | `37` pal rail (3-high `2,352<2,585`, `26.3 t`) / `28` dray |
| **Type 2 Hollow Wall** *(empty shell)* | `580×280×350` · `35.1 kg` | `3` lyr × `6` = **`18` blk** | `1,194` | **`654 kg`** | `1` pal (`18` blk) | `2` pal (`36` blk) | `31` pal (`558` blk, `20.3 t`) | **`40` pal rail** (2-high `2,388<2,585` HC door! `720` blk, `26.2 t`) / `30` dray |
| **Type 3 KD Single Door** | Max `1,160` · `74 kg` max (`6` pcs) | `1` complete kit | `680` | **`317 kg`** | `1` pal (`1` kit) | `2` pal (`2` kits) | Stacks 2-high w/ wall pallets | Stacks 3-high in 40' HC |
| **Type 4 KD Double Door** | Max `1,160` · `76 kg` max (`8` pcs) | `1` complete kit | `840` | **`472 kg`** | `1` pal (`1` kit) | `2` pal (`2` kits) | Stacks 2-high w/ wall pallets | Stacks 3-high in 40' HC |

### 9.3 Verified Mixed-BOM Complete Building Shipments (Zero Fake Single-Mass Math!)
1. **Beachhead SKU A — `1-Story 33.3 m²` Tactical FOB / Wildfire Telecom Shelter:**
   - BOM: `253` Type 2 hollow walls (`8.88 t`, `15` pal @ `654 kg`) + `120` Type 1B spanning roof cassettes (`5.17 t`, `8` pal @ `16/pal`, `712 kg`) + `428` Type 1A on-grade floor pavers (`4.09 t`, `7` pal @ `691 kg`) + `1` KD Type 3 door (`0.30 t`, `1` pal @ `317 kg`) = **`18.44 t` net / `19.12 t` gross across `31` pallets**.
   - **Exact Logistics:** Fits cleanly on **`1×` 53-ft Flatbed Semi (`19.12 t ≤ 20.4 t`, `31/32` floor spots!)** OR **`1×` 40-ft ISO High-Cube Rail Container (`19.12 t ≤ 26.5 t` rail / `≤ 20.0 t` US drayage!)** — and every single pallet (`≤ 712 kg`) can be relayed last-mile by a standard half-ton pickup!
2. **Full `3-Level 100 m²` V4 Modular Outpost / Resilient Home** *(waterproofed cast/grouted Basement + 2 above-grade HexCell stories + 3 spanning decks + Basement floor pavers)*:
   - BOM: `481` Type 2 hollow walls (`16.88 t`, `27` pal) + `360` Type 1B spanning cassettes (`15.52 t`, `23` pal @ `16/pal`) + `428` Type 1A basement pavers (`4.09 t`, `7` pal) + `2×` Type 3 + `1×` Type 4 KD door kits (`1.04 t`, `3` pal) = **`37.53 t` net / `38.85 t` gross across `60` pallets**.
   - **Exact Logistics:** Fits cleanly on **`2×` 53-ft Flatbed Semis (`38.85 t ≤ 40.8 t`, `60/64` floor spots!)** OR **`2×` 40-ft ISO High-Cube Rail Containers (`≤ 53.0 t` rail!)** — meeting `@shark-margins`'s exact `≤ 38 t` net / `≤ 2` semis investability threshold!

---

## 10. Defensible Beachhead GTM, IP Moat & Reordered V4 6-Act Narrative Spec

Closes **`F-15`** and **`F-16`** — directly powering **`voice-v4`**, **`asset-v4`**, and **`app-v4`** in Plan 5!

### 10.1 Target Beachhead Hierarchy & Licensing Business Model
- **Stop pitching grid-tied suburban homes and backyard patios!** Lead with the **3 high-WTP markets** where non-flammable, intermodal, blast/fire-hardened structural energy shells destroy incumbents:
  1. **Defense / Military FOB Deployable Energy Shelters (DoD / DIU / NATO):** Replaces `$15–$400/gal` fully burdened diesel logistics & explosive Li-ion containers with quiet, ballistic-resistant concrete power shelters arriving via rail/flatbed/pickup.
  2. **Wildfire- & Disaster-Resilient Telecom / Municipal Microgrid Vaults:** Replaces flammable wood sheds and `NFPA 855`-rejected Li-ion cabinets protecting `$10k–$100k+/hr` cell towers and municipal water pumps.
  3. **Remote Cold-Climate Off-Grid Outposts & Arctic Research Stations (SKU A + Optional SKU B Thermal Vault):** Replaces `$6–$15+/gal` airlifted heating oil where air-source heat pumps fail below `-20 °C`.
- **Capital-Light Precast Plant Licensing & IP Moat:** Concrete is heavy (`< 250 mi` freight radius). Publish ONLY the reference outer block envelope to drive industry standardization, while protecting **patented `NEC Art. 604` / blind-mate cartridge connectors, hermetic cartridge chemistry/binders, automated robotic insertion tooling, and `UL 9540A` / `MIL-STD-810` / `ICC-ES` certifications**. License tooling + recurring certified cartridge kits to existing regional precast concrete plants!

### 10.2 Mandatory Reordered V4 6-Act Pitch Structure (`story_script.json` v4.0.0)

| V4 Act | Title & Duration Target | Visual Scene (`asset-v4`) | Core Engineering & Commercial Script Beats (`voice-v4`) |
| :--- | :--- | :--- | :--- |
| **Act 1** | **Stop Printing Homes — Solve Hardened Grid Failure** (`~22 s`) | Cracked site-gantry shell transitioning to remote wildfire/FOB site & HexCell precast pallets | Hook with real high-WTP pain (diesel haulage, Li-ion fires, wildfire/disaster destruction) AND why hauling giant on-site 3DCP gantries fails. Introduce HexCell: factory-precast structural energy blocks that ship anywhere and swap out cleanly. |
| **Act 2** | **Factory Mass-Manufacturing, Stacking & Pre-Charging** (`~28 s`) | Automated precast vibro-compaction line (`240 blk/hr`), steam kiln, robotic cartridge/raceway insertion, modular `7,560`-ch pogo-pin pre-charge racks & inline EIS QC | Kill the slow-3DCP confusion! Show **`240 blocks/hr/line`** (`15 s` takt, `$2.02/blk` conversion, `6–8 hr` steam cure), robotic insertion of **6-sided hermetically sealed battery cartridges**, automated rapid-EIS QC, and DOT non-hazmat `<60 V` SELV pre-charging. *(3DCP mentioned solely for R&D mold tooling!)* |
| **Act 3** | **Universal Intermodal Logistics: Rail, Semi & Pickup** (`~28 s`) | Unified `1,200×1,000 mm` pallet flowing cleanly through **40-ft ISO High-Cube Rail Container → 53-ft Flatbed Semi → 1-Ton & Half-Ton Pickup** | Show verified zero-overhang mixed-BOM packing: every pallet **`≤ 712 kg` gross**, **`1` semi or `1` 40-ft ISO HC rail container** carries a complete `1-story 33 m²` tactical/telecom shelter (`19.1 t`, `31` pallets), **`2` semis** carry a full `3-level 100 m²` outpost (`38.9 t` gross / `37.5 t` net), and any single pallet rides last-mile in a half-ton pickup! |
| **Act 4** | **4 Standardized Plug-Together Block Types** (`~34 s`) | Exploded & snapped V4 4-type catalog with front-accessible steel raceway, PT rods, and KD door assembly | Showcase all 4 redesigned, physics-honest SKUs: **Type 1A (`60 mm` on-grade paver) & Type 1B (`160 mm` post-tensioned ribbed spanning cassette, `43 kg`, `5.44 m` span)**; **Type 2 (`35 kg` hollow-core sand-lightweight wall block w/ `Ø28 mm` `M20` Duplex PT seismic ducts & removable battery cartridges) + Type 2-O Outlet Block** featuring **front-accessible `NEC Art. 604` snap-cover metallic raceway (`≥ 24 mm` steel AC/DC separation)**; **Type 3 (`295 kg`, `6` pcs `≤74 kg`) & Type 4 (`450 kg`, `8` pcs `≤76 kg`, spliced HSS box header) bolted knock-down door kits**. |
| **Act 5** | **Modular Rooms: Waterproofed Basement, Ground Floor & Second Floor** (`~38 s`) | 3-level cutaway: waterproofed Basement + optional SKU B Inert Thermal Vault; shored Ground Floor swap-out; Second Floor + honest `4.0 kW` PV | Walk cleanly by level: (1) **Waterproofed Basement** (cast/grouted structural shell, anti-flotation heel) housing optional **SKU B**: **hermetic $\text{N}_2$-inerted `1.80 m³` carbon canister (or `750 °C` MgO) + indirect external HX**, honest **`R-110` vault (`909 W` / `1.84%/d`) + 6-sided `R-42` room (`77 W` habitable leak w/ DHW preheat & summer vent)**, `140 °F` 80-gal DHW, above-roof `NFPA 211` pellet flue w/ fire-separated hopper, and radon-sealed `60 m` closed-loop ground cooling; (2) **Ground Floor** showing **integrated `75×75 mm` shoring jack pockets & removable horizontal shear pins** (`0 kN` wall swap + tool-free `11 kg` cartridge swap!); (3) **Second Floor** with honest `4.0 kW` rooftop PV. |
| **Act 6** | **Hardened Beachhead GTM, Precast Licensing & Pilot Ask** (`~28 s`) | Split-screen: FOB / wildfire telecom / Arctic outpost deployment + regional precast licensing map + SKU A → SKU B roadmap + Seed/Pilot ask | State commercial wedge explicitly (Defense FOB, wildfire telecom vaults, Arctic outposts — NOT suburban ICF), capital-light **regional precast plant licensing + proprietary UL 9540A / MIL-STD-810 certified cartridge & connector kits**, next-12-month certification & 1-shelter paid pilot milestones, and explicit CTA into the interactive **`Tactical / Utility Shelter` & `3-Level Off-Grid Outpost`** simulator! |

---

## 11. Plan 5 Swarm Execution Handoff & Automated Acceptance Gates

| Plan 5 Agent | Owned Deliverables | Mandatory Quantitative Acceptance Gates (`0` Pass Without Proof!) |
| :--- | :--- | :--- |
| **`scad-v4`** | Updated `params.scad`, `physics.scad`, `block_catalog.scad`, `electrode_stack.scad`, `lego_home_3level.scad`, `shipping_pallet.scad`, `export_toolpath.py`, new `factory_precast_line.scad` & `intermodal_rail_semi.scad`, regenerated `tile_metrics.json` & STLs | 1. Every exported STL watertight (`0` non-manifold).<br>2. `trimesh` mass matches `tile_metrics.json` within `±3%` (Type 2 shell `32–38 kg`, Type 1B `≤45 kg`, every KD door sub-piece `<80 kg` & `≤1,160 mm`).<br>3. `scipy` 3D min-distance `min_dist(AC, DC) >= 24.0 mm` across all blocks & doors.<br>4. Pellet flue `Z_max >= 6,300 mm`; `home_carbon_blocks.stl` net vol `= 1.80 ± 0.05 m³`; `export_toolpath.py` zero same-Z collision.<br>5. `HOME_WALL_T == WALL_BLOCK_T == 280.0 mm`, `HOME_SLAB_T == TYPE1B_CASSETTE_H == 160.0 mm`. |
| **`voice-v4`** | Reordered `v4.0.0` `config/story_script.json` (Acts 1–6 per §10.2), Kokoro-82M `.m4a` clips (`-16 LUFS`), Whisper timestamps, `.vtt`/`.srt` | 1. Zero forbidden V3 errors (`98 W`, `1,800` semi, `8.4 kW` roof PV, bare graphite air sweep, unshored swap, buried AC plugs, free suburban patio pitch).<br>2. Explicitly voices automated `240 blk/hr` precast, rail/semi/pickup, SKU A vs SKU B, beachhead customers, and pilot ask. |
| **`asset-v4`** | Refreshed Blender PBR Draco GLBs (incl. factory precast/charging line, rail/semi/pickup intermodal scene, V4 hollow/KD/raceway catalog, V4 inert-canister + above-roof flue home) & `1080p` MP4 | 1. Total GLB bundle `< 15 MB`, `0` missing nodes.<br>2. Visual QA frames confirm visible front-accessible steel raceway, hollow Type 2 cores, bolted KD door splices, shoring pockets, above-roof flue, and rail/semi/pickup pallets. |
| **`app-v4`** | Updated `ScaleCalculator.ts`, `fallbackData.ts`, `ScaleCalculatorOverlay.tsx`, V4 scene stages, root `LICENSE` | 1. Tab 1 = **`Tactical / Utility Shelter (SKU A)`** (`1-story 33 m²`, `1` semi / `1` rail container), Tab 2 = **`3-Level Outpost (SKU A + B)`** (`2` semis, honest `909 W` vault / `77 W` house leak, `4.0 kW` roof PV, active vs gross `Wh/L`). Drop Patio from hero.<br>2. `0` drift between `fallbackData.ts` and `tile_metrics.json`; `bun test` + `bun run typecheck` + Playwright `1280×720` E2E pass 100%. |
