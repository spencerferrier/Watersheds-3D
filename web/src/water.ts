import * as THREE from 'three';
import { G, H0, HEAD } from './shared';
import { inflate, type Stretch } from './data';

/** Tileable ripple slopes built from random waves, so no texture file is needed. */
function ripples(n = 256) {
  let s = 11; const r = () => (s = (s * 16807) % 2147483647) / 2147483647, W: number[][] = []; for (let i = 0; i < 46; i++) { const k = 3 + r() ** 1.6 * 26, a = r() * 6.283; W.push([Math.round(Math.cos(a) * k), Math.round(Math.sin(a) * k), r() * 6.283, 1 / k ** .85]); }
  const f = new Float32Array(n * n * 3); let m = 0; for (let j = 0, q = 0; j < n; j++) for (let i = 0; i < n; i++, q += 3) for (const [kx, ky, p, a] of W) { const t = (kx * i + ky * j) / n * 6.2832 + p, c = Math.cos(t) * a; f[q] += c * kx * .06; f[q + 1] += c * ky * .06; f[q + 2] += Math.sin(t) * a; m = Math.max(m, Math.abs(f[q]), Math.abs(f[q + 1]), Math.abs(f[q + 2])); }
  const d = new Uint8Array(n * n * 4); for (let i = 0; i < n * n; i++) { for (let k = 0; k < 3; k++) d[i * 4 + k] = 127.5 + f[i * 3 + k] / m * 127; d[i * 4 + 3] = 255; }
  const t = new THREE.DataTexture(d, n, n); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.generateMipmaps = true; t.anisotropy = 4; t.needsUpdate = true; return t;
}
/** A thin line along the creek for views from above, where the trees hide the water. It keeps the same width on screen. */
export function courseLine(S: Stretch) {
  const c = S.creek, i0 = c.rm.findIndex(r => r <= 2.42), P: number[] = [], D: number[] = [], I: number[] = []; let k = 0;
  for (let i = i0; i < c.cx.length; i += 3, k++) { const a = Math.max(0, i - 6), b = Math.min(c.cx.length - 1, i + 6); for (const s of [-1, 1]) { P.push(c.cx[i], c.h[i] - H0, -c.cn[i]); D.push(c.cx[b] - c.cx[a], -(c.cn[b] - c.cn[a]), s); } if (k) I.push(k * 2 - 2, k * 2 - 1, k * 2, k * 2, k * 2 - 1, k * 2 + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('aD', new THREE.Float32BufferAttribute(D, 3)); g.setIndex(I);
  const own = { uRes: { value: new THREE.Vector2(1, 1) }, uOn: { value: 0 }, uPx: { value: 1.7 } }, m = new THREE.ShaderMaterial({ transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide, uniforms: { ...G, ...own } as any,
    vertexShader: 'uniform float uEx, uPx; uniform vec2 uRes; attribute vec3 aD; varying float vS; void main(){ vec3 p=vec3(position.x,position.y*uEx,position.z); vec4 a=projectionMatrix*viewMatrix*vec4(p,1.), b=projectionMatrix*viewMatrix*vec4(p+vec3(aD.x,0.,aD.y),1.); vec2 d=(b.xy/b.w-a.xy/a.w)*uRes; d=normalize(d+1e-5); a.xy+=vec2(-d.y,d.x)*aD.z*uPx/uRes*2.*a.w; vS=aD.z; gl_Position=a.w>.5?a:vec4(2.,2.,2.,1.); }',
    fragmentShader: 'uniform float uOn; varying float vS; void main(){ gl_FragColor=vec4(.20,.55,.78,(1.-smoothstep(.55,1.,abs(vS)))*uOn*.8); }' }), o = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 5; return { mesh: o, own };
}
export class Water {
  mesh!: THREE.Mesh; readonly own = { uScene: { value: null as THREE.Texture | null }, uDepth: { value: null as THREE.Texture | null }, uRip: { value: ripples() }, uRes: { value: new THREE.Vector2() }, uNF: { value: new THREE.Vector2() }, uProj: { value: new THREE.Matrix4() }, uInvP: { value: new THREE.Matrix4() }, uSteps: { value: 24 }, uBoat: { value: new THREE.Vector4(0, 0, 0, 0) } };
  async init(S: Stretch) {
    const b = await inflate('data/water.bin'), [n, m] = new Uint32Array(b, 0, 2), ib = new THREE.InterleavedBuffer(new Uint8Array(b, 8, n * 12), 12), g = new THREE.BufferGeometry(), v = new DataView(b, 8, n * 12), pos = new Float32Array(n * 3), x0 = S.detail.west - S.origin.east, z0 = S.origin.north - S.detail.north;
    for (let i = 0; i < n; i++) { pos[i * 3] = x0 + v.getUint16(i * 12, true); pos[i * 3 + 2] = z0 + v.getUint16(i * 12 + 2, true); pos[i * 3 + 1] = S.q[0] + v.getUint16(i * 12 + 4, true) * S.q[1] - H0; }
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); const f = new Int8Array(n * 2), w = new Uint8Array(n * 4); for (let i = 0; i < n; i++) { f[i * 2] = v.getInt8(i * 12 + 6); f[i * 2 + 1] = v.getInt8(i * 12 + 7); for (let k = 0; k < 4; k++) w[i * 4 + k] = v.getUint8(i * 12 + 8 + k); } void ib;
    g.setAttribute('aF', new THREE.BufferAttribute(f, 2, true)); g.setAttribute('aW', new THREE.BufferAttribute(w, 4, true)); g.setIndex(new THREE.BufferAttribute(new Uint32Array(b.slice(8 + n * 12, 8 + n * 12 + m * 4)), 1));
    const mat = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide, uniforms: { ...G, ...this.own } as any,
      vertexShader: 'uniform float uEx; attribute vec2 aF; attribute vec4 aW; varying vec3 vW, vV; varying vec2 vF; varying vec4 vA; void main(){ vec3 p=position; p.y*=uEx; vW=p; vF=aF; vA=aW; vec4 m=viewMatrix*vec4(p,1.); vV=m.xyz; gl_Position=projectionMatrix*m; }',
      fragmentShader: HEAD + /* glsl */`
uniform sampler2D uScene, uDepth, uRip; uniform vec2 uRes, uNF; uniform mat4 uProj, uInvP; uniform float uSteps; uniform vec4 uBoat; varying vec3 vW, vV; varying vec2 vF; varying vec4 vA;
float lin(float d){ float z=d*2.-1.; return 2.*uNF.x*uNF.y/(uNF.y+uNF.x-z*(uNF.y-uNF.x)); }
vec3 rip(vec2 p, vec2 f, float sp){ // two overlapping phases carry the ripples downstream without stretching them
  float t=uTime*.32, a=fract(t), b=fract(t+.5); vec2 o=f*sp*2.6; vec3 A=texture2D(uRip,p-o*a+floor(t)*.37).xyz*2.-1., B=texture2D(uRip,p-o*b+floor(t+.5)*.37+.5).xyz*2.-1.; return mix(A,B,abs(a*2.-1.)); }
void main(){
  if(uBoat.w>.5){ vec2 b=vW.xz-uBoat.xy; float cb=cos(uBoat.z), sb=sin(uBoat.z); b=vec2(b.x*cb-b.y*sb,b.x*sb+b.y*cb); float tb=abs(b.y)/2.45; if(tb<1.&&abs(b.x)<.45*pow(1.-pow(tb,2.4),.72)*.97) discard; }
  vec2 suv=gl_FragCoord.xy/uRes; float sp=vA.x, rf=vA.y, shade=vA.z, dist=length(vV); vec2 f=normalize(vF+1e-4);
  vec2 al=vec2(dot(vW.xz,f),dot(vW.xz,vec2(-f.y,f.x)));
  vec3 r1=rip(vW.xz*.17,f,sp*.17), r2=rip(vW.xz*.55+3.1,f,sp*.6); float calm=smoothstep(.25,.75,fbm(vW.xz*.09-f*uTime*.05)); float amp=mix(.05,.12,calm)+sp*.07+rf*.36; amp*=1./(1.+dist*.006);
  vec2 s=(r1.xy*.8+r2.xy*.62)*amp; vec3 n=normalize(vec3(-s.x,1.,-s.y)); vec3 V=normalize(uCam-vW); float under=step(V.y,0.);
  // what lies below the surface
  float zw=-vV.z, z0=lin(texture2D(uDepth,suv).r); vec2 ruv=suv+n.xz*vec2(.045,.06)*clamp((z0-zw)*.8,0.,1.)/(1.+dist*.05); float z1=lin(texture2D(uDepth,ruv).r); if(z1<zw) {ruv=suv; z1=z0;}
  float thick=max(z1-zw,0.)*dist/zw, deep=thick*max(V.y,.12); vec3 bed=texture2D(uScene,ruv).rgb; vec3 T=exp(-(thick*.55+deep*1.0)*vec3(.95,.72,1.25)); float sunl=max(uSun.y,.05);
  vec3 body=(uSunCol*sunl*.36*(1.-shade*.62)+uAmb*.62)*vec3(.104,.098,.054); vec3 col=bed*T+body*(1.-T);
  // reflection: march the picture already drawn, then fall back to sky and tree line
  vec3 R=reflect(-V,n); R.y=abs(R.y)+.004; R=normalize(R); vec3 sky=skyBase(R); vec2 cp=R.xz/(R.y+.09); float cn=fbm(cp*1.15+vec2(uTime*.0035,uTime*.0012)); sky=mix(sky,uHor*.55+uSunCol*.16,smoothstep(1.-uCloud-.1,1.-uCloud+.3,cn+.13)*smoothstep(.02,.2,R.y)*.8);
  float az=atan(R.z,R.x)*14., line=shade*(.5+.5*fbm(vec2(az*1.3,vW.x*.02+R.y*3.))); vec3 woods=(uSunCol*sunl*.16+uAmb*.4)*(.35+1.1*vn(vec2(az*3.,R.y*7.)))*mix(vec3(.17,.135,.10),vec3(.075,.115,.035),uLeaf); vec3 refl=mix(woods,sky,smoothstep(line*.62,line*.62+.22,R.y));
  if(uSteps>1.&&dist<420.){ vec3 rv=(viewMatrix*vec4(R,0.)).xyz; float grow=1.+4.2/uSteps, len=max(.35,dist*.03), t=len*(.4+ign(gl_FragCoord.xy)*.8); 
    for(float i=0.;i<uSteps;i++){ vec3 q=vV+rv*t; vec4 c=uProj*vec4(q,1.); if(c.w<=0.) break; vec2 u=c.xy/c.w*.5+.5; if(u.x<0.||u.x>1.||u.y>1.||u.y<0.) break; float zs=lin(texture2D(uDepth,u).r), dz=-q.z-zs; if(dz>0.&&dz<max(len*2.4,1.2)){ vec2 e=smoothstep(vec2(0.),vec2(.07),u)*smoothstep(vec2(0.),vec2(.07),1.-u); refl=mix(refl,texture2D(uScene,u).rgb,e.x*e.y); break; } t+=len; len*=grow; } }
  float F=.02+.98*pow(1.-max(dot(n,V),0.),5.); F=mix(F,.0,under*.5); col=mix(col,refl,clamp(F,0.,1.)*.94);
  vec3 H=normalize(V+uSun); float gl=pow(max(dot(n,H),0.),420.)*3.+pow(max(dot(n,H),0.),60.)*.05; col+=uSunCol*gl*(1.-shade*.78)*smoothstep(0.,.08,uSun.y);
  // broken water on riffles, and thin foam lines against the banks
  float fo=rip(vec2(al.x*.13,al.y*.42),vec2(1.,0.),sp*.25).z*.55+rip(vec2(al.x*.55,al.y*1.1),vec2(1.,0.),sp*.8).z*.75+rf*1.1-1.02; float foam=smoothstep(.0,.42,fo)*smoothstep(.12,.5,rf)*(.25+.55*vn(al*vec2(9.,16.)-vec2(uTime*sp*9.,0.)))*1.15; foam+=smoothstep(.16,.0,deep)*smoothstep(.2,.6,vn(al*vec2(.7,2.)-vec2(uTime*sp*.7,0.)))*.10*sp; col=mix(col,(uSunCol*sunl*.3*(1.-shade*.5)+uAmb*.8)*.95,clamp(foam,0.,.85));
  float a=smoothstep(0.,.10,deep+foam*.05); vec3 bank=texture2D(uScene,suv).rgb*mix(vec3(1.),vec3(.62),smoothstep(-.02,.06,deep)); col=mix(bank,col,a);
  float fd=dist; vec3 wdv=-V; float low=exp(-max(uCam.y+wdv.y*fd*.5,0.)/900.); float hz=1.-exp(-pow(fd*uHaze*low,1.25)); col=mix(col,skyBase(normalize(vec3(wdv.x,.035,wdv.z)))*.96,hz*.94);
  gl_FragColor=vec4(col,1.); }` });
    this.mesh = new THREE.Mesh(g, mat); this.mesh.frustumCulled = false;
  }
}
