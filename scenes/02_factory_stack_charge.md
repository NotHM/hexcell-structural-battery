---
id: act2_factory_stack_charge
title: 'Factory Precision: Standardize, Stack & Pre-Charge'
subtitle: Act 2 — Automated Precast Line, Hermetic Cartridges & EIS QC
duration_hint_s: 31
default_mode: factory_line
hotspots:
- id: detour_factory_vs_3dcp
  label: 240 blk/hr Line vs. R&D 3DCP Tooling
  anchor_node: factory_press_station
- id: detour_shark_phd_audit
  label: Hermetic Cartridge & SELV Fixes
  anchor_node: tile_cf_cathode
---

# Scene 02: Factory Precision: Standardize, Stack & Pre-Charge

> Act 2 — Automated Precast Line, Hermetic Cartridges & EIS QC
> Blockquote lines (`>`) and HTML comments (`<!-- ... -->`) are never spoken aloud.

## Beat `a2_b1` — @narrator

<!-- stage: {"camera": {"pos": [4.2, 2.0, 4.8], "target": [-0.3, 0.7, 0.0], "fov": 35}, "scene_state": {"mode": "factory_line", "explode": 0.0, "cutaway": 0.0, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["factory_press_station"], "glow_seams": 0.75, "ion_flow": 0.5, "hotswap_lift": 0.0}} -->

Automated vibro-compaction presses 240 blocks per hour—15-second takt, $2.02 conversion, and a 6 to 8 hour steam cure.

<!-- cue: 240 -> {"highlight_nodes": ["factory_press_station"], "glow_seams": 0.9} -->
<!-- cue: steam -> highlight_nodes=["factory_press_station", "factory_pallet_unit"] -->

## Beat `a2_b2` — @narrator

<!-- stage: {"camera": {"pos": [3.5, 1.65, 4.1], "target": [0.45, 0.7, 0.0], "fov": 34}, "scene_state": {"mode": "factory_line", "explode": 0.0, "cutaway": 0.0, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["factory_pallet_unit", "factory_charge_rack"], "glow_seams": 0.9, "ion_flow": 0.85, "hotswap_lift": 0.0}} -->

Robots insert six-sided hermetically sealed energy cartridges into hollow shells, then run automated rapid-EIS QC on every unit.

<!-- cue: cartridges -> {"highlight_nodes": ["factory_pallet_unit"], "glow_seams": 1.0} -->
<!-- cue: rapid-EIS -> {"highlight_nodes": ["factory_charge_rack"], "ion_flow": 1.0} -->

## Beat `a2_b3` — @narrator

<!-- stage: {"camera": {"pos": [0.38, 0.27, 0.42], "target": [0.0, 0.06, 0.0], "fov": 33}, "scene_state": {"mode": "single_tile", "explode": 0.75, "cutaway": 0.45, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["tile_cf_cathode", "tile_electrolyte", "tile_cf_anode", "busbar_pos", "busbar_neg"], "glow_seams": 0.95, "ion_flow": 0.95, "hotswap_lift": 0.0}} -->

80-slot pogo-pin racks pre-charge below 60 V SELV—DOT non-hazmat aqueous. 3DCP is reserved for R&D mold tooling.

<!-- cue: 80-slot -> {"mode": "factory_line", "highlight_nodes": ["factory_charge_rack"], "ion_flow": 1.0} -->
<!-- cue: SELV -> {"mode": "single_tile", "explode": 0.78, "glow_seams": 1.0} -->
<!-- cue: tooling -> {"explode": 0.45, "highlight_nodes": ["tile_wear_cap", "tile_base"]} -->
