import * as THREE from 'three';
import { G, H0, clamp, lerp, smooth } from './shared';
import type { Land, Stretch } from './data';
import type { Trees } from './trees';

export type Mode = 'canoe' | 'bird' | 'free';
const blur = (a: number[], r: number) => a.map((_, i) => { let s = 0, w = 0; for (let k = -r * 2; k <= r * 2; k++) { const g = Math.exp(-.5 * (k / r) ** 2); s += a[clamp(i + k, 0, a.length - 1)] * g; w += g; } return s / w; });

/** The three ways to travel. All of them move along real positions and never pass through ground or trunks. */
export class View {
  readonly cam = new THREE.PerspectiveCamera(58, 1, .2, 26000); mode: Mode = 'bird'; s = 0; playing = false; speed = 1; readonly start: number; readonly len: number; alt = 62; yaw = 0; pitch = 0; fov = 58;
  private p: Record<'canoe' | 'bird', [number[], number[]]>; private top: number[]; private pos = new THREE.Vector3(); private q = new THREE.Quaternion(); private from?: { p: THREE.Vector3; q: THREE.Quaternion; t: number }; keys = new Set<string>(); stick = { x: 0, y: 0 }; private fly = { p: new THREE.Vector3(), yaw: 0, pitch: -.2 }; private idle = 0; private vel = new THREE.Vector3(); heading = 0; boat = new THREE.Vector3(); above = 50;
  constructor(readonly S: Stretch, private land: Land, private trees: Trees) {
    const c = S.creek, z = c.n.map(v => -v); this.p = { canoe: [c.cx, c.cn.map(v => -v)], bird: [blur(c.x, 42), blur(z, 42)] }; this.top = blur(c.top, 25); this.start = c.rm.findIndex(r => r <= 2.42); this.len = c.rm.length - 1; this.s = this.start;
  }
  private at(a: number[], i: number) { i = clamp(i, 0, a.length - 1); const k = Math.min(a.length - 2, i | 0); return lerp(a[k], a[k + 1], i - k); }
  get mile() { return this.at(this.S.creek.rm, this.s); }
  set mile(v: number) { const r = this.S.creek.rm; let lo = this.start, hi = this.len; while (hi - lo > 1) { const m = (lo + hi) >> 1; r[m] > v ? lo = m : hi = m; } this.s = clamp(lo + (r[lo] - v) / (r[lo] - r[hi] || 1), this.start, this.len); }
  get riffle() { return this.at(this.S.creek.riffle, this.s); }
  setMode(m: Mode) { if (m === this.mode) return; this.from = { p: this.cam.position.clone(), q: this.cam.quaternion.clone(), t: 0 }; if (m === 'free') { const e = new THREE.Euler().setFromQuaternion(this.cam.quaternion, 'YXZ'); this.fly = { p: this.cam.position.clone(), yaw: e.y, pitch: e.x }; this.vel.set(0, 0, 0); } else if (this.mode === 'free') this.nearest(); this.mode = m; this.yaw = this.pitch = 0; }
  private nearest() { let b = 1e12; const [x, z] = this.p.canoe; for (let i = this.start; i <= this.len; i++) { const d = (x[i] - this.cam.position.x) ** 2 + (z[i] - this.cam.position.z) ** 2; if (d < b) { b = d; this.s = i; } } }
  drag(dx: number, dy: number) { this.idle = 0; const k = .0042 * this.fov / 58; if (this.mode === 'free') { this.fly.yaw += dx * k; this.fly.pitch = clamp(this.fly.pitch + dy * k, -1.45, 1.3); } else { this.yaw += dx * k; this.pitch = clamp(this.pitch + dy * k, this.mode === 'bird' ? -.75 : -.55, this.mode === 'bird' ? .9 : .95); } }
  zoom(f: number) { if (this.mode === 'bird') this.alt = clamp(this.alt * f, 26, 900); else this.fov = clamp(this.fov * Math.sqrt(f), 28, 72); }
  jump() { this.from = undefined; }
  update(dt: number) {
    const ex = G.uEx.value, L = this.land, c = this.S.creek; if (this.playing && this.mode !== 'free') { this.s = Math.min(this.len, this.s + dt * this.speed * (this.mode === 'canoe' ? 1.7 : 7) / 2); if (this.s >= this.len) this.playing = false; }
    this.idle += dt; const w = (this.at(c.h, this.s) - H0) * ex, [cx, cz] = this.p.canoe, bx = this.at(cx, this.s), bz = this.at(cz, this.s), hx = this.at(cx, this.s + 3) - this.at(cx, this.s - 3), hz = this.at(cz, this.s + 3) - this.at(cz, this.s - 3), head = Math.atan2(-hx, -hz); let dh = head - this.heading; dh = Math.atan2(Math.sin(dh), Math.cos(dh)); this.heading += dh * (dt > .5 || !this.playing ? 1 : 1 - Math.exp(-dt * 2.2)); const t = G.uTime.value; this.boat.set(bx, Math.max(w + .02, L.sceneY(bx, bz, ex) + .1) + Math.sin(t * 1.1) * .012, bz);
    if (this.mode === 'canoe') {
      const f = new THREE.Vector3(-Math.sin(this.heading), 0, -Math.cos(this.heading)); this.pos.copy(this.boat).addScaledVector(f, -1.0); this.pos.y += .98; if (this.playing && this.idle > 4) { this.yaw *= Math.exp(-dt * .5); this.pitch *= Math.exp(-dt * .5); }
      const e = new THREE.Euler(-.035 + this.pitch + Math.sin(t * .9) * .003, this.heading + this.yaw, Math.sin(t * .7) * .005, 'YXZ'); this.q.setFromEuler(e);
    } else if (this.mode === 'bird') {
      const [x, z] = this.p.bird, px = this.at(x, this.s), pz = this.at(z, this.s), a = this.s, r = 14 + this.alt * .12, vx = this.at(x, a + r) - this.at(x, a - r), vz = this.at(z, a + r) - this.at(z, a - r), l = Math.hypot(vx, vz) || 1, yw = Math.atan2(-vx / l, -vz / l) + this.yaw, back = this.alt * 1.55, pitch = clamp(.52 + this.pitch * .8, .12, 1.45); const ox = Math.sin(yw) * Math.cos(pitch) * back * 1.15, oz = Math.cos(yw) * Math.cos(pitch) * back * 1.15; let y = w + Math.sin(pitch) * back * 1.15; let floor = 0; for (let k = 0; k <= 4; k++) { const qx = px + ox * k / 4, qz = pz + oz * k / 4; floor = Math.max(floor, L.sceneY(qx, qz, ex) + 9); } floor = Math.max(floor, (this.at(this.top, this.s) - this.at(c.h, this.s)) + w + 6); y = Math.max(y, floor);
      this.pos.set(px + ox, y, pz + oz); const ahead = this.alt * .35, m = new THREE.Matrix4().lookAt(this.pos, new THREE.Vector3(px - Math.sin(yw) * ahead, w + 4, pz - Math.cos(yw) * ahead), new THREE.Vector3(0, 1, 0)); const Q = new THREE.Quaternion().setFromRotationMatrix(m); if (this.playing && dt < .5) { this.q.slerp(Q, 1 - Math.exp(-dt * 5)); } else this.q.copy(Q); if (this.playing && this.idle > 6) this.yaw *= Math.exp(-dt * .25);
    } else {
      const F = this.fly, k = this.keys, g = new THREE.Vector3((+k.has('d') || +k.has('arrowright')) - (+k.has('a') || +k.has('arrowleft')) + this.stick.x, (+k.has('e')) - (+k.has('q')), (+k.has('s') || +k.has('arrowdown')) - (+k.has('w') || +k.has('arrowup')) + this.stick.y), e = new THREE.Euler(F.pitch, F.yaw, 0, 'YXZ'); this.q.setFromEuler(e); const ground = L.sceneY(F.p.x, F.p.z, ex), v = clamp((F.p.y - ground) * .75, 5, 260) * (k.has('shift') ? 3 : 1) * Math.sqrt(this.speed); g.clampLength(0, 1).multiplyScalar(v); g.set(g.x, 0, g.z).applyQuaternion(this.q).add(new THREE.Vector3(0, ((+k.has('e')) - (+k.has('q'))) * v, 0)); this.vel.lerp(g, 1 - Math.exp(-dt * 4)); F.p.addScaledVector(this.vel, dt);
      const D = this.S.detail, x0 = L.dx + 20, z0 = L.dz + 20; F.p.x = clamp(F.p.x, x0, x0 + D.cols * D.size - 40); F.p.z = clamp(F.p.z, z0, z0 + D.rows * D.size - 40); this.trees.push(F.p); let near = -1e9; for (const [i, j] of [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]) near = Math.max(near, L.sceneY(F.p.x + i, F.p.z + j, ex)); const cv = L.coverAt(F.p.x, F.p.z); if (cv && cv[2] > 128) near += 1.1 * ex; F.p.y = clamp(F.p.y, near + 1.65, 1600); this.pos.copy(F.p);
    }
    const C = this.cam; if (this.from) { this.from.t += dt / 2.2; const u = smooth(0, 1, this.from.t); C.position.lerpVectors(this.from.p, this.pos, u); C.position.y += Math.sin(Math.PI * u) * (this.mode === 'free' ? 0 : 24); C.quaternion.slerpQuaternions(this.from.q, this.q, u); if (this.from.t >= 1) this.from = undefined; } else { C.position.copy(this.pos); C.quaternion.copy(this.q); }
    this.above = C.position.y - L.sceneY(C.position.x, C.position.z, ex); const n = this.above > 45 ? clamp((this.above - 38) * .3, .25, 160) : .18; if (Math.abs(n / C.near - 1) > .06 || C.fov !== this.fov) { C.near = n; C.fov = this.fov; C.updateProjectionMatrix(); } C.updateMatrixWorld();
  }
}
