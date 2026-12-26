"""Close-up aerial imagery for each 1,024 m pack (present day only): NAIP at 0.6 m, evened out to match the wider imagery around it.
Tiles that the NAIP server has not delivered yet use the National Map imagery instead, and app.json counts them."""
from multiprocessing import Pool
from common import *
import numpy as np
from PIL import Image
from scipy import ndimage as nd
P = 860; tiles, ring = corridor(); have = {t for t in tiles if (RAW / 'naip' / f'{t[0]}_{t[1]}.png').exists()}; TT = set(tiles)
def low(t):                                                 # mean colours on an 8 x 8 grid, for both sources
    f = RAW / 'img1' / f'{t[0]}_{t[1]}.npy'; a = np.load(f).reshape(8, 64, 8, 64, 3).mean((1, 3)); return a, (np.asarray(Image.open(RAW / 'naip' / f'{t[0]}_{t[1]}.png').convert('RGB').resize((8, 8), Image.BOX), 'f4') if t in have else a)
def one(k):
    out = Image.new('RGB', (2 * P, 2 * P), (96, 104, 70)); 
    for t in [(k[0] * 2 + i, k[1] * 2 + j) for j in (0, 1) for i in (0, 1)]:
        if t not in TT: continue
        if t in have:
            A, B, w = np.zeros((24, 24, 3)), np.zeros((24, 24, 3)), np.zeros((24, 24, 1))
            for j in range(3):
                for i in range(3):
                    q = (t[0] + i - 1, t[1] + j - 1)
                    if q in have: a, b = low(q); s = slice(j * 8, j * 8 + 8), slice(i * 8, i * 8 + 8); A[s], B[s], w[s] = a, b, 1
            g = lambda v: nd.gaussian_filter(v, (3, 3, 0)); gain = np.clip(g(A) / np.maximum(g(B), 1e-3), .5, 2.8); jj, ii = np.mgrid[0:P, 0:P]; q = [(jj + .5) / P * 8 + 7.5, (ii + .5) / P * 8 + 7.5]; im = np.asarray(Image.open(RAW / 'naip' / f'{t[0]}_{t[1]}.png').convert('RGB')).astype('f4') * np.stack([nd.map_coordinates(gain[..., c], q, order=1, mode='nearest') for c in range(3)], -1); im = Image.fromarray(np.clip(im, 0, 255).astype('u1'))
        else: im = Image.fromarray(np.load(RAW / 'img1' / f'{t[0]}_{t[1]}.npy')).resize((P, P), Image.BICUBIC)
        out.paste(im, ((t[0] - k[0] * 2) * P, (t[1] - k[1] * 2) * P))
    f = OUT / f'p_{k[0]}_{k[1]}.webp'; out.save(f, quality=74, method=5); return f.stat().st_size
if __name__ == '__main__':
    with Pool(4) as p: s = p.map(one, list(dict.fromkeys((c // 2, r // 2) for c, r in tiles)))
    print('imagery packs', len(s), round(sum(s) / 1e6, 1), 'MB; tiles from NAIP', len(have), 'of', len(tiles))
