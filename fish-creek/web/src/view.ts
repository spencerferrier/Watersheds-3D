import * as THREE from 'three';
import { G, H0, clamp, lerp, smooth } from './shared';
import type { Creek, Land, Slot } from './data';
import type { Trees } from './trees';

export type Mode = 'over' | 'canoe' | 'bird' | 'free';
/** Smooth a line with two running averages, which costs the same for any width. */
const blur = (a: ArrayLike<number>, r: number) => { let p = Float64Array.from(a); const n = p.length; for (let k = 0; k < 3; k++) { const o = new Float64Array(n); let s = 0; const at = (i: number) => p[clamp(i, 0, n - 1)]; for (let i = -r; i <= r; i++) s += at(i); for (let i = 0; i < n; i++) { o[i] = s / (2 * r + 1); s += at(i + r + 1) - at(i - r); } p = o; } return p; };

/** The overview and the three ways to travel. None of them passes through ground or trunks. */
export class View {
  readonly cam = new THREE.PerspectiveCamera(58, 1, .2, 26000); mode: Mode = 'over'; s = 0; playing = false; speed = 1; readonly start = 0; readonly len: number; alt = 62; yaw = 0; pitch = 0; fov = 58; orb = { x: 0, z: 0, d: 42000, yaw: .5, pitch: .72 }; roof = 0; level = 0; slot!: Slot;
  private p: Record<'canoe' | 'bird', [ArrayLike<number>, ArrayLike<number>]>; private top: ArrayLike<number>; private pos = new THREE.Vector3(); private q = new THREE.Quaternion(); private from?: { p: THREE.Vector3; q: THREE.Quaternion; t: number; far: boolean }; keys = new Set<string>(); stick = { x: 0, y: 0 }; fly = { p: new THREE.Vector3(), yaw: 0, pitch: -.2 }; private idle = 0; private vel = new THREE.Vector3(); heading = 0; boat = new THREE.Vector3(); above = 50;
  constructor(readonly C: Creek, private land: Land, private trees: Trees, readonly home: { x: number; z: number; w: number; h: number }) { this.p = { canoe: [C.cx, C.cz], bird: [blur(C.x, 34), blur(C.z, 34)] }; this.top = blur(C.top, 20); this.len = C.rm.length - 1; this.orb.x = home.x; this.orb.z = home.z; }
  private at(a: ArrayLike<number>, i: number) { i = clamp(i, 0, a.length - 1); const k = Math.min(a.length - 2, i | 0); return lerp(a[k], a[k + 1], i - k); }
  get mile() { return this.at(this.C.rm, this.s); }
  set mile(v: number) { const r = this.C.rm; let lo = 0, hi = this.len; while (hi - lo > 1) { const m = (lo + hi) >> 1; r[m] > v ? lo = m : hi = m; } this.s = clamp(lo + (r[lo] - v) / (r[lo] - r[hi] || 1), 0, this.len); }
  get riffle() { return this.at(this.C.riffle, this.s); }
  /** Whether there is enough water here to paddle: above about mile 31 the creek is a narrow headwater. */
  get afloat() { return this.mile < 31.3; }
  /** Distance at which the whole watershed fits the screen; set when the overview is framed. */
  far = 60000;
  get moving() { return !!this.from; }
  setMode(m: Mode) {
    if (m === this.mode) return; this.from = { p: this.cam.position.clone(), q: this.cam.quaternion.clone(), t: 0, far: m === 'over' || this.mode === 'over' };
    if (m === 'free') { if (this.mode === 'over') { const C = this.C, i = this.s | 0; this.fly = { p: new THREE.Vector3(C.cx[i], (C.h[i] - H0) * G.uEx.value + 160, C.cz[i] + 220), yaw: 0, pitch: -.45 }; } else { const e = new THREE.Euler().setFromQuaternion(this.cam.quaternion, 'YXZ'); this.fly = { p: this.cam.position.clone(), yaw: e.y, pitch: e.x }; this.from = undefined; } this.vel.set(0, 0, 0); }
    else if (this.mode === 'free') this.nearest(); this.mode = m; this.yaw = this.pitch = 0; if (m === 'over') this.orb.d = clamp(this.orb.d, 3500, this.far * 1.5);
  }
  private nearest() { let b = 1e12; const [x, z] = this.p.canoe; for (let i = 0; i <= this.len; i += 2) { const d = (x[i] - this.cam.position.x) ** 2 + (z[i] - this.cam.position.z) ** 2; if (d < b) { b = d; this.s = i; } } }
  drag(dx: number, dy: number, pan = false) {
    this.idle = 0; const k = .0042 * this.fov / 58; if (this.mode === 'free') { this.fly.yaw += dx * k; this.fly.pitch = clamp(this.fly.pitch + dy * k, -1.45, 1.3); }
    else if (this.mode === 'over') { const o = this.orb; if (pan) { const u = o.d * .0011, c = Math.cos(o.yaw), s = Math.sin(o.yaw), a = -dx * u, b = -dy * u / Math.max(.5, Math.sin(o.pitch)); o.x = clamp(o.x + c * a + s * b, this.home.x - this.home.w, this.home.x + this.home.w); o.z = clamp(o.z - s * a + c * b, this.home.z - this.home.h, this.home.z + this.home.h); } else { o.yaw -= dx * .005; o.pitch = clamp(o.pitch + dy * .004, .16, 1.54); } }
    else { this.yaw += dx * k; this.pitch = clamp(this.pitch + dy * k, this.mode === 'bird' ? -.75 : -.55, this.mode === 'bird' ? .9 : .95); }
  }
  zoom(f: number) { if (this.mode === 'over') this.orb.d = clamp(this.orb.d * f, 3500, this.far * 1.5); else if (this.mode === 'bird') this.alt = clamp(this.alt * f, 26, 2400); else this.fov = clamp(this.fov * Math.sqrt(f), 28, 72); }
  jump() { this.from = undefined; }
  update(dt: number) {
    const ex = G.uEx.value, L = this.land, c = this.C, lv = this.level, travel = this.mode === 'canoe' || this.mode === 'bird'; if (this.playing && travel && !this.from) { this.s = Math.min(this.len, this.s + dt * this.speed * (this.mode === 'canoe' ? 1.7 : 7) / 2); if (this.s >= this.len) this.playing = false; }
    this.idle += dt; const w = (this.at(c.h, this.s) - H0) * ex, [cx, cz] = this.p.canoe, bx = this.at(cx, this.s), bz = this.at(cz, this.s), hx = this.at(cx, this.s + 3) - this.at(cx, this.s - 3), hz = this.at(cz, this.s + 3) - this.at(cz, this.s - 3), head = Math.atan2(-hx, -hz); let dh = head - this.heading; dh = Math.atan2(Math.sin(dh), Math.cos(dh)); this.heading += dh * (dt > .5 || !this.playing ? 1 : 1 - Math.exp(-dt * Math.min(12, 2.2 * Math.max(1, this.speed * .5)))); const t = G.uTime.value; this.boat.set(bx, Math.max(w + lv * ex + .02, L.sceneY(bx, bz, ex) + .1) + Math.sin(t * 1.1) * .012, bz);
    if (this.mode === 'canoe') {
      const f = new THREE.Vector3(-Math.sin(this.heading), 0, -Math.cos(this.heading)); this.pos.copy(this.boat).addScaledVector(f, -1.0); this.pos.y += this.afloat ? .98 : 1.6; this.pos.y = Math.max(this.pos.y, L.sceneY(this.pos.x, this.pos.z, ex) + 1); if (this.playing && this.idle > 4) { this.yaw *= Math.exp(-dt * .5); this.pitch *= Math.exp(-dt * .5); }
      const e = new THREE.Euler(-.035 + this.pitch + Math.sin(t * .9) * .003, this.heading + this.yaw, Math.sin(t * .7) * .005, 'YXZ'); this.q.setFromEuler(e);
    } else if (this.mode === 'bird') {
      const [x, z] = this.p.bird, px = this.at(x, this.s), pz = this.at(z, this.s), a = this.s, r = 14 + this.alt * .12, vx = this.at(x, a + r) - this.at(x, a - r), vz = this.at(z, a + r) - this.at(z, a - r), l = Math.hypot(vx, vz) || 1, yw = Math.atan2(-vx / l, -vz / l) + this.yaw, back = this.alt * 1.55, pitch = clamp(.6 + this.pitch * .8, .12, 1.45); const ox = Math.sin(yw) * Math.cos(pitch) * back * 1.15, oz = Math.cos(yw) * Math.cos(pitch) * back * 1.15; let y = w + Math.sin(pitch) * back * 1.15; let floor = 0; for (let k = 0; k <= 4; k++) { const qx = px + ox * k / 4, qz = pz + oz * k / 4; floor = Math.max(floor, L.sceneY(qx, qz, ex) + 9 + this.roof * .5); } floor = Math.max(floor, Math.max(this.roof, this.at(this.top, this.s)) + w + 6); y = Math.max(y, floor);
      this.pos.set(px + ox, y, pz + oz); const ahead = this.alt * .35, m = new THREE.Matrix4().lookAt(this.pos, new THREE.Vector3(px - Math.sin(yw) * ahead, w + 4, pz - Math.cos(yw) * ahead), new THREE.Vector3(0, 1, 0)); const Q = new THREE.Quaternion().setFromRotationMatrix(m); if (this.playing && dt < .5) { this.q.slerp(Q, 1 - Math.exp(-dt * 5)); } else this.q.copy(Q); if (this.playing && this.idle > 6) this.yaw *= Math.exp(-dt * .25);
    } else if (this.mode === 'over') {
      const o = this.orb, y0 = L.sceneY(o.x, o.z, ex); this.pos.set(o.x + Math.sin(o.yaw) * Math.cos(o.pitch) * o.d, y0 + Math.sin(o.pitch) * o.d, o.z + Math.cos(o.yaw) * Math.cos(o.pitch) * o.d); this.pos.y = Math.max(this.pos.y, L.sceneY(this.pos.x, this.pos.z, ex) + 260); this.q.setFromRotationMatrix(new THREE.Matrix4().lookAt(this.pos, new THREE.Vector3(o.x, y0, o.z), new THREE.Vector3(0, 1, 0)));
    } else {
      const F = this.fly, k = this.keys, g = new THREE.Vector3((+k.has('d') || +k.has('arrowright')) - (+k.has('a') || +k.has('arrowleft')) + this.stick.x, (+k.has('e')) - (+k.has('q')), (+k.has('s') || +k.has('arrowdown')) - (+k.has('w') || +k.has('arrowup')) + this.stick.y), e = new THREE.Euler(F.pitch, F.yaw, 0, 'YXZ'); this.q.setFromEuler(e); const ground = L.sceneY(F.p.x, F.p.z, ex), v = clamp((F.p.y - ground) * .75, 5, 900) * (k.has('shift') ? 3 : 1) * Math.sqrt(Math.min(this.speed, 5)); g.clampLength(0, 1).multiplyScalar(v); g.set(g.x, 0, g.z).applyQuaternion(this.q).add(new THREE.Vector3(0, ((+k.has('e')) - (+k.has('q'))) * v, 0)); this.vel.lerp(g, 1 - Math.exp(-dt * 4)); F.p.addScaledVector(this.vel, dt);
      const H = this.home; F.p.x = clamp(F.p.x, H.x - H.w * .55, H.x + H.w * .55); F.p.z = clamp(F.p.z, H.z - H.h * .53, H.z + H.h * .53); this.trees.push(F.p, this.slot); let near = -1e9; for (const [i, j] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) near = Math.max(near, L.sceneY(F.p.x + i, F.p.z + j, ex)); const ti = L.tiles.get(L.key(F.p.x, F.p.z)), cv = ti && this.slot.tiles.get(ti.key); if (cv && cv.A[((F.p.z - ti.z | 0) * 512 + (F.p.x - ti.x | 0)) * 4 + 2] > 128) near += 1.6 * ex; F.p.y = clamp(F.p.y, near + 1.65, 6000); this.pos.copy(F.p);
    }
    const C = this.cam; if (this.from) {
      const f = this.from; f.t += dt / (f.far ? 3.2 : 2.2); const u = smooth(0, 1, f.t), y = f.far ? Math.exp(lerp(Math.log(Math.max(f.p.y, 1) + 60), Math.log(Math.max(this.pos.y, 1) + 60), u)) - 60 : lerp(f.p.y, this.pos.y, u) + Math.sin(Math.PI * u) * 24; C.position.lerpVectors(f.p, this.pos, f.far ? (this.mode === 'over' ? u * u : 1 - (1 - u) ** 2) : u); C.position.y = Math.max(y, L.sceneY(C.position.x, C.position.z, ex) + 1.2); C.quaternion.slerpQuaternions(f.q, this.q, u); if (f.t >= 1) { this.from = undefined; C.position.copy(this.pos); C.quaternion.copy(this.q); }
    } else { C.position.copy(this.pos); C.quaternion.copy(this.q); }
    this.above = C.position.y - L.sceneY(C.position.x, C.position.z, ex); const n = this.above > 45 ? clamp((this.above - 38) * .3, .25, 400) : .18, far = this.above > 3000 ? 120000 : 26000; if (Math.abs(n / C.near - 1) > .06 || C.fov !== this.fov || C.far !== far) { C.near = n; C.far = far; C.fov = this.fov; C.updateProjectionMatrix(); } C.updateMatrixWorld();
  }
}
