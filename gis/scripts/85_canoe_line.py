"""A smooth line for the canoe that keeps to the deeper, middle part of the water. Added to stretch.json after 80_tiles.py."""
import json, sys
import numpy as np
import scipy.ndimage as nd
from common import *
f = OUT / 'stretch.json'; J = json.loads(f.read_text()); c, o = J['creek'], AREA['origin']; z = np.load(WORK / 'surfaces.npz'); b = STRETCH
sd = nd.gaussian_filter((z['inn'] - z['wetd']).astype('f4'), 1.0); gy, gx = np.gradient(sd); h = np.array(c['h']); j = b[3] - np.array(c['n']) - o['north'] - .5; i = np.array(c['x']) + o['east'] - b[0] - .5; i0, j0 = i.copy(), j.copy()
at = lambda a, y, x: nd.map_coordinates(a, [y, x], order=1, mode='nearest')
for k in range(120):
    d = at(sd, j, i); push = np.clip((3.2 - d) / 3.2, 0, 1) * .6; i += push * at(gx, j, i); j += push * at(gy, j, i)
    if k < 105: i += .5 * (nd.gaussian_filter1d(i, 3, mode='nearest') - i) + .12 * (i0 - i); j += .5 * (nd.gaussian_filter1d(j, 3, mode='nearest') - j) + .12 * (j0 - j)
i, j = nd.gaussian_filter1d(i, 1.5, mode='nearest'), nd.gaussian_filter1d(j, 1.5, mode='nearest'); m = np.array(c['rm']) <= 2.42; clear = (h - at(z['zb'], j, i))[m]
print('canoe line: least water under it', round(float(clear.min()), 2), 'm; furthest from the mapped centre', round(float(np.hypot(i - i0, j - j0)[m].max()), 1), 'm')
c['cx'] = [round(float(v), 2) for v in i + b[0] + .5 - o['east']]; c['cn'] = [round(float(v), 2) for v in b[3] - j - .5 - o['north']]; f.write_text(json.dumps(J, separators=(',', ':')))
if '-v' in sys.argv:
    r = np.array(c['rm']); off = np.hypot(i - i0, j - j0); cl = h - at(z['zb'], j, i)
    for t in np.where(m & ((off > 9) | (cl < .25)))[0][::3]: print(round(r[t], 3), 'off', off[t].round(1), 'depth', cl[t].round(2), 'inside', at(sd, j, i)[t].round(1), 'was', at(sd, j0, i0)[t].round(1))
