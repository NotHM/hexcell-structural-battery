// =============================================================================
// main.scad — HexCell Structural Battery OpenSCAD Customizer Entrypoint
// Open in OpenSCAD 2026+ (Manifold backend) or run ./build.sh to build all
// watertight STLs, 3MF, JSON telemetry, 3DCP toolpath, and 8-view QA renders.
// =============================================================================

/* [View & Presentation] */
// Select primary presentation mode
view_mode = "cutaway_wedge"; // [assembled, cutaway_half, cutaway_wedge, exploded_layers, print_progress, array_7tile, formwork_mold, demo_print_plate, curb_bms, lego_home_3level, basement_thermal_hvac, shipping_pallet, block_catalog_4types, block_plug_together, wall_outlet_closeup, basement_thermal_room, factory_line, universal_logistics, modular_rooms_exploded]

// Plug-Together Catalog joint explosion factor (0 = snapped together .. 1 = exploded)
plug_explode = 0.0; // [0.0:0.05:1.0]

// Show blind-mate 48V DC & 120V AC power bus connectors in block_plug_together mode
show_power_bus = true;

// Swap-out structural wall block slide distance on First Floor (mm, used in lego_home_3level)
swap_offset = 420.0; // [0.0:20.0:900.0]

// Rooftop wind turbine rotor angle (deg, used in lego_home_3level)
rotor_angle = 18.0; // [0.0:5.0:360.0]

// Electrochemical cell architecture preset
chemistry = "chalmers_nife"; // [chalmers_nife, mit_ec3, interdigitated_3dcp]

// Render authentic swept 3DCP ovoid mortar beads on perimeter wall
render_beads = true;

// Vertical stack explosion factor (used in exploded_layers or interactive inspection)
explode = 0.0; // [0.0:0.05:1.0]

// Progressive 3DCP layer completion fraction (used in print_progress)
print_z_frac = 0.62; // [0.05:0.02:1.0]

// Show dual concrete + continuous CF printhead in print_progress mode
show_nozzle = true;

// Lifted hot-swap tile index in array_7tile mode (-1 = none, 0 = center tile)
highlight_swap = 0; // [-1:1:6]

// Show exploded formwork mold + CF indexing jig in formwork_mold mode
mold_exploded = true;

// Show snap-in series/parallel busbar bridge clip on hero tile
show_bridge = true;

// Show top concrete wear cap (set false to inspect open active core / interdigitated comb)
show_wear_cap = true;

/* [Animation Support] */
// Enable $t-driven animation sweep (0..1) inside OpenSCAD Animate mode
use_animation_t = false;

// ---------- Imports (placed after Customizer variables) ----------
include <lib/params.scad>
use <lib/physics.scad>
use <hexcell.scad>
use <modules/interlock_busbar.scad>
use <modules/curb_bms_tile.scad>

// ---------- Emit Single-Source-of-Truth Physics Telemetry JSON ----------
hexcell_emit_metrics_json(
    preset      = chemistry,
    flat_w      = TILE_FLAT_TO_FLAT,
    tile_h      = TILE_HEIGHT,
    n_stacks    = N_CELL_STACKS,
    array_tiles = 1283
);

// ---------- Effective Animated Parameters ----------
eff_explode = use_animation_t ? (0.5 - 0.5 * cos($t * 360.0)) : explode;
eff_print_z = use_animation_t ? max(0.08, $t) : print_z_frac;

