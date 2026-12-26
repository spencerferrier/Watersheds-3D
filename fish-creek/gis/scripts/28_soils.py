"""USDA SSURGO soil map units for the basin, with drainage class and hydric share."""
from common import *
import requests
from pyproj import Transformer
from shapely import wkt
from shapely.geometry import box, mapping
from shapely.ops import transform
API = 'https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest'
def sda(q):
    for k in range(4):
        r = requests.post(API, json=dict(format='JSON+COLUMNNAME', query=q), timeout=120, headers={'User-Agent': 'watershed-gis-build'})
        if r.ok: break
        time.sleep(2 ** k)
    r.raise_for_status(); t = r.json().get('Table', []); return [dict(zip(t[0], x)) for x in t[1:]]
to_ll, back = Transformer.from_crs(CRS, 4326, always_xy=True).transform, Transformer.from_crs(4326, CRS, always_xy=True).transform
from concurrent.futures import ThreadPoolExecutor
wb = json.loads((RAW / 'wbd_huc10.geojson').read_text())['features']; from shapely.geometry import shape; W = shape(wb[0]['geometry']).buffer(1500); x0, y0, x1, y1 = BASIN; S = 2000
cells = [box(x, y, x + S, y + S) for x in range(x0, x1, S) for y in range(y0, y1, S)]; cells = [c for c in cells if c.intersects(W)]
def part(c):
  b = transform(to_ll, c).wkt; return sda(f"SELECT p.mupolygonkey, p.mukey, p.mupolygongeo.STIntersection(geometry::STGeomFromText('{b}',4326)).STAsText() AS g FROM mupolygon p WHERE p.mupolygongeo.STIntersects(geometry::STGeomFromText('{b}',4326))=1")
with ThreadPoolExecutor(5) as ex: rows = [r for p in ex.map(part, cells) for r in p]
keys = sorted({r['mukey'] for r in rows}); info = {r['mukey']: r for r in sda("SELECT m.mukey, m.musym, m.muname, a.drclassdcd, a.hydclprs, a.flodfreqdcd FROM mapunit m JOIN muaggatt a ON a.mukey=m.mukey WHERE m.mukey IN (" + ','.join(keys) + ')')}
f = [dict(type='Feature', geometry=mapping(transform(back, wkt.loads(r['g']))), properties=info[r['mukey']]) for r in rows if r['g'] and 'POLYGON' in r['g']]
save_geojson('ssurgo_basin.geojson', f)
ver = sda("SELECT areasymbol, saverest FROM sacatalog WHERE areasymbol IN ('OH171','IN033','IN151')"); print('  map units', len(keys), [(i['musym'], i['muname'][:40], i['drclassdcd'], i['hydclprs']) for i in info.values()][:8])
record('soils', title='USDA SSURGO soil survey', source=API, date=', '.join(f"{v['areasymbol']} {v['saverest'].split()[0]}" for v in ver), resolution='1:12,000 to 1:15,840', license='Public domain (U.S. Government)')
