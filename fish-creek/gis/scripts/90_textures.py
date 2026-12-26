"""Draw the close-up textures (ground, bark, leaves, plants). Everything is generated here, nothing is third-party."""
import sys, math, colorsys
from concurrent.futures import ProcessPoolExecutor
from common import ROOT
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage as nd
OUT = ROOT / 'web/public/tex'; OUT.mkdir(parents=True, exist_ok=True); N = 512

def noise(rng, scale, n=N, oct=5, gain=.5):                    # tileable value noise from filtered white noise
    f = np.fft.fftfreq(n) * n; r = np.hypot(*np.meshgrid(f, f)); a = np.fft.fft2(rng.standard_normal((n, n))); out = np.zeros((n, n))
    for o in range(oct): k = scale * 2 ** o; b = np.real(np.fft.ifft2(a * np.exp(-((r - k) / (k * .45 + .5)) ** 2))); out += b / b.std() * gain ** o
    return out / out.std()
def lerp(a, b, t): return a + (b - a) * t[..., None]
def stamp(col, hgt, rng, count, size, kind, colors, z=(0, 1), flat=.5):
    """Scatter small tilted shapes with wrap-around; the higher one wins, as real litter does."""
    for _ in range(count):
        s = rng.uniform(*size); a = rng.uniform(0, 2 * np.pi); cx, cy = rng.uniform(0, N, 2); r = int(s * 1.5) + 2
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]; u = (xx * np.cos(a) + yy * np.sin(a)) / s; v = (-xx * np.sin(a) + yy * np.cos(a)) / s; base = rng.uniform(*z); c = np.array(colors[rng.integers(len(colors))], float) * rng.uniform(.78, 1.18)
        if kind == 'leaf': w = .5 * np.clip(1 - u * u, 0, 1) ** .8 * (1 + .22 * np.sin(u * 13 + base * 9)); m = np.abs(v) < w; h = base + .13 * (1 - np.abs(v) / np.maximum(w, .01)) + .16 * u * rng.uniform(-1, 1); shade = 1 - .28 * (np.abs(v) < .035) + .1 * np.sin(v * 30 + u * 14)
        elif kind == 'stone': q = np.hypot(u * rng.uniform(.8, 1), v * rng.uniform(1.05, 1.5)) + .06 * np.sin(3 * np.arctan2(v, u) + base * 20); m = q < .95; h = base + .55 * np.sqrt(np.clip(1 - q * q, 0, 1)); shade = .72 + .36 * np.sqrt(np.clip(1 - q * q, 0, 1))
        else: w = flat * .1 * (1 - np.clip(u, -1, 1) ** 4); m = (np.abs(v + .16 * u * u) < w) & (np.abs(u) < 1); h = base + .1 * (1 - np.abs(v) / np.maximum(w, .01)) + .3 * (u + 1) * .5; shade = .7 + .42 * (u + 1) * .5
        iy, ix = (yy + int(cy)) % N, (xx + int(cx)) % N; m &= h > hgt[iy, ix]; hgt[iy[m], ix[m]] = h[m]; col[iy[m], ix[m]] = c * (shade if np.isscalar(shade) else shade[m][:, None])
def finish(col, hgt, bump):
    hgt = hgt - nd.gaussian_filter(hgt, 40, mode='wrap'); ao = np.clip(1 + (hgt - nd.gaussian_filter(hgt, 5, mode='wrap')) * 1.1, .45, 1.15); col = np.clip(col * ao[..., None], 0, 255)
    gx, gy = [(np.roll(hgt, -1, k) - np.roll(hgt, 1, k)) * bump for k in (1, 0)]; l = np.sqrt(gx * gx + gy * gy + 1); h = np.clip((hgt - np.percentile(hgt, 2)) / (np.ptp(np.percentile(hgt, [2, 98])) + 1e-6), 0, 1)
    return col.astype('u1'), (np.stack([-gx / l * .5 + .5, gy / l * .5 + .5, h], -1) * 255).astype('u1')
