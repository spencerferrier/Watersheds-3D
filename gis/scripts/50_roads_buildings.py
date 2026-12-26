"""Roads, rail, bridges and buildings for the basin from OpenStreetMap, fetched in small squares that are kept in gis/raw/osm."""
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pyproj import Transformer
from shapely.geometry import box, shape
from common import *
x0, y0, x1, y1 = BASIN; S = 3000; D = RAW / 'osm'; D.mkdir(exist_ok=True); ll = Transformer.from_crs(26916, 4326, always_xy=True); fw = Transformer.from_crs(4326, 26916, always_xy=True)
W = shape(json.loads((RAW / 'wbd_huc10.geojson').read_text())['features'][0]['geometry']).buffer(600)
def part(q):
    f = D / f'{q[0]}_{q[1]}.osm'
    if not f.exists():
        c = [ll.transform(q[0] + i * S, q[1] + j * S) for i in (0, 1) for j in (0, 1)]; b = (min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c))
        f.write_bytes(get('https://api.openstreetmap.org/api/0.6/map', {'bbox': ','.join(f'{v:.5f}' for v in b)}).content)
    return ET.fromstring(f.read_bytes())
cells = [(x, y) for x in range(x0, x1, S) for y in range(y0, y1, S) if box(x, y, x + S, y + S).intersects(W)]; ways = {}
with ThreadPoolExecutor(2) as ex:
    for root in ex.map(part, cells):
        node = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
        for w in root.iter('way'):
            t = {k.get('k'): k.get('v') for k in w.iter('tag')}
            if w.get('id') in ways or not any(k in t for k in ('highway', 'railway', 'building')): continue
            p = [node[n.get('ref')] for n in w.iter('nd') if n.get('ref') in node]
            if len(p) > 1: ways[w.get('id')] = (t, [list(q) for q in zip(*fw.transform(*zip(*p)))])
feats = []
for t, p in ways.values():
    keep = {k: t[k] for k in ('highway', 'railway', 'bridge', 'building', 'surface', 'lanes', 'layer', 'tunnel', 'ref', 'service', 'oneway') if k in t}
    if 'highway' in t and 'name' in t: keep['name'] = t['name']      # road names only; never property names
    area = p[0] == p[-1] and len(p) > 3 and 'building' in t; feats.append({'type': 'Feature', 'properties': keep, 'geometry': {'type': 'Polygon', 'coordinates': [p]} if area else {'type': 'LineString', 'coordinates': p}})
save_geojson('osm_basin.geojson', feats); print('  squares', len(cells), Counter(k for f in feats for k in f['properties'] if k in ('highway', 'railway', 'building', 'bridge')), Counter(f['properties'].get('highway') for f in feats).most_common(14))
record('roads_buildings', title='OpenStreetMap', source='https://api.openstreetmap.org/api/0.6/map', date='live extract', resolution='vector', license='Open Database License (ODbL), credit: OpenStreetMap contributors')
