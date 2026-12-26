"""Work out water, trees, buildings, roads and ground cover for the corridor, in blocks of 4 x 4 tiles.
Input: gis/raw and gis/work/creek.npz. Output: gis/work/tiles/<col>_<row>.npz, trees and buildings per block."""
import sys
from multiprocessing import Pool
from common import *
import numpy as np, rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as nd
from scipy.spatial import cKDTree
from skimage.segmentation import watershed, felzenszwalb
from skimage.feature import peak_local_max
from shapely import STRtree
from shapely.geometry import shape, LineString, Polygon, box
BN, PAD = 4, 192; O = AREA['origin']; OUTT = WORK / 'tiles'; OUTT.mkdir(exist_ok=True)
gj = lambda n: json.loads((RAW / n).read_text())['features']
ROAD = {'motorway': (5.5, 1), 'motorway_link': (2.6, 1), 'trunk': (3.8, 1), 'primary': (3.7, 1), 'secondary': (3.3, 1), 'tertiary': (3.1, 1), 'residential': (3.0, 1), 'unclassified': (2.9, 1), 'service': (1.7, 2), 'track': (1.4, 2), 'living_street': (2.6, 1)}
G = {}
def load():
    osm = gj('osm_basin.geojson'); roads = []
    for f in osm:
        p = f['properties']; k = p.get('highway')
        if k not in ROAD or p.get('tunnel'): continue
        hw, surf = ROAD[k]
        if p.get('surface') in ('gravel', 'unpaved', 'dirt', 'compacted', 'fine_gravel', 'ground'): surf = 2
        if k == 'service' and p.get('surface') in ('asphalt', 'concrete', 'paved'): surf = 1
        roads.append((LineString(f['geometry']['coordinates'] if f['geometry']['type'] == 'LineString' else f['geometry']['coordinates'][0]), hw, surf, k, p))
    bl = [Polygon(f['geometry']['coordinates'][0]).buffer(0) for f in osm if 'building' in f['properties'] and f['geometry']['type'] == 'Polygon']; bl = [b for b in bl if b.geom_type == 'Polygon' and 12 < b.area < 20000]; t = STRtree(bl)
    bl += [m for m in (shape(f['geometry']) for f in gj('msbuildings.geojson')) if m.geom_type == 'Polygon' and 14 < m.area < 20000 and not any(bl[i].intersection(m).area > 1 for i in t.query(m))]
    fl = gj('hydro_flowlines_basin.geojson'); trib = [shape(f['geometry']) for f in fl if (f['properties'].get('streamorder') or 0) >= 3 and f['properties'].get('gnisidlabel') not in ('Fish Creek', 'Saint Joseph River') and f['properties'].get('featuretypelabel') in ('Channel Line', 'Canal', 'Waterbody Connector')]
    wb = gj('hydro_waterbodies_basin.geojson'); lab = lambda s: [shape(f['geometry']).buffer(0) for f in wb if f['properties'].get('featuretypelabel') == s]
    nwt = lambda p: next((v for k, v in p.items() if k.split('.')[-1].upper() == 'WETLAND_TYPE'), '')
    nwi = [(shape(f['geometry']).buffer(0), .8 if 'Forested' in nwt(f['properties']) else 1.) for f in gj('nwi_basin.geojson') if 'Forested' in nwt(f['properties']) or 'Emergent' in nwt(f['properties'])]
    soil = [(shape(f['geometry']).buffer(0), float(f['properties'].get('hydclprs') or 0) / 100) for f in gj('ssurgo_basin.geojson') if float(f['properties'].get('hydclprs') or 0) > 9]
    for k, v in dict(roads=roads, blds=bl, trib=trib, river=lab('River'), lake=lab('Lake') + lab('Reservoir')).items(): G[k] = v
    for k, g in (('roads', [r[0] for r in roads]), ('blds', bl), ('trib', trib), ('river', G['river']), ('lake', G['lake']), ('nwi', [n[0] for n in nwi]), ('soil', [s[0] for s in soil])): G['t_' + k] = STRtree(g)
    G['nwi'], G['soil'] = nwi, soil; G['creek'] = np.load(WORK / 'creek.npz'); G['creek'] = {k: G['creek'][k] for k in G['creek'].files}; G['creek']['half'] = np.interp(G['creek']['rm'], [0, 6, 12, 22, 30, 32, 34.5], [20, 18, 13, 9, 6, 3, 1.7]); G['creek']['width'] = np.minimum(G['creek']['width'], 2 * G['creek']['half']); G['ctree'] = cKDTree(np.c_[G['creek']['x'], G['creek']['y']])
    for n in ('nlcd_2025', 'cdl_basin'):
        with rasterio.open(RAW / f'{n}.tif') as d: G[n] = d.read(1)
    # one field = one connected patch of the same crop on the USDA map; its long side sets the row direction
    q = G['cdl_basin']; row = np.zeros(q.shape, 'u1')
    for v in (1, 5, 24, 26, 36, 37):
        lab_, n = nd.label(q == v)
        for k, sl in enumerate(nd.find_objects(lab_), 1): h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start; row[sl][lab_[sl] == k] = w > h * 1.15
    G['row10'] = row; r = np.random.default_rng(7); G['n1'] = nd.gaussian_filter(r.standard_normal((2048, 2048)), 5, mode='wrap'); G['n2'] = nd.gaussian_filter(r.standard_normal((2048, 2048)), 1.2, mode='wrap'); G['n1'] /= G['n1'].std(); G['n2'] /= G['n2'].std()
    G['tiles'] = set(corridor()[0])