def ground(k):
    rng = np.random.default_rng(k + 1); n1, n2 = noise(rng, 3), noise(rng, 24); h = n1 * .12 + n2 * .06; f = lambda a, b, t=n1: lerp(np.array(a, float), np.array(b, float), np.clip(t * .25 + .5, 0, 1)[..., None][..., 0])
    if k == 0: col = f((58, 66, 30), (74, 74, 40)); stamp(col, h, rng, 9000, (7, 19), 'blade', [(84, 112, 40), (104, 130, 52), (70, 98, 36), (128, 138, 70), (146, 138, 84)], (0, .9)); return finish(col, h, 4)
    if k == 1: col = f((64, 48, 34), (46, 36, 27)); stamp(col, h, rng, 2300, (9, 21), 'leaf', [(126, 92, 58), (104, 74, 48), (142, 112, 76), (88, 64, 46), (150, 120, 88), (98, 86, 58)], (0, 1)); stamp(col, h, rng, 60, (24, 60), 'blade', [(84, 68, 54)], (.7, 1.1), .6); stamp(col, h, rng, 380, (5, 11), 'leaf', [(70, 104, 42), (88, 120, 50)], (.8, 1.2)); return finish(col, h, 5)
    if k == 2: n3 = noise(rng, 60, oct=3); h = np.maximum(n2, n1 * .6) * .2 + n3 * .05; col = f((112, 88, 64), (134, 108, 80), n2 + n1); stamp(col, h, rng, 520, (4, 11), 'stone', [(118, 94, 70), (136, 112, 84), (100, 80, 60)], (0, .35)); stamp(col, h, rng, 420, (8, 30), 'blade', [(186, 164, 116), (200, 180, 134), (164, 140, 98)], (.3, .7), 1.0); return finish(col, h, 5)
    if k == 3: col = f((96, 88, 74), (112, 102, 84)); G = [(142, 134, 120), (120, 112, 100), (160, 148, 128), (104, 98, 92), (150, 128, 104), (92, 90, 90), (172, 164, 150)]; stamp(col, h, rng, 1500, (4, 9), 'stone', G, (-.1, .25)); stamp(col, h, rng, 420, (9, 20), 'stone', G, (0, .4)); stamp(col, h, rng, 46, (22, 38), 'stone', G, (.1, .5)); return finish(col, h, 6)
    if k == 4: h = n1 * .2 + noise(rng, 9) * .1 + n2 * .03; col = f((94, 78, 58), (116, 98, 74)); stamp(col, h, rng, 120, (3, 8), 'stone', [(120, 108, 90), (98, 88, 74)], (.1, .3)); stamp(col, h, rng, 60, (8, 15), 'leaf', [(104, 78, 52), (88, 68, 48)], (.2, .5)); return finish(col, h, 4)
    n3 = noise(rng, 90, oct=3); h = n3 * .06 + n2 * .02; col = f((86, 86, 86), (98, 97, 95), n3 + n1 * .5); crack = np.abs(noise(rng, 5, oct=4)) < .012; col[crack] *= .6; return finish(col, h, 2.2)

# ---------- cut-out plants: colour is spread past the edges so no halo shows ----------
def spread(rgba):
    a = rgba[..., 3]; _, (iy, ix) = nd.distance_transform_edt(a < 128, return_indices=True); return rgba[iy, ix, :3], a
def leafpoly(kind, L, wob):
    t = np.linspace(0, 1, 15)
    if kind == 'oval': w = .3 * np.sin(np.pi * t ** .82) ** .9
    elif kind == 'lobed': w = .4 * np.sin(np.pi * t ** .8) * (1 + .42 * np.sin(t * 21))
    elif kind == 'maple': w = .52 * np.sin(np.pi * t ** .62) * (1 + .5 * np.sin(t * 15 + .9))
    elif kind == 'heart': w = .42 * np.sin(np.pi * t ** .55) ** .8
    else: w = .11 * np.sin(np.pi * t ** .9)
    b = wob * t * t; return np.r_[np.c_[t, b + w], np.c_[t, b - w][::-1]] * L, np.c_[t, b] * L
