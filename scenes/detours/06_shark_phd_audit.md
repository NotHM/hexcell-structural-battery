---
id: detour_shark_phd_audit
title: All 17 P0 & 11 P1 Shark Tank and PhD Audit Fixes
badge: Shark & PhD Fixes
speaker: engineer
anchor_node: home_swap_block
camera:
  pos:
  - 6.4
  - 2.1
  - 7.6
  target:
  - 0.9
  - 1.3
  - 0.5
  fov: 35
scene_state:
  mode: lego_home_3level
  room_build_stage: 3
  explode: 0.0
  cutaway: 0.25
  print_progress: 1.0
  chemistry: chalmers_nife
  show_outlet_power: true
  thermal_room_xray: true
  highlight_nodes:
  - home_swap_block
  - home_solar_array
  - home_carbon_vault
  - home_outlet_blocks
  glow_seams: 1.0
  ion_flow: 0.9
  hotswap_lift: 1.0
  home_swap_offset: 0.85
---

# Detour: All 17 P0 & 11 P1 Shark Tank and PhD Audit Fixes

> Interactive Q&A detour triggered from the bottom pill bar or 3D hotspot.

Our adversarial panel rejected V3, so V4 closed every P0 and P1 defect in geometry and code. We split SKU A shells from optional SKU B thermal vaults, unified 280 millimeter walls and 160 millimeter decks, eliminated phantom mass multipliers, capped strings below 60 volts SELV, and added shored 75×75 millimeter jack pockets for zero-load block swaps. We replaced bloated roof solar with an honest 4.0 kilowatt array, verified active-volume energy metrics, and refocused GTM on Defense FOBs, wildfire vaults, and Arctic outposts through precast licensing.

<!-- cue: SKU -> highlight_nodes=["home_level_ground", "home_carbon_vault"] -->
<!-- cue: shored -> {"hotswap_lift": 1.0, "home_swap_offset": 1.0, "highlight_nodes": ["home_swap_block"]} -->
<!-- cue: Defense -> {"hotswap_lift": 0.0, "home_swap_offset": 0.0, "highlight_nodes": ["home_solar_array", "home_level_upper"], "glow_seams": 1.0} -->
