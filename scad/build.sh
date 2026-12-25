#!/usr/bin/env bash
set -euo pipefail

# Locate OpenSCAD 2026+ CLI binary (prefer Homebrew binary, fallback to App bundle / PATH)
if [[ -x "/opt/homebrew/bin/openscad" ]]; then
    OPENSCAD="/opt/homebrew/bin/openscad"
elif [[ -x "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD" ]]; then
    OPENSCAD="/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"
elif command -v openscad >/dev/null 2>&1; then
    OPENSCAD="$(command -v openscad)"
else
    echo "ERROR: OpenSCAD CLI not found." >&2
    exit 1
fi

UV_BIN="${UV_BIN:-/Users/h/.local/bin/uv}"
if [[ ! -x "$UV_BIN" ]]; then
    UV_BIN="$(command -v uv)"
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$SCRIPT_DIR"

mkdir -p exports/parts exports/assemblies renders "$PROJECT_ROOT/config"

echo "=================================================================="
echo "  HexCell-SCAD Build Pipeline"
echo "  OpenSCAD : $OPENSCAD ($("$OPENSCAD" --version 2>&1))"
echo "  uv       : $UV_BIN ($("$UV_BIN" --version 2>&1))"
echo "=================================================================="

export_part_stl() {
    local part="$1"
    echo "-> Exporting exports/parts/${part}.stl ..."
    "$OPENSCAD" --backend=Manifold --export-format=binstl \
        -D "part_id=\"${part}\"" \
        -o "exports/parts/${part}.stl" export_parts.scad
}

export_assembly_stl() {
    local name="$1"
    local log_file="${2:-}"
    echo "-> Exporting exports/assemblies/${name}.stl ..."
    if [[ -n "$log_file" ]]; then
        "$OPENSCAD" --backend=Manifold --export-format=binstl \
            -D "part_id=\"${name}\"" \
            -o "exports/assemblies/${name}.stl" export_parts.scad 2>&1 | tee "$log_file"
    else
        "$OPENSCAD" --backend=Manifold --export-format=binstl \
            -D "part_id=\"${name}\"" \
            -o "exports/assemblies/${name}.stl" export_parts.scad
    fi
}

render_png() {
    local name="$1"
    local cam="$2"
    shift 2
    echo "-> Rendering renders/${name}.png ..."
    "$OPENSCAD" --backend=Manifold --colorscheme=ClearSky --csglimit=250000 \
        --imgsize=1400,1050 --camera="$cam" --projection=p \
        -o "renders/${name}.png" "$@" main.scad
}

render_png_exact() {
    local name="$1"
    local cam="$2"
    shift 2
    echo "-> Rendering (Manifold exact CSG) renders/${name}.png ..."
    "$OPENSCAD" --backend=Manifold --render --colorscheme=ClearSky --csglimit=250000 \
        --imgsize=1400,1050 --camera="$cam" --projection=p \
        -o "renders/${name}.png" "$@" main.scad
}

# ---- 1. Export All 44 Watertight Per-Material Binary STLs ----
PARTS=(
    tile_base_concrete
    tile_walls_concrete_beads
    tile_walls_concrete_smooth
    tile_wear_cap
    tile_electrolyte_core
    tile_isolation_rings
    tile_cf_anode
    tile_cf_cathode
    tile_cf_anode_interdig
    tile_cf_cathode_interdig
    tile_epdm_gasket
    tile_busbar_pos
    tile_busbar_neg
    tile_bridge_clip
    tile_airflow_diverter
    curb_bms_housing
    curb_bms_electronics
    printer_nozzle_head
    formwork_mold_shell
    formwork_mold_jig
    home_earth_cutaway
    home_level_underground
    home_level_ground
    home_level_upper
    home_swap_block
    home_carbon_vault
    home_carbon_blocks
    home_pellet_burner
    home_hvac_hot_air
    home_hvac_cooling
    home_solar_array
    home_wind_mast
    home_wind_rotor
    shipping_pallet_stack
    block_type1_floor_roof
    block_type2_wall
    block_type2_wall_outlet
    block_type3_door_single
    block_type4_door_double
    block_plug_connectors
    home_thermal_room_partition
    home_water_heater
    home_thermal_dampers
    home_outlet_blocks
    block_type1b_cassette
    factory_press_station
    factory_charge_rack
    logistics_rail_car
    logistics_semi_flatbed
    logistics_pickup_truck
)