// ---------- Render Selected View Mode ----------
if (view_mode == "assembled") {
    hexcell_tile(
        chemistry     = chemistry,
        render_beads  = render_beads,
        cutaway       = "none",
        explode       = eff_explode,
        print_z_frac  = 1.0,
        show_nozzle   = false,
        show_bridge   = show_bridge,
        show_wear_cap = show_wear_cap
    );
} else if (view_mode == "cutaway_half") {
    hexcell_tile(
        chemistry     = chemistry,
        render_beads  = render_beads,
        cutaway       = "half",
        explode       = eff_explode,
        print_z_frac  = 1.0,
        show_nozzle   = false,
        show_bridge   = show_bridge,
        show_wear_cap = show_wear_cap
    );
} else if (view_mode == "cutaway_wedge") {
    hexcell_tile(
        chemistry     = chemistry,
        render_beads  = render_beads,
        cutaway       = "wedge_120",
        explode       = eff_explode,
        print_z_frac  = 1.0,
        show_nozzle   = false,
        show_bridge   = show_bridge,
        show_wear_cap = show_wear_cap
    );
} else if (view_mode == "exploded_layers") {
    hexcell_tile(
        chemistry    = chemistry,
        render_beads = render_beads,
        cutaway      = "none",
        explode      = (eff_explode > 0.01 ? eff_explode : 0.85),
        print_z_frac = 1.0,
        show_nozzle  = false,
        show_bridge  = show_bridge
    );
} else if (view_mode == "print_progress") {
    hexcell_tile(
        chemistry    = chemistry,
        render_beads = render_beads,
        cutaway      = "none",
        explode      = 0.0,
        print_z_frac = eff_print_z,
        show_nozzle  = show_nozzle,
        show_bridge  = false
    );
} else if (view_mode == "array_7tile") {
    hexcell_array(
        layout         = "flower_7",
        highlight_swap = highlight_swap,
        show_curb_bms  = true,
        show_bridges   = true,
        render_beads   = false,
        chemistry      = chemistry
    );
} else if (view_mode == "formwork_mold") {
    hexcell_formwork_kit(
        exploded     = mold_exploded,
        plate_layout = false
    );
} else if (view_mode == "demo_print_plate") {
    hexcell_demo_cutaway_plate(scale_f = 0.5);
} else if (view_mode == "curb_bms") {
    // Architectural closeup: Curbside 48V BMS docked to top mating hex tile + bridge clip
    curb_bms_tile_assembly();
    y_tile = -(CURB_DEPTH / 2.0 + TILE_JOINT_GAP + TILE_FLAT_TO_FLAT / 2.0);
    translate([0, y_tile, 0]) {
        hexcell_tile(
            chemistry    = chemistry,
            render_beads = render_beads,
            cutaway      = "none",
            explode      = 0.0,
            print_z_frac = 1.0,
            show_nozzle  = false,
            show_bridge  = false
        );
        tile_bridge_clip(flat_w = TILE_FLAT_TO_FLAT, face_idx = 1);
    }
} else if (view_mode == "lego_home_3level") {
    hexcell_lego_home_3level(
        swap_offset = use_animation_t ? (500.0 * (0.5 - 0.5 * cos($t * 360.0))) : swap_offset,
        rotor_angle = use_animation_t ? ($t * 720.0) : rotor_angle
    );
} else if (view_mode == "basement_thermal_hvac") {
    hexcell_basement_thermal_hvac();
} else if (view_mode == "shipping_pallet") {
    hexcell_shipping_pallet();
} else if (view_mode == "block_catalog_4types") {
    hexcell_block_catalog_4types();
} else if (view_mode == "block_plug_together") {
    hexcell_block_plug_together(
        plug_explode   = use_animation_t ? (0.5 - 0.5 * cos($t * 360.0)) : plug_explode,
        show_power_bus = show_power_bus
    );
} else if (view_mode == "wall_outlet_closeup") {
    hexcell_wall_outlet_closeup(show_plugs = show_power_bus);
} else if (view_mode == "basement_thermal_room") {
    hexcell_basement_thermal_room();
} else if (view_mode == "factory_line") {
    hexcell_factory_line();
} else if (view_mode == "universal_logistics") {
    hexcell_universal_logistics();
} else if (view_mode == "modular_rooms_exploded") {
    hexcell_modular_rooms_exploded(gap_mm = 1100.0);
} else {
    assert(false, str("Unknown view_mode: ", view_mode));
}
