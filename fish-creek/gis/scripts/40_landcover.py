"""Annual NLCD land cover (30 m) for the whole basin, read in place from the MRLC archives."""
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np, rasterio, sys
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.windows import from_bounds
from rasterio.transform import from_origin
B = 'https://www.mrlc.gov/downloads/sciweb1/shared/mrlc/data-bundles'
x0, y0, x1, y1 = BASIN; W, H = round((x1 - x0) / 10), round((y1 - y0) / 10)
def year(y):
    n = f'Annual_NLCD_LndCov_{y}_CU_C1V2'; z = f'/vsizip//vsicurl/{B}/{n}.zip'
    with rasterio.open(f'{z}/{n}.tif') as d:
        w = from_bounds(*transform_bounds(CRS, d.crs, *BASIN), d.transform).round_offsets().round_lengths(); a = d.read(1, window=w); q = np.zeros((H, W), 'uint8')
        reproject(a, q, src_transform=d.window_transform(w), src_crs=d.crs, dst_transform=from_origin(x0, y1, 10, 10), dst_crs=CRS, resampling=Resampling.nearest)
    with rasterio.open(RAW / f'nlcd_{y}.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype='uint8', crs=CRS, transform=from_origin(x0, y1, 10, 10), compress='deflate') as o: o.write(q, 1)
    v, c = np.unique(q, return_counts=True); return y, dict(zip(v.tolist(), (c / c.sum() * 100).round(1).tolist()))
with ThreadPoolExecutor(2) as ex:
    for r in ex.map(year, [int(a) for a in sys.argv[1:]] or [1993, 2025]): print('  ', *r)
record('land_cover', title='Annual NLCD land cover, Collection 1.2', source=B, date='1993 and 2025', resolution='30 m, nearest-neighbour onto a 10 m grid', license='Public domain (U.S. Government)')
