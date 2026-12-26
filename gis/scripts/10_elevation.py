"""USGS 3DEP elevation: 1 m lidar for the stretch, 1/3 arc-second (about 10 m) for the basin."""
import sys
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.windows import from_bounds, Window
from rasterio.transform import from_origin

S3 = '/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation'
PROJECTS = [('OH_Statewide_Phase1_2019_B19', 'Ohio statewide lidar, phase 1, 2019'), ('IN_Indiana_Statewide_LiDAR_2017_B17', 'Indiana statewide lidar, 2017')]

def lidar(bounds, out):
    x0, y0, x1, y1 = bounds; W, H = round(x1 - x0), round(y1 - y0); T = from_origin(x0, y1, 1, 1)
    jobs = []
    for proj, _ in PROJECTS:
        for cx in range(int(x0 // 1e4), int(x1 // 1e4) + 1):
            for cy in range(int(y0 // 1e4), int(y1 // 1e4) + 1): jobs.append((proj, cx, cy + 1))
    def one(j):
        proj, cx, cy = j; a = np.full((H, W), np.nan, 'f4')
        try: d = rasterio.open(f'{S3}/1m/Projects/{proj}/TIFF/USGS_1M_16_x{cx}y{cy}_{proj}.tif')
        except rasterio.RasterioIOError as e: print('  no tile', proj, cx, cy, str(e)[:80]); return j, a
        with d:
            b = d.bounds; bx0, by0, bx1, by1 = max(x0, b.left), max(y0, b.bottom), min(x1, b.right), min(y1, b.top)
            if bx0 >= bx1 or by0 >= by1: return j, a
            w = from_bounds(bx0, by0, bx1, by1, d.transform).round_offsets().round_lengths()
            z = d.read(1, window=w).astype('f4'); z[(z == d.nodata) | (z < -100)] = np.nan
            c, r = round(bx0 - x0), round(y1 - by1); a[r:r + z.shape[0], c:c + z.shape[1]] = z[:H - r, :W - c]
        return j, a
    z = np.full((H, W), np.nan, 'f4'); src = np.zeros((H, W), 'u1')
    with ThreadPoolExecutor(4) as ex:
        for (proj, cx, cy), a in ex.map(one, jobs):
            k = [p for p, _ in PROJECTS].index(proj) + 1; m = np.isnan(z) & ~np.isnan(a); z[m] = a[m]; src[m] = k
            print(f'  {proj} x{cx}y{cy}: {m.mean():.1%} of the area')
    with rasterio.open(out, 'w', driver='GTiff', width=W, height=H, count=1, dtype='float32', crs=CRS, transform=T, nodata=np.nan, compress='deflate', predictor=3, tiled=True) as o: o.write(z, 1)
    print('  gaps', f'{np.isnan(z).mean():.3%}', 'range', np.nanmin(z), np.nanmax(z)); return src

def ten(bounds, out):
    x0, y0, x1, y1 = bounds; W, H = round((x1 - x0) / 10), round((y1 - y0) / 10); T = from_origin(x0, y1, 10, 10); z = np.full((H, W), np.nan, 'f4')
    for t in ('n42w085', 'n42w086'):
        with rasterio.open(f'{S3}/13/TIFF/current/{t}/USGS_13_{t}.tif') as d:
            b = transform_bounds(CRS, d.crs, *bounds); w = from_bounds(*b, d.transform).intersection(Window(0, 0, d.width, d.height)).round_offsets().round_lengths()
            if w.width < 2: continue
            a = d.read(1, window=w).astype('f4'); a[a < -100] = np.nan; q = np.full((H, W), np.nan, 'f4')
            reproject(a, q, src_transform=d.window_transform(w), src_crs=d.crs, dst_transform=T, dst_crs=CRS, src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.bilinear)
            m = np.isnan(z); z[m] = q[m]
    with rasterio.open(out, 'w', driver='GTiff', width=W, height=H, count=1, dtype='float32', crs=CRS, transform=T, nodata=np.nan, compress='deflate', predictor=3, tiled=True) as o: o.write(z, 1)
    print('  10 m gaps', f'{np.isnan(z).mean():.3%}', 'range', np.nanmin(z), np.nanmax(z))

what = sys.argv[1:] or ['lidar', 'ten']
if 'lidar' in what:
    lidar(STRETCH, RAW / 'dem1_stretch.tif')
    record('elevation_1m', title='USGS 3DEP 1 m digital elevation model', source='https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/', projects=dict(PROJECTS), date='2017 and 2019 lidar', resolution='1 m', license='Public domain (U.S. Government)', vertical='NAVD88 metres')
if 'ten' in what:
    ten(BASIN, RAW / 'dem10_basin.tif')
    record('elevation_10m', title='USGS 3DEP 1/3 arc-second elevation', source='https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/', date='current seamless edition', resolution='about 10 m', license='Public domain (U.S. Government)', vertical='NAVD88 metres')
