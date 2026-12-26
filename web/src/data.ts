import * as THREE from 'three';
import { H0, clamp } from './shared';

export interface Stretch {
  name: string; origin: { east: number; north: number; height: number }; root: { west: number; north: number; size: number }; mid: { west: number; north: number; size: number };
  detail: { west: number; north: number; cols: number; rows: number; size: number }; q: [number, number];
  creek: { x: number[]; n: number[]; cx: number[]; cn: number[]; h: number[]; rm: number[]; riffle: number[]; top: number[] };
  bridges: { name: string; a: number[]; b: number[]; deck: number; half: number; length: number }[];
  buildings: { x: number; y: number; l: number; w: number; a: number; z: number; eave: number; ridge: number; rgb: number[]; fill: number; area: number; ring: number[][] | null }[];
  sources: Record<string, { title: string; source: string; date: string; resolution: string; license: string; retrieved: string }>;
}
export async function inflate(url: string): Promise<ArrayBuffer> {
  const r = await fetch(url); if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return new Response(r.body!.pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();
}
/** Undo the packing in 80_tiles.py: low bytes then high bytes, each row stored as differences. */
export function heights(buf: ArrayBuffer, n: number, q: [number, number], at = 0): Float32Array {
  const b = new Uint8Array(buf, at), m = n * n, out = new Float32Array(m); let first = 0;
  for (let j = 0, k = 0; j < n; j++) { let v = first; for (let i = 0; i < n; i++, k++) { v = (v + b[k] + (b[k + m] << 8)) & 0xffff; if (!i) first = v; out[k] = q[0] + v * q[1]; } }
  return out;
}
export function floatTex(d: Float32Array, n: number) { const t = new THREE.DataTexture(d as Float32Array<ArrayBuffer>, n, n, THREE.RedFormat, THREE.FloatType); t.internalFormat = 'R32F'; t.needsUpdate = true; return t; }
/** Slopes (dh/dx, dh/dz) as a filtered texture, so relief stays visible when the mesh is coarse. */
export function slopeTex(h: Float32Array, n: number, step: number, aniso: number) {
  const m = n - 3, d = new Uint16Array(m * m * 2), f = THREE.DataUtils.toHalfFloat;
  for (let j = 0, k = 0; j < m; j++) for (let i = 0; i < m; i++, k += 2) { const a = (j + 1) * n + i + 1, p = h[a], q = h[a + 1], r = h[a + n], s = h[a + n + 1]; d[k] = f((q - p + s - r) / (2 * step)); d[k + 1] = f((r - p + s - q) / (2 * step)); }
  const t = new THREE.DataTexture(d, m, m, THREE.RGFormat, THREE.HalfFloatType); t.internalFormat = 'RG16F'; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; t.needsUpdate = true; return t;
}
const loader = new THREE.TextureLoader();
export async function image(url: string, aniso: number) { const t = await loader.loadAsync(url); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.anisotropy = aniso; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; return t; }
/** Load a vertical strip of square pictures as an array texture; an optional second strip supplies alpha. */
export async function strip(url: string, size: number, alpha?: string, srgb = true, aniso = 4) {
  const px = async (u: string) => { const i = await loader.loadAsync(u), im = i.image as HTMLImageElement, c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const g = c.getContext('2d', { willReadFrequently: true })!; g.drawImage(im, 0, 0); return g.getImageData(0, 0, c.width, c.height); };
  const [a, m] = await Promise.all([px(url), alpha ? px(alpha) : null]); if (m) for (let i = 0; i < a.data.length; i += 4) a.data[i + 3] = m.data[i];
  const t = new THREE.DataArrayTexture(new Uint8Array(a.data.buffer), size, size, a.height / size); t.format = THREE.RGBAFormat; t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = alpha ? THREE.ClampToEdgeWrapping : THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = aniso; t.needsUpdate = true; return t;
}
export interface Pack { c: number; r: number; x: number; z: number; h: Float32Array; cover: Uint8Array; hTex: THREE.Texture; sTex: THREE.Texture; aTex: THREE.Texture; bTex: THREE.Texture; img: THREE.Texture; used: number }

export class Land {
  packs = new Map<number, Pack>(); private busy = new Set<number>(); root!: Float32Array; mid!: Float32Array; rootTex!: THREE.Texture[]; midTex!: THREE.Texture[];
  readonly rx: number; readonly rz: number; readonly mx: number; readonly mz: number; readonly dx: number; readonly dz: number; readonly cols: number; readonly rows: number; cap = 48; failed = 0;
  constructor(readonly S: Stretch, private aniso: number) {
    const O = S.origin; this.rx = S.root.west - O.east; this.rz = O.north - S.root.north; this.mx = S.mid.west - O.east; this.mz = O.north - S.mid.north; this.dx = S.detail.west - O.east; this.dz = O.north - S.detail.north; this.cols = S.detail.cols; this.rows = S.detail.rows;
  }
  async init() {
    const [r, m, ri, mi] = await Promise.all([inflate('data/root.bin'), inflate('data/mid.bin'), image('data/root.webp', this.aniso), image('data/mid.webp', this.aniso)]);
    this.root = heights(r, 1027, this.S.q); this.mid = heights(m, 1027, this.S.q);
    this.rootTex = [floatTex(this.root, 1027), slopeTex(this.root, 1027, 32, this.aniso), ri]; this.midTex = [floatTex(this.mid, 1027), slopeTex(this.mid, 1027, 8, this.aniso), mi];
  }
  key(x: number, z: number) { const c = Math.floor((x - this.dx) / 512), r = Math.floor((z - this.dz) / 512); return c < 0 || r < 0 || c >= this.cols || r >= this.rows ? -1 : r * this.cols + c; }
  /** Fetch the nearest missing tiles and drop the ones furthest away. */
  stream(x: number, z: number, reach: number, frame: number) {
    const want: [number, number][] = [];
    for (let r = 0; r < this.rows; r++) for (let c = 0; c < this.cols; c++) {
      const px = this.dx + c * 512, pz = this.dz + r * 512, d = Math.hypot(x - clamp(x, px, px + 512), z - clamp(z, pz, pz + 512)), k = r * this.cols + c, p = this.packs.get(k);
      if (p) p.used = frame - d; else if (d < reach && !this.busy.has(k)) want.push([d, k]);
    }
    want.sort((a, b) => a[0] - b[0]);
    for (const [, k] of want.slice(0, 4 - this.busy.size)) this.load(k);
    if (this.packs.size > this.cap) { const [k, p] = [...this.packs].reduce((a, b) => a[1].used < b[1].used ? a : b); for (const t of [p.hTex, p.sTex, p.aTex, p.bTex, p.img]) t.dispose(); this.packs.delete(k); }
    return want.length + this.busy.size;
  }
  private async load(k: number) {
    this.busy.add(k); const c = k % this.cols, r = (k / this.cols) | 0;
    try {
      const [b, img] = await Promise.all([inflate(`data/d_${c}_${r}.bin`), image(`data/d_${c}_${r}.webp`, this.aniso)]), n = 515, h = heights(b, n, this.S.q), src = new Uint8Array(b, n * n * 2), m = 512 * 512, cover = new Uint8Array(m * 8);
      for (let q = 0; q < 8; q++) for (let i = 0, a = q * m; i < m; i++) cover[i * 8 + q] = src[a + i];
      const half = (o: number) => { const d = new Uint8Array(m * 4); for (let i = 0; i < m; i++) for (let q = 0; q < 4; q++) d[i * 4 + q] = cover[i * 8 + o + q]; const t = new THREE.DataTexture(d, 512, 512); t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = this.aniso; t.needsUpdate = true; return t; };
      this.packs.set(k, { c, r, x: this.dx + c * 512, z: this.dz + r * 512, h, cover, hTex: floatTex(h, n), sTex: slopeTex(h, n, 1, this.aniso), aTex: half(0), bTex: half(4), img, used: Infinity });
    } catch (e) { this.failed++; console.warn(e); await new Promise(f => setTimeout(f, 3000)); }
    this.busy.delete(k);
  }
  private bil(h: Float32Array, n: number, u: number, v: number) { const i = clamp(u | 0, 0, n - 2), j = clamp(v | 0, 0, n - 2), a = u - i, b = v - j, k = j * n + i; return (h[k] * (1 - a) + h[k + 1] * a) * (1 - b) + (h[k + n] * (1 - a) + h[k + n + 1] * a) * b; }
  /** Real ground height in metres above sea level. */
  height(x: number, z: number) {
    const p = this.packs.get(this.key(x, z)); if (p) return this.bil(p.h, 515, x - p.x + 1, z - p.z + 1);
    const u = (x - this.mx) / 8 + 1, v = (z - this.mz) / 8 + 1; if (u > 1 && v > 1 && u < 1025 && v < 1025) return this.bil(this.mid, 1027, u, v);
    return this.bil(this.root, 1027, clamp((x - this.rx) / 32 + 1, 0, 1025.9), clamp((z - this.rz) / 32 + 1, 0, 1025.9));
  }
  sceneY(x: number, z: number, ex: number) { return (this.height(x, z) - H0) * ex; }
  coverAt(x: number, z: number) { const p = this.packs.get(this.key(x, z)); return p ? p.cover.subarray(((z - p.z | 0) * 512 + (x - p.x | 0)) * 8) : null; }
}
