"""Work out the creek channel, water surface, riffles, trees and ground cover for the stretch.
Input: gis/raw. Output: gis/work rasters and vectors that 80_tiles.py packs for the app."""
from common import *
import numpy as np, rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as nd
from scipy.optimize import isotonic_regression
from scipy.spatial import cKDTree
from skimage.segmentation import watershed, felzenszwalb
from skimage.feature import peak_local_max
from shapely import STRtree
from shapely.geometry import shape, LineString, Polygon, box
rng = np.random.default_rng(7)
x0, y0, x1, y1 = STRETCH; W, H = round(x1 - x0), round(y1 - y0); T = from_origin(x0, y1, 1, 1)
rd = lambda n: rasterio.open(RAW / n).read()
gj = lambda n: json.loads((RAW / n).read_text())['features']
burn = lambda shapes, touched=False: rasterize(shapes, (H, W), transform=T, all_touched=touched, dtype='uint8').astype(bool) if shapes else np.zeros((H, W), bool)
z = rd('dem1_stretch.tif')[0]; top = rd('top1_stretch.tif')[0]; img = rd('imagery_stretch.tif').transpose(1, 2, 0)
at = lambda a, x, y, order=1: nd.map_coordinates(a, [y1 - np.asarray(y) - .5, np.asarray(x) - x0 - .5], order=order, mode='nearest')

# ---------- Fish Creek centreline: USGS line for river miles, lidar channel for position ----------
F = sorted([f for f in gj('hydro_flowlines_stretch.geojson') if f['properties'].get('gnisidlabel') == 'Fish Creek' and f['properties']['pathlength'] is not None], key=lambda f: -f['properties']['hydrosequence'])
P = []
for f in F:
    for q in f['geometry']['coordinates']:
        if not P or np.hypot(q[0] - P[-1][0], q[1] - P[-1][1]) > .01: P.append(q[:2])
P = np.array(P); d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; s = np.arange(0, d[-1], 1.); X, Y = np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1]); togo = d[-1] - s
keep = (X > x0 + 40) & (X < x1 - 40); X, Y, togo = X[keep], Y[keep], togo[keep]
o = np.arange(-22, 22.1, 1)
def frame(X, Y, g=4):
    tx, ty = np.gradient(nd.gaussian_filter1d(X, g)), np.gradient(nd.gaussian_filter1d(Y, g)); l = np.hypot(tx, ty); return tx / l, ty / l
for it, reach in ((0, 18), (1, 8)):                       # pull the line onto the middle of the wet channel, twice
    tx, ty = frame(X, Y); nx, ny = -ty, tx
    cs = at(z, X[:, None] + nx[:, None] * o, Y[:, None] + ny[:, None] * o); near = np.abs(o) <= reach
    m = np.where(near, cs, 9999).min(1); m = nd.minimum_filter1d(nd.median_filter(m, 31), 9)
    off = np.zeros(len(X))
    for i in range(len(X)):
        low = (cs[i] < m[i] + .22) & near
        if not low.any(): off[i] = np.nan; continue
        lab, n = nd.label(low); k = max(range(1, n + 1), key=lambda k: (lab == k).sum() - .35 * np.abs(o[lab == k]).min()); off[i] = o[lab == k].mean()
    ok = ~np.isnan(off); off = np.interp(np.arange(len(X)), np.flatnonzero(ok), off[ok]); off = nd.gaussian_filter1d(nd.median_filter(off, 15), 6)
    X, Y = X + nx * off, Y + ny * off
