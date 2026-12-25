// =============================================================================
// export_parts.scad — Dedicated Headless Per-Material STL & Assembly Exporter
// Usage:
//   openscad --backend=Manifold --export-format=binstl \
//            -D 'part_id="tile_cf_anode"' -o exports/parts/tile_cf_anode.stl export_parts.scad
// =============================================================================

part_id = "tile_base_concrete";

include <lib/params.scad>
use <lib/physics.scad>
use <hexcell.scad>
use <modules/tile_shell.scad>
use <modules/electrode_stack.scad>
use <modules/interlock_busbar.scad>
use <modules/curb_bms_tile.scad>
use <modules/formwork_mold.scad>
use <modules/printer_gantry_prop.scad>
use <modules/lego_home_3level.scad>
use <modules/shipping_pallet.scad>
use <modules/block_catalog.scad>
use <modules/factory_line.scad>
use <modules/universal_logistics.scad>

// ---- 19 Canonical Per-Material Parts (exports/parts/*.stl) ----
if (part_id == "tile_base_concrete") {
    tile_base_concrete();
} else if (part_id == "tile_walls_concrete_beads") {
    tile_walls_concrete(render_beads = true);
} else if (part_id == "tile_walls_concrete_smooth") {
    tile_walls_concrete(render_beads = false);
} else if (part_id == "tile_wear_cap") {
    tile_wear_cap();
} else if (part_id == "tile_electrolyte_core") {
    tile_electrolyte_core(chemistry = "chalmers_nife");
} else if (part_id == "tile_isolation_rings") {
    tile_isolation_rings();
} else if (part_id == "tile_cf_anode") {
    tile_cf_anode();
} else if (part_id == "tile_cf_cathode") {
    tile_cf_cathode();
} else if (part_id == "tile_cf_anode_interdig") {
    tile_cf_anode_interdig();
} else if (part_id == "tile_cf_cathode_interdig") {
    tile_cf_cathode_interdig();
} else if (part_id == "tile_epdm_gasket") {
    tile_epdm_gasket();
} else if (part_id == "tile_busbar_pos") {
    tile_busbar_pos();
} else if (part_id == "tile_busbar_neg") {
    tile_busbar_neg();
} else if (part_id == "tile_bridge_clip") {
    tile_bridge_clip(face_idx = 0);
} else if (part_id == "curb_bms_housing") {
    curb_bms_housing();
} else if (part_id == "curb_bms_electronics") {
    curb_bms_electronics();
} else if (part_id == "printer_nozzle_head") {
    printer_nozzle_head();
} else if (part_id == "formwork_mold_shell") {
    formwork_mold_shell(exploded = false);
} else if (part_id == "formwork_mold_jig") {
    formwork_mold_jig(exploded = false);

// ---- 15 NEW LEGO Home, Plumber Diverter & Shipping Pallet Per-Material STLs ----
} else if (part_id == "tile_airflow_diverter") {
    tile_airflow_diverter();
} else if (part_id == "home_earth_cutaway") {
    home_earth_cutaway();
} else if (part_id == "home_level_underground") {
    home_level_underground();
} else if (part_id == "home_level_ground") {
    home_level_ground();
} else if (part_id == "home_level_upper") {
    home_level_upper();
} else if (part_id == "home_swap_block") {
    home_swap_block(swap_offset = 0.0);
} else if (part_id == "home_carbon_vault") {
    home_carbon_vault();
} else if (part_id == "home_carbon_blocks") {
    home_carbon_blocks();
} else if (part_id == "home_pellet_burner") {
    home_pellet_burner();
} else if (part_id == "home_hvac_hot_air") {
    home_hvac_hot_air();
} else if (part_id == "home_hvac_cooling") {
    home_hvac_cooling();
} else if (part_id == "home_solar_array") {
    home_solar_array();
} else if (part_id == "home_wind_mast") {
    home_wind_mast();
} else if (part_id == "home_wind_rotor") {
    // Exported strictly centered around local hub pivot [0,0,0] for smooth rotation!
    home_wind_rotor(rotor_angle = 0.0);
} else if (part_id == "shipping_pallet_stack") {
    shipping_pallet_stack();

// ---- 10 NEW V3 Block Catalog & Insulated Basement Thermal Room Per-Material STLs ----
} else if (part_id == "block_type1_floor_roof") {
    block_type1_floor_roof(role = "floor", render_beads = true, show_plugs = false);
} else if (part_id == "block_type2_wall") {
    block_type2_wall(with_outlet = false, show_plugs = false);
} else if (part_id == "block_type2_wall_outlet") {
    block_type2_wall_outlet(show_plugs = false);
} else if (part_id == "block_type3_door_single") {
    block_type3_door_single(show_bridge_bus = false);
} else if (part_id == "block_type4_door_double") {
    block_type4_door_double(show_bridge_bus = false);
} else if (part_id == "block_plug_connectors") {
    block_plug_connectors();
} else if (part_id == "home_thermal_room_partition") {
    home_thermal_room_partition();
} else if (part_id == "home_water_heater") {
    home_water_heater();
} else if (part_id == "home_thermal_dampers") {
    home_thermal_dampers();
} else if (part_id == "home_outlet_blocks") {
    home_outlet_blocks();

// ---- 6 NEW V4 Factory Mass-Mfg, Intermodal Logistics & Type 1B Cassette STLs ----
} else if (part_id == "block_type1b_cassette") {
    block_type1b_cassette();
} else if (part_id == "factory_press_station") {
    factory_press_station();
} else if (part_id == "factory_charge_rack") {
    factory_charge_rack();
} else if (part_id == "logistics_rail_car") {
    logistics_rail_car();
} else if (part_id == "logistics_semi_flatbed") {
    logistics_semi_flatbed();
} else if (part_id == "logistics_pickup_truck") {
    logistics_pickup_truck();

// ---- 10 Canonical Assembly & Print-Plate Exports (exports/assemblies/*) ----
} else if (part_id == "hex_tile_assembled") {
    hexcell_emit_metrics_json();
    hexcell_tile(chemistry = "chalmers_nife", render_beads = true, cutaway = "none", show_bridge = false);
} else if (part_id == "hex_tile_cutaway_wedge") {
    hexcell_tile(chemistry = "chalmers_nife", render_beads = true, cutaway = "wedge_120", show_bridge = true);
} else if (part_id == "hex_array_7tile") {
    hexcell_array(layout = "flower_7", highlight_swap = -1, show_curb_bms = true, show_bridges = true, render_beads = false);
} else if (part_id == "formwork_mold_plate") {
    formwork_mold_plate();
} else if (part_id == "demo_cutaway_plate") {
    hexcell_demo_cutaway_plate(scale_f = 0.5);
} else if (part_id == "lego_home_3level_assembled") {
    lego_home_3level_assembled(swap_offset = 0.0, rotor_angle = 18.0);
} else if (part_id == "shipping_pallet_assembled") {
    shipping_pallet_assembled();
} else if (part_id == "block_catalog_plug_assembled") {
    block_catalog_plug_assembly(plug_explode = 0.0, show_power_bus = true);
} else if (part_id == "factory_line_assembled") {
    factory_line_assembled();
} else if (part_id == "universal_logistics_assembled") {
    universal_logistics_assembled();
} else {
    assert(false, str("Unknown part_id: ", part_id));
}
