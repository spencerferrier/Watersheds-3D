"""Roads, rail, bridges, buildings and other mapped features from OpenStreetMap."""
from common import *
import xml.etree.ElementTree as ET
from pyproj import Transformer
x0, y0, x1, y1 = STRETCH; ll = Transformer.from_crs(26916, 4326, always_xy=True); fw = Transformer.from_crs(4326, 26916, always_xy=True)
c = [ll.transform(x, y) for x in (x0, x1) for y in (y0, y1)]
b = (min(p[0] for p in c), min(p[1] for p in c), max(p[0] for p in c), max(p[1] for p in c))
r = get('https://api.openstreetmap.org/api/0.6/map', {'bbox': ','.join(f'{v:.5f}' for v in b)}); (RAW / 'osm_stretch.osm').write_bytes(r.content)
root = ET.fromstring(r.content); node = {n.get('id'): fw.transform(float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
feats = []
for w in root.iter('way'):
    t = {k.get('k'): k.get('v') for k in w.iter('tag')}
    if not any(k in t for k in ('highway', 'railway', 'building', 'landuse', 'natural', 'waterway', 'man_made')): continue
    p = [list(node[n.get('ref')]) for n in w.iter('nd') if n.get('ref') in node]
    if len(p) < 2: continue
    keep = {k: t[k] for k in ('highway', 'railway', 'bridge', 'building', 'landuse', 'natural', 'waterway', 'surface', 'lanes', 'layer', 'man_made', 'tunnel', 'ref', 'service') if k in t}
    if 'highway' in t and 'name' in t: keep['name'] = t['name']      # road names only; never property names
    area = p[0] == p[-1] and len(p) > 3 and 'highway' not in t and 'railway' not in t
    feats.append({'type': 'Feature', 'properties': keep, 'geometry': {'type': 'Polygon', 'coordinates': [p]} if area else {'type': 'LineString', 'coordinates': p}})
save_geojson('osm_stretch.geojson', feats)
from collections import Counter; print('  ', Counter(k for f in feats for k in f['properties'] if k in ('highway', 'railway', 'building', 'bridge', 'waterway', 'natural')))
record('roads_buildings', title='OpenStreetMap', source='https://api.openstreetmap.org/api/0.6/map', date='live extract', resolution='vector', license='Open Database License (ODbL), credit: OpenStreetMap contributors')
