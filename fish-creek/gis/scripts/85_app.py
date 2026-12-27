"""Write app.json (stops, eras, streams, roads, gages, sources) and creek.png (the creek line, one point every 2 m).

Also finds a smooth line for the canoe that keeps to the deeper, middle part of the water. Stop and era text comes from
reference/case-fish-creek.json; changes agreed with the author are listed in EDITS and nowhere else."""
from common import *
import numpy as np, importlib.util
from scipy import ndimage as nd
from shapely.geometry import shape, LineString, Point
from shapely.ops import linemerge, unary_union
from pyproj import Transformer
sp = importlib.util.spec_from_file_location('pack', ROOT / 'gis/scripts/80_pack.py'); pk = importlib.util.module_from_spec(sp); sp.loader.exec_module(pk)
O = AREA['origin']; TW = WORK / 'tiles'; case = json.loads((ROOT / 'reference/case-fish-creek.json').read_text()); gj = lambda n: json.loads((RAW / n).read_text())['features']
EDITS = {'Artic, river mile 8.3': {'water': 'Close to 98 square miles drain to this part of the creek. River mile 8.3 is a biological sampling site. The federal gage near Artic is a separate place, about two miles downstream near mile 6.5, and it recorded daily flow from 1998 to 2007.'},
         'Douglas Woods and the lake outlet': {'eras': {1: 'Unbroken forest. The woods you can still walk today are a piece of it. Hamilton Lake, upstream, is smaller than it is now. Federal surveyors drew it at about 575 acres in 1831, before a dam raised it in 1837, so its shape here is approximate.'}}}
