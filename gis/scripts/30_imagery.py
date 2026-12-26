"""Aerial imagery of the stretch from The National Map (USGS Imagery Only, mostly USDA NAIP). Present day only."""
import io
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np, rasterio
from PIL import Image
from rasterio.transform import from_origin
SVC = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer'
x0, y0, x1, y1 = STRETCH; N = 800; W, H = round(x1 - x0), round(y1 - y0); img = np.zeros((H, W, 3), 'u1')
def tile(c, r):
    b = (x0 + c * N, y1 - (r + 1) * N, x0 + (c + 1) * N, y1 - r * N)
    q = get(SVC + '/export', dict(bbox=','.join(map(str, b)), bboxSR=26916, imageSR=26916, size=f'{N},{N}', format='png24', f='image'))
    return c, r, np.asarray(Image.open(io.BytesIO(q.content)).convert('RGB'))
with ThreadPoolExecutor(4) as ex:
    for c, r, a in ex.map(lambda t: tile(*t), [(c, r) for c in range(-(-W // N)) for r in range(-(-H // N))]):
        s = img[r * N:(r + 1) * N, c * N:(c + 1) * N]; s[:] = a[:s.shape[0], :s.shape[1]]
with rasterio.open(RAW / 'imagery_stretch.tif', 'w', driver='GTiff', width=W, height=H, count=3, dtype='uint8', crs=CRS, transform=from_origin(x0, y1, 1, 1), compress='deflate', tiled=True) as o: o.write(img.transpose(2, 0, 1))
print('  imagery', img.shape, img.mean((0, 1)))
record('imagery', title='USGS Imagery Only, mostly USDA NAIP, for the wider view', source=SVC, date='NAIP 2017 to 2021 for the lower 48 states, service refreshed June 2024', resolution='about 1.8 m as served, resampled to 1 m', license='Public domain (USDA and USGS)')
