#!/usr/bin/env bash
# Download, clip and process every layer, then write the app's data. Downloads are kept in gis/raw, so a second run is quick.
set -euo pipefail
cd "$(dirname "$0")/scripts"; PY="${PYTHON:-../../.venv/bin/python}"
together() { local j=(); for s in "$@"; do $PY $s & j+=($!); done; for p in "${j[@]}"; do wait "$p"; done; }
$PY 20_water.py                                                        # boundary, streams, river miles, the list of detail tiles
together 10_elevation.py 40_landcover.py 45_crops.py 60_gages.py
together 25_wetlands.py 28_soils.py 30_imagery.py 50_roads_buildings.py
for n in $($PY -c "from common import AREA; print(*AREA['lidar_points'])"); do $PY 15_pointcloud.py "$n"; done   # the longest step: lidar points for tree and building heights
$PY 35_naip.py 170 || echo "Some NAIP tiles are missing. Run 35_naip.py again, then 82_imagery.py and 85_app.py."
$PY 55_buildings.py; $PY 60_channel.py; $PY 65_gage_miles.py; $PY 75_eras.py
$PY 70_blocks.py                                                       # ground, water, crops, trees and buildings for each block
$PY 80_pack.py packs; $PY 80_pack.py wide; $PY 82_imagery.py; $PY 90_textures.py; $PY 85_app.py