def edit(s): e = EDITS.get(s['name'], {}); return {**e, 'eras': [e['eras'].get(i, t) for i, t in enumerate(s['eras'])]} if 'eras' in e else e
# ---------- creek line and canoe line ----------
C = np.load(WORK / 'creek.npz'); k = slice(None, None, 2); x, y, ws, rm, rf, wd = (C[n][k] for n in ('x', 'y', 'ws', 'rm', 'riffle', 'width')); f = 5; tx, ty = np.gradient(nd.gaussian_filter1d(x, f)), np.gradient(nd.gaussian_filter1d(y, f)); l = np.hypot(tx, ty); nx, ny = -ty / l, tx / l; off = np.arange(-9, 9.1, .5); PX, PY = x[:, None] + nx[:, None] * off, y[:, None] + ny[:, None] * off
c, r = ((PX - ROOTB['west']) // TS).astype(int), ((ROOTB['north'] - PY) // TS).astype(int); key = r * 1000 + c; sd, bed, top = np.full(PX.shape, -9.), np.full(PX.shape, 999.), np.zeros(PX.shape)
for q in np.unique(key):
    p = TW / f'{q % 1000}_{q // 1000}.npz'
    if not p.exists(): continue
    D = np.load(p); m = key == q; b = tile_bounds(int(q % 1000), int(q // 1000)); j, i = b[3] - PY[m] - .5, PX[m] - b[0] - .5; at = lambda a, o=1, s=0: nd.map_coordinates(a, [j + s, i + s], order=o, mode='nearest'); sd[m], bed[m], top[m] = at(D['sd']), at(D['zb'], 1, 2), at(D['cantop'], 0)
cost = np.clip(np.minimum(3.0, sd.max(1, keepdims=True) * .9) - sd, 0, None) ** 2 + .006 * off ** 2; best = cost[0].copy(); back = np.zeros(cost.shape, 'i2'); move = .9 * (off[:, None] - off[None]) ** 2 * 4
for i in range(1, len(x)): t = best[None] + move; a = t.argmin(1); back[i] = a; best = t[np.arange(len(off)), a] + cost[i]
o = np.zeros(len(x), int); o[-1] = best.argmin()
for i in range(len(x) - 1, 0, -1): o[i - 1] = back[i][o[i]]
d = nd.gaussian_filter1d(off[o], 5); cx, cy = x + nx * d, y + ny * d; cx, cy = nd.gaussian_filter1d(cx, 1.5, mode='nearest'), nd.gaussian_filter1d(cy, 1.5, mode='nearest'); j = np.clip(np.round((d + 9) / .5).astype(int), 0, len(off) - 1); clear = ws - bed[np.arange(len(x)), j]; ctop = top.max(1)
for a in range(0, 37, 6): m = (rm >= a) & (rm < a + 6); print(f'  canoe line, mile {a} to {a + 6}: least water {clear[m].min():.2f} m, 5% below {np.percentile(clear[m], 5):.2f} m')
bad = np.flatnonzero(clear < .03); runs = np.split(bad, np.flatnonzero(np.diff(bad) > 6) + 1) if len(bad) else []; print('  places where the ground still blocks the channel:', [(round(float(rm[k[0]]), 2), len(k) * 2, round(float(clear[k].min()), 2)) for k in runs])
def split(a): b = a.astype('<i2').tobytes(); return b[0::2] + b[1::2]
def cm(v): q = np.round(v * 100).astype('i8'); d = np.diff(q, prepend=q[0]); assert abs(d).max() < 32000; return np.int32(q[0]).tobytes() + split(d)
body = np.uint32(len(x)).tobytes() + b''.join(cm(v) for v in (x - O['east'], y - O['north'], cx - O['east'], cy - O['north'])) + cm(ws) + b''.join(np.clip(v, 0, 255).round().astype('u1').tobytes() for v in (rf * 255, wd * 8, (ctop - ws) * 5)); n = pk.png('creek.png', body, 2048); print('creek points', len(x), n // 1000, 'KB')
# ---------- vectors ----------
W = shape(gj('wbd_huc10.geojson')[0]['geometry']); rel = lambda g, tol: [[round(a - O['east']), round(b - O['north'])] for a, b in g.simplify(tol).coords]
def flat(p): p = np.array(p); return np.r_[p[:1], np.diff(p, axis=0)].ravel().tolist()
def lines(gs, tol, least): m = unary_union(gs).intersection(W.buffer(40)); m = linemerge(m) if m.geom_type == 'MultiLineString' else m; return [flat(rel(g, tol)) for g in getattr(m, 'geoms', [m]) if g.length > least]
fl = gj('hydro_flowlines_basin.geojson'); keep = [f for f in fl if f['properties'].get('featuretypelabel') in ('Channel Line', 'Canal') and f['properties'].get('gnisidlabel') != 'Fish Creek']; streams = [[w, l] for w, sel in ((2, lambda q: q >= 3), (1, lambda q: q == 2), (0, lambda q: q < 2)) for l in lines([shape(f['geometry']) for f in keep if sel(f['properties'].get('streamorder') or 0)], 7, 150)]
rd = [(shape(f['geometry']), f['properties']['highway']) for f in gj('osm_basin.geojson') if f['properties'].get('highway') and f['geometry']['type'] == 'LineString']; roads = [[w, l] for w, ks in ((3, ('motorway',)), (2, ('trunk', 'primary', 'secondary')), (1, ('tertiary', 'unclassified'))) for l in lines([g for g, k in rd if k in ks], 5, 60)] + [[1, l] for l in lines([g for g, k in rd if k == 'residential' and g.length > 700], 5, 700)]
T = Transformer.from_crs(4269, 26916, always_xy=True); gages = []
for k_, v in json.loads((RAW / 'gages.json').read_text()).items(): e, n = T.transform(*v['lonlat']); gages.append(dict(id=k_, name=v['name'].title().replace(', In', '').replace(' Oh', '').replace(' Nr ', ' near '), x=round(e - O['east']), y=round(n - O['north']), sqmi=v['drainage_sqmi'], first=v.get('first', '')[:4], last=v.get('last', '')[:4]))
g = AREA['reference_grid']; places = [dict(name=p['name'], water=bool(p.get('water')), x=round(g['west'] + p['x'] * 1000 - O['east']), y=round(g['north'] - p['y'] * 1000 - O['north'])) for p in case['places']]
basis = ['Reconstruction', 'Reconstruction', 'Reconstruction', 'Mapped', 'Mapped', 'Scenario', 'Scenario']; names = ['ice', 'y1820', 'y1880', 'y1993', 'today', 'trend', 'repair']
eras = [dict(id=n, short=e['short'], label=e['label'], title=e['title'], evidence=e['evidence'], basis=b, flow=e['flow']) for n, e, b in zip(names, case['eras'], basis)]; stops = [{**{q: s[q] for q in ('name', 'km', 'water', 'life', 'people', 'look', 'eras')}, **edit(s)} for s in case['stations']]
tiles, _ = corridor(); wb = W.buffer(500); from shapely.geometry import box
src = json.loads((ROOT / 'gis/SOURCES.json').read_text()); naip = sum((RAW / 'naip' / f'{c}_{r}.png').exists() for c, r in tiles)
J = dict(name=AREA['name'], credit=case['credit'], note=case['note'], origin=O, root=AREA['root'], q=[pk.Q0, pk.Q1], miles=AREA['river_miles']['table'], packs=[list(p) for p in dict.fromkeys((c // 2, r // 2) for c, r in tiles)], tiles=[list(t) for t in tiles], mids=[[c, r] for c, r in pk.MIDS if box(*tile_bounds(c * 16, r * 16, 16)).intersects(wb)], naip=[naip, len(tiles)],
 eras=eras, stops=stops, places=places, gages=gages, spill=round(pk.SPILL, 2), boundary=flat(rel(W.exterior if W.geom_type == 'Polygon' else max(W.geoms, key=lambda q: q.area).exterior, 12)), streams=streams, roads=roads, sources=src)
s = json.dumps(J, separators=(',', ':'), ensure_ascii=False); assert '\u2014' not in s; (OUT / 'app.json').write_text(s); print('app.json', len(s) // 1000, 'KB; streams', len(streams), 'roads', len(roads), 'NAIP', naip, [(q['id'], q['name'], q['first'], q['last']) for q in gages]); print('all files', len(list(OUT.glob('*'))), f"{sum(f.stat().st_size for f in OUT.glob('*')) / 1e6:.1f} MB")
