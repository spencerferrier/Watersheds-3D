"""USDA NAIP imagery along the creek at 0.6 m, one 512 m tile at a time. Present day only.

The USGS server is often slow, so finished tiles are kept and a second run only asks for what is missing.
Usage: 35_naip.py [minutes]
"""
import io, sys
from concurrent.futures import ThreadPoolExecutor
from common import *
from PIL import Image
S = 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer'; stop = time.time() + 60 * float(sys.argv[1] if len(sys.argv) > 1 else 20)
d = RAW / 'naip'; d.mkdir(exist_ok=True); P = 860; tiles, _ = corridor(); log = []; UA = {'User-Agent': 'watershed-gis-build'}; have = lambda: sum((d / f'{c}_{r}.png').exists() for c, r in tiles)
def one(t):
    f = d / f'{t[0]}_{t[1]}.png'
    if f.exists(): return
    while not f.exists() and time.time() < stop:
        try:
            q = requests.get(S + '/exportImage', dict(bbox=','.join(map(str, tile_bounds(*t))), bboxSR=26916, imageSR=26916, size=f'{P},{P}', format='png', interpolation='RSP_BilinearInterpolation', f='image'), timeout=100, headers=UA); q.raise_for_status(); im = Image.open(io.BytesIO(q.content)).convert('RGB'); assert im.size == (P, P) and max(im.convert('L').getextrema()) > 40; im.save(f)
        except Exception as e: log.append(str(e)[:80]); time.sleep(6)
    print(f'  {have()} of {len(tiles)}', f.name, f.exists(), flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(one, tiles))
print('NAIP tiles', have(), 'of', len(tiles), 'failed tries', len(log), log[-1:])
def photo(t):                                               # which photo lies here, and when it was taken
    b = tile_bounds(*t)
    for _ in range(4):
        try:
            j = requests.get(S + '/identify', dict(f='json', geometry=json.dumps(dict(x=b[0] + 256, y=b[1] + 256, spatialReference=dict(wkid=26916))), geometryType='esriGeometryPoint', returnCatalogItems='true', returnGeometry='false'), timeout=150, headers=UA).json()
            return next((a['Name'], datetime.datetime.fromtimestamp(a['acquisition_date'] / 1000, datetime.timezone.utc).date().isoformat()) for a in (q['attributes'] for q in j['catalogItems']['features']) if a.get('acquisition_date'))
        except Exception: time.sleep(4)
if have():
    with ThreadPoolExecutor(3) as ex: ph = sorted({p for p in ex.map(photo, tiles[::16]) if p})
    print('photos', ph)
    if ph: record('imagery_naip', title='USDA NAIP aerial imagery, from the USGS NAIP Plus service', source=S, date=', '.join(sorted({p[1] for p in ph})), photos=[p[0] for p in ph], resolution='photos at 0.3 or 0.6 m, used at 0.6 m', license='Public domain (USDA)')
