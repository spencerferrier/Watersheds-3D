/// <reference lib="webworker" />
/** Runs off the main thread: unpacks map tiles, and works out ground cover and trees for each era. */
export const ERAS = ['ice', 'y1820', 'y1880', 'y1993', 'today', 'trend', 'repair'] as const; const TODAY = 4;
const N = 512, H = 515, G = 2048; let base = '', q0 = 0, q1 = 0, rx = 0, rz = 0, hs = 0;
interface Tile { h: Float32Array; p: Uint8Array[]; trees: Float32Array }
const tiles = new Map<number, Tile>(), cls = new Map<number, Uint8Array>(), mids = new Map<number, Float32Array>(); let root: Float32Array, layers: Uint8Array;
/** The data files are PNG pictures holding one byte per pixel; read their bytes directly instead of drawing them. */
async function bytes(name: string) {
  const r = await fetch(base + name); if (!r.ok) throw new Error(name + ' ' + r.status); const b = await r.arrayBuffer(), v = new DataView(b), parts: Uint8Array<ArrayBuffer>[] = []; const w = v.getUint32(16);
  for (let i = 8; i < b.byteLength;) { const n = v.getUint32(i); if (v.getUint32(i + 4) === 0x49444154) parts.push(new Uint8Array(b, i + 8, n)); i += n + 12; }
  const raw = new Uint8Array(await new Response(new Blob(parts).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()), rows = raw.length / (w + 1), o = new Uint8Array(rows * w); for (let j = 0; j < rows; j++) o.set(raw.subarray(j * (w + 1) + 1, (j + 1) * (w + 1)), j * w); return o;
}
function heights(b: Uint8Array, n: number) { const m = n * n, q = new Uint16Array(m), o = new Float32Array(m); for (let j = 0, k = 0; j < n; j++) for (let i = 0; i < n; i++, k++) { q[k] = b[k] + (b[k + m] << 8) + (i ? q[k - 1] : 0) + (j ? q[k - n] : 0) - (i && j ? q[k - n - 1] : 0); o[k] = q0 + q[k] * q1; } return o; }
function plane(b: Uint8Array) { const o = new Uint8Array(N * N); for (let j = 0, k = 0; j < N; j++) for (let i = 0; i < N; i++, k++) o[k] = b[k] + (i ? o[k - 1] : 0) + (j ? o[k - N] : 0) - (i && j ? o[k - N - 1] : 0); return o; }
const fb = new Float32Array(1), ib = new Uint32Array(fb.buffer); const half = (v: number) => { fb[0] = v; const x = ib[0], s = (x >> 16) & 0x8000, e = ((x >> 23) & 255) - 112, m = (x >> 13) & 0x3ff; return e <= 0 ? s : e >= 31 ? s | 0x7bff : s | (e << 10) | m; };
function slopes(h: Float32Array, n: number, step: number) { const m = n - 3, d = new Uint16Array(m * m * 2); for (let j = 0, k = 0; j < m; j++) for (let i = 0; i < m; i++, k += 2) { const a = (j + 1) * n + i + 1, p = h[a], q = h[a + 1], r = h[a + n], s = h[a + n + 1]; d[k] = half((q - p + s - r) / (2 * step)); d[k + 1] = half((r - p + s - q) / (2 * step)); } return d; }
const bil = (h: Float32Array, n: number, u: number, v: number) => { const i = Math.min(n - 2, Math.max(0, u | 0)), j = Math.min(n - 2, Math.max(0, v | 0)), a = u - i, b = v - j, k = j * n + i; return (h[k] * (1 - a) + h[k + 1] * a) * (1 - b) + (h[k + n] * (1 - a) + h[k + n + 1] * a) * b; };
/** Ground height from metres east and south of the north-west corner. */
function ground(x: number, y: number) { const t = tiles.get((y / N | 0) * 64 + (x / N | 0)); if (t) return bil(t.h, H, x % N + 1, y % N + 1); const m = mids.get((y / 8192 | 0) * 4 + (x / 8192 | 0)); if (m) return bil(m, 1027, x % 8192 / 8 + 1, y % 8192 / 8 + 1); return bil(root, 1027, x / 32 + 1, y / 32 + 1); }
const hash = (x: number, y: number, s = 0) => { let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(s, 1274126177); h = Math.imul(h ^ (h >>> 13), 1103515245); h ^= h >>> 16; return (h >>> 0) / 4294967296; };
const noise = (x: number, y: number, s = 0) => { const i = Math.floor(x), j = Math.floor(y); let a = x - i, b = y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b); return (hash(i, j, s) * (1 - a) + hash(i + 1, j, s) * a) * (1 - b) + (hash(i, j + 1, s) * (1 - a) + hash(i + 1, j + 1, s) * a) * b; };
const wood = (c: number) => c < 2;

