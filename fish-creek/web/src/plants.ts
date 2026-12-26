import * as THREE from 'three';
import { H0, LEAFLIGHT, patch } from './shared';
import { noiAt, type Land, type Slot } from './data';

/** Grass, crops, wetland and woodland plants close to the camera. The shader reads the ground cover to decide what grows where.
 * Every plant belongs to a fixed spot on the ground, CELL metres apart. The grid is wrapped round the viewer, so a plant stays the same plant until it is out of range.
 * RANK gives each spot, in a repeating TILE by TILE block, its place in the queue: lower quality levels draw the first part of the queue, which is the same part wherever the viewer is. */
const M = 224, CELL = .52, TILE = 52, RANK = (() => { const r = Float32Array.from({ length: TILE * TILE }, (_, i) => (i + .5) / (TILE * TILE)); let s = 9; for (let i = r.length - 1; i > 0; i--) { s = (s * 16807) % 2147483647; const j = s % (i + 1), t = r[i]; r[i] = r[j]; r[j] = t; } return r; })();
export class Plants {
  readonly group = new THREE.Group(); readonly cold = { value: 0 }; private h = new Float32Array(M * M); private a = new Uint8Array(M * M * 4); private b = new Uint8Array(M * M * 4); private at = ''; private x0 = 1e9; private z0 = 1e9; private rings: { g: THREE.InstancedBufferGeometry; o: THREE.Mesh; rank: number[] }[] = [];
  private u: Record<string, THREE.IUniform>; count = 0;
  constructor(private land: Land, tex: THREE.DataArrayTexture) {
    const t = (d: Uint8Array) => { const q = new THREE.DataTexture(d as Uint8Array<ArrayBuffer>, M, M); q.minFilter = q.magFilter = THREE.LinearFilter; return q; }, f = new THREE.DataTexture(this.h as Float32Array<ArrayBuffer>, M, M, THREE.RedFormat, THREE.FloatType); f.internalFormat = 'R32F';
    this.u = { uPH: { value: f }, uPA: { value: t(this.a) }, uPB: { value: t(this.b) }, uPO: { value: new THREE.Vector2() }, uPl: { value: tex }, uCold: { value: 0 } }; this.u.uCold = this.cold;
    this.ring(1, 104, 27); this.ring(2, 156, 78);
  }
  /** step 1: every spot, near the viewer. step 2: every second spot each way, from there out to r1. n spots each way must cover r1 and be a whole number of tiles. */
  private ring(step: number, n: number, r1: number) {
    const g = new THREE.InstancedBufferGeometry(), P: number[] = [], U: number[] = [], I: number[] = []; for (let q = 0; q < 2; q++) { const c = q ? 0 : 1, s = q ? 1 : 0, b = P.length / 3; for (const [x, y] of [[-.5, 0], [.5, 0], [-.5, .5], [.5, .5], [-.5, 1], [.5, 1]]) { P.push(x * c, y, x * s); U.push(x + .5, 1 - y); } I.push(b, b + 1, b + 2, b + 2, b + 1, b + 3, b + 2, b + 3, b + 4, b + 4, b + 3, b + 5); }
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(P.map((_, i) => i % 3 === 1 ? 1 : 0), 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); g.setIndex(I);
    const c: [number, number, number][] = []; for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) c.push([i, j, RANK[(i * step % TILE) * TILE + j * step % TILE]]); c.sort((a, b) => a[2] - b[2]); const A = new Float32Array(c.length * 2); c.forEach((q, i) => { A[i * 2] = q[0]; A[i * 2 + 1] = q[1]; }); g.setAttribute('iG', new THREE.InstancedBufferAttribute(A, 2));
    const own = { ...this.u, uGrid: { value: new THREE.Vector3(step, n, r1) } }, m = patch(new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, alphaToCoverage: true }), 'plant', own, s => {
      s.vertexShader = s.vertexShader.replace('void main() {', /* glsl */`attribute vec2 iG; uniform highp sampler2D uPH; uniform sampler2D uPA, uPB; uniform vec2 uPO; uniform vec3 uGrid; uniform float uCold; varying vec3 vP; varying vec4 vI; varying float vG;
float ph(ivec2 i){ return texelFetch(uPH,clamp(i,ivec2(0),ivec2(${M - 1})),0).r; }
void main() {`).replace('#include <beginnormal_vertex>', `vec2 id=(iG+uGrid.y*floor((uCam.xz/(uGrid.x*${CELL})-iG)/uGrid.y+.5))*uGrid.x; vec2 jt=h22(id); vec3 objectNormal=normalize(vec3((jt.x-.5)*1.1,1.,(jt.y-.5)*1.1));`).replace('#include <begin_vertex>', /* glsl */`
bool both=uGrid.x>1.5||max(mod(id.x,2.),mod(id.y,2.))<.5; vec2 p=(id+(both?jt*2.-.5:jt))*${CELL}; vec2 q=(p-uPO)/${M.toFixed(1)}; vec4 A=textureLod(uPA,q,0.), B=textureLod(uPB,q,0.); ivec2 ni=ivec2(p-uPO); float ct=floor(texelFetch(uPB,clamp(ni,ivec2(0),ivec2(${M - 1})),0).g*255./32.+.5), rc=texelFetch(uPA,clamp(ni,ivec2(0),ivec2(${M - 1})),0).g*255.;
float surf=floor(rc/64.), hw=(rc-surf*64.)/63.*6., rd=A.r*10., wd=(A.b*255.-128.)/8., can=A.a, wet=B.b, pv=B.a*255., r=h12(id+17.3), r2=h12(id+3.7), patchy=fbm(p*.09); float k=-1., s=0., w=1.; float d0=distance(p,uCam.xz);
if(d0>uGrid.z+1.||uGrid.x>1.5&&d0<22.||surf>.5&&rd<hw+.9||pv>150.||wd>.25||q.x<.01||q.y<.01||q.x>.99||q.y>.99){ k=-1.; }
else if(B.r>.55){ float kind=floor(ct*.5), rowX=mod(ct,2.); if(kind<.5){ if(uWheat>.05){ k=8.; s=.98*uWheat+.04; w=1.25; } else if(r<.5){ k=7.; s=.16; w=1.6; } } else if(kind<2.5){ float grow=kind<1.5?uCorn:uSoy; if(grow>.03){ if(rowX>.5) p.y=floor(p.y/.76+.5)*.76; else p.x=floor(p.x/.76+.5)*.76; p+=(jt-.5)*.09; k=kind<1.5?3.:4.; s=kind<1.5?2.75*grow:.95*grow; w=kind<1.5?.62:1.25; } else if(r<.10*(1.-uGreen*.5)){ k=7.; s=.2; w=1.5; } } else { k=0.; s=.42*uGreen+.10; w=1.6; } }
else if(can>.5){ if(wd>-1.6&&r<.55){ k=1.; s=.55*uGreen+.12; w=1.1; } else if(r<.62*smoothstep(.25,.6,patchy+.12)+.10){ k=5.; s=(.26+.42*r2)*uGreen*step(.04,uLeaf); w=1.15; } else if(r>.93){ k=7.; s=.3; } }
else if(wet>.62&&pv<30.){ k=r<.13+.4*smoothstep(.5,.75,patchy)?2.:1.; s=k>1.5?1.9:.95; s*=.55+.45*uGreen; w=k>1.5?.7:1.05; }
else if(pv>40.){ k=0.; s=.085+.05*uGreen; w=3.2; }
else if(wd>-3.&&r<.7){ k=1.; s=.8*(.5+.5*uGreen); }
else { k=r<.03*uGreen*smoothstep(.4,.7,patchy+.05)?6.:(r<.16?7.:0.); s=k>5.5&&k<6.5?.85:(.38+.5*patchy)*(.55+.45*uGreen); w=k<.5?1.35:1.; }
if(uCold>.5&&k>=0.){ if(k>1.5&&k<2.5) k=1.; s*=k<.5?.55:.62; } s*=.72+.56*r2; float dd=distance(p,uCam.xz); if(both){ s*=1.-smoothstep(58.,78.,dd); w*=mix(1.,1.45,smoothstep(16.,28.,dd)); if((dd<24.)==(uGrid.x>1.5)) k=-1.; } else s*=1.-smoothstep(17.,27.,dd);
vec2 hp=p-uPO-.5; ivec2 hi=ivec2(floor(hp)); vec2 hf=fract(hp); float gh=mix(mix(ph(hi),ph(hi+ivec2(1,0)),hf.x),mix(ph(hi+ivec2(0,1)),ph(hi+ivec2(1,1)),hf.x),hf.y)-${H0.toFixed(1)};
float an=r*6.28318; if(k>2.5&&k<4.5) an*=.12; float ca=cos(an), sa=sin(an); vec3 lp=vec3(position.x*w*s,position.y*s,position.z*w*s); lp.xz=mat2(ca,sa,-sa,ca)*lp.xz; float wind=(sin(uTime*1.6+p.x*.35+p.y*.21)+.5*sin(uTime*3.7+p.x*1.3))*.055*position.y*position.y*s; float push=(1.-smoothstep(.2,1.3,dd))*position.y; vec3 transformed=vec3(p.x+lp.x+wind,gh*uEx+lp.y-.03-push*s*.8,p.y+lp.z+wind*.5);
if(k<0.||s<.02) transformed=vec3(0.,-9999.,0.); vP=vec3(uv,k>7.5?0.:k); vG=k>7.5?1.:0.; vI=vec4(r2,position.y,can,smoothstep(.2,.9,dd));`);
      s.fragmentShader = s.fragmentShader.replace('void main() {', 'uniform highp sampler2DArray uPl; varying vec3 vP; varying vec4 vI; varying float vG;\nvoid main() {').replace('#include <map_fragment>', /* glsl */`vec4 t=texture(uPl,vP); vec2 du=fwidth(vP.xy)*256.; float al=t.a*(1.+max(0.,.5*log2(dot(du,du)*.5))*.42); al=clamp((al-.4)/max(fwidth(al),.0001)+.5,0.,1.); if(al<uCut) discard;
vec3 c=t.rgb; if(vP.z>5.5&&vP.z<6.5) c*=.72; float y=dot(c,vec3(.3,.6,.1)); c=mix(vec3(y),c,.72)*vec3(1.42,1.02,.60); float dead=vP.z<2.5||vP.z>5.5&&vP.z<6.5?1.-uGreen:(vP.z>2.5&&vP.z<4.5?uRipe*.95:0.); c=mix(c,vec3(.62,.46,.25)*(y*3.2+.06),dead*step(vP.z,6.5)); if(vG>.5) c=mix(c*vec3(.95,1.1,.9),vec3(.80,.60,.28)*(y*2.6+.10),uGold); else if(vP.z<.5) c*=mix(vec3(1.),vec3(1.04,1.12,.75),uFresh); c*=(.78+.44*vI.x)*mix(.42,1.05,smoothstep(0.,.7,vI.y)); c=mix(c,vec3(.8,.84,.9),uSnow*.55); diffuseColor=vec4(c,al);`)
        .replace('#include <normal_fragment_begin>', 'float faceDirection=1.; vec3 normal=normalize(vNormal); vec3 nonPerturbedNormal=normal;').replace('#include <lights_lambert_pars_fragment>', LEAFLIGHT).replace('#include <opaque_fragment>', 'gl_FragColor=vec4(outgoingLight,al);');
    });
    const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.receiveShadow = true; this.group.add(o); this.rings.push({ g, o, rank: c.map(q => q[2]) });
  }
  /** Refill the grid when the viewer has moved, more map data has arrived, or one era is dissolving into another. */
  update(cam: THREE.Vector3, density: number, above: number, slot: Slot, old: Slot | null, mix: number) {
    const on = above < 60; this.group.visible = on; if (!on) { this.count = 0; return; } this.count = 0; for (const r of this.rings) { let n = r.rank.length; if (density < 1) { let lo = 0; while (lo < n) { const m = (lo + n) >> 1; if (r.rank[m] < density) lo = m + 1; else n = m; } } r.g.instanceCount = n; this.count += r.g.instanceCount; }
    const x0 = Math.floor(cam.x) - M / 2, z0 = Math.floor(cam.z) - M / 2, L = this.land, key = [slot.e, slot.version, L.version, old ? old.e + ':' + Math.floor(mix * 8) : ''].join(); if (Math.abs(x0 - this.x0) < 24 && Math.abs(z0 - this.z0) < 24 && key === this.at) return; this.at = key; this.x0 = x0; this.z0 = z0;
    let tk = -2, p: ReturnType<typeof L.tiles.get>, s: ReturnType<typeof slot.tiles.get>, w: typeof s;
    for (let j = 0, k = 0; j < M; j++) for (let i = 0; i < M; i++, k++) { const x = x0 + i, z = z0 + j, q = L.key(x, z); if (q !== tk) { tk = q; p = L.tiles.get(q); s = slot.tiles.get(q); w = old?.tiles.get(q); } const c = old && noiAt(x, z) >= mix ? w : s; if (!p || !c) { this.h[k] = H0; this.a.fill(0, k * 4, k * 4 + 4); this.b.fill(0, k * 4, k * 4 + 4); this.b[k * 4 + 3] = 255; continue; }
      const u = x - p.x, v = z - p.z, o = (v * 512 + u) * 4, g = (v + 1) * 515 + u + 1; this.h[k] = (p.h[g] + p.h[g + 1] + p.h[g + 515] + p.h[g + 516]) / 4; for (let e = 0; e < 4; e++) { this.a[k * 4 + e] = c.A[o + e]; this.b[k * 4 + e] = c.B[o + e]; } }
    this.u.uPO.value.set(x0, z0); for (const t of ['uPH', 'uPA', 'uPB']) this.u[t].value.needsUpdate = true;
  }
}
