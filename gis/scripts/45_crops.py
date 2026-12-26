"""USDA Cropland Data Layer: which fields were corn, soybeans, wheat or hay (present day only).

The bulk files at nass.usda.gov were not available, so this reads the CropScape map service, which draws each class in a
fixed colour on the layer's own 30 m grid. Colours are turned back into classes.
"""
import io
from common import *
import numpy as np, rasterio
from PIL import Image
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
W0 = 'https://nassgeodata.gmu.edu/CropScapeService/wms_cdlall.cgi'
COL = {1: (255, 211, 0), 5: (38, 112, 0), 24: (165, 112, 0), 26: (112, 112, 0), 36: (255, 165, 226), 37: (165, 242, 140), 176: (232, 255, 191)}   # corn, soybeans, winter wheat, wheat then soybeans, alfalfa, other hay, grass
x0, y0, x1, y1 = STRETCH; W, H = round((x1 - x0) / 5), round((y1 - y0) / 5); T = from_origin(x0, y1, 5, 5)
l, b, r, t = transform_bounds(CRS, 5070, *STRETCH); g = lambda v, f: 30 * f(v / 30) + 15; l, b, r, t = g(l, np.floor) - 30, g(b, np.floor) - 30, g(r, np.ceil) + 30, g(t, np.ceil) + 30; w, h = round((r - l) / 30), round((t - b) / 30)
for y in range(datetime.date.today().year, 2019, -1):
    q = get(W0, dict(service='WMS', version='1.1.1', request='GetMap', layers=f'cdl_{y}', styles='', srs='EPSG:5070', bbox=f'{l},{b},{r},{t}', width=w, height=h, format='image/png'))
    if 'image' not in q.headers.get('content-type', ''): print('  no map for', y); continue
    a = np.asarray(Image.open(io.BytesIO(q.content)).convert('RGB')).astype(int); k = np.array(list(COL)); d = np.abs(a[..., None, :] - np.array(list(COL.values()))).max(-1); c = np.where(d.min(-1) <= 3, k[d.argmin(-1)], 0).astype('uint8')
    if (c > 0).mean() < .1: print('  no crops drawn for', y, np.unique(a.reshape(-1, 3), axis=0)[:4].tolist()); continue
    o = np.zeros((H, W), 'uint8'); reproject(c, o, src_transform=from_origin(l, t, 30, 30), src_crs=5070, dst_transform=T, dst_crs=CRS, resampling=Resampling.nearest)
    with rasterio.open(RAW / 'cdl_stretch.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype='uint8', crs=CRS, transform=T, compress='deflate') as f: f.write(o, 1)
    u, n = np.unique(o, return_counts=True); print('  crop map', y, {int(a): round(float(v), 1) for a, v in zip(u, n / n.sum() * 100)})
    record('crops', title='USDA NASS Cropland Data Layer', source=W0, date=str(y), resolution='30 m', license='Public domain (U.S. Government)'); break
