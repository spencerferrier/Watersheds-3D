# Fish Creek through time

A 3D model of the Fish Creek watershed (HUC-10 0410000304) in Steuben and DeKalb Counties, Indiana, and Williams County, Ohio.
It covers the creek from source to mouth, in seven eras. Created by Spencer Ferrier.

- **Overview:** the whole watershed, with map layers to switch on and off
- **Travel:** by canoe, as a bird, or in free flight, with river miles counted up from the mouth
- **Time:** the ice age, about 1820, 1880, 1993, today, and two scenarios for 2075
- **Stops:** ten places, each with water, life, people and what to look for
- **Compare:** two eras side by side at the same place

## Run it

You need Node 20 or later.

    cd web
    npm install
    npm run dev          # while you work
    npm run build        # writes web/dist, which any web server can host
    npm run preview      # serves web/dist at http://localhost:4173

Checks, with the preview running (they need Playwright):

    node test/controls.cjs    # controls, eras, compare, text rules, phone layout, camera clearance along the whole creek
    node test/cost.cjs        # work per frame at each quality level
    node test/steady.cjs      # plants and trees keep their shape while the viewer moves, at each quality level

Frame rate depends on the device. In the app, open Settings and tap **Measure frame rate**.

**Keys:** 1 to 4 choose the view, comma and period change the era, C compares, Space plays or pauses. In free flight, W A S D move, E and Q go up and down.

## Rebuild the map data

You need Python 3.11 or later and an internet connection.

    python3 -m venv .venv
    .venv/bin/pip install -r gis/requirements.txt
    ./gis/build.sh

Downloads stay in `gis/raw` and working files in `gis/work`. Neither is in git. The finished data is in `web/public/data`, so the app runs without a rebuild.
Everything uses NAD83 / UTM zone 16N (EPSG:26916), in metres.

## Data sources

`gis/SOURCES.json` records the exact address, date, resolution and license of each layer. The app lists them under Settings.

| Layer | Source | Date | Resolution |
| --- | --- | --- | --- |
| Elevation near the creek | USGS 3DEP lidar | 2017 (Indiana), 2019 (Ohio) | 1 m |
| Elevation elsewhere | USGS 3DEP | current edition | about 10 m |
| Tree and building heights | USGS 3DEP lidar points | 2017, 2019 | 1 m |
| Streams, lakes | USGS 3DHP and NHD | current service | 1:24,000 or better |
| Watershed boundary | USGS WBD | current service | 1:24,000 |
| Land cover | Annual NLCD | 1993, 2025 | 30 m |
| Crops | USDA Cropland Data Layer | 2025 | 30 m |
| Imagery near the creek | USDA NAIP | 2022 (Indiana), 2023 (Ohio) | used at 0.6 m |
| Imagery elsewhere | USGS National Map imagery, mostly NAIP | 2017 to 2021 | about 1.8 m |
| Wetlands | USFWS National Wetlands Inventory | current service | 1:24,000 or better |
| Soils | USDA SSURGO | 2026 | 1:12,000 to 1:15,840 |
| Streamflow | USGS gages | 1969 to present, by site | daily |
| Roads, bridges, some buildings | OpenStreetMap (ODbL) | live extract | vector |
| More buildings | Microsoft building footprints (ODbL) | 2026 | vector |

The stops, eras and river miles come from `reference/case-fish-creek.json`, unchanged except for the edits listed in `gis/scripts/85_app.py`.

## Mapped, modeled, reconstructed

- **Mapped:** ground height, channel and water level, land cover in 1993 and today, crops, wetlands, soils, roads, building footprints, and tree positions and heights today.
- **Modeled:** the creek bed under the water, riffles, the kind of each tree, small plants, and the walls and colors of buildings.
- **Reconstructed:** the ice age, about 1820 and 1880. The shares of each land cover come from the case file. Exact places are estimated from soils and the survey grid.
- **Scenarios:** the two 2075 views change today's map only where the case file does. They are not forecasts.

`docs/lab-appendix.md` labels each statement as Fact, Inference or Open. Keep those labels out of the app.

## Known limits

- The creek follows today's course, on today's ground, in every era. Lakes keep today's shapes too, except Hamilton Lake in the ice age and 1820. It was raised by a dam in 1837, so those eras use its shape on the survey plats of 1831 (`reference/hamilton-lake-1831.geojson`). The surveyors sketched most of the shore, so the shape is approximate, and the plants on the low ground around it are estimated. Ball Lake was lowered about four feet by a ditch in 1890 (1955 county history). The maps of 1831 and 1880 draw it at about 95 and 92 acres, against 89 today, so its shape is left as it is.
- The roads and buildings shown in 1993 and 2075 are today's. Farmsteads in 1880 are typical, not mapped.
- Aerial imagery is used only in Today.
- Close-up data covers a strip about 250 m each side of the creek, wider at Edgerton. Land beyond it is drawn at 8 m and 32 m, with trees placed from land cover and no single buildings.
- Published river miles are known at the source, miles 31.3, 14.3 and 5.6, and the mouth. Miles between them are interpolated.
- Above about mile 31 the creek is too narrow to paddle, so the canoe view becomes a walk along the channel.
- In a few fields the crop map is blank, so the crop is estimated.
- Lakes cover slightly more of the past eras here than in the case file (about 1.9% against 1.3%).
- The USGS NAIP server is slow. `35_naip.py` keeps finished tiles and can be run again. Until a tile is in, that place shows the coarser National Map imagery.

## Add another watershed

1. Copy the project. Write a case file with the stops, eras and coarse land cover for the new place. `reference/README.md` gives the format.
2. Edit `gis/area.json`: name, HUC-10 number, the creek's name on USGS maps, basin bounds, root square, scene origin, lidar survey names, the corner of the case file's grid, and the river mile table.
3. Empty `gis/raw`, `gis/work` and `web/public/data`.
4. Change what is written for Fish Creek in the scripts:
   - `common.py`: the projected coordinate system, if the place is outside UTM zone 16N
   - `60_gages.py`: the USGS gage numbers
   - `75_eras.py`: the state line used for the 1880 section grid, and the rules for each past era
   - `80_pack.py`: `SPILL`, the place where the 1993 diesel entered
   - `85_app.py`: `EDITS`, the changes to stop text
5. Check the trees and plants for each era in `web/src/worker.ts` and `web/src/trees.ts`. They suit northern Indiana and Ohio.
6. Change the title and descriptions in `web/index.html` and the notes in `web/src/ui.ts`.
7. Run `./gis/build.sh`, then the two checks.

The scripts have been run for Fish Creek only, so expect to adjust them for a new place.

## Folders

- `reference/` the earlier version of the tour, unchanged
- `gis/` download and processing scripts
- `web/` the app (Vite, TypeScript, Three.js)
- `docs/` the lab appendix
