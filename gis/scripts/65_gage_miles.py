"""Where do the USGS gages sit along Fish Creek? Measures each gage's distance from the mouth along the mapped channel."""
import json, sys
import numpy as np
from shapely.geometry import LineString, MultiLineString, Point, shape
from shapely.ops import linemerge
from pyproj import Transformer
from common import *
H = 'https://hydro.nationalmap.gov/arcgis/rest/services'
f = RAW / 'nhd_fishcreek_mainstem.geojson'
if not f.exists(): save_geojson(f.name, arcgis_features(f'{H}/nhd/MapServer/6', "gnis_name='Fish Creek'", BASIN))
segs = []
for q in json.loads(f.read_text())['features']:
    g = shape(q['geometry']); segs += list(g.geoms) if isinstance(g, MultiLineString) else [g]
import collections, heapq
key = lambda p: (round(p[0]), round(p[1])); G = collections.defaultdict(list)
for s in segs: a, b = key(s.coords[0]), key(s.coords[-1]); G[a].append((b, s)); G[b].append((a, s))
T = Transformer.from_crs(4269, CRS, always_xy=True); st = json.loads((ROOT / 'web/public/data/stretch.json').read_text()); c, o = st['creek'], st['origin']; mouth = Point(c['x'][-1] + o['east'], c['n'][-1] + o['north'])
start = min(G, key=lambda k: Point(k).distance(mouth)); print('segments', len(segs), 'mouth node', start, 'distance to modelled mouth', round(Point(start).distance(mouth)), 'm')
D = {start: 0.}; h = [(0., start)]
while h:
    d, k = heapq.heappop(h)
    if d > D[k]: continue
    for n, s in G[k]:
        if d + s.length < D.get(n, 1e12): D[n] = d + s.length; heapq.heappush(h, (D[n], n))
print('mapped length reached from the mouth', round(max(D.values()) / 1609.344, 2), 'miles')
def mile(p):
    s = min(segs, key=lambda s: s.distance(p)); a, b = key(s.coords[0]), key(s.coords[-1]); t = s.project(p); return min(D.get(a, 1e12) + t, D.get(b, 1e12) + s.length - t) / 1609.344, s.distance(p)
out = {}
for k, v in json.loads((RAW / 'gages.json').read_text()).items():
    m, off = mile(Point(T.transform(*v['lonlat']))); out[k] = dict(name=v['name'], channel_miles_from_mouth=round(m, 2), metres_from_line=round(off), drainage_sqmi=v['drainage_sqmi']); print(k, out[k])
i = np.searchsorted(-np.array(c['rm']), -2.0); m, off = mile(Point(c['x'][i] + o['east'], c['n'][i] + o['north'])); print('check: tour river mile 2.00 measures', round(m, 2), 'channel miles')
(WORK / 'gage_miles.json').write_text(json.dumps(out, indent=1))
