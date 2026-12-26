---
id: detour_thermal_room
title: 'Optional SKU B: Inert Canister, R-110/R-42 Math & 140 °F DHW'
badge: Thermal Room & DHW
speaker: engineer
anchor_node: home_carbon_vault
camera:
  pos:
  - 4.9
  - -0.58
  - 5.5
  target:
  - 0.0
  - -1.28
  - 0.2
  fov: 35
scene_state:
  mode: basement_thermal_hvac
  room_build_stage: 1
  explode: 0.0
  cutaway: 0.85
  print_progress: 1.0
  chemistry: chalmers_nife
  season_mode: summer_cool
  dhw_demand_active: true
  thermal_room_xray: true
  pellet_burner_active: true
  diverter_mode: cool_floor_blocks
  highlight_nodes:
  - home_carbon_vault
  - home_carbon_blocks
  - home_thermal_room_partition
  - home_water_heater
  - home_pellet_burner
  - home_hvac_cooling
  glow_seams: 0.95
  ion_flow: 0.9
  hotswap_lift: 0.0
---

# Detour: Optional SKU B: Inert Canister, R-110/R-42 Math & 140 °F DHW

> Interactive Q&A detour triggered from the bottom pill bar or 3D hotspot.

Optional SKU B never blows house air across bare graphite. A welded 310SS canister holds 1.80 cubic meters of carbon under dry nitrogen, or swaps for air-stable 750 °C MgO ceramic bricks, transferring heat through an indirect external HX. Honest two-stage math puts the R-110 vault at 909 watts, or 1.84 percent per day, while a true six-sided R-42 room holds habitable house leakage at 77 watts via DHW preheat and a summer vent. Add 140 °F 80-gallon DHW, an above-roof NFPA 211 flue with fire-separated hopper, and 60 meter radon-sealed ground cooling.

<!-- cue: nitrogen -> highlight_nodes=["home_carbon_vault", "home_carbon_blocks"] -->
<!-- cue: 909 -> highlight_nodes=["home_thermal_room_partition"] -->
<!-- cue: flue -> {"highlight_nodes": ["home_pellet_burner", "home_hvac_cooling"], "glow_seams": 1.0} -->