/** Ground cover of one tile in one era, in the same eight channels the lidar tiles use:
 * distance to road, road type, water distance, canopy | crop, field type, wetness, mown grass and pavement. */
function cover(t: Tile, c: number, r: number, e: number) {
  const P = t.p, m = N * N, A = new Uint8Array(m * 4), B = new Uint8Array(m * 4), past = e < 3; if (e === TODAY) { for (let i = 0; i < m; i++) { const o = i * 4; for (let k = 0; k < 4; k++) { A[o + k] = P[k][i]; B[o + k] = P[4 + k][i]; } } return [A, B]; }
  const E = cls.get(e)!, T = cls.get(TODAY)!, M = G * G, x0 = c * N, y0 = r * N, nx = new Float32Array(130 * 130), ny = new Float32Array(130 * 130), nz = new Float32Array(130 * 130); for (let j = 0, k = 0; j < 130; j++) for (let i = 0; i < 130; i++, k++) { const X = (x0 + i * 4), Y = (y0 + j * 4); nx[k] = noise(X / 21, Y / 21, 1) - .5; ny[k] = noise(X / 21, Y / 21, 2) - .5; nz[k] = noise(X / 13, Y / 13, 3); }
  const amp = e === 2 ? 5 : 24;
  for (let j = 0, k = 0; j < N; j++) for (let i = 0; i < N; i++, k++) {
    const o = k * 4, n = (j >> 2) * 130 + (i >> 2), fx = (i & 3) / 4, fy = (j & 3) / 4, jx = nx[n] * (1 - fx) + nx[n + 1] * fx, jy = ny[n] * (1 - fy) + ny[n + 130] * fy, z = nz[n] * (1 - fx) * (1 - fy) + nz[n + 1] * fx * (1 - fy) + nz[n + 130] * (1 - fx) * fy + nz[n + 131] * fx * fy, g = Math.min(G - 1, Math.max(0, (y0 + j + jy * amp) / 16 | 0)) * G + Math.min(G - 1, Math.max(0, (x0 + i + jx * amp) / 16 | 0)), a = E[g], was = T[g], f = E[M + g], wat = P[2][k], wd = (128 - wat) / 8;
    A[o + 2] = wat;
    if (past) {
      let can = 0, crop = 0, cat = 0, wet = P[9][k] >> 2, pv = 0; const road = e === 2 && P[8][k] > 0; A[o] = road ? P[0][k] : 255; A[o + 1] = road ? 128 + 23 : 0;
      if (wood(a)) { can = 255; if (a === 1) wet = 175; } else if (a === 2) wet = 235; else if (a === 4) { crop = 255; cat = ((f & 3) * 2 + ((f >> 2) & 1)) << 5; } else if (a === 5 || a === 6) pv = 60;
      if (wat < 128 && wd < 11 && e > 0 && !can) { crop = 0; if (wd < 9 && z > .44) can = 210; } if (wat >= 124) can = crop = 0; if (road && P[0][k] < 60) can = crop = 0; if (e === 0 && a === 8) wet = P[9][k] >> 1; if (wd < 7 && wet < 150 && a !== 4) wet = 150;
      A[o + 3] = can; B[o] = crop; B[o + 1] = cat; B[o + 2] = wet; B[o + 3] = pv;
    } else {
      let can = P[3][k], crop = P[4][k], cat = P[5][k], wet = P[6][k], pv = P[7][k]; A[o] = P[0][k]; A[o + 1] = P[1][k];
      if (a !== was && wat < 124 && P[0][k] > 120) {
        if (wood(a)) { if (!wood(was)) { can = Math.max(can, 235); crop = 0; if (a === 1) wet = Math.max(wet, 165); pv = 0; } }
        else { if (wood(was) && wd > 7) can = z > .8 ? can : 0; if (a === 4) { crop = can > 90 ? 0 : 255; cat = ((f & 3) * 2 + ((f >> 2) & 1)) << 5; wet = 0; pv = 0; } else { crop = 0; if (a === 2) { wet = 235; can = Math.min(can, 60); } else if (a === 3) pv = 0; else if (a === 5) pv = Math.max(pv, 95); else if (a === 6) pv = Math.max(pv, z > .5 ? 235 : 95); } }
      }
      A[o + 3] = can; B[o] = crop; B[o + 1] = cat; B[o + 2] = wet; B[o + 3] = pv;
    }
  }
  return [A, B];
}
/** Trees of one 512 m square in one era. Today's come from the lidar inside the corridor; every other tree stands where the era's map has woods.
 * Eight numbers each: x, height above scene zero, z, turn, crown radius, height, random, kind. */
