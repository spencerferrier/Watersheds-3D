import * as THREE from 'three';
import { G, H0, clamp } from './shared';

export interface Building { x: number; y: number; l: number; w: number; a: number; z: number; eave: number; ridge: number; rgb: number[]; fill: number; area: number; ring: number[][] | null; farm?: number }
export interface Bridge { name: string | null; a: number[]; b: number[]; half: number; length: number; kind: string }
export interface Era { id: string; short: string; label: string; title: string; evidence: string; basis: 'Reconstruction' | 'Mapped' | 'Scenario'; flow: number }
export interface Stop { name: string; km: number; water: string; life: string; people: string; look: string; eras: string[] }
export interface App {
  name: string; credit: string; origin: { east: number; north: number }; root: { west: number; north: number; size: number }; q: [number, number]; miles: [number, number][];
  packs: [number, number][]; tiles: [number, number][]; mids: [number, number][]; naip: [number, number]; eras: Era[]; stops: Stop[]; places: { name: string; water: boolean; x: number; y: number }[];
  gages: { id: string; name: string; x: number; y: number; sqmi: number; first: string; last: string }[]; spill: number; boundary: number[]; streams: [number, number[]][]; roads: [number, number[]][];
  sources: Record<string, { title: string; source: string; date: string; resolution: string; license: string; retrieved: string }>;
}
export interface Creek { x: Float32Array; z: Float32Array; cx: Float32Array; cz: Float32Array; h: Float32Array; rm: Float32Array; riffle: Float32Array; width: Float32Array; top: Float32Array }
export const TODAY = 4, TS = 512;

