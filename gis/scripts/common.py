"""Shared settings and helpers for every GIS script. All work is in EPSG:26916 (NAD83 / UTM 16N, metres)."""
import json, os, datetime, pathlib, time
import requests

ROOT = pathlib.Path(__file__).resolve().parents[2]
RAW, WORK = ROOT / 'gis/raw', ROOT / 'gis/work'
OUT = ROOT / 'web/public/data'
CRS = 'EPSG:26916'
AREA = json.loads((ROOT / 'gis/area.json').read_text())
STRETCH = tuple(AREA['stretch']['bounds'])      # xmin, ymin, xmax, ymax
BASIN = tuple(AREA['basin']['bounds'])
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
