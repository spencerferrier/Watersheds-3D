"""USDA Cropland Data Layer: which fields were corn, soybeans, wheat or hay (present day only)."""
import sys
from common import *
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.windows import from_bounds
from rasterio.transform import from_origin
x0, y0, x1, y1 = STRETCH; W, H = round((x1 - x0) / 5), round((y1 - y0) / 5); T = from_origin(x0, y1, 5, 5)
for y in ([int(sys.argv[1])] if len(sys.argv) > 1 else [2025, 2024, 2023]):
    z = f'https://www.nass.usda.gov/Research_and_Science/Cropland/Release/datasets/{y}_30m_cdls.zip'
    try: d = rasterio.open(f'/vsizip//vsicurl/{z}/{y}_30m_cdls.tif')
    except rasterio.RasterioIOError as e: print('  not available', y, str(e)[:120]); continue
    w = from_bounds(*transform_bounds(CRS, d.crs, *STRETCH), d.transform).round_offsets().round_lengths(); a = d.read(1, window=w); q = np.zeros((H, W), 'uint8')
    reproject(a, q, src_transform=d.window_transform(w), src_crs=d.crs, dst_transform=T, dst_crs=CRS, resampling=Resampling.nearest)
    with rasterio.open(RAW / 'cdl_stretch.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype='uint8', crs=CRS, transform=T, compress='deflate') as o: o.write(q, 1)
    v, c = np.unique(q, return_counts=True); print('  ', y, sorted(zip((c / c.sum() * 100).round(1).tolist(), v.tolist()), reverse=True)[:12])
    record('crops', title='USDA NASS Cropland Data Layer', source=z, date=str(y), resolution='30 m', license='Public domain (U.S. Government)'); break
