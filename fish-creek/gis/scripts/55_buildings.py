"""Microsoft Global ML Building Footprints, used where OpenStreetMap has no building. Corridor tiles only."""
from common import *
import csv, gzip, io, math
from pyproj import Transformer
from shapely.geometry import shape, mapping, box
from shapely.ops import transform
fw = Transformer.from_crs(4326, 26916, always_xy=True); ll = Transformer.from_crs(26916, 4326, always_xy=True)
def key(lon, lat, z=9):
    n = 2 ** z; x = int((lon + 180) / 360 * n); y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    return ''.join(str(((x >> i) & 1) + 2 * ((y >> i) & 1)) for i in range(z - 1, -1, -1))
x0, y0, x1, y1 = BASIN; tiles = set(corridor()[0]); W0, N0 = ROOTB['west'], ROOTB['north']; keys = {key(*ll.transform(x, y)) for x in (x0, (x0 + x1) / 2, x1) for y in (y0, (y0 + y1) / 2, y1)}
links = [r for r in csv.DictReader(io.StringIO(get('https://minedbuildings.z5.web.core.windows.net/global-buildings/dataset-links.csv').text)) if r['Location'] == 'UnitedStates' and r['QuadKey'].lstrip('0') in {k.lstrip('0') for k in keys}]
out = []; a = ll.transform(x0 - 50, y0 - 50); b = ll.transform(x1 + 50, y1 + 50)
for r in links:
    for line in gzip.decompress(get(r['Url']).content).splitlines():
        f = json.loads(line); lon, lat = f['geometry']['coordinates'][0][0]
        if not (a[0] - .01 < lon < b[0] + .01 and a[1] - .01 < lat < b[1] + .01): continue
        g = transform(fw.transform, shape(f['geometry']))
        if (int((g.centroid.x - W0) // TS), int((N0 - g.centroid.y) // TS)) in tiles: out.append({'type': 'Feature', 'properties': {'building': 'yes'}, 'geometry': mapping(g)})
save_geojson('msbuildings.geojson', out)
record('buildings_ms', title='Microsoft Global ML Building Footprints', source='https://github.com/microsoft/GlobalMLBuildingFootprints', date=links[0]['UploadDate'] if links else '', resolution='vector, detected from imagery', license='Open Database License (ODbL)')