def block(a):
    c0, r0 = a; t0 = time.time(); rng = np.random.default_rng(c0 * 1000 + r0); x0, y0, x1, y1 = tile_bounds(c0, r0, BN, PAD); W = H = x1 - x0; T = from_origin(x0, y1, 1, 1); here = box(x0, y0, x1, y1); mine = [t for t in G['tiles'] if c0 <= t[0] < c0 + BN and r0 <= t[1] < r0 + BN]
    burn = lambda s, touched=False, dt='uint8': rasterize(s, (H, W), transform=T, all_touched=touched, dtype=dt) if s else np.zeros((H, W), dt)
    pick = lambda k: [G[k][i] for i in G['t_' + k].query(here, predicate='intersects')]
    z = mosaic('dem1', c0, r0, BN, PAD, np.nan); hole = np.isnan(z)
    if hole.any(): j, i = nd.distance_transform_edt(hole, return_distances=False, return_indices=True); z = z[j, i]
    A, B = AREA['lidar_points']; top = mosaic(f'top1/{A}', c0, r0, BN, PAD, -9999); t2 = mosaic(f'top1/{B}', c0, r0, BN, PAD, -9999); none = nd.maximum_filter((top > 0).astype('u1'), 7) == 0; top = np.where(none, t2, top); img = mosaic('img1', c0, r0, BN, PAD, 90, 3, 1, 'u1')
    at = lambda a, x, y, order=1: nd.map_coordinates(a, [y1 - np.asarray(y) - .5, np.asarray(x) - x0 - .5], order=order, mode='nearest'); yy, xx = np.mgrid[0:H, 0:W]; gx, gy = x0 + xx + .5, y1 - yy - .5
    C = G['creek']; near_c = (C['x'] > x0 - 30) & (C['x'] < x1 + 30) & (C['y'] > y0 - 30) & (C['y'] < y1 + 30); wsf = np.full((H, W), np.nan, 'f4'); rif = np.zeros((H, W), 'f4'); hw_ = np.zeros((H, W), 'f4'); creek = np.zeros((H, W), bool); dist = np.full((H, W), 99., 'f4'); rmin = 1.4
    if near_c.any():
        runs = np.split(np.flatnonzero(near_c), np.flatnonzero(np.diff(np.flatnonzero(near_c)) > 1) + 1); line = burn([LineString(np.c_[C['x'][k], C['y'][k]]) for k in runs if len(k) > 1], True).astype(bool); dist = nd.distance_transform_edt(~line); near = dist < 26; dd, ii = G['ctree'].query(np.c_[gx[near], gy[near]]); wsf[near] = C['ws'][ii]; rif[near] = C['riffle'][ii]; hw_[near] = C['half'][ii]; rmin = 1.2 + 1.0 * float(np.clip((np.median(C['width'][near_c]) - 5) / 6, 0, 1))
        rough = near & (z < np.nan_to_num(wsf, nan=-99) + .2); rough = nd.binary_opening(rough, iterations=1) | (dist < np.minimum(rmin, np.maximum(hw_, 1))); lab, _ = nd.label(rough); ids = np.unique(lab[line]); creek = np.isin(lab, ids[ids > 0]) & (dist < hw_); creek = nd.binary_fill_holes(nd.binary_closing(creek, iterations=2)) & (dist < np.maximum(hw_, 1))
    river = burn(pick('river')).astype(bool); lake = burn(pick('lake')).astype(bool); creek &= ~nd.binary_erosion(river)
    # side streams: lowest ground near the mapped line, smoothed so it never rises downstream
    side = np.zeros((H, W), bool); sws = np.full((H, W), np.nan, 'f4'); sdir = np.zeros((H, W, 2), 'f4'); zmin = nd.minimum_filter(z, 9)
    for g in pick('trib'):
        for l in (g.geoms if hasattr(g, 'geoms') else [g]):
            s = np.arange(0, l.length, 2.); p = np.array([l.interpolate(v).coords[0][:2] for v in s]); k = (p[:, 0] > x0 + 5) & (p[:, 0] < x1 - 5) & (p[:, 1] > y0 + 5) & (p[:, 1] < y1 - 5); p = p[k]
            if len(p) < 12: continue
            lv = np.minimum.accumulate(nd.median_filter(at(zmin, p[:, 0], p[:, 1], 0), 9)); lv = nd.gaussian_filter1d(np.maximum(lv, at(zmin, p[:, 0], p[:, 1], 0) - .3), 4) + .05; d = nd.gaussian_filter1d(np.gradient(p, axis=0), 3, axis=0); d /= np.hypot(*d.T)[:, None] + 1e-6; tk = cKDTree(p); i0, i1, j0, j1 = int(max(0, p[:, 0].min() - x0 - 12)), int(min(W, p[:, 0].max() - x0 + 12)), int(max(0, y1 - p[:, 1].max() - 12)), int(min(H, y1 - p[:, 1].min() + 12)); q, i = tk.query(np.c_[gx[j0:j1, i0:i1].ravel(), gy[j0:j1, i0:i1].ravel()], distance_upper_bound=9); q = q.reshape(j1 - j0, i1 - i0); i = np.minimum(i, len(p) - 1).reshape(q.shape); m = (q < 9) & (z[j0:j1, i0:i1] < lv[i] + .12); side[j0:j1, i0:i1] |= m; v = sws[j0:j1, i0:i1]; v[m] = lv[i][m]; sdir[j0:j1, i0:i1][m] = d[i][m]
    side = nd.binary_closing(side, iterations=1) & ~creek & ~river
    rng5 = nd.maximum_filter(z, 5) - nd.minimum_filter(z, 5); lab, n = nd.label(rng5 < .004); sz = np.bincount(lab.ravel()); still = (sz[lab] > 350) & (lab > 0); still = nd.binary_dilation(still, iterations=2) & (nd.maximum_filter(z, 3) - nd.minimum_filter(z, 3) < .08); ponds = (lake | still) & ~river & ~creek; side &= ~ponds
    river_ws = nd.gaussian_filter(np.where(river, z, 0), 6) / np.maximum(nd.gaussian_filter(river.astype('f4'), 6), 1e-3); lev = np.full((H, W), np.nan, 'f4'); m = side & ~np.isnan(sws); lev[m] = sws[m]; lev[creek] = wsf[creek]; lev[river] = river_ws[river]; lab, n = nd.label(ponds, np.ones((3, 3)))
    for k, sl in enumerate(nd.find_objects(lab), 1): m = lab[sl] == k; lev[sl][m] = np.median(z[sl][m])
    side &= ~np.isnan(lev); water = creek | river | ponds | side
    if not water.any(): water[0, 0] = True; lev[0, 0] = z[0, 0]
    iy, ix = nd.distance_transform_edt(np.isnan(lev), return_distances=False, return_indices=True); wide = lev[iy, ix]
    # estimated bed under the water (lidar does not see through water)
    inn = nd.distance_transform_edt(water).astype('f4'); u, v = (gx.astype(int) % 2048), (gy.astype(int) % 2048); n1, n2 = G['n1'][v, u], G['n2'][v, u]; narrow = np.clip(rmin - 1.2, 0, 1); deep = np.where(river, 2.2, np.where(ponds, 2.0, np.where(side, .4, (.45 + .5 * narrow) - (.30 + .42 * narrow) * rif))); sh = 1 - np.exp(-np.maximum(inn - .5, 0) / np.where(river | ponds, 5., 1.4 + .9 * narrow)); bed = wide - np.maximum(.06, deep * sh * (1 + .18 * n1)) + .025 * n2 * (1 + rif)
    zb = np.where(water, np.minimum(z, bed), z).astype('f4'); e = nd.gaussian_filter(zb, .8); band = nd.binary_dilation(water, iterations=2) & ~nd.binary_erosion(water, iterations=2); zb[band] = e[band]; ln = ~water & nd.binary_dilation(water, iterations=2); zb[ln] = np.maximum(zb[ln], (wide + .02)[ln])
    # roads
    road_d = np.full((H, W), 99., 'f4'); road_h = np.zeros((H, W), 'f4'); road_s = np.zeros((H, W), 'u1'); road_o = np.zeros((H, W), 'u1')
    for i in G['t_roads'].query(here, predicate='intersects'):
        g, hw, surf, kd, p = G['roads'][i]; c = np.asarray(g.coords); old = 1 if kd in ('tertiary', 'unclassified', 'secondary', 'primary') or (kd == 'residential' and g.length > 700) else 0   # likely an old section road
        for a, b in zip(c[:-1], c[1:]):
            i0, i1 = int(max(0, min(a[0], b[0]) - x0 - 14)), int(min(W, max(a[0], b[0]) - x0 + 14)); j0, j1 = int(max(0, y1 - max(a[1], b[1]) - 14)), int(min(H, y1 - min(a[1], b[1]) + 14))
            if i0 >= i1 or j0 >= j1: continue
            px, py = gx[j0:j1, i0:i1] - a[0], gy[j0:j1, i0:i1] - a[1]; vx, vy = b[0] - a[0], b[1] - a[1]; t = np.clip((px * vx + py * vy) / max(vx * vx + vy * vy, 1e-9), 0, 1); q = np.hypot(px - t * vx, py - t * vy); sl = slice(j0, j1), slice(i0, i1); m = q - hw < road_d[sl] - road_h[sl]; road_d[sl][m] = q[m]; road_h[sl][m] = hw; road_s[sl][m] = surf; road_o[sl][m] = old
    # buildings
    blds = pick('blds'); bmask = burn(blds).astype(bool); BL = []
    for b in blds:
        r = b.minimum_rotated_rectangle; c = np.asarray(r.exterior.coords)[:4]; e1, e2 = c[1] - c[0], c[2] - c[1]; L1, L2 = np.hypot(*e1), np.hypot(*e2)
        if L1 < L2: e1, L1, L2 = e2, L2, L1
        cx, cy = r.centroid.x, r.centroid.y; t = int((cx - ROOTB['west']) // TS), int((ROOTB['north'] - cy) // TS)
        if t not in mine or not (x0 + 2 < b.bounds[0] and b.bounds[2] < x1 - 2 and y0 + 2 < b.bounds[1] and b.bounds[3] < y1 - 2): continue
        i0, i1, j0, j1 = int(b.bounds[0] - x0), int(b.bounds[2] - x0) + 1, int(y1 - b.bounds[3]), int(y1 - b.bounds[1]) + 1; m = rasterize([b.buffer(-.7) if b.buffer(-.7).area > 4 else b], (j1 - j0, i1 - i0), transform=from_origin(x0 + i0, y1 - j0, 1, 1), all_touched=True).astype(bool); tt = top[j0:j1, i0:i1][m]; tt = tt[tt > 0]
        if len(tt) < 3: continue
        base = float(np.median(z[j0:j1, i0:i1][m])); ridge, eave = float(np.percentile(tt, 92)) - base, float(np.percentile(tt, 12)) - base; rgb = np.median(img[j0:j1, i0:i1][m], 0)
        if not 2 < ridge < 45: ridge, eave = (4.5, 2.7) if b.area < 400 else (6, 5)
        eave = float(np.clip(eave, 2.1, max(2.2, ridge - .2))); simple = b.area / (L1 * L2); BL.append((t, dict(x=round(cx - O['east'], 2), y=round(cy - O['north'], 2), l=round(L1, 2), w=round(L2, 2), a=round(float(np.arctan2(e1[1], e1[0])), 4), z=round(base, 2), eave=round(eave, 2), ridge=round(ridge, 2), rgb=[int(v) for v in rgb], fill=round(simple, 2), area=round(b.area), ring=[[round(q[0] - O['east'], 2), round(q[1] - O['north'], 2)] for q in b.exterior.coords[:-1]] if simple < .86 or b.area > 700 else None)))
    # bridges: tagged ones, and any road that crosses the creek or a side stream
    BR = []
    for i in G['t_roads'].query(here, predicate='intersects'):
        g, hw, surf, kd, p = G['roads'][i]
        if p.get('bridge') and p['bridge'] != 'no': cr = [(g, g.length)]
        elif kd in ('service', 'track') or not near_c.any(): continue
        else:
            cr = []
            for k in runs:
                if len(k) < 2: continue
                l = LineString(np.c_[C['x'][k], C['y'][k]]); q = g.intersection(l)
                for pt in ([q] if q.geom_type == 'Point' else [w for w in getattr(q, 'geoms', []) if w.geom_type == 'Point']): s = g.project(pt); w_ = float(C['width'][k[np.argmin(np.hypot(C['x'][k] - pt.x, C['y'][k] - pt.y))]]) / 2 + 2.5; cr.append((LineString([g.interpolate(max(0, s - w_)), g.interpolate(min(g.length, s + w_))]), 2 * w_))
        for q, ln_ in cr:
            c = np.asarray(q.coords); a, b = c[0], c[-1]; l = np.hypot(*(b - a)); m = (a + b) / 2; t = int((m[0] - ROOTB['west']) // TS), int((ROOTB['north'] - m[1]) // TS)
            if t not in mine or l < 4 or l > 260: continue
            un = (b - a) / l; za, zc = (float(np.median(at(z, *(v + un * s * np.linspace(1, 7, 7)[:, None]).T))) for v, s in ((a, -1), (b, 1))); cw = a + (b - a) * np.linspace(0, 1, 40)[:, None]
            if not water[np.clip((y1 - cw[:, 1]).astype(int), 0, H - 1), np.clip((cw[:, 0] - x0).astype(int), 0, W - 1)].any() and min(za, zc) - float(at(z, *cw.T).min()) < 2.2: continue
            if any(np.hypot(m[0] - w['mx'], m[1] - w['my']) < 7 for _, w in BR): continue
            BR.append((t, dict(name=p.get('name') or p.get('ref'), a=[a[0], a[1], za], b=[b[0], b[1], zc], half=hw + .9, length=float(l), kind=kd, mx=float(m[0]), my=float(m[1]))))
    # cut the road bank away under bridge decks, so water runs through
    for t, q in BR:
        a, b = np.array(q['a'][:2]), np.array(q['b'][:2]); poly = LineString([a, b]).buffer(q['half'] + 1.5, cap_style=2); m = burn([poly]).astype(bool) & (dist < 12) & ~water; lim = wide + .3 + np.maximum(0, dist - inn.max() * 0 - C['width'][G['ctree'].query([q['mx'], q['my']])[1]] / 2) * .7; zb[m] = np.minimum(zb[m], lim[m])
    # trees from the lidar canopy
    chm = np.where(top > 0, top - z, 0); chm[nd.binary_dilation(bmask, iterations=3) | (road_d < road_h + .3) & (chm < 9)] = 0; chm = np.clip(chm, 0, 42)
    if BR: chm[burn([LineString([q['a'][:2], q['b'][:2]]).buffer(q['half'] + 3) for _, q in BR]).astype(bool)] = 0
    sm = nd.gaussian_filter(nd.grey_closing(chm, 3), .9); pk = peak_local_max(sm, min_distance=1, threshold_abs=2.2, exclude_border=3); h = sm[pk[:, 0], pk[:, 1]]; od = np.argsort(-h); pk, h = pk[od], h[od]; taken = np.zeros((H, W), bool); sel = []
    for (j, i), hh in zip(pk, h):                            # taller trees keep more room
        if taken[j, i]: continue
        r = int(round(1.1 + .105 * hh)); sel.append((j, i)); ja, ia = max(0, j - r), max(0, i - r); v = taken[ja:j + r + 1, ia:i + r + 1]; v |= DISC[r][ja - j + r:ja - j + r + v.shape[0], ia - i + r:ia - i + r + v.shape[1]]
    sel = np.array(sel, int).reshape(-1, 2); h = np.maximum(chm[sel[:, 0], sel[:, 1]], sm[sel[:, 0], sel[:, 1]]); mk = np.zeros((H, W), 'i4'); mk[sel[:, 0], sel[:, 1]] = np.arange(1, len(sel) + 1); seg = watershed(-sm, mk, mask=sm > 1.5); rad = np.sqrt(np.bincount(seg.ravel(), minlength=len(sel) + 1)[1:] / np.pi) * 1.12; rad = np.clip(rad, .11 * h + .5, .3 * h + 1.2)
    hand = z - wide; wetd = nd.distance_transform_edt(~water).astype('f4'); tj, ti = sel.T; tallwood = nd.uniform_filter((chm > 6).astype('f4'), 41)[tj, ti]; above, dw = hand[tj, ti], wetd[tj, ti]; u, u2 = rng.random(len(sel)), rng.random(len(sel)); sp = np.full(len(sel), 3)      # 0 silver maple 1 sycamore 2 cottonwood 3 oak 4 hickory 5 sugar maple 6 box elder and willow 7 pine and spruce 8 shrub
    flood = (above < 2.3) & (dw < 260); sp[flood] = np.select([u < .5, u < .62, u < .76, u < .9], [0, 1, 2, 6], 5)[flood]; bank = flood & (dw < 14) & (h > 14); sp[bank] = np.select([u < .42, u < .8], [0, 1], 2)[bank]; sp[~flood] = np.select([u < .36, u < .58, u < .86], [3, 4, 5], 0)[~flood]; yard = nd.distance_transform_edt(~bmask)[tj, ti] < 45; con = (yard & (u2 < .22) | (tallwood < .3) & (u2 < .05)) & (h > 4); sp[con] = 7; sp[(h < 7) & flood] = 6; sp[h < 3.6] = 8
    E_, N_ = x0 + ti + rng.random(len(sel)), y1 - tj - rng.random(len(sel)); sd = nd.gaussian_filter(wetd - inn, 1.2); gy_, gx_ = np.gradient(sd); want = 1.3 + 1.6 * rng.random(len(sel)) + np.minimum(rad * .08, .6)   # trunks stand on the bank: lidar only sees the crown, which often leans over the creek
    for _ in range(14): d_ = at(sd, E_, N_); mv = d_ < want; a_, b_ = at(gx_, E_, N_), at(gy_, E_, N_); l_ = np.hypot(a_, b_) + 1e-3; E_ = E_ + np.where(mv, a_ / l_ * .8, 0); N_ = N_ - np.where(mv, b_ / l_ * .8, 0)
    wood = nd.uniform_filter((chm > 3).astype('f4'), 31)[tj, ti]; ok = ~mv & (at(bmask.astype('f4'), E_, N_, 0) < .5); trees = np.c_[E_, N_, at(zb, E_, N_), h, rad, sp, u2, wood][ok]
    # ground cover: 30 m land cover snapped to field edges seen in the imagery
    b10 = BASIN; ii, jj = ((gx - b10[0]) / 10).astype(int), ((b10[3] - gy) / 10).astype(int); nl, cd, r10 = G['nlcd_2025'][jj, ii], G['cdl_basin'][jj, ii], G['row10'][jj, ii]
    sg = felzenszwalb(nd.gaussian_filter(img[::2, ::2].astype('f4') / 255, (1, 1, 0)), scale=160, sigma=.6, min_size=250); sg = np.repeat(np.repeat(sg, 2, 0), 2, 1)[:H, :W]; cropf = nd.gaussian_filter((nl == 82).astype('f4'), 6); cnt = np.bincount(sg.ravel()); frac = np.bincount(sg.ravel(), cropf.ravel()) / np.maximum(cnt, 1); crop = np.where(cnt[sg] > 1200, frac[sg] > .52, cropf > .5); can = nd.gaussian_filter((chm > 2.6).astype('f4'), 1.6)
    crop &= (nd.uniform_filter((chm > 1.5).astype('f4'), 5) < .12) & ~water & (road_d > road_h + 3.2) & (nd.distance_transform_edt(~bmask) > 9) & (wetd > 5); crop = nd.binary_closing(nd.binary_opening(crop, iterations=3), iterations=2); kindc = np.zeros(256, 'u1'); kindc[[1]] = 1; kindc[[5, 26]] = 2; kindc[[36, 37, 176]] = 3   # 0 small grain 1 corn 2 soybeans 3 hay and grass
    lab, n = nd.label(crop); sz = np.bincount(lab.ravel()); row = np.zeros((H, W), 'u1'); kind = np.full((H, W), 2, 'u1'); guess = 0
    for k, sl in enumerate(nd.find_objects(lab), 1):
        m = lab[sl] == k
        if sz[k] < 2500: crop[sl][m] = False; continue
        # inside one patch of open cropland, split by the crop map, smoothed to keep clean edges
        q = cd[sl]; best = np.stack([nd.gaussian_filter(np.isin(q, w).astype('f4'), 8) for w in ((24,), (1,), (5, 26), (36, 37, 176))]); pick_ = best.argmax(0); main = np.bincount(pick_[m], minlength=4).argmax()
        for v in range(4):                                  # a sliver of another crop along a field edge is map noise
            l2, n2 = nd.label((pick_ == v) & m); z2 = np.bincount(l2.ravel()); pick_[(l2 > 0) & (z2[l2] < 9000)] = main
        kind[sl][m] = pick_[m]; blank = best.max(0) < .05; guess += int((blank & m).sum()); kind[sl][m & blank] = 2; row[sl][m] = (nd.uniform_filter(r10[sl].astype('f4'), 61) > .5)[m]
    ras = lambda k: rasterize(sorted([G[k][i] for i in G['t_' + k].query(here, predicate='intersects')], key=lambda q: q[1]) or [(box(0, 0, 1, 1), 0)], (H, W), transform=T, dtype='float32'); nwi, hyd = ras('nwi'), ras('soil')
    wet = np.clip(np.maximum(nwi, np.where(np.isin(nl, (90, 95)), .35 + .4 * hyd, 0)) + np.clip(1.1 - hand / 1.3, 0, 1) * (wetd < 180), 0, 1); wet = nd.gaussian_filter(np.where(crop, 0, wet).astype('f4'), 6); pave = nd.gaussian_filter((np.isin(nl, (23, 24)) & (img.min(2) > 120) & ~crop & (chm < 1)).astype('f4'), 1.); lawn = nd.gaussian_filter(((nd.gaussian_filter(np.isin(nl, (21, 22, 23)).astype('f4'), 5) > .45) | (nd.distance_transform_edt(~bmask) < 22)).astype('f4') * ~crop * (wet < .5), 1)
    cat = np.where(crop, kind * 2 + row, 0); j, i = nd.distance_transform_edt(~crop, return_distances=False, return_indices=True) if crop.any() else (yy, xx); cat = cat[j, i] * 32; far = road_d < 14
    planes = np.stack([np.clip(road_d / 10 * 255, 0, 255), (road_h / 6 * 63).astype('u1') * far + 64 * road_s * far, np.where(water, 128 + np.clip(inn, 0, 15.8) * 8, 128 - np.clip(wetd, 0, 16) * 8).clip(0, 255), can * 255, nd.gaussian_filter(crop.astype('f4'), .8) * 255, cat, wet * 255, np.where(pave > .5, 255, lawn * 110), road_o * far, hyd * 255]).round().astype('u1')
    sd2 = (inn - wetd).astype('f4'); cantop = nd.maximum_filter(np.maximum(top, z), 9)
    sheet = nd.binary_dilation(water, iterations=3) | ((zb < wide + .8) & (wetd < 26) & (dist < 34))
    # which way the water runs, and how fast
    fx = np.zeros((H, W), 'f4'); fy = np.zeros((H, W), 'f4'); fx[side], fy[side] = sdir[side, 0], sdir[side, 1]
    for t in mine:
        a, b = (t[0] - c0) * TS + PAD, (t[1] - r0) * TS + PAD; s2 = slice(b - 2, b + TS + 3), slice(a - 2, a + TS + 3); s1 = slice(b, b + TS), slice(a, a + TS)
        np.savez(OUTT / f'{t[0]}_{t[1]}.npz', zb=zb[s2], level=nd.gaussian_filter(wide, 1.5)[s2], sheet=sheet[s2], river=river[s2], ponds=ponds[s2], side=side[s2], sdx=fx[s2], sdy=fy[s2], planes=planes[(slice(None),) + s1], sd=sd2[s1], cantop=cantop[s1], zraw=z[s1])
    keep = np.isin(((trees[:, 0] - ROOTB['west']) // TS) * 1000 + (ROOTB['north'] - trees[:, 1]) // TS, [t[0] * 1000 + t[1] for t in mine]); np.save(OUTT / f'trees_{c0}_{r0}.npy', trees[keep]); (OUTT / f'built_{c0}_{r0}.json').write_text(json.dumps(dict(buildings=BL, bridges=BR)))
    return a and (c0, r0), len(mine), int(keep.sum()), len(BL), [q['name'] for _, q in BR], round(guess / 1e4, 1), round(time.time() - t0)
DISC = {r: np.hypot(*np.mgrid[-r:r + 1, -r:r + 1]) <= r for r in range(1, 9)}
if __name__ == '__main__':
    load(); tiles, _ = corridor(); blocks = list(dict.fromkeys((c // BN * BN, r // BN * BN) for c, r in tiles)); only = [tuple(map(int, a.split(','))) for a in sys.argv[1:]]; blocks = [b for b in blocks if not only or b in only]; print('blocks', len(blocks), flush=True)
    with Pool(3) as p:
        for r in p.imap_unordered(block, blocks): print('  ', *r, flush=True)