X, Y = nd.gaussian_filter1d(X, 5), nd.gaussian_filter1d(Y, 5); tx, ty = frame(X, Y); nx, ny = -ty, tx
cs = at(z, X[:, None] + nx[:, None] * o, Y[:, None] + ny[:, None] * o)
raw_ws = np.percentile(np.where(np.abs(o) <= 6, cs, np.nan)[:, np.abs(o) <= 6], 20, axis=1)
ws = isotonic_regression(nd.median_filter(raw_ws, 21), increasing=False).x; ws = nd.gaussian_filter1d(ws, 12); ws = np.minimum.accumulate(ws)
slope = -np.gradient(nd.gaussian_filter1d(ws, 14)); riffle = np.clip((slope - .0007) / .0016, 0, 1); riffle = nd.gaussian_filter1d(riffle, 6)
print('fall', round(ws[0] - ws[-1], 2), 'm over', len(ws), 'm =', round((ws[0] - ws[-1]) / .3048 / (len(ws) / 1609.34), 2), 'ft per mile; riffle share', round((riffle > .4).mean(), 2))

# ---------- water masks ----------
tree = cKDTree(np.c_[X, Y]); yy, xx = np.mgrid[0:H, 0:W]; gx, gy = x0 + xx + .5, y1 - yy - .5
line = burn([LineString(np.c_[X, Y])], True); dist = nd.distance_transform_edt(~line); near = dist < 26
dd, ii = tree.query(np.c_[gx[near], gy[near]]); wsf = np.full((H, W), np.nan, 'f4'); wsf[near] = ws[ii]; rif = np.zeros((H, W), 'f4'); rif[near] = riffle[ii]
rough = near & (z < np.nan_to_num(wsf, nan=-99) + .2); rough = nd.binary_opening(rough, iterations=1) | (dist < 2.2)
lab, _ = nd.label(rough); ids = np.unique(lab[line]); creek = np.isin(lab, ids[ids > 0]) & (dist < 20); creek = nd.binary_closing(creek, iterations=2); creek = nd.binary_fill_holes(creek) & (dist < 20)
river_poly = [shape(f['geometry']) for f in gj('hydro_waterbodies_stretch.geojson') if f['properties'].get('featuretypelabel') == 'River']; river = burn(river_poly)
ponds = burn([shape(f['geometry']) for f in gj('hydro_waterbodies_stretch.geojson') if f['properties'].get('featuretypelabel') == 'Lake'])
creek &= ~nd.binary_erosion(river, iterations=1); 
# flat open water in the lidar (hydro-flattened ponds and river)
flat = (nd.maximum_filter(z, 5) - nd.minimum_filter(z, 5)) < .004; lab, n = nd.label(flat); sz = nd.sum(flat, lab, range(1, n + 1)); still = np.isin(lab, 1 + np.flatnonzero(sz > 350)); still = nd.binary_dilation(still, iterations=2) & (nd.maximum_filter(z, 3) - nd.minimum_filter(z, 3) < .08)
ponds = (ponds | still) & ~river & ~creek
rz = z.copy(); river_ws = nd.gaussian_filter(np.where(river, z, 0), 6) / np.maximum(nd.gaussian_filter(river.astype('f4'), 6), 1e-3)
w_level = np.full((H, W), np.nan, 'f4'); w_level[creek] = wsf[creek]; w_level[river] = river_ws[river]
lab, n = nd.label(ponds, np.ones((3, 3)))
for k, sl in enumerate(nd.find_objects(lab), 1): 
    m = lab[sl] == k; w_level[sl][m] = np.median(z[sl][m])
water = creek | river | ponds
# spread the level a little past the bank so the water sheet meets the terrain
_, (iy, ix) = nd.distance_transform_edt(np.isnan(w_level), return_indices=True); w_wide = w_level[iy, ix]

# ---------- estimated bed under the water (lidar does not see through water) ----------
inn = nd.distance_transform_edt(water); n1 = nd.gaussian_filter(rng.standard_normal((H, W)), 5); n1 /= n1.std(); n2 = nd.gaussian_filter(rng.standard_normal((H, W)), 1.2); n2 /= n2.std()
deep = np.where(river, 2.2, np.where(ponds, 2.0, .95 - .72 * rif)); shape_f = 1 - np.exp(-np.maximum(inn - .5, 0) / np.where(river, 5., np.where(ponds, 5., 2.3)))
bed = w_wide - np.maximum(.06, deep * shape_f * (1 + .18 * n1)) + .025 * n2 * (1 + rif)
zb = np.where(water, np.minimum(z, bed), z).astype('f4')
edge = nd.gaussian_filter(zb, .8); band = nd.binary_dilation(water, iterations=2) & ~nd.binary_erosion(water, iterations=2); zb[band] = edge[band]
land_near = ~water & nd.binary_dilation(water, iterations=2); zb[land_near] = np.maximum(zb[land_near], (w_wide + .02)[land_near])

