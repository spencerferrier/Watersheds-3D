"""Watershed boundary (WBD), streams and water bodies (3DHP), and the corridor of detail tiles along the creek."""
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np
from shapely.geometry import shape, box
from shapely.ops import unary_union
H = 'https://hydro.nationalmap.gov/arcgis/rest/services'; x0, y0, x1, y1 = BASIN; n = 3; dx, dy = (x1 - x0) / n, (y1 - y0) / n
cells = [(x0 + i * dx, y0 + j * dy, x0 + (i + 1) * dx, y0 + (j + 1) * dy) for i in range(n) for j in range(n)]
def layer(url, name):
    with ThreadPoolExecutor(4) as ex: parts = list(ex.map(lambda b: arcgis_features(url, bounds=b), cells))
    save_geojson(name, list({f['properties'].get('id3dhp') or json.dumps(f['geometry'])[:90]: f for p in parts for f in p}.values()))
if not (RAW / 'hydro_waterbodies_basin.geojson').exists():
    save_geojson('wbd_huc10.geojson', arcgis_features(f'{H}/wbd/MapServer/5', f"huc10='{AREA['huc10']}'"))
    save_geojson('wbd_huc12.geojson', arcgis_features(f'{H}/wbd/MapServer/6', f"huc12 LIKE '{AREA['huc10']}%'"))
    layer(f'{H}/3DHP_all/MapServer/50', 'hydro_flowlines_basin.geojson'); layer(f'{H}/3DHP_all/MapServer/60', 'hydro_waterbodies_basin.geojson')
    record('watershed_boundary', title='Watershed Boundary Dataset', source=f'{H}/wbd/MapServer', date='current service', resolution='1:24,000', license='Public domain (U.S. Government)')
    record('streams', title='3D Hydrography Program (streams and water bodies)', source=f'{H}/3DHP_all/MapServer', date='current service', resolution='1:24,000 or better', license='Public domain (U.S. Government)')

# main stem from source to mouth, one point per metre, with published river miles
F = sorted([f for f in json.loads((RAW / 'hydro_flowlines_basin.geojson').read_text())['features'] if f['properties'].get('gnisidlabel') == AREA['gnis_name'] and f['properties']['pathlength'] is not None], key=lambda f: -f['properties']['hydrosequence']); P = []
for f in F:
    g = f['geometry']
    for l in ([g['coordinates']] if g['type'] == 'LineString' else g['coordinates']):
        for q in l:
            if not P or np.hypot(q[0] - P[-1][0], q[1] - P[-1][1]) > .01: P.append(q[:2])
P = np.array(P); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; s = np.arange(0, d[-1], 1.)
T = np.array(AREA['river_miles']['table']); rm = np.interp(s / 1000 * T[-1, 0] / (d[-1] / 1000), T[:, 0], T[:, 1])
np.save(WORK / 'mainstem.npy', np.c_[np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1]), s, rm]); print('main stem', round(d[-1] / 1609.344, 2), 'channel miles, published', T[0, 1])
line = unary_union([shape(f['geometry']) for f in F]); h, g = AREA['corridor']['halfwidth'], AREA['corridor']['ring']; plus = unary_union([box(*tile_bounds(c, r)).union(box(*tile_bounds(c + w - 1, r + n - 1))).envelope for c, r, w, n in AREA['corridor'].get('extra', [])]).buffer(-1); B = line.buffer(h).union(plus); B2 = line.buffer(h + g).union(plus.buffer(g)); N = AREA['root']['size'] // TS
allt = [(c, r) for r in range(N) for c in range(N) if box(*tile_bounds(c, r)).intersects(B2)]; tiles = [t for t in allt if box(*tile_bounds(*t)).intersects(B)]
near = lambda t: -int(np.argmin(np.hypot(np.interp(s[::10], d, P[:, 0]) - (tile_bounds(*t)[0] + 256), np.interp(s[::10], d, P[:, 1]) - (tile_bounds(*t)[1] + 256))))
tiles.sort(key=near); ring = sorted(set(allt) - set(tiles), key=near); (WORK / 'corridor.json').write_text(json.dumps(dict(tiles=tiles, ring=ring))); print('detail tiles', len(tiles), 'ring', len(ring))
