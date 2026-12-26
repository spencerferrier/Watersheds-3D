"""Aerial imagery from The National Map (USGS Imagery Only, mostly USDA NAIP). Present day only.
1 m tiles along the corridor (used to read field edges and to even out NAIP), 4 m pictures of the middle distance, 8 m for the whole area."""
import io
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np
from PIL import Image
SVC = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer'
def pic(b, px): return Image.open(io.BytesIO(get(SVC + '/export', dict(bbox=','.join(map(str, b)), bboxSR=26916, imageSR=26916, size=f'{px},{px}', format='png24', f='image')).content)).convert('RGB')
(RAW / 'img1').mkdir(exist_ok=True); (RAW / 'img4').mkdir(exist_ok=True); tiles, ring = corridor()
def one(t):
    f = RAW / 'img1' / f'{t[0]}_{t[1]}.npy'
    if not f.exists(): np.save(f, np.asarray(pic(tile_bounds(*t), TS)))
def four(t):                                                # 4,096 m squares, 1,024 pixels
    f = RAW / 'img4' / f'{t[0]}_{t[1]}.png'
    if not f.exists(): pic(tile_bounds(t[0] * 8, t[1] * 8, 8), 1024).save(f)
with ThreadPoolExecutor(6) as ex: list(ex.map(one, tiles + ring)); list(ex.map(four, [(c, r) for r in range(8) for c in range(8)]))
print('1 m tiles', len(list((RAW / 'img1').glob('*.npy'))), '4 m squares', len(list((RAW / 'img4').glob('*.png'))))
record('imagery', title='USGS Imagery Only, mostly USDA NAIP, for the wider view', source=SVC, date='NAIP 2017 to 2021 for the lower 48 states, service refreshed June 2024', resolution='about 1.8 m as served, resampled to 1 m and 4 m', license='Public domain (USDA and USGS)')
