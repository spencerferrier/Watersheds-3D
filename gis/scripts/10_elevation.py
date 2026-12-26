"""USGS 3DEP elevation: 1 m lidar for every corridor tile (gis/raw/dem1/*.npy), 1/3 arc-second (about 10 m) for the basin."""
import sys, threading
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np, rasterio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.windows import from_bounds, Window
from rasterio.transform import from_origin
S3 = '/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation'; PROJECTS = AREA['lidar_dem']; loc = threading.local()
def src(proj, cx, cy):
    if not hasattr(loc, 'd'): loc.d = {}
    k = (proj, cx, cy)
    if k not in loc.d:
        try: loc.d[k] = rasterio.open(f'{S3}/1m/Projects/{proj}/TIFF/USGS_1M_16_x{cx}y{cy}_{proj}.tif')
        except rasterio.RasterioIOError: loc.d[k] = None
    return loc.d[k]
def one(t):
    f = RAW / 'dem1' / f'{t[0]}_{t[1]}.npy'; b = tile_bounds(*t)
    if f.exists(): return t, None, 0
    z = np.full((TS, TS), np.nan, 'f4'); used = []
    for k, (proj, _) in enumerate(PROJECTS):
        for cx in range(int(b[0] // 1e4), int(b[2] // 1e4) + 1):
            for cy in range(int(b[1] // 1e4), int(b[3] // 1e4) + 1):
                if not np.isnan(z).any(): break
                d = src(proj, cx, cy + 1)
                if d is None: continue
                q = d.bounds; x0, y0, x1, y1 = max(b[0], q.left), max(b[1], q.bottom), min(b[2], q.right), min(b[3], q.top)
                if x0 >= x1 or y0 >= y1: continue
                a = d.read(1, window=from_bounds(x0, y0, x1, y1, d.transform).round_offsets().round_lengths()).astype('f4'); a[(a == d.nodata) | (a < -100)] = np.nan
                i, j = round(x0 - b[0]), round(b[3] - y1); a = a[:TS - j, :TS - i]; v = z[j:j + a.shape[0], i:i + a.shape[1]]; m = np.isnan(v) & ~np.isnan(a); v[m] = a[m]
                if m.any(): used.append(k)
    np.save(f, z); return t, sorted(set(used)), float(np.isnan(z).mean())
def ten(bounds, out):
    x0, y0, x1, y1 = bounds; W, H = round((x1 - x0) / 10), round((y1 - y0) / 10); T = from_origin(x0, y1, 10, 10); z = np.full((H, W), np.nan, 'f4')
    for t in ('n42w085', 'n42w086'):
        with rasterio.open(f'{S3}/13/TIFF/current/{t}/USGS_13_{t}.tif') as d:
            b = transform_bounds(CRS, d.crs, *bounds); w = from_bounds(*b, d.transform).intersection(Window(0, 0, d.width, d.height)).round_offsets().round_lengths()
            if w.width < 2: continue
            a = d.read(1, window=w).astype('f4'); a[a < -100] = np.nan; q = np.full((H, W), np.nan, 'f4')
            reproject(a, q, src_transform=d.window_transform(w), src_crs=d.crs, dst_transform=T, dst_crs=CRS, src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling.bilinear); m = np.isnan(z); z[m] = q[m]
    with rasterio.open(out, 'w', driver='GTiff', width=W, height=H, count=1, dtype='float32', crs=CRS, transform=T, nodata=np.nan, compress='deflate', predictor=3, tiled=True) as o: o.write(z, 1)
if not (RAW / 'dem10_basin.tif').exists():
    ten(BASIN, RAW / 'dem10_basin.tif'); record('elevation_10m', title='USGS 3DEP 1/3 arc-second elevation', source='https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/', date='current seamless edition', resolution='about 10 m', license='Public domain (U.S. Government)', vertical='NAVD88 metres')
(RAW / 'dem1').mkdir(exist_ok=True); tiles, ring = corridor(); use = {}; bad = []
with ThreadPoolExecutor(8) as ex:
    for k, (t, u, gap) in enumerate(ex.map(one, tiles + ring)):
        if u is not None: use[str(u)] = use.get(str(u), 0) + 1
        if gap: bad.append((t, round(gap, 3)))
print('1 m tiles', len(tiles + ring), 'by project', use, 'with gaps', bad)
record('elevation_1m', title='USGS 3DEP 1 m digital elevation model', source='https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/', projects=dict(PROJECTS), date='2017 (Indiana) and 2019 (Ohio) lidar', resolution='1 m', license='Public domain (U.S. Government)', vertical='NAVD88 metres')