# ---------- roads, buildings ----------
osm = gj('osm_stretch.geojson'); K = {'motorway': (5.5, 1), 'trunk': (3.8, 1), 'primary': (3.7, 1), 'secondary': (3.3, 1), 'tertiary': (3.1, 1), 'residential': (3.0, 1), 'unclassified': (2.9, 1), 'service': (1.7, 2), 'track': (1.4, 2), 'living_street': (2.6, 1)}
roads = []
for f in osm:
    p = f['properties']; k = p.get('highway')
    if k not in K: continue
    hw, surf = K[k]
    if p.get('surface') in ('gravel', 'unpaved', 'dirt', 'compacted', 'fine_gravel', 'ground'): surf = 2
    if k == 'service' and p.get('surface') in ('asphalt', 'concrete', 'paved'): surf = 1
    roads.append((LineString(f['geometry']['coordinates'] if f['geometry']['type'] == 'LineString' else f['geometry']['coordinates'][0]), hw, surf, k, p))
road_d = np.full((H, W), 99., 'f4'); road_h = np.zeros((H, W), 'f4'); road_s = np.zeros((H, W), 'u1'); road_main = np.zeros((H, W), 'u1')
def seg_dist(g, pad=14):
    c = np.asarray(g.coords)
    for a, b in zip(c[:-1], c[1:]):
        i0, i1 = int(max(0, min(a[0], b[0]) - x0 - pad)), int(min(W, max(a[0], b[0]) - x0 + pad)); j0, j1 = int(max(0, y1 - max(a[1], b[1]) - pad)), int(min(H, y1 - min(a[1], b[1]) + pad))
        if i0 >= i1 or j0 >= j1: continue
        px, py = gx[j0:j1, i0:i1] - a[0], gy[j0:j1, i0:i1] - a[1]; vx, vy = b[0] - a[0], b[1] - a[1]; t = np.clip((px * vx + py * vy) / max(vx * vx + vy * vy, 1e-9), 0, 1); yield (slice(j0, j1), slice(i0, i1)), np.hypot(px - t * vx, py - t * vy)
for g, hw, surf, k, p in roads:
    for sl, q in seg_dist(g):
        m = q - hw < road_d[sl] - road_h[sl]; road_d[sl][m] = q[m]; road_h[sl][m] = hw; road_s[sl][m] = surf; road_main[sl][m] = k in ('primary', 'secondary', 'tertiary', 'residential') and hw >= 3
