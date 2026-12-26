"""Pack everything for the app (web/public/data).
Data files are real PNG pictures with one grey value per byte: the browser gets lossless, compressed bytes from any web host.
  root.png             heights for the whole area at 32 m         era_<name>.png   land cover class, then crop and tone, 16 m
  m_<col>_<row>.png    heights for 8,192 m squares at 8 m         layers.png       watershed, wetlands and soils, 16 m
  p_<col>_<row>.png    one 1,024 m pack: up to four 512 m tiles with 1 m heights and ground cover, water, trees
  *.webp               aerial imagery (present day only)
  app.json             creek line, stops, eras, streams, roads, sources
"""
import struct, sys, zlib
from multiprocessing import Pool
from common import *
import numpy as np, rasterio
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from shapely.geometry import shape, LineString, box
from shapely.ops import linemerge, unary_union
O, R = AREA['origin'], AREA['root']; TW = WORK / 'tiles'; Q0, Q1 = 230., .005; tiles, _ = corridor(); TSET = set(tiles)
def png(name, data, width=4096):
    data = bytes(data); h = -(-len(data) // width); data += bytes(h * width - len(data)); rows = b''.join(b'\0' + data[i * width:(i + 1) * width] for i in range(h)); ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    b = b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', width, h, 8, 0, 0, 0, 0)) + ch(b'IDAT', zlib.compress(rows, 9)) + ch(b'IEND', b''); (OUT / name).write_bytes(b); return len(b)
def grad(q, mask): p = np.zeros((q.shape[0] + 1, q.shape[1] + 1), 'i8'); p[1:, 1:] = q; return ((q - (p[1:, :-1] + p[:-1, 1:] - p[:-1, :-1])) & mask)
def pack_h(a): d = grad(np.clip(np.round((a - Q0) / Q1), 0, 65535).astype('i8'), 0xffff).astype('<u2').tobytes(); return d[0::2] + d[1::2]
def pack8(a): return grad(a.astype('i8'), 0xff).astype('u1').tobytes()
# ---------- heights ----------
dem = rasterio.open(RAW / 'dem10_basin.tif'); z10 = dem.read(1); db = dem.bounds; s10 = lambda e, n: nd.map_coordinates(z10, [(db.top - n) / 10 - .5, (e - db.left) / 10 - .5], order=1, mode='nearest')
NT = R['size'] // TS; tm = np.zeros((NT + 2, NT + 2), bool)
for c, r in tiles: tm[r + 1, c + 1] = True
class Z:                                                    # 1 m heights with a 2 m border
    c = {}
    def __class_getitem__(k, t):
        if t not in k.c:
            if len(k.c) > 40: k.c.pop(next(iter(k.c)))
            k.c[t] = np.load(TW / f'{t[0]}_{t[1]}.npz')['zb']
        return k.c[t]
def height(e, n):
    """Lidar inside the corridor, 10 m model outside, blended over the last 60 m so tiles always agree."""
    a = s10(e, n).astype('f8'); x, y = e - R['west'], R['north'] - n; c, r = np.floor(x / TS).astype(int), np.floor(y / TS).astype(int); u, v = x - c * TS, y - r * TS; I = lambda dc, dr: tm[np.clip(r + dr + 1, 0, NT + 1), np.clip(c + dc + 1, 0, NT + 1)]; ins = I(0, 0)
    # points on a shared edge belong to whichever side has a tile
    for dc, dr, m in ((-1, 0, u == 0), (0, -1, v == 0), (-1, -1, (u == 0) & (v == 0))): k = ~ins & m & I(dc, dr); c, r, u, v = np.where(k, c + dc, c), np.where(k, r + dr, r), np.where(k, u - dc * TS, u), np.where(k, v - dr * TS, v); ins = ins | k
    I = lambda dc, dr: tm[np.clip(r + dr + 1, 0, NT + 1), np.clip(c + dc + 1, 0, NT + 1)]; edge = np.full(e.shape, 60.)
    for dc, dr, d in ((-1, 0, u), (1, 0, TS - u), (0, -1, v), (0, 1, TS - v), (-1, -1, np.hypot(u, v)), (1, -1, np.hypot(TS - u, v)), (-1, 1, np.hypot(u, TS - v)), (1, 1, np.hypot(TS - u, TS - v))): edge = np.where(I(dc, dr), edge, np.minimum(edge, d))
    t = np.clip(edge / 60, 0, 1); w = ins & (t > 0); k = r * 1000 + c
    for q in np.unique(k[w]): m = w & (k == q); b = nd.map_coordinates(Z.__class_getitem__((int(q % 1000), int(q // 1000))), [v[m] + 1.5, u[m] + 1.5], order=1, mode='nearest'); a[m] = a[m] * (1 - t[m]) + b * t[m]
    return a
def grid(w, n, size, step, border=0): k = np.arange(-border, size // step + 1 + border) * step; return np.meshgrid(w + k, n - k)
C = np.load(WORK / 'creek.npz'); C = {k: C[k] for k in C.files}; ck = cKDTree(np.c_[C['x'], C['y']]); tx, ty = np.gradient(nd.gaussian_filter1d(C['x'], 5)), np.gradient(nd.gaussian_filter1d(C['y'], 5)); l = np.hypot(tx, ty); tx, ty = tx / l, ty / l
rp, rt = [], []
for f in json.loads((RAW / 'hydro_flowlines_basin.geojson').read_text())['features']:
    if f['properties'].get('gnisidlabel') == 'Saint Joseph River': p = np.array([q[:2] for q in f['geometry']['coordinates']]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; q = np.arange(0, d[-1], 4.); a = np.c_[np.interp(q, d, p[:, 0]), np.interp(q, d, p[:, 1])]; g = np.gradient(nd.gaussian_filter1d(a, 4, axis=0), axis=0) if len(a) > 2 else np.zeros_like(a); rp.append(a); rt.append(g / np.maximum(np.hypot(*g.T), 1e-6)[:, None])
rp, rt = np.vstack(rp), np.vstack(rt); rk = cKDTree(rp); MIDS = [(c, r) for r in range(4) for c in range(4)]
SPILL = float(np.interp(48.14, np.array(AREA['river_miles']['table'])[:, 0], np.array(AREA['river_miles']['table'])[:, 1]))
def tile(t):
    """Bytes of one 512 m tile: heights, ground cover, water sheet."""
    c, r = t; x0, y0, x1, y1 = tile_bounds(c, r); D = np.load(TW / f'{c}_{r}.npz'); e, n = grid(x0, y1, TS, 1, 1); P = D['planes'].copy(); P[3] = (P[3] >> 3) << 3; P[6] = (P[6] >> 3) << 3; P[7] = (P[7] >> 2) << 2; P[9] = (P[9] >> 4) << 4; P[2] = np.where((P[2] > 40) & (P[2] < 200), P[2], (P[2] >> 3) << 3); P[0] = np.where(P[0] < 200, P[0], 255)
    st = 2; ge, gn = np.meshgrid(np.arange(0, TS + 1, st), np.arange(0, TS + 1, st)); at = lambda k, o=1: nd.map_coordinates(D[k].astype('f4'), [gn + 1.5, ge + 1.5], order=o, mode='nearest'); on = at('sheet', 0) > .5; quad = on[:-1, :-1] | on[1:, :-1] | on[:-1, 1:] | on[1:, 1:]
    if quad.any():
        use = np.zeros_like(on); use[:-1, :-1] |= quad; use[1:, :-1] |= quad; use[:-1, 1:] |= quad; use[1:, 1:] |= quad; ue, un = x0 + ge[use].astype('f8'), y1 - gn[use].astype('f8'); dc, ic = ck.query(np.c_[ue, un]); dr, ir = rk.query(np.c_[ue, un]); lev = at('level'); isr, pond, side = at('river')[use], at('ponds', 0)[use] > .5, at('side')[use]; sx, sy = at('sdx')[use], at('sdy')[use]
        wr = np.clip(isr + ((dr < dc) & (dr < 60)) * 1., 0, 1); ws = np.where(dc > 9, np.clip(side * 1.5, 0, 1), 0) * (1 - wr); fx = tx[ic] * (1 - wr) + rt[ir, 0] * wr; fy = ty[ic] * (1 - wr) + rt[ir, 1] * wr; fx, fy = np.where(ws > .3, sx, fx), np.where(ws > .3, sy, fy); fl = np.hypot(fx, fy) + 1e-6; mid = np.exp(-(np.minimum(dc, 9) / 7) ** 2); spd = np.where(wr > .5, .45, np.where(ws > .3, .4, (.35 + .65 * C['riffle'][ic]) * (.35 + .65 * mid))); far = np.where(wr > .5, dr > 60, (dc > 26) & (ws <= .3)) | (pond & (dc > 14)); spd = np.where(far, .02, spd); rif = np.where((wr > .5) | far | (ws > .3), 0, C['riffle'][ic]); below = np.where((dc < 34) & (wr < .5) & ~pond, np.clip((SPILL - C['rm'][ic]) * 20, 0, 1), 0); below = np.maximum(below, np.where((wr > .5) & (un < C['y'][-1] + 30), .35, 0))
        idx = np.full(on.shape, -1, 'i4'); idx[use] = np.arange(use.sum()); q = np.argwhere(quad); a, b, c_, d = (idx[q[:, 0] + i, q[:, 1] + j] for i, j in ((0, 0), (0, 1), (1, 0), (1, 1))); tri = np.stack([a, c_, b, b, c_, d], 1).astype('<u2'); shade = nd.map_coordinates(nd.uniform_filter(P[3].astype('f4'), 25), [gn[use] - .5, ge[use] - .5], order=1, mode='nearest') * 1.6
        h = np.round((lev[use] - Q0) / Q1).astype('<u2').tobytes(); cols = [(ge[use] / 2).clip(0, 255), (gn[use] / 2).clip(0, 255), np.round(fx / fl * 127) + 128, np.round(-fy / fl * 127) + 128, spd * 255, rif * 255, shade.clip(0, 255), below * 255]; edge = (ge[use] == TS).astype('u1') | ((gn[use] == TS).astype('u1') << 1); w = struct.pack('<II', use.sum(), len(tri) * 6) + h[0::2] + h[1::2] + edge.tobytes() + b''.join(np.clip(q, 0, 255).astype('u1').tobytes() for q in cols); q = tri.reshape(-1).astype('i4'); q = (np.diff(q, prepend=0) & 0xffff).astype('<u2').tobytes(); w += q[0::2] + q[1::2]
    else: w = struct.pack('<II', 0, 0)
    return pack_h(height(e, n)) + b''.join(pack8(p) for p in P) + w
def trees(t, T):
    x0, y0, x1, y1 = tile_bounds(*t); m = (T[:, 0] >= x0) & (T[:, 0] < x1) & (T[:, 1] > y0) & (T[:, 1] <= y1); T = T[m]; h = np.round((height(T[:, 0], T[:, 1]) - Q0) / Q1).astype('<u2').tobytes(); xy = [np.round((T[:, 0] - x0) / TS * 65535).astype('<u2').tobytes(), np.round((y1 - T[:, 1]) / TS * 65535).astype('<u2').tobytes()]
    return struct.pack('<I', len(T)) + b''.join(b[0::2] + b[1::2] for b in xy + [h]) + b''.join(np.clip(v, a, 255).astype('u1').tobytes() for v, a in ((T[:, 3] * 6, 1), (T[:, 4] * 20, 1), (T[:, 5], 0), (T[:, 6] * 255, 0), (T[:, 7] * 255, 0)))
def pack(k):
    """One 1,024 m pack: a small index, then the tiles. Heights of buildings and bridges travel as JSON."""
    c, r = k; mine = [(c * 2 + i, r * 2 + j) for j in (0, 1) for i in (0, 1) if (c * 2 + i, r * 2 + j) in TSET]; b0 = f'{mine[0][0] // 4 * 4}_{mine[0][1] // 4 * 4}'; T = np.load(TW / f'trees_{b0}.npy'); B = json.loads((TW / f'built_{b0}.json').read_text()); parts, idx = [], []
    for t in mine:
        rel = lambda p: [round(p[0] - O['east'], 2), round(p[1] - O['north'], 2), round(p[2], 2)]; j = json.dumps(dict(buildings=[b for q, b in B['buildings'] if tuple(q) == t], bridges=[dict(name=b['name'], a=rel(b['a']), b=rel(b['b']), half=b['half'], length=round(b['length'], 1), kind=b['kind']) for q, b in B['bridges'] if tuple(q) == t]), separators=(',', ':')).encode()
        a, w, j = tile(t), trees(t, T), j; idx.append((t[0], t[1], len(a), len(w), len(j))); parts += [a, w, j]
    n = png(f'p_{c}_{r}.png', struct.pack('<I', len(idx)) + b''.join(struct.pack('<5I', *i) for i in idx) + b''.join(parts)); return k, n
def mid(k): c, r = k; e, n = grid(R['west'] + c * 8192, R['north'] - r * 8192, 8192, 8, 1); return png(f'm_{c}_{r}.png', pack_h(height(e, n)))
def pic(k):
    im = Image.new('RGB', (2048, 2048)); [im.paste(Image.open(RAW / 'img4' / f'{k[0] * 2 + i}_{k[1] * 2 + j}.png'), (i * 1024, j * 1024)) for i in (0, 1) for j in (0, 1)]; im.save(OUT / f'm_{k[0]}_{k[1]}.webp', quality=78, method=5); return (OUT / f'm_{k[0]}_{k[1]}.webp').stat().st_size, im.resize((512, 512), Image.BOX)
if __name__ == '__main__':
    what = sys.argv[1:] or ['packs', 'wide']; packs = list(dict.fromkeys((c // 2, r // 2) for c, r in tiles))
    with Pool(4) as p:
        if 'packs' in what:
            for f in OUT.glob('p_*.png'): f.unlink()
            s = [n for _, n in p.imap_unordered(pack, packs)]; print('packs', len(s), round(sum(s) / 1e6, 1), 'MB, largest', round(max(s) / 1e6, 2), flush=True)
        if 'wide' in what:
            wb = shape(json.loads((RAW / 'wbd_huc10.geojson').read_text())['features'][0]['geometry']).buffer(500); ms = [k for k in MIDS if box(*tile_bounds(k[0] * 16, k[1] * 16, 16)).intersects(wb)]; s = p.map(mid, ms); im = p.map(pic, MIDS); big = Image.new('RGB', (2048, 2048)); [big.paste(i, (c * 512, r * 512)) for (c, r), (_, i) in zip(MIDS, im)]; big.save(OUT / 'root.webp', quality=82, method=6)
            for k in MIDS:
                if k not in ms: (OUT / f'm_{k[0]}_{k[1]}.webp').unlink()
            e, n = grid(R['west'], R['north'], R['size'], 32, 1); a = png('root.png', pack_h(height(e, n))); E = np.load(WORK / 'eras.npz'); es = [png(f'era_{k}.png', E['cls'][i].tobytes() + E['field'][i].tobytes()) for i, k in enumerate(E['names'])]; ly = png('layers.png', E['layers'].tobytes()); print('8 m squares', ms, round(sum(s) / 1e6, 1), 'MB; root', round(a / 1e6, 2), 'eras', [round(v / 1e3) for v in es], 'KB, layers', round(ly / 1e3), 'KB')
