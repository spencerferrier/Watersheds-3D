"""Land cover for every era on one 16 m grid (gis/work/eras.npz), plus the wetland, soil and watershed layers.

1993 and today: Annual NLCD, 30 m.
2075, both:     today's map, changed only where the scenario in reference/case-fish-creek.json changes it.
Ice age, 1820:  the reconstruction in the case file (150 m cells), with its edges fitted to today's hydric soils.
1880:           the case file's farm and woodland shares, laid out on fields of the survey's section grid.
Classes: 0 forest 1 wet woods 2 open wetland 3 hay and grass 4 cropland 5 roads and yards 6 buildings and pavement 7 lakes 8 tundra and spruce
"""
from common import *
import numpy as np, rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy import ndimage as nd
from shapely.geometry import shape
K = 'FSWPCRULT'; N, P = 2048, ROOTB['size'] // 2048; T = from_origin(ROOTB['west'], ROOTB['north'], P, P); rng = np.random.default_rng(5); jj, ii = np.mgrid[0:N, 0:N]; E, Nn = ROOTB['west'] + (ii + .5) * P, ROOTB['north'] - (jj + .5) * P
gj = lambda n: json.loads((RAW / n).read_text())['features']; burn = lambda s, dt='uint8', **k: rasterize(s, (N, N), transform=T, dtype=dt, **k)
def noise(s): a = nd.gaussian_filter(rng.standard_normal((N, N)), s, mode='wrap'); return (a / a.std()).astype('f4')
nz = noise(3) * .5 + noise(9) * .6 + noise(26) * .5; wx, wy = noise(7), noise(7)
W = burn([(shape(f['geometry']), 1) for f in gj('wbd_huc10.geojson')]).astype(bool)
soil = gj('ssurgo_basin.geojson'); has = burn([(shape(f['geometry']), 1) for f in soil]).astype(bool); hyd = burn([(shape(f['geometry']), float(f['properties'].get('hydclprs') or 0) / 100) for f in soil], 'float32'); very = burn([(shape(f['geometry']), float('Very poorly' in (f['properties'].get('drclassdcd') or ''))) for f in soil], 'float32'); hyd, very = nd.gaussian_filter(np.where(has, hyd, .3), 1.2), nd.gaussian_filter(np.where(has, very, .1), 1.2)
nwt = lambda p: next((v for k, v in p.items() if k.split('.')[-1].upper() == 'WETLAND_TYPE'), ''); wc = {'Freshwater Forested/Shrub Wetland': 1, 'Freshwater Emergent Wetland': 2, 'Freshwater Pond': 3, 'Lake': 3}; nwi = burn([(shape(f['geometry']), wc[nwt(f['properties'])]) for f in gj('nwi_basin.geojson') if nwt(f['properties']) in wc])
fl = gj('hydro_flowlines_basin.geojson'); chan = burn([(shape(f['geometry']), 1) for f in fl if f['properties'].get('featuretypelabel') in ('Channel Line', 'Canal', 'Waterbody Connector')], all_touched=True).astype(bool); dch = nd.distance_transform_edt(~chan) * P; lake = burn([(shape(f['geometry']), 1) for f in gj('hydro_waterbodies_basin.geojson') if f['properties'].get('featuretypelabel') in ('Lake', 'Reservoir') and f['geometry']], all_touched=False).astype(bool)
river = burn([(shape(f['geometry']), 1) for f in gj('hydro_waterbodies_basin.geojson') if f['properties'].get('featuretypelabel') == 'River']).astype(bool)
# ---------- mapped years ----------
LUT = np.full(256, 3, 'u1')
for v, c in {41: 0, 42: 0, 43: 0, 90: 1, 95: 2, 82: 4, 21: 5, 22: 6, 23: 6, 24: 6, 11: 7}.items(): LUT[v] = c
c10, r10 = ((E - BASIN[0]) / 10).astype(int), ((BASIN[3] - Nn) / 10).astype(int); ok = (c10 >= 0) & (r10 >= 0) & (c10 < (BASIN[2] - BASIN[0]) // 10) & (r10 < (BASIN[3] - BASIN[1]) // 10); c10, r10 = c10.clip(0, (BASIN[2] - BASIN[0]) // 10 - 1), r10.clip(0, (BASIN[3] - BASIN[1]) // 10 - 1)
nl = lambda y: LUT[rasterio.open(RAW / f'nlcd_{y}.tif').read(1)][r10, c10]; today, y93 = nl(2025), nl(1993)
# ---------- the case file, warped a little so its 150 m squares do not show ----------
case = json.loads((ROOT / 'reference/case-fish-creek.json').read_text()); g = AREA['reference_grid']; nx, ny = case['terrain']['nx'], case['terrain']['ny']; cov = {e['short']: np.array([K.index(ch) for ch in e['cover']], 'u1').reshape(ny, nx) for e in case['eras']}
u, v = (E - g['west']) / g['cell'] - .5, (g['north'] - Nn) / g['cell'] - .5                 # cell centres
def smooth(m, amp=.45): return nd.map_coordinates(m.astype('f4'), [v + wy * amp, u + wx * amp], order=1, mode='nearest')
def score(e, cls, amp=.45): return smooth(cov[e] == cls, amp)
drn = np.array(case['terrain']['drain']).reshape(ny, nx) >= 0
def settle(s, e, keep=None):
    """Pick the class with the highest score, after small offsets that bring the watershed's totals to the case file's shares."""
    k = list(s); q = np.stack([s[c] for c in k]).astype('f4'); keep = W & ~big if keep is None else keep; want = np.array([np.mean(cov[e][drn] == c) for c in k]); want /= want.sum(); add = np.zeros(len(k), 'f4'); w = q[:, keep][:, ::3]
    for _ in range(60): have = np.bincount((w + add[:, None]).argmax(0), minlength=len(k)) / w.shape[1]; add += (want - have).astype('f4') * .5
    return np.array(k, 'u1')[(q + add[:, None, None]).argmax(0)]
lab_, n_ = nd.label(lake); big = np.bincount(lab_.ravel())[lab_] * P * P > 30000; big &= lake                  # farm ponds are modern; lakes over about 7 acres are kept in every era, but see Hamilton Lake below
wetb = (hyd - .45) * .9 + nz * .10; ice = settle({8: score('Ice age', 8) + nz * .04, 2: score('Ice age', 2) + wetb * .5}, 'Ice age'); y1820 = settle({0: score('1820', 0) + nz * .03, 1: score('1820', 1) + wetb * .75, 2: score('1820', 2) + (very - .4) * .55 + wetb * .2}, '1820')
# ---------- section grid, fitted to the mapped roads, one for each state ----------
from pyproj import Transformer
sl = Transformer.from_crs(4326, 26916, always_xy=True); a_, b_ = sl.transform(-84.806, 41.4437), sl.transform(-84.806, 41.69); ohio = E > a_[0] + (Nn - a_[1]) / (b_[1] - a_[1]) * (b_[0] - a_[0]); M = 1609.344; gu, gv = np.zeros((N, N)), np.zeros((N, N)); roads = [q for q in gj('osm_basin.geojson') if q['properties'].get('highway') in ('tertiary', 'unclassified', 'residential', 'secondary') and q['geometry']['type'] == 'LineString']
for st in (0, 1):
    S = []
    for q in roads:
        c = np.array(q['geometry']['coordinates'])
        for p, r in zip(c[:-1], c[1:]):
            m, l = (p + r) / 2, np.hypot(*(r - p))
            if l > 120 and (m[0] > a_[0] + (m[1] - a_[1]) / (b_[1] - a_[1]) * (b_[0] - a_[0])) == bool(st): S.append((*m, np.degrees(np.arctan2(r[1] - p[1], r[0] - p[0])), l))
    S = np.array(S); ang = (S[:, 2] + 45) % 90 - 45; best = None
    for A in np.arange(.8, 3., .1):
        t = np.radians(A); m = abs(ang - A) < 1.2; ew = abs((S[:, 2] + 90) % 180 - 90) < 45; uu, vv = S[:, 0] * np.cos(t) + S[:, 1] * np.sin(t), -S[:, 0] * np.sin(t) + S[:, 1] * np.cos(t); zz = [(S[k, 3] * np.exp(2j * np.pi * val[k] / M)).sum() for val, k in ((uu, m & ~ew), (vv, m & ew))]; sc = abs(zz[0]) + abs(zz[1])
        if best is None or sc > best[0]: best = sc, A, [np.angle(q) / 2 / np.pi * M for q in zz]
    t = np.radians(best[1]); m = ohio == bool(st); gu[m] = ((E * np.cos(t) + Nn * np.sin(t) - best[2][0]) / M)[m]; gv[m] = ((-E * np.sin(t) + Nn * np.cos(t) - best[2][1]) / M)[m]; print('section grid', ['Indiana', 'Ohio'][st], 'angle', round(best[1], 1), 'fit', round(best[0] / S[:, 3].sum(), 2))
def parcels(nu, nv, seed):
    """Split sections into nu x nv fields; some are halved again. Returns an id and three random numbers per field."""
    a, b = np.floor(gu * nu).astype('i8'), np.floor(gv * nv).astype('i8'); h = lambda *q: (np.abs(np.sin(sum(x * w for x, w in zip(q, (12.9898, 78.233, 37.719))) + seed)) * 43758.5453) % 1; half = h(a, b, 1 + ohio) < .45; b2 = np.floor(gv * nv * 2).astype('i8') % 2 * half; i = (a * 73856093 ^ b * 19349663 ^ b2 * 83492791 ^ ohio * 2654435761) & 0xffffffff; return i, h(a, b, b2 + 3 + ohio), h(a, b, b2 + 11 + ohio), h(a, b, b2 + 23 + ohio)
def mean_by(i, a): q, k = np.unique(i, return_inverse=True); k = k.reshape(i.shape); return (np.bincount(k.ravel(), a.ravel()) / np.bincount(k.ravel()))[k]
fid, f1, f2, f3 = parcels(8, 4, 1.); fr = {c: mean_by(fid, score('1880', c, .2)) for c in (0, 1, 3, 4)}
y1880 = settle({4: fr[4] + f1 * .12, 0: fr[0] * 1.25 + f2 * .12, 3: fr[3] * 1.25 + f3 * .14 - .02, 1: fr[1] * 1.1 + wetb * .75, 2: score('1880', 2) + (very - .4) * .5}, '1880'); town = score('1880', 6) > .45; y1880[town] = 5
rim = ~W; y1880[rim] = np.select([(hyd > .75) & (f2 < .5), f1 < .17, f1 < .26], [1, 0, 3], 4)[rim]                  # outside the watershed the case file has no 1880 map: the same mix, spread by chance
# ---------- the two 2075 scenarios: change today's map only where the case file does ----------
def change(e):
    a, b = cov['Today'], cov[e]; out = today.copy()
    for c in np.unique(b[a != b]): m = smooth((a != b) & (b == c), .5) > .5; out[m & (today != 7)] = c
    return out
trend, repair = change('Trend'), change('Repair'); m = W & (dch < 26 + 9 * nz) & np.isin(repair, (3, 4)); repair[m] = np.where(hyd[m] > .4, 1, 0)
out = dict(ice=ice, y1820=y1820, y1880=y1880, y1993=y93, today=today, trend=trend, repair=repair)
# Hamilton Lake before the dam of 1837: the shape on the survey plats of 1831. Where the lake is larger today, the low shore is drawn as wet woods and marsh
hl = json.loads((ROOT / 'reference/hamilton-lake-1831.geojson').read_text())['features']; h31 = burn([(shape(f['geometry']), 1) for f in hl]).astype(bool); hid = np.bincount(lab_[h31 & big]).argmax(); ham = nd.binary_closing(lab_ == hid, iterations=1); shore = ham & ~h31; before = nd.binary_closing(big & (lab_ != hid), iterations=1) | (ham & h31); print('Hamilton Lake, acres: today', round(ham.sum() * P * P / 4046.86), 'before the dam', round((ham & h31).sum() * P * P / 4046.86))
for k, a in out.items():
    if k in ('ice', 'y1820'): a[shore] = np.where(nz[shore] > .35, 2, 1) if k == 'y1820' else 2; a[before] = 7
    elif k == 'y1880': a[nd.binary_closing(big, iterations=1)] = 7
    a[river] = 7
# ---------- crops and field tones: bits 0-1 kind, bit 2 row direction, bits 3-7 tone ----------
cd = rasterio.open(RAW / 'cdl_basin.tif').read(1)[r10, c10]; kd = np.full(256, 2, 'u1'); kd[24] = 0; kd[1] = 1; kd[[36, 37, 176]] = 3; kind = kd[cd]; blank = (cd == 0) & (today == 4); f10 = nd.distance_transform_edt(cd == 0, return_distances=False, return_indices=True); kind[blank] = kd[cd[f10[0], f10[1]]][blank]; lab, n = nd.label(np.ones((N, N))); tone = np.zeros((N, N), 'u1'); row = np.zeros((N, N), 'u1')
for v_ in range(4):
    lab, n = nd.label((kind == v_) & (today == 4)); r = rng.integers(0, 32, n + 1).astype('u1'); m = lab > 0; tone[m] = r[lab[m]]; w = np.zeros(n + 1, 'u1')
    for q, s in enumerate(nd.find_objects(lab), 1): w[q] = (s[1].stop - s[1].start) > (s[0].stop - s[0].start) * 1.15
    row[m] = w[lab[m]]
now = kind | (row << 2) | (tone << 3); k80 = np.select([f3 < .38, f3 < .82], [1, 0], 3).astype('u1'); then = k80 | ((f1 < .5).astype('u1') << 2) | ((f2 * 31).astype('u1') << 3); names = list(out); field = {k: then if k == 'y1880' else now for k in names}
old = case['eras']; dr = np.array(case['terrain']['drain']).reshape(ny, nx) >= 0; print('share of the watershed, this map / case file')
for k, e in zip(names, old):
    a = out[k][W]; b = cov[e['short']][dr]; print(f"  {e['short']:8s}", '  '.join(f'{K[c]} {np.mean(a == c):.1%}/{np.mean(b == c):.1%}' for c in range(9) if (a == c).any() or (b == c).any()))
layers = (W.astype('u1') | (nwi << 1) | ((np.clip(hyd, 0, 1) * 31).round().astype('u1') << 3)); np.savez_compressed(WORK / 'eras.npz', names=names, cls=np.stack([out[k] for k in names]), field=np.stack([field[k] for k in names]), layers=layers)
