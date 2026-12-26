---
id: act3_universal_logistics
title: 'Universal Logistics: Rail, Semi & Pickup'
subtitle: Act 3 — Zero-Overhang 1,200×1,000 mm Intermodal Pallet
duration_hint_s: 30
default_mode: universal_logistics
hotspots:
- id: detour_universal_logistics
  label: Mixed-BOM Rail, Semi & Pickup Math
  anchor_node: logistics_semi_flatbed
- id: detour_factory_vs_3dcp
  label: Palletized Factory Output
  anchor_node: logistics_transfer_pallet
---

# Scene 03: Universal Logistics: Rail, Semi & Pickup

> Act 3 — Zero-Overhang 1,200×1,000 mm Intermodal Pallet
> Blockquote lines (`>`) and HTML comments (`<!-- ... -->`) are never spoken aloud.

## Beat `a3_b1` — @narrator

<!-- stage: {"camera": {"pos": [9.5, 4.2, 11.2], "target": [0.0, 0.9, 0.0], "fov": 36}, "scene_state": {"mode": "universal_logistics", "explode": 0.0, "cutaway": 0.0, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["logistics_transfer_pallet", "logistics_rail_car", "logistics_semi_flatbed", "logistics_pickup_truck"], "glow_seams": 0.65, "ion_flow": 0.45, "hotswap_lift": 0.0}} -->

One universal 1,200×1,000 millimeter zero-overhang pallet holds ≤712 kg gross—no custom skids, zero site gantries.

<!-- cue: pallet -> {"highlight_nodes": ["logistics_transfer_pallet"], "glow_seams": 0.95} -->
<!-- cue: gantries -> ion_flow=0.75 -->

## Beat `a3_b2` — @narrator

<!-- stage: {"camera": {"pos": [7.8, 3.3, 9.2], "target": [-0.8, 1.0, 0.0], "fov": 35}, "scene_state": {"mode": "universal_logistics", "explode": 0.0, "cutaway": 0.0, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["logistics_rail_car", "logistics_semi_flatbed"], "glow_seams": 0.9, "ion_flow": 0.85, "hotswap_lift": 0.0}} -->

One 53-foot flatbed semi, or one 40-foot ISO High-Cube rail container, delivers a 33 m², 19.1 tonne shelter.

<!-- cue: rail -> highlight_nodes=["logistics_rail_car"] -->
<!-- cue: semi -> {"highlight_nodes": ["logistics_semi_flatbed"], "glow_seams": 1.0} -->

## Beat `a3_b3` — @narrator

<!-- stage: {"camera": {"pos": [5.8, 2.2, 6.8], "target": [2.2, 0.7, 0.0], "fov": 34}, "scene_state": {"mode": "universal_logistics", "explode": 0.0, "cutaway": 0.0, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["logistics_pickup_truck", "logistics_transfer_pallet"], "glow_seams": 1.0, "ion_flow": 1.0, "hotswap_lift": 0.0}} -->

Two semis carry the full 3-level, 100 m², 38.9 tonne outpost—and half-ton or 1-ton pickups drop pallets last-mile.

<!-- cue: outpost -> highlight_nodes=["logistics_semi_flatbed", "logistics_rail_car"] -->
<!-- cue: pickup -> {"highlight_nodes": ["logistics_pickup_truck", "logistics_transfer_pallet"], "glow_seams": 1.0} -->
