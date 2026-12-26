"""USDA NAIP imagery of the finished stretch at 0.6 m, one 512 m tile at a time. Present day only.

The USGS server is often slow, so finished tiles are kept and a second run only asks for what is missing.
Usage: 35_naip.py [minutes]
"""
import io, sys, threading
from concurrent.futures import ThreadPoolExecutor
from common import *
from PIL import Image
S = 'https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer'; stop = time.time() + 60 * float(sys.argv[1] if len(sys.argv) > 1 else 20)
b = AREA['detail']['bounds']; d = RAW / 'naip'; d.mkdir(exist_ok=True); P = 860
cr = json.loads((WORK / 'creek.json').read_text()) if (WORK / 'creek.json').exists() else None
tiles = [(c, r) for r in range((b[3] - b[1]) // 512) for c in range((b[2] - b[0]) // 512)]; log = []
if cr:                                                       # tiles along the creek first
    away = lambda t: min(((x - b[0]) / 512 - t[0] - .5) ** 2 + ((b[3] - y) / 512 - t[1] - .5) ** 2 for x, y, m in zip(cr['x'][::20], cr['y'][::20], cr['rm'][::20]) if m < 2.5)
    tiles.sort(key=away)
def one(t):
    c, r = t; f = d / f'{c}_{r}.png'
    while not f.exists() and time.time() < stop:
        w, n = b[0] + c * 512, b[3] - r * 512
        try:
            q = requests.get(S + '/exportImage', dict(bbox=f'{w},{n - 512},{w + 512},{n}', bboxSR=26916, imageSR=26916, size=f'{P},{P}', format='png', interpolation='RSP_BilinearInterpolation', f='image'), timeout=100, headers={'User-Agent': 'watershed-gis-build'}); q.raise_for_status(); im = Image.open(io.BytesIO(q.content)).convert('RGB'); assert im.size == (P, P) and max(im.convert('L').getextrema()) > 40; im.save(f)
        except Exception as e: log.append(str(e)[:80]); time.sleep(6)
    print(f'  {len(list(d.glob("*.png")))} of {len(tiles)}', f.name, f.exists(), flush=True)
with ThreadPoolExecutor(3) as ex: list(ex.map(one, tiles))
n = len(list(d.glob('*.png'))); print('NAIP tiles', n, 'of', len(tiles), 'failed tries', len(log), log[-1:])
def photo(x, y):                                            # which photo lies here, and when it was taken
    for _ in range(4):
        try:
            j = requests.get(S + '/identify', dict(f='json', geometry=json.dumps(dict(x=x, y=y, spatialReference=dict(wkid=26916))), geometryType='esriGeometryPoint', returnCatalogItems='true', returnGeometry='false'), timeout=45, headers={'User-Agent': 'watershed-gis-build'}).json()
            return next((a['Name'], datetime.datetime.fromtimestamp(a['acquisition_date'] / 1000, datetime.timezone.utc).date().isoformat()) for a in (q['attributes'] for q in j['catalogItems']['features']) if a.get('acquisition_date'))
        except Exception: time.sleep(4)
if n:
    ph = sorted({p for x in (b[0] + 300, (b[0] + b[2]) // 2, b[2] - 300) if (p := photo(x, (b[1] + b[3]) // 2))}); print('photos', ph)
    if ph: record('imagery_naip', title='USDA NAIP aerial imagery, from the USGS NAIP Plus service', source=S, date=', '.join(sorted({p[1] for p in ph})), photos=[p[0] for p in ph], resolution='photos at 0.3 m, used at 0.6 m', license='Public domain (USDA)')
