"""Lidar point cloud: highest return per square metre, for tree and building heights, kept per tile in gis/raw/top1.
Reads only the needed nodes of the public USGS point cloud tiles (Entwine format). Where two surveys overlap, the first listed one counts.
Usage: 15_pointcloud.py <survey name> [depth]"""
import io, sys, threading
from concurrent.futures import ThreadPoolExecutor
from common import *
import numpy as np, laspy
from pyproj import Transformer
name = sys.argv[1]; DEPTH = int(sys.argv[2]) if len(sys.argv) > 2 else 12; B = 'https://s3-us-west-2.amazonaws.com/usgs-lidar-public/' + name; D = RAW / 'top1' / name; D.mkdir(parents=True, exist_ok=True)
S = requests.Session(); S.mount('https://', requests.adapters.HTTPAdapter(pool_maxsize=40, max_retries=5))
def raw(u): r = S.get(u, timeout=90); r.raise_for_status(); return r
ept = raw(f'{B}/ept.json').json(); b = ept['bounds']; size = b[3] - b[0]; bc = ept['boundsConforming']; fw = Transformer.from_crs(CRS, 3857, always_xy=True)
tiles, ring = corridor(); todo_t = [t for t in tiles + ring if not (D / f'{t[0]}_{t[1]}.npy').exists()]; box = {}
for t in todo_t:
    q = tile_bounds(*t); p = [fw.transform(x, y) for x in (q[0], q[2]) for y in (q[1], q[3])]; m = min(a[0] for a in p), min(a[1] for a in p), max(a[0] for a in p), max(a[1] for a in p)
    if m[0] < bc[3] and m[2] > bc[0] and m[1] < bc[4] and m[3] > bc[1]: box[t] = m
BX = np.array(list(box.values())); T = np.array(list(box)); print(name, 'tiles in range', len(box), flush=True)
def hit(k):
    d, x, y, z = map(int, k.split('-')); s = size / 2 ** d; X, Y = b[0] + x * s, b[1] + y * s; return bool(((X < BX[:, 2]) & (X + s > BX[:, 0]) & (Y < BX[:, 3]) & (Y + s > BX[:, 1])).any())
nodes, todo = {}, ['0-0-0-0'] if len(box) else []
with ThreadPoolExecutor(24) as ex:
    while todo:
        nxt = []
        for h in ex.map(lambda k: raw(f'{B}/ept-hierarchy/{k}.json').json(), todo):
            for k, n in h.items():
                if int(k.split('-')[0]) > DEPTH or not hit(k): continue
                if n == -1: nxt.append(k)
                elif n > 0: nodes[k] = n
        todo = nxt
print('nodes', len(nodes), 'points', round(sum(nodes.values()) / 1e6, 1), 'M', flush=True)
N = 64; idx = np.full((N, N), -1); 
for i, (c, r) in enumerate(T): idx[r, c] = i
top = np.full((len(T), TS * TS), -9999, 'f4'); hits = np.zeros((len(T), TS * TS), 'u1'); lock = threading.Lock(); local = threading.local(); done = [0]; W0, N0 = ROOTB['west'], ROOTB['north']
def one(k):
    if not hasattr(local, 't'): local.t = Transformer.from_crs(3857, CRS, always_xy=True)
    las = laspy.read(io.BytesIO(raw(f'{B}/ept-data/{k}.laz').content)); c = np.asarray(las.classification); m = (c != 7) & (c != 18); x, y = local.t.transform(np.asarray(las.x)[m], np.asarray(las.y)[m]); z = np.asarray(las.z)[m].astype('f4')
    i, j = np.floor(x - W0).astype(int), np.floor(N0 - y).astype(int); m = (i >= 0) & (j >= 0) & (i < N * TS) & (j < N * TS); i, j, z = i[m], j[m], z[m]; t = idx[j // TS, i // TS]; m = t >= 0; q = t[m] * TS * TS + (j[m] % TS) * TS + i[m] % TS; z = z[m]
    if len(q):
        o = np.lexsort((z, q)); q, z = q[o], z[o]; last = np.r_[q[1:] != q[:-1], True]; q, z = q[last], z[last]
        with lock: top.reshape(-1)[q] = np.maximum(top.reshape(-1)[q], z); hits.reshape(-1)[q] = 1
    with lock:
        done[0] += 1
        if done[0] % 1000 == 0: print('  ', done[0], flush=True)
with ThreadPoolExecutor(10) as ex: list(ex.map(one, nodes))
cov = hits.mean(1) if len(T) else []
for i, (c, r) in enumerate(T): np.save(D / f'{c}_{r}.npy', top[i].reshape(TS, TS))
print('covered tiles', int((np.array(cov) > .5).sum()), 'of', len(T), 'mean cells with a return', round(float(np.mean(cov)), 2) if len(T) else 0)
record('point_cloud', title='USGS 3DEP lidar point clouds', source='https://s3-us-west-2.amazonaws.com/usgs-lidar-public/', projects=AREA['lidar_points'], date='2017 (Indiana) and 2019 (Ohio)', resolution='highest return per square metre', license='Public domain (U.S. Government)')