on_road = road_d < road_h + .5
blds = [Polygon(f['geometry']['coordinates'][0]) for f in osm if 'building' in f['properties'] and f['geometry']['type'] == 'Polygon']; blds = [b.buffer(0) for b in blds]; blds = [b for b in blds if b.geom_type == 'Polygon' and 12 < b.area < 20000]
tre = STRtree(blds); blds += [m for m in (shape(f['geometry']) for f in gj('msbuildings_stretch.geojson')) if m.geom_type == 'Polygon' and 14 < m.area < 20000 and not any(blds[i].intersection(m).area > 1 for i in tre.query(m))]
bmask = burn(blds); bnear = nd.binary_dilation(bmask, iterations=3)
B = []
for b in blds:

    r = b.minimum_rotated_rectangle; c = np.asarray(r.exterior.coords)[:4]; e1, e2 = c[1] - c[0], c[2] - c[1]; L1, L2 = np.hypot(*e1), np.hypot(*e2)
    if L1 < L2: e1, L1, L2 = e2, L2, L1
    cx, cy = r.centroid.x, r.centroid.y
    if not (x0 + 2 < b.bounds[0] and b.bounds[2] < x1 - 2 and y0 + 2 < b.bounds[1] and b.bounds[3] < y1 - 2): continue
    i0, i1, j0, j1 = int(b.bounds[0] - x0), int(b.bounds[2] - x0) + 1, int(y1 - b.bounds[3]), int(y1 - b.bounds[1]) + 1
    m = rasterize([b.buffer(-.7) if b.buffer(-.7).area > 4 else b], (j1 - j0, i1 - i0), transform=from_origin(x0 + i0, y1 - j0, 1, 1), all_touched=True).astype(bool); zz = z[j0:j1, i0:i1][m]; tt = top[j0:j1, i0:i1][m]; tt = tt[tt > 0]
    if len(tt) < 3: continue
    base = float(np.median(zz)); ridge, eave = float(np.percentile(tt, 92)) - base, float(np.percentile(tt, 12)) - base; rgb = np.median(img[j0:j1, i0:i1][m], 0)
    if not 2 < ridge < 45: ridge, eave = (4.5, 2.7) if b.area < 400 else (6, 5)
    eave = float(np.clip(eave, 2.1, max(2.2, ridge - .2))); simple = b.area / (L1 * L2)
    B.append(dict(x=round(cx - AREA['origin']['east'], 2), y=round(cy - AREA['origin']['north'], 2), l=round(L1, 2), w=round(L2, 2), a=round(float(np.arctan2(e1[1], e1[0])), 4), z=round(base, 2), eave=round(eave, 2), ridge=round(ridge, 2), rgb=[int(v) for v in rgb], fill=round(simple, 2), area=round(b.area),
                  ring=[[round(q[0] - AREA['origin']['east'], 2), round(q[1] - AREA['origin']['north'], 2)] for q in b.exterior.coords[:-1]] if simple < .86 or b.area > 700 else None))
(WORK / 'buildings.json').write_text(json.dumps(B)); print('buildings', len(B))

# ---------- bridges ----------
br = []
for g, hw, surf, k, p in roads:
    if p.get('bridge') != 'yes': continue
    c = np.asarray(g.coords); a, b = c[0], c[-1]; u = (b - a) / np.hypot(*(b - a)); t = np.linspace(0, 1, 60)[:, None]; q = a + (b - a) * t; tt = at(top, q[:, 0], q[:, 1], 0); za, zb_ = float(np.median(at(z, *(a - u * np.linspace(2, 8, 7)[:, None]).T))), float(np.median(at(z, *(b + u * np.linspace(2, 8, 7)[:, None]).T)))
    deck = float(np.median(tt[tt > 0])); br.append(dict(name=p.get('name') or p.get('ref'), a=[a[0], a[1], za], b=[b[0], b[1], zb_], deck=deck, half=hw + .9, length=float(np.hypot(*(b - a))))); print('bridge', br[-1])
(WORK / 'bridges.json').write_text(json.dumps(br))

# ---------- trees from the lidar canopy ----------
chm = np.where(top > 0, top - z, 0); chm[bnear | (road_d < road_h + .3) & (chm < 9)] = 0; chm = np.clip(chm, 0, 42); chm[nd.binary_dilation(burn([LineString([q['a'][:2], q['b'][:2]]).buffer(q['half'] + 2) for q in br]), iterations=1)] = 0
sm = nd.gaussian_filter(nd.grey_closing(chm, 3), .9); pk = peak_local_max(sm, min_distance=1, threshold_abs=2.2, exclude_border=3); h = sm[pk[:, 0], pk[:, 1]]; order = np.argsort(-h); pk, h = pk[order], h[order]
taken = np.zeros((H, W), bool); sel = []
for (j, i), hh in zip(pk, h):                                # taller trees keep more room
    if taken[j, i]: continue
    r = int(round(1.1 + .105 * hh)); sel.append((j, i)); a = slice(max(0, j - r), j + r + 1), slice(max(0, i - r), i + r + 1); q = np.hypot(yy[a] - j, xx[a] - i) <= r; taken[a] |= q
