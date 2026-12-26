"""USFWS National Wetlands Inventory polygons for the basin."""
from common import *
SVC = 'https://fwspublicservices.wim.usgs.gov/wetlandsmapservice/rest/services/Wetlands/MapServer/0'
from concurrent.futures import ThreadPoolExecutor
x0, y0, x1, y1 = BASIN; n = 6; dx, dy = (x1 - x0) / n, (y1 - y0) / n; f = {}
with ThreadPoolExecutor(4) as ex:
    for part in ex.map(lambda b: arcgis_features(SVC, bounds=b, page=500), [(x0 + i * dx, y0 + j * dy, x0 + (i + 1) * dx, y0 + (j + 1) * dy) for i in range(n) for j in range(n)]):
        for q in part: f[json.dumps(q['geometry'])[:120]] = q
f = list(f.values()); save_geojson('nwi_basin.geojson', f)
import collections; print('  by type', collections.Counter(next((v for k, v in q['properties'].items() if k.split('.')[-1].upper() == 'WETLAND_TYPE'), '?') for q in f).most_common())
record('wetlands', title='National Wetlands Inventory', source=SVC, date='current service', resolution='1:24,000 or better', license='Public domain (U.S. Fish and Wildlife Service)')