/** Calls to the background worker that unpacks map data. */
export class Engine {
  private w = new Worker(new URL('./worker.ts', import.meta.url), { type: 'module' }); private wait = new Map<number, [(v: any) => void, (e: any) => void]>(); private n = 0;
  constructor() { this.w.onmessage = e => { const p = this.wait.get(e.data.id); this.wait.delete(e.data.id); if (p) e.data.err ? p[1](new Error(e.data.err)) : p[0](e.data.out); }; this.w.onerror = e => { for (const p of this.wait.values()) p[1](new Error(e.message)); this.wait.clear(); }; }
  call(op: string, a: any = {}): Promise<any> { const id = ++this.n; return new Promise((y, n) => { this.wait.set(id, [y, n]); this.w.postMessage({ id, op, a }); }); }
}
const loader = new THREE.TextureLoader();
export async function image(url: string, aniso: number) { const t = await loader.loadAsync(url); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.anisotropy = aniso; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; return t; }
/** Load a vertical strip of square pictures as an array texture; an optional second strip supplies alpha. */
export async function strip(url: string, size: number, alpha?: string, srgb = true, aniso = 4) {
  const px = async (u: string) => { const i = await loader.loadAsync(u), im = i.image as HTMLImageElement, c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d', { willReadFrequently: true })!; g.drawImage(im, 0, 0); return g.getImageData(0, 0, c.width, c.height); };
  const [a, m] = await Promise.all([px(url), alpha ? px(alpha) : null]); if (m) for (let i = 0; i < a.data.length; i += 4) a.data[i + 3] = m.data[i];
  const t = new THREE.DataArrayTexture(new Uint8Array(a.data.buffer), size, size, a.height / size); t.format = THREE.RGBAFormat; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = alpha ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; t.needsUpdate = true; return t;
}
const floatTex = (d: Float32Array, n: number) => { const t = new THREE.DataTexture(d as Float32Array<ArrayBuffer>, n, n, THREE.RedFormat, THREE.FloatType); t.internalFormat = 'R32F'; t.needsUpdate = true; return t; };
const slopeTex = (d: Uint16Array, m: number, aniso: number) => { const t = new THREE.DataTexture(d as Uint16Array<ArrayBuffer>, m, m, THREE.RGFormat, THREE.HalfFloatType); t.internalFormat = 'RG16F'; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; t.needsUpdate = true; return t; };
export const rgba = (d: Uint8Array, n: number, aniso: number, srgb = false) => { const t = new THREE.DataTexture(d as Uint8Array<ArrayBuffer>, n, n); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; t.needsUpdate = true; return t; };

export interface Patch { h: Float32Array; hTex: THREE.Texture; sTex: THREE.Texture; img?: THREE.Texture; imgBusy?: boolean; used: number }
export interface WaterData { pos: Float32Array; f: Int8Array; s: Uint8Array; ix: Uint16Array }
export interface TileData extends Patch { c: number; r: number; x: number; z: number; key: number; water: WaterData | null; buildings: Building[]; bridges: Bridge[]; pack: PackPic }
export interface PackPic { c: number; r: number; x: number; z: number; img?: THREE.Texture; busy?: boolean; tiles: TileData[]; used: number }

/** The ground: one 32 m grid for the whole area, 8 m squares loaded when needed, and 1 m tiles along the creek. */
export class Land {
  tiles = new Map<number, TileData>(); packs = new Map<number, PackPic>(); mids = new Map<number, Patch>(); root!: Patch; mask!: THREE.Texture; private busy = new Set<number>(); private midBusy = new Set<number>(); private hasMid = new Set<number>(); readonly corridor = new Set<number>(); private list: [number, number][];
  readonly rx: number; readonly rz: number; cap = 12; failed = 0; onTile?: (t: TileData) => void; offTile?: (t: TileData) => void; imagery = true; version = 0;
  constructor(readonly S: App, readonly E: Engine, private aniso: number) { this.rx = S.root.west - S.origin.east; this.rz = S.origin.north - S.root.north; for (const [c, r] of S.mids) this.hasMid.add(r * 4 + c); for (const [c, r] of S.tiles) this.corridor.add(r * 64 + c); this.list = S.packs; }
  async init() {
    const [o, img] = await Promise.all([this.E.call('init', { base: new URL('data/', location.href).href, q0: this.S.q[0], q1: this.S.q[1], rx: this.rx, rz: this.rz, hs: H0 }), image('data/root.webp', this.aniso)]);
    this.root = { h: o.root, hTex: floatTex(o.root, 1027), sTex: slopeTex(o.slope, 1024, this.aniso), img, used: 0 }; this.mask = rgba(o.mask, 512, 1);
  }
  key(x: number, z: number) { const c = Math.floor((x - this.rx) / TS), r = Math.floor((z - this.rz) / TS); return c < 0 || r < 0 || c > 63 || r > 63 ? -1 : r * 64 + c; }
  midKey(x: number, z: number) { const c = Math.floor((x - this.rx) / 8192), r = Math.floor((z - this.rz) / 8192); return c < 0 || r < 0 || c > 3 || r > 3 ? -1 : r * 4 + c; }
  /** The 8 m square here, or nothing yet; asks for it to be loaded. */
  mid(k: number, frame: number) {
    const m = this.mids.get(k); if (m) { m.used = frame; if (this.imagery && !m.img && !m.imgBusy) { m.imgBusy = true; image(`data/m_${k % 4}_${k >> 2}.webp`, this.aniso).then(t => { if (this.mids.get(k) === m) m.img = t; else t.dispose(); }).catch(() => { this.failed++; }); } return m; }
    if (this.hasMid.has(k) && !this.midBusy.has(k) && this.midBusy.size < 2) { this.midBusy.add(k); this.E.call('mid', { c: k % 4, r: k >> 2 }).then(o => { this.mids.set(k, { h: o.h, hTex: floatTex(o.h, 1027), sTex: slopeTex(o.slope, 1024, this.aniso), used: frame }); this.version++; if (this.mids.size > 7) { const [q, p] = [...this.mids].reduce((a, b) => a[1].used < b[1].used ? a : b); for (const t of [p.hTex, p.sTex, p.img]) t?.dispose(); this.mids.delete(q); this.E.call('dropMid', { k: q }); } }).catch(() => { this.failed++; }).finally(() => this.midBusy.delete(k)); }
    return undefined;
  }
  midReady(k: number) { return this.mids.has(k) || !this.hasMid.has(k); }
  /** Fetch the nearest missing 1,024 m packs and drop the ones used longest ago. Returns how many are still to come. */
  stream(x: number, z: number, reach: number, frame: number) {
    const want: [number, number, number][] = [];
    for (const [c, r] of this.list) { const px = this.rx + c * 1024, pz = this.rz + r * 1024, d = Math.hypot(x - clamp(x, px, px + 1024), z - clamp(z, pz, pz + 1024)), k = r * 32 + c, p = this.packs.get(k); if (p) { p.used = frame - d; if (this.imagery && !p.img && !p.busy && d < reach) this.picture(p); } else if (d < reach && !this.busy.has(k)) want.push([d, c, r]); }
    want.sort((a, b) => a[0] - b[0]); for (const [, c, r] of want.slice(0, Math.max(0, 2 - this.busy.size))) this.load(c, r);
    if (this.packs.size > this.cap) { const [k, p] = [...this.packs].reduce((a, b) => a[1].used < b[1].used ? a : b); if (p.used < frame - reach) { for (const t of p.tiles) { this.offTile?.(t); t.hTex.dispose(); t.sTex.dispose(); this.tiles.delete(t.key); } p.img?.dispose(); this.packs.delete(k); this.version++; this.E.call('drop', { keys: p.tiles.map(t => t.key) }); } }
    return want.length + this.busy.size;
  }
  private picture(p: PackPic) { p.busy = true; image(`data/p_${p.c}_${p.r}.webp`, this.aniso).then(t => { if (this.packs.get(p.r * 32 + p.c) === p) p.img = t; else t.dispose(); }).catch(() => { this.failed++; }); }
  private async load(c: number, r: number) {
    const k = r * 32 + c; this.busy.add(k);
    try {
      const o = await this.E.call('pack', { c, r }), p: PackPic = { c, r, x: this.rx + c * 1024, z: this.rz + r * 1024, tiles: [], used: 1e9 };
      for (const t of o) { const j = JSON.parse(t.js), T: TileData = { c: t.c, r: t.r, x: this.rx + t.c * TS, z: this.rz + t.r * TS, key: t.r * 64 + t.c, h: t.h, hTex: floatTex(t.h, 515), sTex: slopeTex(t.slope, 512, this.aniso), water: t.water, buildings: j.buildings, bridges: j.bridges, pack: p, used: 0 }; p.tiles.push(T); this.tiles.set(T.key, T); this.onTile?.(T); }
      this.packs.set(k, p); this.version++; if (this.imagery) this.picture(p);
    } catch (e) { this.failed++; console.warn(e); await new Promise(f => setTimeout(f, 3000)); }
    this.busy.delete(k);
  }
  private bil(h: Float32Array, n: number, u: number, v: number) { const i = clamp(u | 0, 0, n - 2), j = clamp(v | 0, 0, n - 2), a = u - i, b = v - j, k = j * n + i; return (h[k] * (1 - a) + h[k + 1] * a) * (1 - b) + (h[k + n] * (1 - a) + h[k + n + 1] * a) * b; }
  /** Real ground height in metres above sea level. */
  height(x: number, z: number) {
    const p = this.tiles.get(this.key(x, z)); if (p) return this.bil(p.h, 515, x - p.x + 1, z - p.z + 1);
    const mk = this.midKey(x, z), m = this.mids.get(mk); if (m) return this.bil(m.h, 1027, (x - this.rx - (mk % 4) * 8192) / 8 + 1, (z - this.rz - (mk >> 2) * 8192) / 8 + 1);
    return this.bil(this.root.h, 1027, clamp((x - this.rx) / 32 + 1, 0, 1025.9), clamp((z - this.rz) / 32 + 1, 0, 1025.9));
  }
  sceneY(x: number, z: number, ex: number) { return (this.height(x, z) - H0) * ex; }
}

/** What one era puts on the ground: colours for distant land, 1 m ground cover for each tile, and trees. */
export interface Square { key: number; x: number; z: number; data: Float32Array; cells: number[][]; mesh?: THREE.Mesh; used: number }
export class Slot {
  cls?: THREE.Texture; tiles = new Map<number, { A: Uint8Array; B: Uint8Array; aTex: THREE.Texture; bTex: THREE.Texture; farms: Building[] }>(); squares = new Map<number, Square>(); private busy = new Set<number>(); private key = ''; dead = false; version = 0;
  onSquare?: (s: Square) => void; offSquare?: (s: Square) => void; onFarms?: (k: number, b: Building[]) => void;
  constructor(readonly e: number, private L: Land, private size: number, private aniso: number) { }
  get past() { return this.e < 3; }
  /** Colours of distant ground for the season. */
  async paint(pal: number[]) { const k = pal.map(v => v.toFixed(3)).join(); if (k === this.key) return; this.key = k; const d = await this.L.E.call('paint', { e: this.e, pal, size: this.size }); if (this.dead || k !== this.key) return; this.cls?.dispose(); this.cls = rgba(d, this.size, this.aniso, true); this.cls.wrapS = this.cls.wrapT = THREE.ClampToEdgeWrapping; }
  /** Ask for ground cover and trees near a point. Returns how many are still to come within the inner reach. */
  stream(x: number, z: number, reach: number, inner: number, frame: number) {
    const L = this.L, R = Math.ceil(reach / TS), c0 = Math.floor((x - L.rx) / TS), r0 = Math.floor((z - L.rz) / TS), want: [number, number, number, number][] = []; let left = 0;
    for (let j = -R; j <= R; j++) for (let i = -R; i <= R; i++) { const c = c0 + i, r = r0 + j; if (c < 0 || r < 0 || c > 63 || r > 63) continue; const px = L.rx + c * TS, pz = L.rz + r * TS, d = Math.hypot(x - clamp(x, px, px + TS), z - clamp(z, pz, pz + TS)), k = r * 64 + c; if (d > reach) continue; const q = this.squares.get(k); if (q) { q.used = frame - d; continue; } if (d < inner) left++; if (this.busy.has(k)) continue; if (L.corridor.has(k) ? !L.tiles.has(k) : !L.midReady(L.midKey(px + 1, pz + 1))) { if (!L.corridor.has(k)) L.mid(L.midKey(px + 1, pz + 1), frame); continue; } want.push([d, k, c, r]); }
    want.sort((a, b) => a[0] - b[0]); for (const [, k, c, r] of want.slice(0, Math.max(0, 3 - this.busy.size))) this.load(k, c, r);
    const cap = (2 * R + 1) ** 2 + 6; if (this.squares.size > cap) { const s = [...this.squares.values()].reduce((a, b) => a.used < b.used ? a : b); this.drop(s.key); }
    return left;
  }
  private async load(k: number, c: number, r: number) {
    this.busy.add(k); try {
      const o = await this.L.E.call('era', { c, r, e: this.e }); if (this.dead || (this.L.corridor.has(k) && (!this.L.tiles.has(k) || !o.A))) return;
      if (o.A) { this.tiles.set(k, { A: o.A, B: o.B, aTex: rgba(o.A, TS, this.aniso), bTex: rgba(o.B, TS, this.aniso), farms: o.farms }); if (o.farms.length) this.onFarms?.(k, o.farms); }
      const d: Float32Array = o.trees, cells: number[][] = Array.from({ length: 64 }, () => []), x = this.L.rx + c * TS, z = this.L.rz + r * TS; for (let i = 0; i < d.length; i += 8) cells[clamp((d[i + 2] - z) / 64 | 0, 0, 7) * 8 + clamp((d[i] - x) / 64 | 0, 0, 7)].push(i);
      const s: Square = { key: k, x, z, data: d, cells, used: 1e9 }; this.squares.set(k, s); this.version++; this.onSquare?.(s);
    } catch (e) { console.warn(e); } finally { this.busy.delete(k); }
  }
  drop(k: number) { const s = this.squares.get(k), t = this.tiles.get(k); if (s) { this.offSquare?.(s); this.squares.delete(k); } if (t) { t.aTex.dispose(); t.bTex.dispose(); this.tiles.delete(k); } this.version++; }
  dispose() { this.dead = true; for (const k of [...this.squares.keys()]) this.drop(k); this.cls?.dispose(); }
}

/** The dissolve pattern between two eras: evenly spread values, so the change moves at a steady pace. Shared by the shaders and the plants. */
export const NOI = (() => { const n = 256, a = new Float32Array(n * n); let s = 77; const R = () => (s = (s * 16807) % 2147483647) / 2147483647; for (const [w, amp] of [[8, 1], [32, .45], [128, .16]]) { const g = Array.from({ length: w * w }, R); for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const u = i / n * w, v = j / n * w, x = u | 0, y = v | 0, f = (t: number) => t * t * (3 - 2 * t), p = f(u - x), q = f(v - y), at = (b: number, c: number) => g[(c % w) * w + b % w]; a[j * n + i] += amp * ((at(x, y) * (1 - p) + at(x + 1, y) * p) * (1 - q) + (at(x, y + 1) * (1 - p) + at(x + 1, y + 1) * p) * q); } } const o = Array.from(a.keys()).sort((p, q) => a[p] - a[q]), d = new Uint8Array(n * n); o.forEach((k, i) => { d[k] = i / o.length * 256; }); return d; })();
export const noiAt = (x: number, z: number) => NOI[((Math.floor(z / 2) & 255) << 8) + (Math.floor(x / 2) & 255)] / 255;
export function noiTex() { const t = new THREE.DataTexture(NOI as Uint8Array<ArrayBuffer>, 256, 256, THREE.RedFormat); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearFilter; t.needsUpdate = true; return t; }

