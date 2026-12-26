"""Write the close-up imagery tiles from NAIP (0.6 m), evened out to match the wider imagery around them.

Tiles that NAIP has not delivered keep the coarser National Map imagery; 35_naip.py fetches the creek first.
"""
from common import *
import numpy as np, rasterio
from PIL import Image
from scipy import ndimage as nd
b = AREA['detail']['bounds']; nc, nr, P = (b[2] - b[0]) // 512, (b[3] - b[1]) // 512, 860; d = RAW / 'naip'; have = len(list(d.glob('*.png'))) if d.exists() else 0
if not have: raise SystemExit('  no NAIP tiles yet: keeping the National Map imagery')
big = np.zeros((nr * P, nc * P, 3), 'u1'); gaps = []
for r in range(nr):
    for c in range(nc):
        if (d / f'{c}_{r}.png').exists(): big[r * P:(r + 1) * P, c * P:(c + 1) * P] = np.asarray(Image.open(d / f'{c}_{r}.png').convert('RGB'))
        else: gaps.append((c, r))
x0, y0, x1, y1 = STRETCH; old = rasterio.open(RAW / 'imagery_stretch.tif').read().transpose(1, 2, 0)[y1 - b[3]:y1 - b[1], b[0] - x0:b[2] - x0]

for c, r in gaps: big[r * P:(r + 1) * P, c * P:(c + 1) * P] = np.asarray(Image.fromarray(old[r * 512:(r + 1) * 512, c * 512:(c + 1) * 512]).resize((P, P), Image.BICUBIC))
sz = (nc * 64, nr * 64); lo = [nd.gaussian_filter(np.asarray(Image.fromarray(a).resize(sz, Image.BOX)).astype('f4'), (16, 16, 0), mode='nearest') for a in (old, big)]; gain = np.clip(lo[0] / np.maximum(lo[1], 4), .5, 2.8); tot = 0; print('  mean colour, National Map and NAIP', old.mean((0, 1)).round(), big.mean((0, 1)).round())
for r in range(nr):
    for c in range(nc):
        jj, ii = np.mgrid[0:P, 0:P]; q = [(jj / P + r) * 64 - .5, (ii / P + c) * 64 - .5]; g = np.stack([nd.map_coordinates(gain[..., k], q, order=1, mode='nearest') for k in range(3)], -1)
        f = OUT / f'd_{c}_{r}.webp'; Image.fromarray(np.clip(big[r * P:(r + 1) * P, c * P:(c + 1) * P] * g, 0, 255).astype('u1')).save(f, quality=78, method=5); tot += f.stat().st_size
print('  NAIP tiles written', have, 'of', nc * nr, round(tot / 1e6, 1), 'MB')
J = json.loads((OUT / 'stretch.json').read_text()); s = json.loads((ROOT / 'gis/SOURCES.json').read_text()); J['sources'].update({k: s[k] for k in ('imagery_naip',) if k in s}); (OUT / 'stretch.json').write_text(json.dumps(J, separators=(',', ':')))