function trees(c: number, r: number, e: number, farms: number[][], A?: Uint8Array) {
  const t = tiles.get(r * 64 + c), E = cls.get(e)!, T = cls.get(TODAY)!, x0 = c * N, y0 = r * N, out: number[] = [], put = (x: number, y: number, h: number, rad: number, k: number, u: number, g = ground(x, y)) => out.push(rx + x, g - hs - .08, rz + y, u * 97 % 6.283, rad, h, u, k), at = (a: Uint8Array, x: number, y: number) => a[Math.min(G - 1, y / 16 | 0) * G + Math.min(G - 1, x / 16 | 0)];
  if (t && e >= 3) { const L = t.trees; for (let i = 0; i < L.length; i += 8) { const x = L[i], y = L[i + 1]; let h = L[i + 3], rad = L[i + 4]; if (e !== TODAY) { const was = at(T, x, y), now = at(E, x, y), wd = (128 - t.p[2][(y - y0 | 0) * N + (x - x0 | 0)]) / 8; if (wood(was) && !wood(now) && wd > 7 && L[i + 7] > 80) continue; if (e === 3) { h *= .8; rad *= .85; if (h < 3) continue; } else { h = Math.min(h * 1.06 + 1, 40); rad *= 1.05; } } put(x, y, h, rad, L[i + 5], L[i + 6], L[i + 2]); } if (e === TODAY) return new Float32Array(out); }
  const old = e === 1 ? 1 : 0, gap = e === 0 ? 13 : t ? (old ? 7.8 : 7) : 10.5, n = Math.floor(N / gap), s = N / n;
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    const X = c * n + i, Y = r * n + j, x = x0 + (i + .1 + .8 * hash(X, Y, 11)) * s, y = y0 + (j + .1 + .8 * hash(X, Y, 12)) * s, k = (y - y0 | 0) * N + (x - x0 | 0), a = at(E, x, y), u = hash(X, Y, 13), v = hash(X, Y, 14), w = hash(X, Y, 15), hy = (layers[Math.min(G - 1, y / 16 | 0) * G + Math.min(G - 1, x / 16 | 0)] >> 3) / 31, wat = t ? t.p[2][k] : a === 7 ? 200 : 60, wd = (128 - wat) / 8;
    if (wat > 116 || a === 7 || farms.some(f => Math.hypot(f[0] - x, f[1] - y) < f[2])) continue;
    if (e === 0) { const patch = noise(x / 150, y / 150, 21) + .3 * noise(x / 40, y / 40, 22); if (a === 2) { if (v < .2 && patch > .55) put(x, y, 2 + 5 * w * w, .5 + .7 * w, v < .07 ? 10 : 8, u); } else if (patch > .74 && v < .75) put(x, y, 3.5 + 8 * w, .7 + .13 * (3.5 + 8 * w), 7, u); else if (v < .09) put(x, y, .9 + 1.3 * w, .9 + .8 * w, 8, u); continue; }
    if (e >= 3) { if (t) { if (!(A && A[k * 4 + 3] > 150 && t.p[3][k] < 70 && wood(a))) continue; } else if (!wood(a) || v > .93) continue; }
    else if (t ? !(A && A[k * 4 + 3] > 128) : !wood(a)) { if (a > 2 && a < 5 && v < (e === 2 ? .0035 : .02)) put(x, y, 13 + 9 * w, 3.6 + 2.4 * w, v * 1e4 % 1 < .6 ? 3 : 9, u); continue; }
    if (old && v > .9) continue; const near = wd < 14, wetw = a === 1 || hy > .72; let K: number;
    if (near) K = u < .36 ? 0 : u < .66 ? 1 : u < .8 ? 2 : u < .92 ? (e < 3 ? 9 : 6) : 6;
    else if (wetw) K = e < 3 ? (hy > .9 && noise(x / 120, y / 120, 31) > .72 && v < .7 ? 10 : u < .34 ? 0 : u < .68 ? 9 : u < .8 ? 2 : u < .92 ? 4 : 3) : u < .55 ? 0 : u < .68 ? 1 : u < .84 ? 2 : 6;
    else { const dry = noise(x / 380, y / 380, 41); K = e < 3 ? (dry > .55 ? (u < .5 ? 3 : u < .78 ? 4 : u < .93 ? 5 : 9) : (u < .62 ? 5 : u < .76 ? 3 : u < .86 ? 4 : u < .95 ? 9 : 2)) : u < .4 ? 3 : u < .62 ? 4 : 5; }
    if (w > .86 && !old) K = 8; let h = K === 8 ? 2 + 2 * w : e === 1 ? 23 + 12 * w : e === 2 ? 15 + 12 * w : e >= 5 && t ? 12 + 8 * w : 13 + 11 * w; if (K === 10) h *= .72; const rad = K === 8 ? 1.4 + w : K === 10 ? h * .13 : h * (old ? .19 : .2) + .9 + v; put(x, y, h, rad, K, u);
  }
  for (let i = out.length / 8 - 1; i > 0; i--) { const j = hash(i, c * 64 + r, 9) * (i + 1) | 0; for (let k = 0; k < 8; k++) { const q = out[i * 8 + k]; out[i * 8 + k] = out[j * 8 + k]; out[j * 8 + k] = q; } }   // mixed order, so any part of the list covers the whole square
  return new Float32Array(out);
}
/** 1880: typical farmsteads beside the old section roads. Their places are not mapped. */
function farmsteads(t: Tile, c: number, r: number) {
  const out: any[] = [], clear: number[][] = [], D = t.p[0], W = t.p[2], F = t.p[8], x0 = c * N, y0 = r * N;
  for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) for (let k = 0; k < 60; k++) {
    const u = 40 + i * 216 + hash(c * 2 + i, r * 2 + j, 60 + k) * 200 | 0, v = 40 + j * 216 + hash(c * 2 + i, r * 2 + j, 160 + k) * 200 | 0, q = v * N + u; if (!F[q] || D[q] < 200 || D[q] > 252) continue;
    let gx = D[q + 4] - D[q - 4], gy = D[q + 4 * N] - D[q - 4 * N]; const l = Math.hypot(gx, gy); if (l < 20) break; gx /= l; gy /= l; const at = (a: number, b: number) => [u + gx * a - gy * b, v + gy * a + gx * b], hp = at(11, 0), bp = at(38, 20); if ([hp, bp].some(p => p[0] < 12 || p[1] < 12 || p[0] > 500 || p[1] > 500 || W[(p[1] | 0) * N + (p[0] | 0)] < 8 || W[(p[1] | 0) * N + (p[0] | 0)] >= 128)) break;
    if (hash(c * 2 + i, r * 2 + j, 77) > .62) break; const a = Math.atan2(-gx, -gy) , put = (p: number[], l: number, w: number, eave: number, ridge: number, rgb: number[], farm: number) => { const g = bil(t.h, H, p[0] + 1, p[1] + 1); out.push({ x: rx + x0 + p[0], y: -(rz + y0 + p[1]), l, w, a, z: +g.toFixed(2), eave, ridge, rgb, fill: 1, area: l * w, ring: null, farm }); clear.push([x0 + p[0], y0 + p[1], l * .5 + 5]); };
    put(hp, 9.5, 7, 4.9, 7.8, [98, 90, 82], 0); put(bp, 16, 11, 5, 9.6, [110, 104, 96], 1); if (hash(c, r, i + j * 2 + 5) > .5) put(at(20, -19), 5, 4, 2.4, 3.8, [104, 98, 90], 1); break;
  }
  return [out, clear] as const;
}
/** One colour picture of an era's land cover for distant ground: colour from the season's palette, alpha for open water. */
function paint(e: number, pal: number[], size: number) {
  const E = cls.get(e)!, M = G * G, s = G / size, o = new Uint8ClampedArray(size * size * 4), en = (v: number) => 255 * (v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055), lut = new Float32Array(16 * 32 * 3); for (let k = 0; k < 13; k++) for (let t = 0; t < 32; t++) for (let c = 0; c < 3; c++) lut[(k * 32 + t) * 3 + c] = en(pal[k * 3 + c] * (.86 + .28 * t / 31));
  for (let j = 0, q = 0; j < size; j++) for (let i = 0; i < size; i++, q += 4) { let a = 0, b = 0, d = 0, w = 0; for (let y = 0; y < s; y++) for (let x = 0; x < s; x++) { const g = (j * s + y) * G + i * s + x, c = E[g], f = E[M + g], k = c === 4 ? 9 + (f & 3) : c, t = c === 4 ? f >> 3 : Math.imul(g, 2654435761) >>> 27, l = (k * 32 + t) * 3; a += lut[l]; b += lut[l + 1]; d += lut[l + 2]; if (c === 7) w++; } const n = s * s; o[q] = a / n; o[q + 1] = b / n; o[q + 2] = d / n; o[q + 3] = w / n * 255; }
  return o;
}
/** Map layers for the overview, drawn over the ground: 1 land cover, 2 wetlands, 4 wet soils. */
function overlay(flags: number, e: number, cols: number[][], size: number) {
  const E = cls.get(e), s = G / size, o = new Uint8ClampedArray(size * size * 4); for (let j = 0, q = 0; j < size; j++) for (let i = 0; i < size; i++, q += 4) { const g = j * s * G + i * s, L = layers[g], w = (L >> 1) & 3; let c: number[] | null = null; if (flags & 1 && E) c = cols[E[g]]; if (flags & 4 && L >> 3 > 15) c = cols[12]; if (flags & 2 && w) c = cols[8 + w]; if (c) { o[q] = c[0]; o[q + 1] = c[1]; o[q + 2] = c[2]; o[q + 3] = c[3]; } }
  return o;
}
async function load(c: number, r: number) {
  const b = await bytes(`p_${c}_${r}.png`), v = new DataView(b.buffer), n = v.getUint32(0, true), out: any[] = [], move: Transferable[] = []; let at = 4 + n * 20;
  for (let i = 0; i < n; i++) {
    const [tc, tr, la, lt, lj] = [0, 1, 2, 3, 4].map(k => v.getUint32(4 + i * 20 + k * 4, true)), a = b.subarray(at, at + la), w = b.subarray(at + la, at + la + lt), js = new TextDecoder().decode(b.subarray(at + la + lt, at + la + lt + lj)); at += la + lt + lj; const m = H * H * 2, h = heights(a, H), p: Uint8Array[] = []; for (let k = 0; k < 10; k++) p.push(plane(a.subarray(m + k * N * N)));
    const T = new Uint8Array(w), tn = new DataView(T.buffer).getUint32(0, true), u16 = (o: number, k: number) => T[4 + o * tn + k] + (T[4 + (o + 1) * tn + k] << 8), u8 = (o: number, k: number) => T[4 + o * tn + k], tree = new Float32Array(tn * 8); for (let k = 0; k < tn; k++) tree.set([tc * N + u16(0, k) / 65535 * N, tr * N + u16(2, k) / 65535 * N, q0 + u16(4, k) * q1, u8(6, k) / 6, u8(7, k) / 20, u8(8, k), u8(9, k) / 255, u8(10, k)], k * 8);
    tiles.set(tr * 64 + tc, { h, p, trees: tree }); const W = a.slice(m + 10 * N * N), wn = new DataView(W.buffer).getUint32(0, true), wi = new DataView(W.buffer).getUint32(4, true); let water: any = null;
    if (wn) { const D = W.subarray(8), pos = new Float32Array(wn * 3), f = new Int8Array(wn * 2), s = new Uint8Array(wn * 4), ix = new Uint16Array(wi), io = wn * 11; let q = 0; for (let k = 0; k < wn; k++) { const eg = D[wn * 2 + k]; pos[k * 3] = rx + tc * N + D[wn * 3 + k] * 2 + (eg & 1 ? 2 : 0); pos[k * 3 + 2] = rz + tr * N + D[wn * 4 + k] * 2 + (eg & 2 ? 2 : 0); pos[k * 3 + 1] = q0 + (D[k] + (D[wn + k] << 8)) * q1 - hs; f[k * 2] = D[wn * 5 + k] - 128; f[k * 2 + 1] = D[wn * 6 + k] - 128; for (let z = 0; z < 4; z++) s[k * 4 + z] = D[wn * (7 + z) + k]; } for (let k = 0; k < wi; k++) { q = (q + D[io + k] + (D[io + wi + k] << 8)) & 0xffff; ix[k] = q; } water = { pos, f, s, ix }; move.push(pos.buffer, f.buffer, s.buffer, ix.buffer); }
    const hc = h.slice(), sl = slopes(h, H, 1); move.push(hc.buffer, sl.buffer); out.push({ c: tc, r: tr, h: hc, slope: sl, water, js });
  }
  return [out, move] as const;
}
const used: number[] = [];
async function classes(e: number) { if (!cls.has(e)) cls.set(e, await bytes(`era_${ERAS[e]}.png`)); const i = used.indexOf(e); if (i >= 0) used.splice(i, 1); used.push(e); while (used.length > 4) { const k = used.findIndex(v => v !== TODAY); cls.delete(used.splice(k, 1)[0]); } }
onmessage = async ev => {
  const { id, op, a } = ev.data; try {
    let out: any = null, move: Transferable[] = [];
    if (op === 'init') { ({ base, q0, q1, rx, rz, hs } = a); const [rb, lb] = await Promise.all([bytes('root.png'), bytes('layers.png')]); root = heights(rb, 1027); layers = lb;
      const m = new Float32Array(512 * 512); for (let j = 0; j < 512; j++) for (let i = 0; i < 512; i++) { let s = 0; for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) s += lb[(j * 4 + y) * G + i * 4 + x] & 1; m[j * 512 + i] = s / 16; } const blur = (a: Float32Array, R: number) => { const t = new Float32Array(a.length); for (const [sx, sy] of [[1, 512], [512, 1]]) { for (let k = 0; k < 512; k++) { let s = 0; const g = (i: number) => a[Math.min(511, Math.max(0, i)) * sx + k * sy]; for (let i = -R; i <= R; i++) s += g(i); for (let i = 0; i < 512; i++) { t[i * sx + k * sy] = s / (2 * R + 1); s += g(i + R + 1) - g(i - R); } } a.set(t); } return a; };
      const soft = blur(m.slice(), 1), wide = blur(blur(m.slice(), 26), 26), mask = new Uint8Array(512 * 512 * 4); for (let i = 0; i < 512 * 512; i++) { mask[i * 4] = soft[i] * 255; mask[i * 4 + 1] = Math.min(1, wide[i] * 1.6) * 255; mask[i * 4 + 3] = 255; }
      const rc = root.slice(), lc = lb.slice(), s = slopes(root, 1027, 32); out = { root: rc, slope: s, layers: lc, mask }; move = [rc.buffer, s.buffer, lc.buffer, mask.buffer]; }
    else if (op === 'mid') { const h = heights(await bytes(`m_${a.c}_${a.r}.png`), 1027), s = slopes(h, 1027, 8), hc = h.slice(); mids.set(a.r * 4 + a.c, h); out = { h: hc, slope: s }; move = [hc.buffer, s.buffer]; }
    else if (op === 'pack') { const [o, m] = await load(a.c, a.r); out = o; move = m; }
    else if (op === 'paint') { await classes(a.e); const o = paint(a.e, a.pal, a.size); out = new Uint8Array(o.buffer); move = [o.buffer]; }
    else if (op === 'overlay') { if (a.flags & 1) await classes(a.e); const o = overlay(a.flags, a.e, a.cols, a.size); out = new Uint8Array(o.buffer); move = [o.buffer]; }
    else if (op === 'raw') { const o = await bytes(a.name); out = o; move = [o.buffer]; }
    else if (op === 'era') { await Promise.all([classes(a.e), classes(TODAY)]); const t = tiles.get(a.r * 64 + a.c); let A, B; if (t) [A, B] = cover(t, a.c, a.r, a.e); const [farms, clear] = t && a.e === 2 ? farmsteads(t, a.c, a.r) : [[], []] as [any[], number[][]]; const T = trees(a.c, a.r, a.e, clear, A); out = { A, B, trees: T, farms }; move = [T.buffer]; if (A && B) move.push(A.buffer, B.buffer); }
    else if (op === 'drop') { for (const k of a.keys) tiles.delete(k); }
    else if (op === 'dropMid') mids.delete(a.k);
    postMessage({ id, out }, move);
  } catch (e) { postMessage({ id, err: String(e) }); }
};