/** Creek line: one point every 2 m from source to mouth. */
export function readCreek(b: Uint8Array, S: App): Creek {
  const v = new DataView(b.buffer, b.byteOffset), n = v.getUint32(0, true); let at = 4; const cm = () => { const o = new Float32Array(n); let q = v.getInt32(at, true); at += 4; for (let i = 0; i < n; i++) { q += (b[at + i] | b[at + n + i] << 8) << 16 >> 16; o[i] = q / 100; } at += 2 * n; return o; }, u8 = (k: number) => { const o = new Float32Array(n); for (let i = 0; i < n; i++) o[i] = b[at + i] * k; at += n; return o; }, neg = (a: Float32Array) => a.map(q => -q);
  const x = cm(), z = neg(cm()), cx = cm(), cz = neg(cm()), h = cm(), riffle = u8(1 / 255), width = u8(1 / 8), top = u8(1 / 5), T = S.miles, len = T[T.length - 1][0] - T[0][0], rm = new Float32Array(n); for (let i = 0, k = 0; i < n; i++) { const km = T[0][0] + len * i / (n - 1); while (k < T.length - 2 && T[k + 1][0] < km) k++; rm[i] = T[k][1] + (T[k + 1][1] - T[k][1]) * (km - T[k][0]) / (T[k + 1][0] - T[k][0]); }
  return { x, z, cx, cz, h, rm, riffle, width, top };
}
/** Colours of distant ground by class, for the season. Order: the nine classes, then grain, corn, soybeans, hay. */
export function palette(): number[] {
  const mix = (a: number[], b: number[], t: number) => a.map((v, i) => v + (b[i] - v) * t), leaf = G.uLeaf.value, gr = G.uGreen.value, fr = G.uFresh.value, tu = G.uTurn.value, grass = mix([.235, .195, .105], mix([.085, .125, .032], [.10, .165, .035], fr), gr), bare = [.185, .135, .087];
  const wood = mix([.095, .078, .058], mix(mix([.034, .055, .016], [.05, .085, .02], fr), [.17, .085, .022], tu), leaf), wetw = mix([.088, .074, .055], mix(mix([.036, .054, .021], [.052, .082, .026], fr), [.15, .10, .028], tu), leaf), field = (g: number, c: number[], ripe: number[], r: number) => mix(bare, mix(c, ripe, r), clamp((g - .1) / .6, 0, 1));
  return [wood, wetw, mix([.20, .165, .095], [.060, .105, .050], gr), grass.map(v => v * 1.05), bare, mix(grass, [.21, .20, .185], .35), mix(grass, [.25, .24, .22], .72), [.018, .032, .036], mix([.17, .14, .085], [.150, .140, .068], gr), field(G.uWheat.value, [.075, .125, .035], [.44, .33, .13], G.uGold.value), field(G.uCorn.value, [.052, .105, .022], [.36, .27, .12], G.uRipe.value), field(G.uSoy.value, [.062, .125, .025], [.30, .21, .075], G.uRipe.value), grass.map(v => v * .95)].flat();
}