def cluster(args):
    kind, L, count, seed, cols, n = args; ss = 3; S = n * ss; rng = np.random.default_rng(seed); im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); items = []
    def twig(p, a, l, w, dep):
        q = p; seg = 6
        for i in range(seg):
            a += rng.normal(0, .12); r = q + np.array([math.cos(a), -math.sin(a)]) * l / seg; items.append((-1, 'twig', q, r, w * (1 - .5 * i / seg))); q = r
            if dep and i > 0: twig(q, a + rng.choice([-1, 1]) * rng.uniform(.5, 1.05), l * rng.uniform(.42, .62), w * .6, dep - 1)
            for _ in range(rng.poisson(count / 150)): items.append((rng.random(), 'leaf', q + rng.normal(0, S * .012, 2), a + rng.normal(0, .95), L * S * rng.uniform(.6, .95)))
    for a in (-.62, -.3, 0, .3, .62): twig(np.array([S * .5, S * .97]), math.pi / 2 + a + rng.normal(0, .08), S * rng.uniform(.4, .52) * (1 - .25 * abs(a)), S * .008, 2)
    items.sort(key=lambda t: t[0])
    for it in items:
        if it[1] == 'twig': d.line([tuple(it[2]), tuple(it[3])], fill=(92, 78, 62, 255), width=max(1, int(it[4])))
        else:
            z, _, p, a, l = it; pts, rib = leafpoly(kind, l, rng.normal(0, .12)); R = np.array([[math.cos(a), -math.sin(a)], [-math.sin(a), -math.cos(a)]]); squash = rng.uniform(.45, 1); pts = pts * [1, squash] @ R.T + p; rib = rib * [1, squash] @ R.T + p
            c = np.array(cols[rng.integers(len(cols))], float) * (.52 + .56 * z) * rng.uniform(.88, 1.12); c = tuple(int(v) for v in np.clip(c, 0, 255)); d.polygon([tuple(q) for q in pts], fill=c + (255,)); d.line([tuple(q) for q in rib], fill=tuple(min(255, int(v * 1.22)) for v in c) + (255,), width=max(1, int(l * .025)))
    return np.asarray(im.resize((n, n), Image.LANCZOS))
def needles(args):
    seed, n = args; ss = 3; S = n * ss; rng = np.random.default_rng(seed); im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def spray(p, a, l, dep):
        q = p; seg = 16
        for i in range(seg):
            a += rng.normal(0, .035); r = q + np.array([math.cos(a), -math.sin(a)]) * l / seg; d.line([tuple(q), tuple(r)], fill=(96, 76, 56, 255), width=int(S * .006))
            if dep and i in (2, 4, 6, 8, 10, 12): [spray(r, a + s * .85, l * .52 * (1 - i / 24), dep - 1) for s in (-1, 1)]
            for _ in range(8):
                b = a + rng.choice([-1, 1]) * rng.uniform(.35, 1.0); m = S * rng.uniform(.035, .06); g = rng.uniform(.65, 1.15); e = r + np.array([math.cos(b), -math.sin(b)]) * m; d.line([tuple(r), tuple(e)], fill=(int(52 * g), int(84 * g), int(56 * g), 255), width=max(2, int(S * .0032)))
            q = r
    for a in (-.5, 0, .5): spray(np.array([S * .5, S * .97]), math.pi / 2 + a, S * .8, 1)
    return np.asarray(im.resize((n, n), Image.LANCZOS))