for part in "${PARTS[@]}"; do
    export_part_stl "$part"
done

# ---- 2. Export All 9 Canonical Assemblies & Printable Plates ----
METRICS_LOG="$(mktemp)"
trap 'rm -f "$METRICS_LOG"' EXIT

export_assembly_stl "hex_tile_assembled"        "$METRICS_LOG"
export_assembly_stl "hex_tile_cutaway_wedge"
export_assembly_stl "hex_array_7tile"
export_assembly_stl "formwork_mold_plate"
export_assembly_stl "demo_cutaway_plate"
export_assembly_stl "lego_home_3level_assembled"
export_assembly_stl "shipping_pallet_assembled"
export_assembly_stl "block_catalog_plug_assembled"
export_assembly_stl "factory_line_assembled"
export_assembly_stl "universal_logistics_assembled"

echo "-> Exporting exports/assemblies/hex_tile_cutaway.3mf ..."
"$OPENSCAD" --backend=Manifold \
    -D 'view_mode="cutaway_wedge"' -D 'render_beads=true' -D 'show_bridge=true' \
    -o "exports/assemblies/hex_tile_cutaway.3mf" main.scad

# ---- 3. Capture Single-Source-of-Truth Physics JSON -> config/tile_metrics.json ----
echo "-> Extracting config/tile_metrics.json from OpenSCAD HEXCELL_METRICS_JSON ..."
"$UV_BIN" run --python 3.12 python - "$METRICS_LOG" "$PROJECT_ROOT/config/tile_metrics.json" <<'PY'
import json, re, sys
from pathlib import Path

log_text = Path(sys.argv[1]).read_text(encoding="utf-8")
m = re.search(r'HEXCELL_METRICS_JSON:(\{.*\})', log_text)
if not m:
    raise SystemExit("ERROR: HEXCELL_METRICS_JSON line not found in OpenSCAD output!")
raw = m.group(1)
# Strip trailing OpenSCAD echo closing quote if present
if raw.endswith('"'):
    raw = raw[:-1]
data = json.loads(raw)
out = Path(sys.argv[2])
out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print(f"Wrote {out} (tile_volume_l={data['tile_volume_l']} L, mass={data['tile_mass_kg']} kg)")
PY

# ---- 4. Generate Deterministic 3DCP Toolpath JSON -> config/toolpath_3dcp.json ----
echo "-> Generating config/toolpath_3dcp.json ..."
"$UV_BIN" run --python 3.12 scripts/export_toolpath.py

# ---- 5. Render 14 Verification PNG Views ----
# Camera format: eye_x,eye_y,eye_z,center_x,center_y,center_z
render_png "01_hero_assembled"      "430,-500,320,0,0,28" \
    -D 'view_mode="assembled"' -D 'render_beads=true' -D 'show_bridge=true'

render_png_exact "02_cutaway_wedge" "375,-465,275,0,0,28" \
    -D 'view_mode="cutaway_wedge"' -D 'render_beads=true' -D 'show_bridge=true'

render_png "03_exploded_layers"     "510,-620,360,0,0,105" \
    -D 'view_mode="exploded_layers"' -D 'render_beads=true' -D 'explode=0.88' -D 'show_bridge=true'

render_png "04_interdigitated_core" "260,-340,410,0,0,26" \
    -D 'view_mode="assembled"' -D 'chemistry="interdigitated_3dcp"' -D 'show_wear_cap=false' -D 'render_beads=true' -D 'show_bridge=false'

render_png_exact "05_3dcp_print_midway" "450,-630,420,-35,0,105" \
    -D 'view_mode="print_progress"' -D 'print_z_frac=0.56' -D 'render_beads=true' -D 'show_nozzle=true'

render_png "06_array_7tile_hotswap" "1020,-1280,900,0,90,42" \
    -D 'view_mode="array_7tile"' -D 'highlight_swap=0'

