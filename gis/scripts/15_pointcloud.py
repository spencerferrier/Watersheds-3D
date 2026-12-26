"""Lidar point cloud: highest return per square metre, for tree and building heights.
Reads only the needed nodes of the public USGS point cloud tiles (Entwine format)."""
import io, sys, threading
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np, laspy, rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
B = 'https://s3-us-west-2.amazonaws.com/usgs-lidar-public/' + AREA['stretch']['pointcloud']
DEPTH = int(sys.argv[1]) if len(sys.argv) > 1 else 12
S = requests.Session(); S.mount('https://', requests.adapters.HTTPAdapter(pool_maxsize=24, max_retries=4))
def raw(u): r = S.get(u, timeout=90); r.raise_for_status(); return r
ept = raw(f'{B}/ept.json').json(); b = ept['bounds']; size = b[3] - b[0]
x0, y0, x1, y1 = STRETCH; W, H = round(x1 - x0), round(y1 - y0)
fw = Transformer.from_crs(CRS, 3857, always_xy=True); cs = [fw.transform(x, y) for x in (x0, x1) for y in (y0, y1)]
mx0, my0, mx1, my1 = min(c[0] for c in cs), min(c[1] for c in cs), max(c[0] for c in cs), max(c[1] for c in cs)
def hit(k):
    d, x, y, z = map(int, k.split('-')); s = size / 2 ** d; return b[0] + x * s < mx1 and b[0] + (x + 1) * s > mx0 and b[1] + y * s < my1 and b[1] + (y + 1) * s > my0
nodes, todo = {}, ['0-0-0-0']
with ThreadPoolExecutor(12) as ex:
    while todo:
        nxt = []
        for h in ex.map(lambda k: raw(f'{B}/ept-hierarchy/{k}.json').json(), todo):
            for k, n in h.items():
                if int(k.split('-')[0]) > DEPTH or not hit(k): continue
                if n == -1: nxt.append(k)
                elif n > 0: nodes[k] = n
        todo = nxt
print('nodes', len(nodes), 'points', sum(nodes.values()) / 1e6, 'M', flush=True)
top = np.full(H * W, -9999, 'f4'); bld = np.zeros(H * W, 'u2'); veg = np.zeros(H * W, 'u2'); hits = np.zeros(H * W, 'u2'); cls = np.zeros(256, 'i8'); lock = threading.Lock(); local = threading.local(); done = [0]
def one(k):
    if not hasattr(local, 't'): local.t = Transformer.from_crs(3857, CRS, always_xy=True)
    las = laspy.read(io.BytesIO(raw(f'{B}/ept-data/{k}.laz').content)); c = np.asarray(las.classification); x, y = np.asarray(las.x), np.asarray(las.y)
    m = (x > mx0) & (x < mx1) & (y > my0) & (y < my1) & (c != 7) & (c != 18); x, y = local.t.transform(x[m], y[m]); z = np.asarray(las.z)[m].astype('f4'); c = c[m]
    i, j = np.floor(x - x0).astype(int), np.floor(y1 - y).astype(int); m = (i >= 0) & (j >= 0) & (i < W) & (j < H); q = j[m] * W + i[m]; z, c = z[m], c[m]
    with lock:
        np.maximum.at(top, q, z); np.add.at(hits, q, 1); np.add.at(bld, q[c == 6], 1); np.add.at(veg, q[(c >= 3) & (c <= 5)], 1); cls[:] += np.bincount(c, minlength=256); done[0] += 1
        if done[0] % 500 == 0: print('  ', done[0], flush=True)
with ThreadPoolExecutor(8) as ex: list(ex.map(one, nodes))
print('classes', {i: int(n) for i, n in enumerate(cls) if n}, 'cells with a return', f'{(hits > 0).mean():.1%}')
with rasterio.open(RAW / 'top1_stretch.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype='float32', crs=CRS, transform=from_origin(x0, y1, 1, 1), nodata=-9999, compress='deflate', tiled=True) as o: o.write(top.reshape(H, W), 1)
np.savez_compressed(RAW / 'pc_counts.npz', bld=bld.reshape(H, W), veg=veg.reshape(H, W), hits=hits.reshape(H, W))
record('point_cloud', title='USGS 3DEP lidar point cloud', source=B, date='2019', resolution='aggregated to 1 m', license='Public domain (U.S. Government)')