sel = np.array(sel); h = chm[sel[:, 0], sel[:, 1]]; h = np.maximum(h, sm[sel[:, 0], sel[:, 1]]); mk = np.zeros((H, W), 'i4'); mk[sel[:, 0], sel[:, 1]] = np.arange(1, len(sel) + 1)
seg = watershed(-sm, mk, mask=sm > 1.5); area = np.bincount(seg.ravel(), minlength=len(sel) + 1)[1:]; rad = np.sqrt(area / np.pi) * 1.12
rad = np.clip(rad, .11 * h + .5, .3 * h + 1.2)
hand = z - w_wide; wetd = nd.distance_transform_edt(~water); tj, ti = sel.T
tallwood = nd.uniform_filter((chm > 6).astype('f4'), 41)[tj, ti]; above, dw = hand[tj, ti], wetd[tj, ti]; u = rng.random(len(sel)); u2 = rng.random(len(sel))
gr = nd.uniform_filter(img.astype('f4'), (3, 3, 1))[tj, ti]; dark = gr.sum(1) < 215
sp = np.full(len(sel), 3)                                  # 0 silver maple 1 sycamore 2 cottonwood 3 oak 4 hickory 5 sugar maple 6 box elder and willow 7 pine and spruce 8 shrub
flood = (above < 2.3) & (dw < 260)
sp[flood] = np.select([u < .5, u < .62, u < .76, u < .9], [0, 1, 2, 6], 5)[flood]; bank = flood & (dw < 14) & (h > 14); sp[bank] = np.select([u < .42, u < .8], [0, 1], 2)[bank]
sp[~flood] = np.select([u < .36, u < .58, u < .86], [3, 4, 5], 0)[~flood]; yard = nd.distance_transform_edt(~bmask)[tj, ti] < 45; con = (yard & (u2 < .22) | (tallwood < .3) & (u2 < .05)) & (h > 4); sp[con] = 7
sp[(h < 7) & flood] = 6; sp[h < 3.6] = 8; inwater = water[tj, ti] & (wetd[tj, ti] == 0) & (inn[tj, ti] > 1.6)
# crowns that hang over the water: the trunk stands on the bank
_, (by, bx) = nd.distance_transform_edt(water, return_indices=True); tj2, ti2 = np.where(inwater, by[tj, ti], tj), np.where(inwater, bx[tj, ti], ti); far = inwater & (inn[tj, ti] > 9); ok = ~far & ~bmask[tj2, ti2]
E_, N_ = x0 + ti2 + rng.random(len(sel)), y1 - tj2 - rng.random(len(sel)); trees = np.c_[E_ - AREA['origin']['east'], N_ - AREA['origin']['north'], at(zb, E_, N_), h, rad, sp, u2][ok]
np.save(WORK / 'trees.npy', trees.astype('f4')); print('trees', len(trees), 'height quantiles', np.percentile(trees[:, 3], [5, 25, 50, 75, 95, 100]).round(1), 'by kind', np.bincount(trees[:, 5].astype(int), minlength=9))

