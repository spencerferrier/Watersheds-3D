#!/usr/bin/env bash
# Download, clip and process every layer, then write the app's data. Downloads are kept in gis/raw, so a second run is quick.
set -euo pipefail
cd "$(dirname "$0")/scripts"; PY="${PYTHON:-../../.venv/bin/python}"
"$PY" 20_water.py
"$PY" 10_elevation.py & "$PY" 15_pointcloud.py & "$PY" 30_imagery.py & "$PY" 40_landcover.py & "$PY" 60_gages.py & "$PY" 25_wetlands.py & "$PY" 28_soils.py & "$PY" 45_crops.py & "$PY" 35_naip.py 60 & "$PY" 50_roads_buildings.py &
for j in $(jobs -p); do wait "$j"; done
"$PY" 31_imagery_basin.py; "$PY" 55_buildings.py
"$PY" 70_surfaces.py; "$PY" 80_tiles.py; "$PY" 85_canoe_line.py; "$PY" 82_naip_tiles.py || true; "$PY" 90_textures.py; "$PY" 65_gage_miles.py