render_png "07_curb_bms_closeup"    "420,-490,320,0,-55,46" \
    -D 'view_mode="curb_bms"' -D 'render_beads=true'

render_png "08_fdm_formwork_kit"    "540,-640,415,0,0,58" \
    -D 'view_mode="formwork_mold"' -D 'mold_exploded=true'

render_png "09_lego_home_3level_cutaway" "15200,-20400,8800,-100,200,2450" \
    -D 'view_mode="lego_home_3level"' -D 'swap_offset=560' -D 'rotor_angle=18'

render_png "10_basement_carbon_thermal_hvac" "5200,-9600,3200,-550,200,-1250" \
    -D 'view_mode="basement_thermal_hvac"'

render_png "11_pickup_pallet_logistics" "1650,-1950,1280,0,0,340" \
    -D 'view_mode="shipping_pallet"'

render_png "12_four_block_types_catalog" "-200,-13800,4100,-100,0,1150" \
    -D 'view_mode="block_catalog_4types"'

render_png "13_plug_together_outlet_assembly" "-2100,-10800,3750,0,0,1320" \
    -D 'view_mode="block_plug_together"' -D 'plug_explode=0.55' -D 'show_power_bus=true'

render_png "14_basement_insulated_thermal_room" "3200,-8800,2600,0,150,-1220" \
    -D 'view_mode="basement_thermal_room"'

render_png "15_factory_mass_mfg_charge" "8200,-20500,7200,800,0,1800" \
    -D 'view_mode="factory_line"'

render_png "16_universal_logistics_rail_semi_pickup" "15000,-28500,11500,0,600,1600" \
    -D 'view_mode="universal_logistics"'

render_png "17_modular_rooms_exploded" "18500,-27500,11800,0,200,2600" \
    -D 'view_mode="modular_rooms_exploded"'

# ---- 6. Quick STL Watertight / Signed-Volume Summary ----
echo "-> Checking exported binary STL triangle counts, bounds & signed volumes..."
"$UV_BIN" run --python 3.12 python - <<'PY'
import glob, os, struct

def inspect_stl(path: str):
    with open(path, "rb") as f:
        f.read(80)
        (n_tri,) = struct.unpack("<I", f.read(4))
        vol = 0.0
        xmin = ymin = zmin = float("inf")
        xmax = ymax = zmax = float("-inf")
        for _ in range(n_tri):
            data = struct.unpack("<12fH", f.read(50))
            v0, v1, v2 = data[3:6], data[6:9], data[9:12]
            for v in (v0, v1, v2):
                if v[0] < xmin: xmin = v[0]
                if v[0] > xmax: xmax = v[0]
                if v[1] < ymin: ymin = v[1]
                if v[1] > ymax: ymax = v[1]
                if v[2] < zmin: zmin = v[2]
                if v[2] > zmax: zmax = v[2]
            cx = v1[1]*v2[2] - v1[2]*v2[1]
            cy = v1[2]*v2[0] - v1[0]*v2[2]
            cz = v1[0]*v2[1] - v1[1]*v2[0]
            vol += (v0[0]*cx + v0[1]*cy + v0[2]*cz) / 6.0
    size_kb = os.path.getsize(path) / 1024.0
    dx, dy, dz = xmax - xmin, ymax - ymin, zmax - zmin
    print(f"  {os.path.relpath(path):44s} {n_tri:7d} tris | {size_kb:7.1f} KB | vol={vol/1e6:7.4f} L | bbox=({dx:5.1f}x{dy:5.1f}x{dz:5.1f}) z=[{zmin:5.1f},{zmax:5.1f}]")

for path in sorted(glob.glob("exports/parts/*.stl")) + sorted(glob.glob("exports/assemblies/*.stl")):
    inspect_stl(path)
PY

if [[ -f "scripts/verify_scad.py" ]]; then
    echo "-> Running independent verifier scripts/verify_scad.py ..."
    "$UV_BIN" run --python 3.12 --with numpy --with trimesh --with scipy scripts/verify_scad.py
fi

echo "Done! All 50 parts, 10 assemblies, 17 renders, and V4 JSON configs built cleanly."
