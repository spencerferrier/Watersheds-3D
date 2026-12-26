"""Find the creek in the lidar: centre of the wet channel, falling water level and riffles, one point per metre from source to mouth."""
from common import *
import numpy as np
from scipy import ndimage as nd
from scipy.optimize import isotonic_regression
z = Tiles('dem1', 300.); X, Y, S, RM = np.load(WORK / 'mainstem.npy').T; o = np.arange(-22, 22.1, 1)
def frame(X, Y, g=4): tx, ty = np.gradient(nd.gaussian_filter1d(X, g)), np.gradient(nd.gaussian_filter1d(Y, g)); l = np.hypot(tx, ty) + 1e-9; return tx / l, ty / l
def cross(X, Y): tx, ty = frame(X, Y); nx, ny = -ty, tx; return nx, ny, z(X[:, None] + nx[:, None] * o, Y[:, None] + ny[:, None] * o)
for reach in (18, 8):                                       # pull the line onto the middle of the wet channel, twice
    nx, ny, cs = cross(X, Y); near = np.abs(o) <= reach; m = np.where(near, cs, 9999).min(1); m = nd.minimum_filter1d(nd.median_filter(m, 31), 9); off = np.full(len(X), np.nan)
    for i in range(len(X)):
        low = (cs[i] < m[i] + .22) & near
        if not low.any(): continue
        e = np.flatnonzero(np.diff(np.r_[0, low.astype('i1'), 0])); runs = [(a, b) for a, b in zip(e[::2], e[1::2])]; a, b = max(runs, key=lambda q: (q[1] - q[0]) - .35 * np.abs(o[q[0]:q[1]]).min()); off[i] = o[a:b].mean()
    ok = ~np.isnan(off); off = np.interp(np.arange(len(X)), np.flatnonzero(ok), off[ok]); off = nd.gaussian_filter1d(nd.median_filter(off, 15), 6); X, Y = X + nx * off, Y + ny * off
X, Y = nd.gaussian_filter1d(X, 5), nd.gaussian_filter1d(Y, 5); nx, ny, cs = cross(X, Y)
raw = np.percentile(cs[:, np.abs(o) <= 6], 20, axis=1); low5 = cs[:, np.abs(o) <= 3].min(1); up = RM > 24; raw = np.where(up, low5 + .04, raw)      # narrow headwater channels: use the lowest ground
ws = isotonic_regression(nd.median_filter(raw, 21), increasing=False).x; ws = np.minimum.accumulate(nd.gaussian_filter1d(ws, 12))
slope = -np.gradient(nd.gaussian_filter1d(ws, 14)); usual = np.maximum(nd.gaussian_filter1d(slope, 900), .0003); riffle = nd.gaussian_filter1d(np.clip((slope / usual - 1.15) / 2.6, 0, 1), 6)
wid = nd.gaussian_filter1d((cs < ws[:, None] + .25).sum(1).astype('f8'), 60)
np.savez(WORK / 'creek.npz', x=X, y=Y, ws=ws, s=S, rm=RM, riffle=riffle, width=wid)
mi = len(ws) / 1609.344; print('fall', round((ws[0] - ws[-1]) / .3048), 'ft over', round(mi, 1), 'miles =', round((ws[0] - ws[-1]) / .3048 / mi, 2), 'ft per mile; riffle share', round((riffle > .4).mean(), 2))
for a in range(0, 37, 4): m = (RM >= a) & (RM < a + 4); print(f'  mile {a:2d} to {a + 4}: fall {(ws[m][0] - ws[m][-1]) / .3048 / (m.sum() / 1609.344):.1f} ft per mile, width about {np.median(wid[m]):.0f} m, level {ws[m].mean():.0f} m, gap between ground and level {np.percentile(np.abs(raw - ws)[m], 95):.2f} m')
