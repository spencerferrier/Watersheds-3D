"""Shared settings and helpers for every GIS script. All work is in EPSG:26916 (NAD83 / UTM 16N, metres)."""
import json, os, datetime, pathlib, time
import requests

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW, WORK = ROOT / 'gis/raw', ROOT / 'gis/work'
OUT = ROOT / 'web/public/data'
CRS = 'EPSG:26916'
AREA = json.loads((ROOT / 'gis/area.json').read_text())
BASIN = tuple(AREA['basin']['bounds'])               # xmin, ymin, xmax, ymax
ROOTB, TS = AREA['root'], 512
for d in (RAW, WORK, OUT): d.mkdir(parents=True, exist_ok=True)

# GDAL reads remote files in windows, so whole lidar tiles are never downloaded
os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR')
os.environ.setdefault('GDAL_HTTP_MULTIRANGE', 'YES')
os.environ.setdefault('GDAL_HTTP_MERGE_CONSECUTIVE_RANGES', 'YES')
os.environ.setdefault('GDAL_HTTP_MAX_RETRY', '4')
os.environ.setdefault('GDAL_HTTP_RETRY_DELAY', '2')
os.environ.setdefault('VSI_CACHE', 'TRUE')
_ca = os.environ.get('SSL_CERT_FILE') or os.environ.get('REQUESTS_CA_BUNDLE')
if _ca: os.environ.setdefault('CURL_CA_BUNDLE', _ca)

def get(url, params=None, tries=4, **kw):
    for k in range(tries):
        try:
            r = requests.get(url, params=params, timeout=90, headers={'User-Agent': 'watershed-gis-build'}, **kw)
            r.raise_for_status(); return r
        except requests.RequestException as e:
            status = getattr(e.response, 'status_code', None)
            if k == tries - 1 or (status and status < 500 and status != 429): raise
            time.sleep(2 ** k)

def arcgis_features(layer_url, where='1=1', bounds=None, page=1000):
    """Every feature of an ArcGIS REST layer as GeoJSON features in the working CRS."""
    feats, off = [], 0
    while True:
        p = dict(where=where, outFields='*', outSR=26916, f='geojson', resultOffset=off, resultRecordCount=page)
        if bounds: p.update(geometry=','.join(map(str, bounds)), geometryType='esriGeometryEnvelope', inSR=26916, spatialRel='esriSpatialRelIntersects')
        j = get(layer_url + '/query', p).json()
        if 'error' in j: raise RuntimeError(f"{layer_url}: {j['error']}")
        feats += j['features']; off += len(j['features'])
        if len(j['features']) < page and not j.get('exceededTransferLimit') and not j.get('properties', {}).get('exceededTransferLimit'): return feats

def save_geojson(name, feats):
    (RAW / name).write_text(json.dumps({'type': 'FeatureCollection', 'crs': {'type': 'name', 'properties': {'name': CRS}}, 'features': feats}))
    print(f'  {name}: {len(feats)} features')

def record(layer, **info):
    """Write one entry of the data register (gis/SOURCES.json)."""
    f = ROOT / 'gis/SOURCES.json'; j = json.loads(f.read_text()) if f.exists() else {}
    j[layer] = {**info, 'retrieved': datetime.date.today().isoformat()}
    f.write_text(json.dumps(j, indent=1, sort_keys=True, ensure_ascii=False) + '\n')

# ---------- the corridor of 512 m detail tiles along the creek ----------
def tile_bounds(c, r, n=1, pad=0):
    w, t = ROOTB['west'] + c * TS, ROOTB['north'] - r * TS
    return w - pad, t - n * TS - pad, w + n * TS + pad, t + pad
def corridor():
    """Detail tiles in order from mouth to source, and the ring of extra tiles around them."""
    j = json.loads((WORK / 'corridor.json').read_text()); return [tuple(t) for t in j['tiles']], [tuple(t) for t in j['ring']]
def mosaic(folder, c0, r0, n, pad, fill=0, bands=None, scale=1, dtype='f4'):
    """Join per-tile .npy files into one array covering n x n tiles plus a margin (metres)."""
    import numpy as np
    S = TS * scale; P = pad * scale; k = -(-pad // TS); size = n * S + 2 * P
    out = np.full((size, size) + (() if bands is None else (bands,)), fill, dtype)
    for r in range(r0 - k, r0 + n + k):
        for c in range(c0 - k, c0 + n + k):
            f = RAW / folder / f'{c}_{r}.npy'
            if not f.exists(): continue
            a = np.load(f); x, y = (c - c0) * S + P, (r - r0) * S + P
            xa, ya, xb, yb = max(0, x), max(0, y), min(size, x + S), min(size, y + S)
            if xa < xb and ya < yb: out[ya:yb, xa:xb] = a[ya - y:yb - y, xa - x:xb - x]
    return out
class Tiles:
    """Read values at any point from a folder of per-tile arrays, a tile at a time."""
    def __init__(self, folder, fill=0.): self.f, self.fill, self.c = folder, fill, {}
    def tile(self, c, r):
        if (c, r) not in self.c:
            if len(self.c) > 24: self.c.pop(next(iter(self.c)))
            self.c[c, r] = mosaic(self.f, c, r, 1, 2, self.fill)
        return self.c[c, r]
    def __call__(self, e, n, order=1):
        import numpy as np
        from scipy import ndimage as nd
        e, n = np.asarray(e, 'f8'), np.asarray(n, 'f8'); sh = e.shape; e, n = e.ravel(), n.ravel(); x, y = e - ROOTB['west'], ROOTB['north'] - n; c, r = (x // TS).astype(int), (y // TS).astype(int); out = np.empty(len(e)); k = r * 4096 + c
        for t in np.unique(k): m = k == t; ct, rt = int(t % 4096), int(t // 4096); out[m] = nd.map_coordinates(self.tile(ct, rt), [y[m] - rt * TS + 1.5, x[m] - ct * TS + 1.5], order=order, mode='nearest')
        return out.reshape(sh)
