---
id: detour_factory_vs_3dcp
title: Automated Precast Scale vs. Site 3DCP Gantries
badge: Factory Scale
speaker: engineer
anchor_node: factory_press_station
camera:
  pos:
  - 4.2
  - 2.0
  - 4.8
  target:
  - 0.0
  - 0.7
  - 0.0
  fov: 35
scene_state:
  mode: factory_line
  explode: 0.0
  cutaway: 0.0
  print_progress: 1.0
  chemistry: chalmers_nife
  highlight_nodes:
  - factory_press_station
  - factory_charge_rack
  - factory_pallet_unit
  glow_seams: 0.9
  ion_flow: 0.9
  hotswap_lift: 0.0
---

# Detour: Automated Precast Scale vs. Site 3DCP Gantries

> Interactive Q&A detour triggered from the bottom pill bar or 3D hotspot.

On-site 3DCP takes fourteen to twenty-one minutes per block, needing roughly sixty printers to match one automated vibro-compaction precast line pressing 240 blocks per hour at a 15-second takt and $2.02 per block conversion. A 6 to 8 hour steam kiln shrinks curing WIP to 42 pallets. Robots drop in hermetically sealed cartridges, rapid-EIS stations check every cell, and 80-slot pogo-pin racks pre-charge below 60 volts SELV. We reserve 3DCP strictly for R&D molds and custom tooling.

<!-- cue: 240 -> {"highlight_nodes": ["factory_press_station"], "glow_seams": 1.0} -->
<!-- cue: rapid-EIS -> {"highlight_nodes": ["factory_charge_rack"], "ion_flow": 1.0} -->
