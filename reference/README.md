# Creek tour viewer

`index.html` (viewer) + `three.min.js` (three 0.160.0, from npm) + one case file. To load a real watershed, write a new `case-<name>.json`, change `CASE` near the top of the script, and update the `claude:search` text. Republish to the same artifact.

Case file (lengths in km, heights in metres, x runs right, y runs down the map):
- `name`, `sample` (false for a real place), `note` (line under the title), `refEra` (index of the era that station distances use)
- `terrain`: `nx`,`ny`,`widthKm`,`heightKm`,`exaggeration`,`contourM`; `heights` = row-major DEM; `drain` = per cell, creek km x 10 where its runoff joins the main creek, or -1 outside the watershed (compute from flow directions)
- `classes`: letter -> name, colour. The viewer places trees for F, W, P, C, U, T and houses on U
- `paths`: name -> [[x,y],...] source to mouth. Every path needs the SAME number of points, matched by position (about 400)
- `tributaries`: list of polylines ending at the creek
- `structures`: `type` dam or bridge, `km`, `riseM` (dams with a pond), `eras` = 0/1 per era
- `eras`: `short`,`label`,`title`,`evidence`,`flow` (width factor),`path`,`cover` (one class letter per cell)
- `stations`: `name`,`km`,`water`,`life`,`people`,`look`,`eras` (one sentence per era)

`tools/make-sample-case.mjs` builds the invented sample and shows the format. In published pages only the files next to index.html load, so include the case file in the publish.

## Optional fields (used by case-fish-creek.json)
- `credit`, `fine` (extra footnote text), `yaw` (starting turn of the overview), `terrain.contourText`
- `lengthKm`: true creek length, used to scale the drawn path; `riverMiles`: `[[km from source, river mile], ...]`, shown as "River mile N" counting up from the mouth
- `lines`: roads, `{name,color,width,eras,pts}`; `places`: `{name,x,y,water?}` labels in the overview
- structure type `plume`: a dark ribbon from `km` to the mouth in the eras marked 1
- classes S (wet woods), R (roads and yards) and L (lakes) also have tree and house rules

Fish Creek's case file is built by `/mnt/project-files/fish-creek/tools/case.py` (stop text in `stops.py`). Those scripts read scratch files in /tmp/fc that are not kept; net.py, rm.py, geo.py and cover.py rebuild them from `/mnt/project-files/fish-creek/data` plus USGS downloads.
