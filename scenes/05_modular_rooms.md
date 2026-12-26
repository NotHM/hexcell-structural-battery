---
id: act5_modular_rooms
title: 'Build Modular Rooms: Basement, Ground Floor & Second Floor'
subtitle: Act 5 — Waterproofed Basement, Optional SKU B, Shored Swap & 4.0 kW PV
duration_hint_s: 42
default_mode: lego_home_3level
hotspots:
- id: detour_thermal_room
  label: R-110 Vault, 77 W Leak & 140 °F DHW
  anchor_node: home_carbon_vault
- id: detour_shark_phd_audit
  label: Shored Swap & NFPA 211 Safety Fixes
  anchor_node: home_swap_block
---

# Scene 05: Build Modular Rooms: Basement, Ground Floor & Second Floor

> Act 5 — Waterproofed Basement, Optional SKU B, Shored Swap & 4.0 kW PV
> Blockquote lines (`>`) and HTML comments (`<!-- ... -->`) are never spoken aloud.

## Beat `a5_b1` — @narrator

<!-- stage: {"camera": {"pos": [7.8, 2.2, 9.2], "target": [0.0, -0.6, 0.0], "fov": 37}, "scene_state": {"mode": "lego_home_3level", "room_build_stage": 1, "home_level_basement": true, "home_level_first": false, "home_level_second": false, "explode": 0.0, "cutaway": 0.35, "print_progress": 1.0, "chemistry": "chalmers_nife", "highlight_nodes": ["home_level_underground", "home_earth_cutaway"], "glow_seams": 0.75, "ion_flow": 0.5, "hotswap_lift": 0.0}} -->

Start with a waterproofed monolithic Basement shell and anti-flotation heel built for full groundwater head.

<!-- cue: Basement -> {"highlight_nodes": ["home_level_underground", "home_earth_cutaway"], "glow_seams": 0.9} -->
<!-- cue: anti-flotation -> cutaway=0.5 -->

## Beat `a5_b2` — @narrator

<!-- stage: {"camera": {"pos": [5.0, -0.55, 5.7], "target": [0.0, -1.3, 0.2], "fov": 36}, "scene_state": {"mode": "basement_thermal_hvac", "room_build_stage": 1, "home_level_basement": true, "home_level_first": false, "home_level_second": false, "explode": 0.0, "cutaway": 0.85, "print_progress": 1.0, "chemistry": "chalmers_nife", "season_mode": "summer_cool", "dhw_demand_active": true, "thermal_room_xray": true, "pellet_burner_active": true, "diverter_mode": "cool_floor_blocks", "highlight_nodes": ["home_carbon_vault", "home_carbon_blocks", "home_thermal_room_partition", "home_water_heater", "home_pellet_burner", "home_hvac_cooling"], "glow_seams": 0.95, "ion_flow": 0.9, "hotswap_lift": 0.0}} -->

Optional SKU B: N₂-inerted carbon canister, external HX, R-110 vault at 909 watts, R-42 room leaking 77 watts, 140 °F DHW, above-roof flue, and 60 m cooling.

<!-- cue: canister -> highlight_nodes=["home_carbon_vault", "home_carbon_blocks"] -->
<!-- cue: DHW -> {"dhw_demand_active": true, "highlight_nodes": ["home_water_heater", "home_thermal_dampers"]} -->
<!-- cue: cooling -> highlight_nodes=["home_hvac_cooling", "home_pellet_burner"] -->

## Beat `a5_b3` — @narrator

<!-- stage: {"camera": {"pos": [6.4, 2.1, 7.6], "target": [1.0, 1.2, 0.5], "fov": 35}, "scene_state": {"mode": "lego_home_3level", "room_build_stage": 2, "home_level_basement": true, "home_level_first": true, "home_level_second": false, "explode": 0.0, "cutaway": 0.15, "print_progress": 1.0, "chemistry": "chalmers_nife", "show_outlet_power": true, "highlight_nodes": ["home_level_ground", "home_outlet_blocks", "home_swap_block"], "glow_seams": 0.95, "ion_flow": 0.85, "hotswap_lift": 0.0, "home_swap_offset": 0.0}} -->

Ground Floor: Type 4 Double Door, Built-In Outlets, and shored 75×75 mm pockets for zero-load swaps or 11 kg cartridges.

<!-- cue: Ground -> highlight_nodes=["home_level_ground", "home_outlet_blocks"] -->
<!-- cue: shored -> {"hotswap_lift": 1.0, "home_swap_offset": 1.0, "highlight_nodes": ["home_swap_block"]} -->
<!-- cue: cartridges -> {"hotswap_lift": 0.0, "home_swap_offset": 0.0, "glow_seams": 1.0} -->

## Beat `a5_b4` — @narrator

<!-- stage: {"camera": {"pos": [9.2, 5.2, 10.6], "target": [0.0, 2.8, 0.0], "fov": 36}, "scene_state": {"mode": "lego_home_3level", "room_build_stage": 3, "home_level_basement": true, "home_level_first": true, "home_level_second": true, "explode": 0.0, "cutaway": 0.2, "print_progress": 1.0, "chemistry": "chalmers_nife", "show_outlet_power": true, "highlight_nodes": ["home_level_upper", "home_solar_array"], "glow_seams": 1.0, "ion_flow": 1.0, "hotswap_lift": 0.0, "home_swap_offset": 0.0}} -->

Top it with the Second Floor, Type 3 KD Single Door, and an honest 4.0 kW rooftop solar PV array.

<!-- cue: Second -> highlight_nodes=["home_level_upper"] -->
<!-- cue: solar -> {"highlight_nodes": ["home_solar_array"], "glow_seams": 1.0} -->