def plant(args):
    k, n = args; ss = 3; S = n * ss; rng = np.random.default_rng(40 + k); im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def blade(x, y, h, lean, w, c, droop=.25, seg=14):
        t = np.linspace(0, 1, seg); px = x + lean * t ** 1.6 * S; py = y - h * S * (t - droop * t ** 3 * min(1, abs(lean) * 3)); ww = w * S * (1 - t ** 1.7) + 1; l = [(a - b, c_) for a, b, c_ in zip(px, ww, py)]; r = [(a + b, c_) for a, b, c_ in zip(px, ww, py)][::-1]; d.polygon(l + r, fill=c + (255,)); d.line(list(zip(px, py)), fill=tuple(min(255, int(v * 1.18)) for v in c) + (255,), width=max(1, int(w * S * .3))); return px[-1], py[-1]
    def v(c, a=.18): g = rng.uniform(1 - a, 1 + a); return tuple(int(np.clip(q * g * rng.uniform(.95, 1.05), 0, 255)) for q in c)
    if k == 0: [blade(rng.normal(.5, .17) * S, S, rng.uniform(.35, .9), rng.normal(0, .16), rng.uniform(.004, .008), v((106, 134, 56) if rng.random() < .8 else (156, 148, 92))) for _ in range(120)]                      # meadow grass
    if k == 1: [blade(rng.normal(.5, .15) * S, S, rng.uniform(.55, .97), rng.normal(0, .22), rng.uniform(.006, .011), v((82, 118, 56)), .45) for _ in range(70)]                                                                  # sedge
    if k == 2:                                                                                                                                                                                                                   # cattail
        for i in range(26): blade(rng.normal(.5, .15) * S, S, rng.uniform(.65, .97), rng.normal(0, .09), rng.uniform(.008, .013), v((96, 128, 66)), .1)
        for i in range(5):
            x = rng.normal(.5, .16) * S; h = rng.uniform(.68, .9) * S; d.line([(x, S), (x, S - h)], fill=(122, 128, 74, 255), width=int(S * .007)); d.rounded_rectangle([x - S * .014, S - h - S * .02, x + S * .014, S - h + S * .13], S * .014, fill=(104, 68, 40, 255)); d.line([(x, S - h), (x, S - h - S * .07)], fill=(150, 130, 80, 255), width=int(S * .006))
    if k == 3:                                                                                                                                                                                                                   # corn
        d.line([(S * .5, S), (S * .5, S * .1)], fill=(112, 138, 62, 255), width=int(S * .026)); y = .9
        for i in range(11): s = 1 if i % 2 else -1; blade(S * .5, S * y, .3 + .05 * rng.random(), s * rng.uniform(.26, .42), rng.uniform(.03, .042), v((82, 126, 48), .08), .95); y -= .068
        for i in range(8): blade(S * .5, S * .16, rng.uniform(.1, .15), rng.normal(0, .06), .004, v((186, 160, 98)))
        d.polygon([(S * .52, S * .56), (S * .575, S * .4), (S * .545, S * .37), (S * .505, S * .5)], fill=(140, 158, 82, 255))
    if k == 4:                                                                                                                                                                                                                   # soybean
        for i in range(17):
            x0, a = rng.normal(.5, .05) * S, rng.normal(0, .5); h = rng.uniform(.45, .9) * S; x1, y1 = x0 + math.sin(a) * h * .75, S - math.cos(a) * h; d.line([(x0, S), (x1, y1)], fill=(110, 128, 70, 255), width=int(S * .008))
            for j in range(6):
                t = rng.uniform(.35, 1); px, py = x0 + (x1 - x0) * t, S + (y1 - S) * t
                for b in (-.8, 0, .8): p, _ = leafpoly('oval', S * rng.uniform(.1, .15), 0); q = b + rng.normal(math.pi / 2, .5); R = np.array([[math.cos(q), -math.sin(q)], [-math.sin(q), -math.cos(q)]]); d.polygon([tuple(z) for z in p * [1, 1.35] @ R.T + [px, py]], fill=v((74, 116, 46), .22) + (255,))
    if k == 5:                                                                                                                                                                                                                   # woodland plants: nettle, wild ginger, young shoots
        for i in range(15):
            x0, a = rng.normal(.5, .13) * S, rng.normal(0, .28); h = rng.uniform(.35, .9) * S; x1, y1 = x0 + math.sin(a) * h, S - math.cos(a) * h; d.line([(x0, S), (x1, y1)], fill=(92, 104, 58, 255), width=int(S * .006))
            for j in range(7):
                t = .3 + .7 * j / 6; px, py = x0 + (x1 - x0) * t, S + (y1 - S) * t
                for b in (-1, 1): p, _ = leafpoly('heart' if i % 3 else 'oval', S * rng.uniform(.09, .15) * (1.2 - .5 * t), 0); q = math.pi / 2 - b * rng.uniform(1.0, 1.6); R = np.array([[math.cos(q), -math.sin(q)], [-math.sin(q), -math.cos(q)]]); d.polygon([tuple(z) for z in p @ R.T + [px, py]], fill=v((72, 112, 48), .24) + (255,))
    if k == 6:                                                                                                                                                                                                                   # tall flowers: goldenrod, joe pye weed, aster
        for i in range(12):
            x0, a = rng.normal(.5, .12) * S, rng.normal(0, .17); h = rng.uniform(.6, .92) * S; x1, y1 = x0 + math.sin(a) * h, S - math.cos(a) * h; d.line([(x0, S), (x1, y1)], fill=(96, 112, 60, 255), width=int(S * .007)); c = [(214, 178, 52), (178, 120, 146), (226, 222, 214)][i % 3]
            for j in range(18): t = rng.uniform(.15, .88); blade(x0 + (x1 - x0) * t, S + (y1 - S) * t, .05, rng.choice([-1, 1]) * rng.uniform(.05, .1), .007, v((88, 118, 54)), .5)
            for j in range(46): r = S * rng.uniform(.004, .009); px, py = x1 + rng.normal(0, .032) * S, y1 + rng.uniform(-.02, .09) * S; d.ellipse([px - r, py - r, px + r, py + r], fill=v(c) + (255,))
    if k == 7: [blade(rng.normal(.5, .16) * S, S, rng.uniform(.3, .85), rng.normal(0, .26), rng.uniform(.004, .008), v((176, 154, 108)), .5) for _ in range(90)]                                                                   # dormant grass
    return np.asarray(im.resize((n, n), Image.LANCZOS))