# ---------- ground cover: 30 m land cover snapped to field edges seen in the imagery ----------
with rasterio.open(RAW / 'nlcd_2025.tif') as q: n30 = q.read(1); c, r = (gx - q.bounds.left) / 10, (q.bounds.top - gy) / 10; nl = n30[r.astype(int), c.astype(int)]
sg = felzenszwalb(nd.gaussian_filter(img[::2, ::2].astype('f4') / 255, (1, 1, 0)), scale=160, sigma=.6, min_size=250); sg = np.repeat(np.repeat(sg, 2, 0), 2, 1)[:H, :W]; cropf = nd.gaussian_filter((nl == 82).astype('f4'), 6)
frac = np.bincount(sg.ravel(), cropf.ravel()) / np.maximum(np.bincount(sg.ravel()), 1); crop = np.where(np.bincount(sg.ravel())[sg] > 1200, frac[sg] > .52, cropf > .5)
can = nd.gaussian_filter((chm > 2.6).astype('f4'), 1.6); near_house = nd.distance_transform_edt(~bmask) < 9
crop &= (nd.uniform_filter((chm > 1.5).astype('f4'), 5) < .12) & ~water & (road_d > road_h + 3.2) & ~near_house & (wetd > 5); crop = nd.binary_opening(crop, iterations=3); crop = nd.binary_closing(crop, iterations=2)
lab, n = nd.label(crop); sz = np.bincount(lab.ravel()); row = np.zeros((H, W), 'u1'); kind = np.zeros((H, W), 'u1'); green = (img[..., 1].astype('f4') - img[..., 0]); nf = named = 0; q_ = rasterio.open(RAW / 'cdl_stretch.tif').read(1); cdl = np.repeat(np.repeat(q_, 5, 0), 5, 1)[:H, :W]
for k, sl in enumerate(nd.find_objects(lab), 1):
    m = lab[sl] == k
    if sz[k] < 2500: crop[sl][m] = False; continue
    nf += 1; hh, ww = m.shape; g = np.median(green[sl][m]); row[sl][m] = 1 if ww > hh * 1.15 else 0; v = np.bincount(cdl[sl][m], minlength=256); v[[0, 176]] //= 3; top_ = int(v.argmax()); kind[sl][m] = 1 if top_ == 1 else 2 if top_ in (5, 26) else 3 if top_ else (3 if g > 26 else 2); named += top_ in (1, 5, 24, 26, 36, 37)
print('fields', nf, 'with a crop from the USDA map', named, 'crop share', crop.mean().round(3), 'canopy share', (can > .5).mean().round(3))
polys = lambda n, keep: [(shape(f['geometry']), v) for f in json.loads((RAW / n).read_text())['features'] if (v := keep(f['properties'])) is not None]
nwt = lambda p: next((v for k, v in p.items() if k.split('.')[-1].upper() == 'WETLAND_TYPE'), '')
ras = lambda q: rasterize(q, (H, W), transform=T, dtype='float32') if q else np.zeros((H, W), 'f4')
nwi = ras(polys('nwi_stretch.geojson', lambda p: .8 if 'Forested' in nwt(p) else 1. if 'Emergent' in nwt(p) else None)); hyd = ras(polys('ssurgo_stretch.geojson', lambda p: float(p.get('hydclprs') or 0) / 100))
print('mapped wetland share', (nwi > 0).mean().round(3), 'hydric soil share', (hyd > .5).mean().round(3))
wet = np.clip(np.maximum(nwi, np.where(np.isin(nl, (90, 95)), .35 + .4 * hyd, 0)) + np.clip(1.1 - hand / 1.3, 0, 1) * (wetd < 180), 0, 1); wet = nd.gaussian_filter(np.where(crop, 0, wet).astype('f4'), 6)
pave = nd.gaussian_filter((np.isin(nl, (23, 24)) & (img.min(2) > 120) & ~crop & (chm < 1)).astype('f4'), 1.)
np.savez_compressed(WORK / 'surfaces.npz', zb=zb, level=w_wide.astype('f4'), water=water, creek=creek, river=river, ponds=ponds, rif=rif, inn=inn.astype('f4'), wetd=wetd.astype('f4'), road_d=road_d, road_h=road_h, road_s=road_s, road_main=road_main, can=can.astype('f4'), crop=crop, row=row, kind=kind, wet=wet.astype('f4'), pave=pave.astype('f4'), bmask=bmask)
(WORK / 'creek.json').write_text(json.dumps(dict(x=X.round(2).tolist(), y=Y.round(2).tolist(), ws=ws.round(3).tolist(), rm=(togo / 1609.344).round(4).tolist(), riffle=riffle.round(3).tolist())))
