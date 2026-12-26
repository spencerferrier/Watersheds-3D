# Fish Creek through time

A 3D model of Fish Creek (HUC-10 0410000304), built from public map data. Created by Spencer Ferrier.

**Status:** review build. It covers one finished stretch, river mile 2.4 to the mouth at Edgerton, Ohio, in the present day.
The full creek, the seven eras, the ten stops, the overview layers and the compare view come after the look is approved.

## Run it

    cd web
    npm install
    npm run dev                       # or: npm run build && npm run preview
    node test/controls.cjs            # checks the controls, with the preview running (needs Playwright)

## Rebuild the map data

    python3 -m venv .venv && .venv/bin/pip install -r gis/requirements.txt
    ./gis/build.sh

Everything uses NAD83 / UTM zone 16N (EPSG:26916), in metres. `gis/area.json` holds the area and the stretch.
`gis/SOURCES.json` records the source, date, resolution and license of each layer.

## What is mapped and what is modeled

Mapped: ground heights, creek channel and water level, riffle places, tree positions, heights and crown widths,
building footprints and heights, roads, bridges, wetlands, soils, crops (2025), imagery and land cover.

Modeled: the creek bed under the water, the kind of each tree, small plants,
and the walls, windows and colors of buildings.

## Known limits

- Frame rate has to be measured on a real device: Settings, Measure frame rate. `node test/cost.cjs` reports the work per frame.
- The USGS NAIP server is slow. `gis/scripts/35_naip.py` keeps finished tiles, so it can be run again until all are in.
- Only the stretch near Edgerton has close-up data. The rest of the basin is shown at 8 m and 32 m.

## Folders

- `reference/` the earlier version of the tour, unchanged
- `gis/` download and processing scripts
- `web/` the app (Vite, TypeScript, Three.js)
