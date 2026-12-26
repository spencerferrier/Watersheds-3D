"""Pack everything for the app (web/public/data).
root.bin / mid.bin   heights for distant and middle ground, 32 m and 8 m posts
d_<col>_<row>.bin    512 m detail tiles: 1 m heights and 1 m ground cover, with a 1 post border
*.webp               aerial imagery
stretch.json         creek line, water sheet index, bridges, sources"""
import zlib, struct
from common import *
import numpy as np, rasterio
from PIL import Image
from scipy import ndimage as nd
from rasterio.transform import from_origin
S = np.load(WORK / 'surfaces.npz'); R, D, O = AREA['root'], AREA['detail']['bounds'], AREA['origin']; x0, y0, x1, y1 = STRETCH
for f in OUT.glob('*'): f.unlink()
z1 = S['zb']; H1, W1 = z1.shape
dem = rasterio.open(RAW / 'dem10_basin.tif'); z10 = dem.read(1); db = dem.bounds
def s10(e, n, sm=0):
    a = nd.gaussian_filter(z10, sm) if sm else z10; return nd.map_coordinates(a, [(db.top - n) / 10 - .5, (e - db.left) / 10 - .5], order=1, mode='nearest')
def s1(a, e, n, order=1): return nd.map_coordinates(a, [y1 - n - .5, e - x0 - .5], order=order, mode='nearest')
def grid(w, n, size, step, border=0):
    k = np.arange(-border, size // step + 1 + border) * step; return np.meshgrid(w + k, n - k)
def height(e, n, sm=0):
    """Lidar inside the detail area, 10 m model outside, blended over the last 60 m so tiles always agree."""
    a = s10(e, n, sm); ins = (e >= D[0]) & (e <= D[2]) & (n >= D[1]) & (n <= D[3]); edge = np.minimum.reduce([e - D[0], D[2] - e, n - D[1], D[3] - n])
    if ins.any(): b = s1(z1, e[ins], n[ins]); t = np.clip(edge[ins] / 60, 0, 1); a[ins] = a[ins] * (1 - t) + b * t
    return a
Q0, Q1 = 230., .0025                                         # metres = Q0 + value * Q1
def pack_h(a):
    q = np.clip(np.round((a - Q0) / Q1), 0, 65535).astype('<u2'); dl = np.diff(q.astype('i4'), axis=1, prepend=0); dl[:, 0] = np.diff(q[:, 0].astype('i4'), prepend=0); return (dl & 0xffff).astype('<u2')
def split(a): b = a.tobytes(); return b[0::2] + b[1::2]        # low bytes then high bytes, compresses better
def put(name, *parts): c = zlib.compress(b''.join(parts), 9); (OUT / name).write_bytes(c); return len(c)
sizes = {}
e, n = grid(R['west'], R['north'], R['size'], 32, 1); sizes['root'] = put('root.bin', split(pack_h(height(e, n))))
M = dict(west=R['west'] + 9 * 2048, north=R['north'] - 11 * 2048, size=8192)
e, n = grid(M['west'], M['north'], M['size'], 8, 1); sizes['mid'] = put('mid.bin', split(pack_h(height(e, n))))
im = Image.open(RAW / 'imagery_root.png'); im.resize((2048, 2048), Image.LANCZOS).save(OUT / 'root.webp', quality=82, method=6)

# ---------- ground cover channels, 8 bits each ----------
rdc = np.clip(S['road_d'] / 10 * 255, 0, 255)                                         # distance to road centre, 0 to 10 m
rcl = (S['road_h'] / 6 * 63).astype('u1') * (S['road_d'] < 14) + 64 * S['road_s'].astype('u1') * (S['road_d'] < 14); rcl = rcl.astype('u1')  # half width + surface
wat = np.where(S['water'], 128 + np.clip(S['inn'], 0, 15.8) * 8, 128 - np.clip(S['wetd'], 0, 16) * 8)     # signed distance to the water edge
can = S['can'] * 255; crop = nd.gaussian_filter(S['crop'].astype('f4'), .8) * 255
cat = np.where(S['crop'], S['kind'] * 2 + S['row'], 0)                                   # field kind and row direction
yy, xx = nd.distance_transform_edt(cat == 0, return_distances=False, return_indices=True); cat = cat[yy, xx] * 32
wet = S['wet'] * 255
nlr = rasterio.open(RAW / 'nlcd_2025.tif'); na = np.isin(nlr.read(1), (21, 22, 23)).astype('f4'); gyy, gxx = np.mgrid[0:H1, 0:W1]; na = nd.map_coordinates(nd.gaussian_filter(na, .8), [(nlr.bounds.top - (y1 - gyy - .5)) / 10 - .5, (x0 + gxx + .5 - nlr.bounds.left) / 10 - .5], order=1)
lawn = np.maximum((na > .45), nd.distance_transform_edt(~S['bmask']) < 22) & ~S['crop'] & (S['wet'] < .5); pav = np.where(S['pave'] > .5, 255, nd.gaussian_filter(lawn.astype('f4'), 1) * 110)       # 0 to 110 mown grass, 255 pavement
chan = [rdc, rcl, np.clip(wat, 0, 255), can, crop, cat, wet, pav]; nearest = {1, 5}
im1 = rasterio.open(RAW / 'imagery_stretch.tif').read().transpose(1, 2, 0).astype('f4')
nc, nr = (D[2] - D[0]) // 512, (D[3] - D[1]) // 512; tot = 0
for r in range(nr):
    for c in range(nc):
        w, t = D[0] + c * 512, D[3] - r * 512; e, n = grid(w, t, 512, 1, 1); hh = pack_h(height(e, n))
        ce, cn = np.meshgrid(w + np.arange(512) + .5, t - np.arange(512) - .5); planes = [np.round(s1(np.asarray(a, 'f4'), ce, cn, 0 if k in nearest else 1)).astype('u1').tobytes() for k, a in enumerate(chan)]
        tot += put(f'd_{c}_{r}.bin', split(hh), *planes)
        i0, j0 = w - x0, y1 - t; Image.fromarray(im1[j0:j0 + 512, i0:i0 + 512].astype('u1')).save(OUT / f'd_{c}_{r}.webp', quality=84, method=6)
sizes['detail'] = tot
# mid imagery: 4 m, fetched once
f = RAW / 'imagery_mid.png'
if not f.exists():
    import io
    from concurrent.futures import ThreadPoolExecutor
    SVC = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export'; big = Image.new('RGB', (4096, 4096)); s = M['size'] / 4
    def t(c, r): return c, r, Image.open(io.BytesIO(get(SVC, dict(bbox=f"{M['west'] + c * s},{M['north'] - (r + 1) * s},{M['west'] + (c + 1) * s},{M['north'] - r * s}", bboxSR=26916, imageSR=26916, size='1024,1024', format='png24', f='image')).content)).convert('RGB')
    with ThreadPoolExecutor(4) as ex:
        for c, r, i in ex.map(lambda q: t(*q), [(c, r) for c in range(4) for r in range(4)]): big.paste(i, (c * 1024, r * 1024))
    big.save(f)
Image.open(f).resize((2048, 2048), Image.LANCZOS).save(OUT / 'mid.webp', quality=84, method=6)

# ---------- water sheet: 2 m cells near water. x, z, level, flow direction and speed, riffle ----------
C = json.loads((WORK / 'creek.json').read_text()); cx, cy, cw, rf = (np.array(C[k]) for k in ('x', 'y', 'ws', 'riffle'))
from scipy.spatial import cKDTree
tk = cKDTree(np.c_[cx, cy]); tx, ty = np.gradient(nd.gaussian_filter1d(cx, 5)), np.gradient(nd.gaussian_filter1d(cy, 5)); l = np.hypot(tx, ty); tx, ty = tx / l, ty / l
riv = [f for f in json.loads((RAW / 'hydro_flowlines_stretch.geojson').read_text())['features'] if f['properties'].get('gnisidlabel') == 'Saint Joseph River']; rp, rt = [], []
for f in riv:
    p = np.array([q[:2] for q in f['geometry']['coordinates']]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; q = np.arange(0, d[-1], 4.); a = np.c_[np.interp(q, d, p[:, 0]), np.interp(q, d, p[:, 1])]; g = np.gradient(nd.gaussian_filter1d(a, 4, axis=0), axis=0); rp.append(a); rt.append(g / np.maximum(np.hypot(*g.T), 1e-6)[:, None])
rp, rt = np.vstack(rp), np.vstack(rt); rk = cKDTree(rp)
st = 2; ge, gn = np.meshgrid(np.arange(D[0], D[2] + 1, st), np.arange(D[3], D[1] - 1, -st)); near = nd.binary_dilation(S['water'], iterations=3); on = s1(near.astype('f4'), ge, gn, 0) > .5; lev = s1(nd.gaussian_filter(S['level'], 1.5), ge, gn)
quad = on[:-1, :-1] | on[1:, :-1] | on[:-1, 1:] | on[1:, 1:]; use = np.zeros_like(on); use[:-1, :-1] |= quad; use[1:, :-1] |= quad; use[:-1, 1:] |= quad; use[1:, 1:] |= quad
ue, un = ge[use].astype('f8'), gn[use].astype('f8'); dc, ic = tk.query(np.c_[ue, un]); dr, ir = rk.query(np.c_[ue, un]); isr = s1(S['river'].astype('f4'), ue, un, 1); pond = s1(S['ponds'].astype('f4'), ue, un, 0) > .5
wr = np.clip(isr + (dr < dc) * 1., 0, 1); fx, fy = tx[ic] * (1 - wr) + rt[ir, 0] * wr, ty[ic] * (1 - wr) + rt[ir, 1] * wr; fl = np.hypot(fx, fy) + 1e-6; mid = np.exp(-(np.minimum(dc, 9) / 7) ** 2); spd = np.where(wr > .5, .45, (.35 + .65 * rf[ic]) * (.35 + .65 * mid)); far = np.where(wr > .5, dr > 45, dc > 24) | (pond & (dc > 14)); spd = np.where(far, .02, spd); rif = np.where((wr > .5) | far, 0, rf[ic])
idx = np.full(on.shape, -1, 'i4'); idx[use] = np.arange(use.sum()); q = np.argwhere(quad); a, b, c, d = idx[q[:, 0], q[:, 1]], idx[q[:, 0], q[:, 1] + 1], idx[q[:, 0] + 1, q[:, 1]], idx[q[:, 0] + 1, q[:, 1] + 1]; tri = np.c_[a, c, b, b, c, d]
cell = (q[:, 1] * st // 512) + (q[:, 0] * st // 512) * nc; order = np.argsort(cell, kind='stable'); tri, cell = tri[order], cell[order]; cnt = np.bincount(cell, minlength=nc * nr)
vb = np.zeros(len(ue), dtype=[('x', '<u2'), ('z', '<u2'), ('h', '<u2'), ('f', 'i1', 2), ('s', 'u1'), ('r', 'u1'), ('c', 'u1'), ('p', 'u1')]); vb['x'] = ue - D[0]; vb['z'] = D[3] - un; vb['h'] = np.round((lev[use] - Q0) / Q1); vb['f'][:, 0] = np.round(fx / fl * 127); vb['f'][:, 1] = np.round(-fy / fl * 127); vb['s'] = np.clip(spd * 255, 0, 255); vb['r'] = np.clip(rif * 255, 0, 255); vb['c'] = np.clip(s1(nd.uniform_filter(S['can'], 25), ue, un) * 255 * 1.6, 0, 255)
sizes['water'] = put('water.bin', struct.pack('<II', len(vb), len(tri) * 6), vb.tobytes(), tri.astype('<u4').tobytes()); print('water', len(vb), 'points', len(tri) * 2, 'triangles')

# ---------- trees: detail area from lidar, middle ground from land cover ----------
rng = np.random.default_rng(3); t = np.load(WORK / 'trees.npy').astype('f8'); E, N = t[:, 0] + O['east'], t[:, 1] + O['north']; k = (E > D[0]) & (E < D[2]) & (N > D[1]) & (N < D[3]); t = t[k]
# trunks stand on the bank, not in the water: lidar only sees the crown, which often leans over the creek
sd = nd.gaussian_filter((S['wetd'] - S['inn']).astype('f4'), 1.2); gy, gx = np.gradient(sd); sx0, sy1 = x0, y1; want = 1.3 + 1.6 * rng.random(len(t)); rad_ = np.minimum(t[:, 4] * .08, .6)
for _ in range(14):
    pj = [sy1 - (t[:, 1] + O['north']) - .5, t[:, 0] + O['east'] - sx0 - .5]; d_ = nd.map_coordinates(sd, pj, order=1, mode='nearest'); mv = d_ < want + rad_; a_, b_ = (nd.map_coordinates(g_, pj, order=1, mode='nearest') for g_ in (gx, gy)); l_ = np.hypot(a_, b_) + 1e-3; t[:, 0] += np.where(mv, a_ / l_ * .8, 0); t[:, 1] -= np.where(mv, b_ / l_ * .8, 0)
t = t[~mv]; moved = height(t[:, 0] + O['east'], t[:, 1] + O['north']); t[:, 2] = moved; near_n = len(t); print('trees dropped because no bank was near', int(mv.sum()))
nl = rasterio.open(RAW / 'nlcd_2025.tif'); a = nl.read(1); wood = np.isin(a, (41, 42, 43, 90)); g = 11.; ge, gn = np.meshgrid(np.arange(M['west'], M['west'] + M['size'], g), np.arange(M['north'] - M['size'], M['north'], g)); ge = ge + rng.random(ge.shape) * g; gn = gn + rng.random(gn.shape) * g
ins = (ge > D[0]) & (ge < D[2]) & (gn > D[1]) & (gn < D[3]); p = nd.map_coordinates(nd.gaussian_filter(wood.astype('f4'), 1), [(nl.bounds.top - gn) / 10 - .5, (ge - nl.bounds.left) / 10 - .5], order=1); pick = (p > .5) & ~ins; ge, gn = ge[pick], gn[pick]; m = len(ge); h = np.clip(rng.normal(19, 4, m), 9, 29)
low = np.isin(a, (90,))[((nl.bounds.top - gn) / 10).astype(int), ((ge - nl.bounds.left) / 10).astype(int)]; u = rng.random(m); sp = np.where(low, np.select([u < .55, u < .68, u < .84], [0, 1, 2], 6), np.select([u < .4, u < .62], [3, 4], 5))
far = np.c_[ge - O['east'], gn - O['north'], height(ge, gn), h, h * .23 + .8, sp, rng.random(m)]
def pack_t(t):
    b = np.zeros(len(t), dtype=[('x', '<u2'), ('z', '<u2'), ('y', '<u2'), ('h', 'u1'), ('r', 'u1'), ('k', 'u1'), ('u', 'u1')]); q = M['size'] / 65535
    b['x'] = np.round((t[:, 0] + O['east'] - M['west']) / q); b['z'] = np.round((M['north'] - t[:, 1] - O['north']) / q); b['y'] = np.round((t[:, 2] - Q0) / Q1); b['h'] = np.clip(t[:, 3] * 6, 1, 255); b['r'] = np.clip(t[:, 4] * 20, 1, 255); b['k'] = t[:, 5]; b['u'] = t[:, 6] * 255; return b.tobytes()
sizes['trees'] = put('trees.bin', struct.pack('<II', near_n, m), pack_t(t), pack_t(far)); print('trees', near_n, 'near', m, 'middle ground')

keep = (cx > D[0] + 1) & (cx < D[2] - 1); BR = json.loads((WORK / 'bridges.json').read_text()); B = [b for b in json.loads((WORK / 'buildings.json').read_text()) if D[0] + 8 < b['x'] + O['east'] < D[2] - 8 and D[1] + 8 < b['y'] + O['north'] < D[3] - 8]
rel = lambda p: [round(p[0] - O['east'], 2), round(p[1] - O['north'], 2), round(p[2], 2)]
can_top = nd.maximum_filter(np.maximum(rasterio.open(RAW / 'top1_stretch.tif').read(1), z1), 9)
J = dict(name=AREA['name'], origin=O, root=R, mid=M, detail=dict(west=D[0], north=D[3], cols=nc, rows=nr, size=512), q=[Q0, Q1],
 creek=dict(x=(cx[keep][::2] - O['east']).round(1).tolist(), n=(cy[keep][::2] - O['north']).round(1).tolist(), h=cw[keep][::2].round(2).tolist(), rm=np.array(C['rm'])[keep][::2].round(4).tolist(), riffle=rf[keep][::2].round(2).tolist(), top=s1(can_top, cx[keep][::2], cy[keep][::2], 0).round(1).tolist()),
 bridges=[dict(b, a=rel(b['a']), b=rel(b['b'])) for b in BR if D[0] < b['a'][0] < D[2]], buildings=B, sources=json.loads((ROOT / 'gis/SOURCES.json').read_text()))
(OUT / 'stretch.json').write_text(json.dumps(J, separators=(',', ':'))); print({k: f'{v / 1e6:.2f} MB' for k, v in sizes.items()}); print('all files', len(list(OUT.glob('*'))), f"{sum(f.stat().st_size for f in OUT.glob('*')) / 1e6:.1f} MB")