def bark(k):
    rng = np.random.default_rng(80 + k); y, x = np.mgrid[0:256, 0:256]; w = noise(rng, 4, 256) * 7
    if k == 0: r = np.abs(np.sin((x + w) * 2 * np.pi * 9 / 256)); h = r ** .6 + noise(rng, 20, 256) * .16; col = lerp(np.array([66., 56, 47]), np.array([142., 128, 110]), np.clip(h, 0, 1))
    else: n = noise(rng, 3, 256); h = n * .1; col = lerp(np.array([196., 190, 172]), np.array([132., 128, 104]), (n > .35).astype(float)); col = lerp(col, np.array([232., 228, 214]), (n < -.75).astype(float) * .8)
    return col.clip(0, 255).astype('u1')

if __name__ == '__main__':
    G = 256
    with ProcessPoolExecutor(4) as ex:
        g = [ex.submit(ground, k) for k in range(6)]; b = [ex.submit(bark, k) for k in range(2)]
        green = [(98, 128, 54), (112, 142, 60), (84, 114, 48), (126, 150, 74)]
        c = [ex.submit(cluster, a) for a in (('maple', .085, 330, 1, green, 512), ('heart', .08, 330, 2, green, 512), ('lobed', .1, 280, 3, green, 512), ('willow', .13, 420, 4, green, 512))] + [ex.submit(needles, (5, 512))]
        p = [ex.submit(plant, (k, G)) for k in range(8)]
        g = [f.result() for f in g]; Image.fromarray(np.vstack([a for a, _ in g])).save(OUT / 'ground.webp', quality=86, method=6); Image.fromarray(np.vstack([n for _, n in g])).save(OUT / 'ground_n.webp', quality=90, method=6)
        Image.fromarray(np.vstack([f.result() for f in b])).save(OUT / 'bark.webp', quality=86, method=6)
        for name, fs in (('leaves', c), ('plants', p)): q = [spread(f.result()) for f in fs]; Image.fromarray(np.vstack([a for a, _ in q])).save(OUT / f'{name}.webp', quality=88, method=6); Image.fromarray(np.vstack([a for _, a in q])).convert('L').save(OUT / f'{name}_a.webp', quality=90, method=6); print(name, 'cover', [round(float((a > 128).mean()), 2) for _, a in q])
    print({f.name: f.stat().st_size // 1024 for f in OUT.glob('*')}, 'KB')
