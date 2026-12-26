# Watersheds 3D

3D models of real watersheds, built from public map data. Created by Spencer Ferrier.

| Watershed | Folder |
| --- | --- |
| Fish Creek, Indiana and Ohio, in seven eras from the ice age to 2075 | [`fish-creek/`](fish-creek/) |

Each folder has its own README with setup, data sources and known limits.

## Web page

`.github/workflows/pages.yml` builds the app and puts it on GitHub Pages after every push to `main`.
It needs one setting: **Settings, Pages, Source: GitHub Actions**. The page is then at
<https://spencerferrier.github.io/Watersheds-3D/>.

## Licenses

The code is under the MIT License (see `LICENSE`). The map data keeps its own terms:

- Roads, bridges and buildings come from OpenStreetMap (© OpenStreetMap contributors) and Microsoft building footprints. That data is under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/).
- Elevation, streams, land cover, imagery, wetlands, soils, crops and streamflow come from U.S. Government sources in the public domain.
- `fish-creek/gis/SOURCES.json` lists every source with its date, resolution and license.
