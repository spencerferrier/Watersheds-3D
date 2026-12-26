import * as THREE from 'three';
import { G, H0, HEAD } from './shared';
import type { Creek, Land, TileData } from './data';

/** Tileable ripple slopes built from random waves, so no texture file is needed. */
function ripples(n = 256) {
  let s = 11; const r = () => (s = (s * 16807) % 2147483647) / 2147483647, W: number[][] = []; for (let i = 0; i < 46; i++) { const k = 3 + r() ** 1.6 * 26, a = r() * 6.283; W.push([Math.round(Math.cos(a) * k), Math.round(Math.sin(a) * k), r() * 6.283, 1 / k ** .85]); }
  const f = new Float32Array(n * n * 3); let m = 0; for (let j = 0, q = 0; j < n; j++) for (let i = 0; i < n; i++, q += 3) for (const [kx, ky, p, a] of W) { const t = (kx * i + ky * j) / n * 6.2832 + p, c = Math.cos(t) * a; f[q] += c * kx * .06; f[q + 1] += c * ky * .06; f[q + 2] += Math.sin(t) * a; m = Math.max(m, Math.abs(f[q]), Math.abs(f[q + 1]), Math.abs(f[q + 2])); }
  const d = new Uint8Array(n * n * 4); for (let i = 0; i < n * n; i++) { for (let k = 0; k < 3; k++) d[i * 4 + k] = 127.5 + f[i * 3 + k] / m * 127; d[i * 4 + 3] = 255; }
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}
const LINE = (m: { mesh: THREE.Mesh; own: any }) => { m.mesh.frustumCulled = false; m.mesh.renderOrder = 5; return m; };
function lineMat(own: any) {
  return new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide, uniforms: { ...G, ...own } as any,
    vertexShader: 'uniform float uEx, uPx; uniform vec2 uRes; attribute vec4 aD; varying float vS, vM; void main(){ vec3 p=vec3(position.x,position.y*uEx,position.z); vec4 a=projectionMatrix*viewMatrix*vec4(p,1.), b=projectionMatrix*viewMatrix*vec4(p+vec3(aD.x,0.,aD.y),1.); vec2 d=(b.xy/b.w-a.xy/a.w)*uRes; d=normalize(d+1e-5); a.xy+=vec2(-d.y,d.x)*sign(aD.z)*uPx*abs(aD.z)/uRes*2.*a.w; vS=sign(aD.z); vM=aD.w; gl_Position=a.w>.5?a:vec4(2.,2.,2.,1.); }',
    fragmentShader: 'uniform float uOn, uSpill; uniform vec3 uCol; varying float vS, vM; void main(){ vec3 c=vM<uSpill?vec3(.74,.40,.10):uCol; gl_FragColor=vec4(c,(1.-smoothstep(.55,1.,abs(vS)))*uOn); }' });
}
/** A thin line along the creek for views from above, where the trees hide the water. It keeps the same width on screen. In 1993 the part below the spill is drawn in amber. */
export function courseLine(c: Creek) {
  const P: number[] = [], D: number[] = [], I: number[] = [], n = c.cx.length; let k = 0; for (let i = 0; i < n; i += 4, k++) { const a = Math.max(0, i - 6), b = Math.min(n - 1, i + 6); for (const s of [-1, 1]) { P.push(c.cx[i], c.h[i] - H0, c.cz[i]); D.push(c.cx[b] - c.cx[a], c.cz[b] - c.cz[a], s, c.rm[i]); } if (k) I.push(k * 2 - 2, k * 2 - 1, k * 2, k * 2, k * 2 - 1, k * 2 + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('aD', new THREE.Float32BufferAttribute(D, 4)); g.setIndex(I); const own = { uRes: { value: new THREE.Vector2(1, 1) }, uOn: { value: 0 }, uPx: { value: 1.7 }, uCol: { value: new THREE.Vector3(.20, .55, .78) }, uSpill: { value: -1 } }; return LINE({ mesh: new THREE.Mesh(g, lineMat(own)), own });
}
/** Map lines for the overview: streams, roads, the edge of the watershed. Coordinates arrive as steps in metres east and north. */
export function ribbons(lines: [number, number[]][], col: [number, number, number], px: (w: number) => number, land: Land, close = false) {
  const P: number[] = [], D: number[] = [], I: number[] = []; for (const [w, f] of lines) { let x = 0, y = 0; const q: number[][] = []; for (let i = 0; i < f.length; i += 2) { x += f[i]; y += f[i + 1]; q.push([x, -y]); } if (close) q.push(q[0]); q.forEach((p, i) => { const a = q[Math.max(0, i - 1)], b = q[Math.min(q.length - 1, i + 1)], k = P.length / 3, h = land.height(p[0], p[1]) - H0; for (const s of [-1, 1]) { P.push(p[0], h, p[1]); D.push(b[0] - a[0], b[1] - a[1], s * px(w), 99); } if (i) I.push(k - 2, k - 1, k, k, k - 1, k + 1); }); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('aD', new THREE.Float32BufferAttribute(D, 4)); g.setIndex(I); const own = { uRes: { value: new THREE.Vector2(1, 1) }, uOn: { value: 1 }, uPx: { value: 1 }, uCol: { value: new THREE.Vector3(...col) }, uSpill: { value: -1 } }, m = LINE({ mesh: new THREE.Mesh(g, lineMat(own)), own }); m.mesh.renderOrder = 4; return m;
}
/** How each era's water differs: height in metres above today's, glacial silt, the 1993 diesel film, speed, and shade from trees. */
export const WATERS = [[.55, 1, 0, 1.6, 0], [.06, 0, 0, 1, 1.2], [0, 0, 0, 1, .7], [0, 0, 1, 1, 1], [0, 0, 0, 1, 1], [.12, .12, 0, 1.2, 1], [.04, 0, 0, 1, 1.15]];
export class Water {
  readonly own = { uScene: { value: null as THREE.Texture | null }, uDepth: { value: null as THREE.Texture | null }, uRip: { value: ripples() }, uRes: { value: new THREE.Vector2() }, uNF: { value: new THREE.Vector2() }, uProj: { value: new THREE.Matrix4() }, uInvP: { value: new THREE.Matrix4() }, uSteps: { value: 24 }, uBoat: { value: new THREE.Vector4(0, 0, 0, 0) }, uLevel: { value: 0 }, uMilk: { value: 0 }, uOil: { value: 0 }, uFlow: { value: 1 }, uShadeK: { value: 1 } };
  readonly group = new THREE.Group(); private mat: THREE.ShaderMaterial; private meshes = new Map<number, THREE.Mesh>();
  /** The creek line, x and z every 2 m from source to mouth. Films and foam are laid along it. */
  creek: { x: Float32Array; z: Float32Array } = { x: new Float32Array(2), z: new Float32Array(2) };
  /** For each point of a water surface: metres along the creek, and metres to one side of it. */
  private along(p: Float32Array): Float32Array {
    const { x, z } = this.creek, n = p.length / 3, o = new Float32Array(n * 2), near: number[] = []; let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (let i = 0; i < n; i++) { a = Math.min(a, p[i * 3]); c = Math.max(c, p[i * 3]); b = Math.min(b, p[i * 3 + 2]); d = Math.max(d, p[i * 3 + 2]); }
    for (let i = 0; i < x.length; i += 6) if (x[i] > a - 80 && x[i] < c + 80 && z[i] > b - 80 && z[i] < d + 80) near.push(i); if (!near.length) for (let i = 0; i < x.length; i += 60) near.push(i);
    for (let i = 0; i < n; i++) { const X = p[i * 3], Z = p[i * 3 + 2]; let m = 1e18, k = 1; for (const q of near) { const e = (x[q] - X) ** 2 + (z[q] - Z) ** 2; if (e < m) { m = e; k = q; } } const c0 = k; for (let q = Math.max(1, c0 - 6); q < Math.min(x.length - 1, c0 + 7); q++) { const e = (x[q] - X) ** 2 + (z[q] - Z) ** 2; if (e < m) { m = e; k = q; } }
      k = Math.min(Math.max(k, 1), x.length - 2); const tx = x[k + 1] - x[k - 1], tz = z[k + 1] - z[k - 1], l = Math.hypot(tx, tz) || 1, dx = X - x[k], dz = Z - z[k]; o[i * 2] = k * 2 + Math.max(-3, Math.min(3, (dx * tx + dz * tz) / l)); o[i * 2 + 1] = (dz * tx - dx * tz) / l; }
    return o;
  }
  add(t: TileData) {
    const w = t.water; if (!w) return; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(w.pos, 3)); g.setAttribute('aF', new THREE.BufferAttribute(w.f, 2, true)); g.setAttribute('aW', new THREE.BufferAttribute(w.s, 4, true)); g.setAttribute('aS', new THREE.BufferAttribute(this.along(w.pos), 2)); g.setIndex(new THREE.BufferAttribute(w.ix, 1)); g.computeBoundingSphere(); g.boundingSphere!.radius += 200;
    const o = new THREE.Mesh(g, this.mat); o.renderOrder = 1; this.meshes.set(t.key, o); this.group.add(o);
  }
  drop(k: number) { const o = this.meshes.get(k); if (!o) return; this.group.remove(o); o.geometry.dispose(); this.meshes.delete(k); }
  /** Water of one era, or part way between two. */
  era(a: number, b: number, t: number) { const u = [this.own.uLevel, this.own.uMilk, this.own.uOil, this.own.uFlow, this.own.uShadeK]; u.forEach((q, i) => { q.value = WATERS[b][i] + (WATERS[a][i] - WATERS[b][i]) * t; }); }
  constructor() {
    this.mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { ...G, ...this.own } as any,
      vertexShader: 'uniform float uEx, uLevel; attribute vec2 aF; attribute vec4 aW; attribute vec2 aS; varying vec3 vW, vV; varying vec2 vF, vS; varying vec4 vA; void main(){ vec3 p=position; p.y=(p.y+uLevel)*uEx; vW=p; vF=aF; vS=aS; vA=aW; vec4 m=viewMatrix*vec4(p,1.); vV=m.xyz; gl_Position=projectionMatrix*m; }',
      fragmentShader: HEAD + /* glsl */`
uniform sampler2D uScene, uDepth, uRip; uniform vec2 uRes, uNF; uniform mat4 uProj, uInvP; uniform float uSteps, uMilk, uOil, uFlow, uShadeK; uniform vec4 uBoat; varying vec3 vW, vV; varying vec2 vF, vS; varying vec4 vA;
float lin(float d){ float z=d*2.-1.; return 2.*uNF.x*uNF.y/(uNF.y+uNF.x-z*(uNF.y-uNF.x)); }
vec3 rip(vec2 p, vec2 f, float sp){ // two overlapping phases carry the ripples downstream without stretching them
  float t=uTime*.32, a=fract(t), b=fract(t+.5); vec2 o=f*sp*2.6; vec3 A=texture2D(uRip,p-o*a+floor(t)*.37).xyz*2.-1., B=texture2D(uRip,p-o*b+floor(t+.5)*.37+.5).xyz*2.-1.; return mix(A,B,abs(a*2.-1.)); }
void main(){
  if(uBoat.w>.5){ vec2 b=vW.xz-uBoat.xy; float cb=cos(uBoat.z), sb=sin(uBoat.z); b=vec2(b.x*cb-b.y*sb,b.x*sb+b.y*cb); float tb=abs(b.y)/2.45; if(tb<1.&&abs(b.x)<.45*pow(1.-pow(tb,2.4),.72)*.97) discard; }
  vec2 suv=gl_FragCoord.xy/uRes; float sp=vA.x*uFlow, rf=vA.y, shade=min(vA.z*uShadeK,1.), dist=length(vV); vec2 f=normalize(vF+1e-4);
  vec2 al=vS; // metres along the creek and to one side
  vec3 r1=rip(vW.xz*.17,f,sp*.17), r2=rip(vW.xz*.55+3.1,f,sp*.6); float calm=smoothstep(.25,.75,fbm(vW.xz*.09-f*uTime*.05)); float amp=mix(.05,.12,calm)+sp*.07+rf*.36; amp*=1./(1.+dist*.006);
  vec2 s=(r1.xy*.8+r2.xy*.62)*amp; vec3 n=normalize(vec3(-s.x,1.,-s.y)); vec3 V=normalize(uCam-vW); float under=step(V.y,0.);
  // what lies below the surface
  float zw=-vV.z, z0=lin(texture2D(uDepth,suv).r); vec2 ruv=suv+n.xz*vec2(.045,.06)*clamp((z0-zw)*.8,0.,1.)/(1.+dist*.05); float z1=lin(texture2D(uDepth,ruv).r); if(z1<zw) {ruv=suv; z1=z0;}
  float thick=max(z1-zw,0.)*dist/zw, deep=thick*max(V.y,.12); vec3 bed=texture2D(uScene,ruv).rgb; vec3 T=exp(-(thick*.55+deep*1.0)*mix(vec3(.95,.72,1.25),vec3(5.,4.4,4.2),uMilk)); float sunl=max(uSun.y,.05);
  vec3 body=(uSunCol*sunl*.36*(1.-shade*.62)+uAmb*.62)*mix(vec3(.104,.098,.054),vec3(.30,.33,.31),uMilk); vec3 col=bed*T+body*(1.-T);
  // reflection: march the picture already drawn, then fall back to sky and tree line
  vec3 R=reflect(-V,n); R.y=abs(R.y)+.004; R=normalize(R); vec3 sky=skyBase(R); vec2 cp=R.xz/(R.y+.09); float cn=fbm(cp*1.15+vec2(uTime*.0035,uTime*.0012)); sky=mix(sky,uHor*.55+uSunCol*.16,smoothstep(1.-uCloud-.1,1.-uCloud+.3,cn+.13)*smoothstep(.02,.2,R.y)*.8);
  float az=atan(R.z,R.x)*14., line=shade*(.5+.5*fbm(vec2(az*1.3,vW.x*.02+R.y*3.))); vec3 woods=(uSunCol*sunl*.16+uAmb*.4)*(.35+1.1*vn(vec2(az*3.,R.y*7.)))*mix(vec3(.17,.135,.10),vec3(.075,.115,.035),uLeaf); vec3 refl=mix(woods,sky,smoothstep(line*.62,line*.62+.22,R.y));
  if(uSteps>1.&&dist<420.){ vec3 rv=(viewMatrix*vec4(R,0.)).xyz; float grow=1.+4.2/uSteps, len=max(.35,dist*.03), t=len*(.4+ign(gl_FragCoord.xy)*.8); 
    for(float i=0.;i<uSteps;i++){ vec3 q=vV+rv*t; vec4 c=uProj*vec4(q,1.); if(c.w<=0.) break; vec2 u=c.xy/c.w*.5+.5; if(u.x<0.||u.x>1.||u.y>1.||u.y<0.) break; float zs=lin(texture2D(uDepth,u).r), dz=-q.z-zs; if(dz>0.&&dz<max(len*2.4,1.2)){ vec2 e=smoothstep(vec2(0.),vec2(.07),u)*smoothstep(vec2(0.),vec2(.07),1.-u); refl=mix(refl,texture2D(uScene,u).rgb,e.x*e.y); break; } t+=len; len*=grow; } }
  float F=.02+.98*pow(1.-max(dot(n,V),0.),5.); F=mix(F,.0,under*.5); col=mix(col,refl,clamp(F,0.,1.)*.94);
  vec3 H=normalize(V+uSun); float gl=pow(max(dot(n,H),0.),420.)*3.+pow(max(dot(n,H),0.),60.)*.05; col+=uSunCol*gl*(1.-shade*.78)*smoothstep(0.,.08,uSun.y);
  if(uOil>0.&&vA.w>.02){ // the 1993 diesel: a thin film in drifting patches, dark with faint colour bands
    vec2 op=vec2(al.x*.05-uTime*sp*.05,al.y*.24); float film=fbm(op*1.5+4.)*.8+vn(op*5.+9.)*.2, cover=smoothstep(.36,.56,film)*vA.w*uOil, th=film*4.5;  vec3 band=.5+.5*cos(6.28318*(th+vec3(0.,.33,.67))); vec3 sheen=mix(vec3(dot(band,vec3(.333))),band,.6)*(uSunCol*sunl*.05*(1.-shade*.5)+uAmb*.22); col=mix(col,col*vec3(.55,.48,.38)+vec3(.012,.008,.003)+sheen*(.2+.6*smoothstep(.6,.4,film))/(1.+dist*.02),cover*.75); }
  // broken water on riffles, and thin foam lines against the banks
  float fo=rip(vec2(al.x*.13,al.y*.42),vec2(1.,0.),sp*.25).z*.55+rip(vec2(al.x*.55,al.y*1.1),vec2(1.,0.),sp*.8).z*.75+rf*1.1-1.02; float foam=smoothstep(.0,.42,fo)*smoothstep(.12,.5,rf)*(.25+.55*vn(al*vec2(9.,16.)-vec2(uTime*sp*9.,0.)))*1.15; foam+=smoothstep(.16,.0,deep)*smoothstep(.2,.6,vn(al*vec2(.7,2.)-vec2(uTime*sp*.7,0.)))*.10*sp; col=mix(col,(uSunCol*sunl*.3*(1.-shade*.5)+uAmb*.8)*.95,clamp(foam,0.,.85)/(1.+dist*.012));
  float a=smoothstep(0.,.10,deep+foam*.05); vec3 bank=texture2D(uScene,suv).rgb*mix(vec3(1.),vec3(.62),smoothstep(-.02,.06,deep)); col=mix(bank,col,a);
  float fd=dist; vec3 wdv=-V; float low=exp(-max(uCam.y+wdv.y*fd*.5,0.)/900.); float hz=1.-exp(-pow(fd*uHaze*low,1.25)); col=mix(col,skyBase(normalize(vec3(wdv.x,.035,wdv.z)))*.96,hz*.94);
  gl_FragColor=vec4(col,1.); }` });
  }
}
