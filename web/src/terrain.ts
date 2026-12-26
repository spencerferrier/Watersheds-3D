import * as THREE from 'three';
import { G, H0, patch, type Quality } from './shared';
import { NOI, noiTex, type Land, type Slot, type TileData } from './data';

/** Quadtree terrain. Every node is the same 64 x 64 grid; vertices slide onto the coarser grid before a node changes level, so there are no cracks or pops. */
const N = 64, REACH = 185;

const VERT = /* glsl */`
uniform highp sampler2D uH; uniform ivec2 uOff; uniform int uStr; uniform vec2 uOrg; uniform float uStep; uniform vec2 uMorph; varying vec3 vW;
float hh(vec2 g){ return texelFetch(uH,uOff+ivec2(g)*uStr,0).r-${H0.toFixed(1)}; }`;
const BEGIN = /* glsl */`
vec2 g0=position.xz; float hA=hh(g0); vec2 w0=uOrg+g0*uStep; float dm=distance(vec3(w0.x,hA*uEx,w0.y),uCam); float mk=clamp((dm-uMorph.x)/(uMorph.y-uMorph.x),0.,1.);
vec2 od=mod(g0,2.); float hB=hh(g0-od); vec2 wp=w0-od*mk*uStep; vec3 transformed=vec3(wp.x,mix(hA,hB,mk)*uEx,wp.y); vW=transformed;`;

const FRAG_HEAD = /* glsl */`
varying vec3 vW; uniform sampler2D uImg, uSlope, uC, uC2, uNoi, uMask, uOver; uniform vec4 uUv, uIv, uRoot; uniform float uMix, uIw, uIw2, uFocus, uNs, uOn; uniform highp sampler2DArray uGnd, uGndN;
#ifdef PACK
uniform sampler2D uA, uB, uA2, uB2;
#endif
vec3 gN, gEm; float gRough;
void layer(float k, vec2 p, float d, out vec3 c, out vec3 n, out float h){ // two scales, so the pattern does not repeat visibly
  vec3 a=texture(uGnd,vec3(p,k)).rgb, b=texture(uGnd,vec3(p.yx*.37+.31,k)).rgb; vec3 t=texture(uGndN,vec3(p,k)).rgb; float m=smoothstep(.35,.65,vn(p*.21)); c=mix(a,b,m*.55); n=vec3(t.xy*2.-1.,1.)*vec3(1.-m*.35,1.-m*.35,1.); h=t.z; }`;
const FRAG = /* glsl */`
vec2 uv=(vW.xz-uUv.xy)*uUv.z, iv=(vW.xz-uIv.xy)*uIv.z, ruv=(vW.xz-uRoot.xy)*uRoot.z; float dist=distance(vW,uCam), fineC=1.-smoothstep(2500.,9000.,dist); vec2 cuv=ruv+(vec2(vn(vW.xz*.05),vn(vW.xz*.05+31.))-.5)*22.*uRoot.z*fineC;
bool nw=texture2D(uNoi,vW.xz*uNs).r<uMix; vec4 cc=texture2D(uC,cuv); if(uMix<1.){ vec4 c2=texture2D(uC2,cuv); if(!nw) cc=c2; } float iw=nw?uIw:uIw2; cc.rgb*=mix(1.,.72+.56*vn(vW.xz*.16),fineC); vec3 img=mix(cc.rgb,texture2D(uImg,iv).rgb,iw); gEm=vec3(0.); vec2 sl=texture2D(uSlope,uv).rg*uEx; vec3 bn=normalize(vec3(-sl.x,1.,-sl.y)); vec3 col=img; float rough=1.; vec2 dn=vec2(0.);
float big=fbm(vW.xz*.013), med=vn(vW.xz*.11);
#ifdef PACK
vec4 A=texture2D(uA,uv), B=texture2D(uB,uv); vec2 nu=(floor(uv*512.)+.5)/512.; float rc=textureLod(uA,nu,0.).g*255., ct=floor(textureLod(uB,nu,0.).g*255./32.+.5); if(uMix<1.){ vec4 a2=texture2D(uA2,uv), b2=texture2D(uB2,uv); if(!nw){ A=a2; B=b2; rc=textureLod(uA2,nu,0.).g*255.; ct=floor(textureLod(uB2,nu,0.).g*255./32.+.5); } }
float wd=(A.b*255.-128.)/8., can=A.a, crop=smoothstep(.35,.65,B.r), wet=B.b, pv=B.a*255., pave=smoothstep(150.,210.,pv), lawn=smoothstep(30.,80.,pv)*(1.-pave), kind=floor(ct*.5), rowX=mod(ct,2.);
float surf=floor(rc/64.), hw=(rc-surf*64.)/63.*6., rd=A.r*10., near=1.-smoothstep(45.,240.,dist), road=surf>.5?1.-smoothstep(-.12,.14+dist*.002,rd-hw):0.;
vec3 soft=mix(cc.rgb,textureLod(uImg,iv,3.2).rgb,iw); float lum=dot(soft,vec3(.3,.6,.1));
// seasonal colour of the imagery, which was flown in early summer
vec3 grassC=mix(vec3(.235,.195,.105),mix(vec3(.075,.125,.028),vec3(.10,.165,.03),uFresh),uGreen);
float grow=kind<.5?uWheat:(kind<1.5?uCorn:(kind<2.5?uSoy:uGreen)); vec3 cropC=kind<.5?mix(vec3(.075,.125,.035),vec3(.44,.33,.13),uGold):kind<1.5?mix(vec3(.052,.105,.022),vec3(.36,.27,.12),uRipe):(kind<2.5?mix(vec3(.062,.125,.025),vec3(.30,.21,.075),uRipe):grassC*1.15); float cover=smoothstep(.12,.75,grow);
vec3 bare=mix(vec3(.165,.118,.075),vec3(.21,.155,.10),big); vec3 field=mix(mix(bare,soft*.72,.55*uGreen+.15),cropC*(.75+.5*med),cover);
float greenish=smoothstep(.0,.05,soft.g-max(soft.r,soft.b)); vec3 open_=mix(soft,grassC*(.7+.6*big),mix(.45,1.,1.-uGreen*greenish)*(.35+.65*(1.-uGreen))+.25); open_=mix(open_,grassC*(.85+.3*med),lawn*.5);
vec3 floor_=mix(vec3(.115,.078,.046),vec3(.052,.066,.022),uLeaf*.62)*(.7+.6*med);
float wood=smoothstep(.3,.75,can); col=mix(mix(img,open_,.55+.45*(1.-uGreen)),mix(img,field,.62+.38*cover),crop); col=mix(col,floor_,wood); col=mix(col,vec3(.30,.29,.27)*(.85+.3*med),pave*.7);
// banks: bare mud just above the water, gravel where it is shallow
float bank=smoothstep(-3.2,-.5,wd+(med-.5)*2.6)*(1.-road), under=smoothstep(-.3,.3,wd); float grav=clamp(smoothstep(.42,.62,vn(vW.xz*.055+9.))+.0,0.,1.);
col=mix(col,vec3(.155,.122,.082),bank*.8); col=mix(col,mix(vec3(.10,.085,.055),vec3(.165,.136,.092),grav),under);
if(near>.004){ // close up: real ground textures, tinted to the colours above
  float k1,k2,mixk; float wSoil=crop*(1.-cover*.35), wLit=wood*(1.-bank), wGr=(1.-crop)*(1.-wood)*(1.-bank), wBank=bank*(1.-under*grav), wGrav=max(under,bank*.55)*grav;
  k1=0.; float bst=wGr; k2=2.; float snd=0.;
  if(wLit>bst){k2=k1;snd=bst;k1=1.;bst=wLit;}else{k2=1.;snd=wLit;}
  if(wSoil>bst){k2=k1;snd=bst;k1=2.;bst=wSoil;}else if(wSoil>snd){k2=2.;snd=wSoil;}
  if(wBank>bst){k2=k1;snd=bst;k1=4.;bst=wBank;}else if(wBank>snd){k2=4.;snd=wBank;}
  if(wGrav>bst){k2=k1;snd=bst;k1=3.;bst=wGrav;}else if(wGrav>snd){k2=3.;snd=wGrav;}
  vec2 p=vW.xz; vec3 c1,c2,n1,n2; float h1,h2; layer(k1,p/(k1>2.5&&k1<3.5?1.5:1.9),dist,c1,n1,h1); layer(k2,p/(k2>2.5&&k2<3.5?1.5:1.9)+.5,dist,c2,n2,h2);
  mixk=snd/max(bst+snd,1e-4); mixk=smoothstep(.0,.28,mixk+(h2-h1)*.3-.36); vec3 mean1=k1<.5?vec3(.10,.125,.042):k1<1.5?vec3(.135,.085,.046):k1<2.5?vec3(.21,.145,.085):k1<3.5?vec3(.20,.175,.145):vec3(.135,.10,.064), mean2=k2<.5?vec3(.10,.125,.042):k2<1.5?vec3(.135,.085,.046):k2<2.5?vec3(.21,.145,.085):k2<3.5?vec3(.20,.175,.145):vec3(.135,.10,.064);
  float keep=.62; vec3 t1=mix(c1,c1/mean1*col,keep), t2=mix(c2,c2/mean2*col,keep); vec3 det=mix(t1,t2,mixk); dn=mix(n1.xy,n2.xy,mixk);
  if(crop>.4&&kind>.5&&kind<2.5){ float a=rowX>.5?p.y:p.x; float f=fwidth(a)/.76; float s=cos(a/.76*6.28318); det*=1.+.2*s*(1.-smoothstep(.18,.5,f)); dn+=(rowX>.5?vec2(0.,1.):vec2(1.,0.))*sin(a/.76*6.28318)*.35*(1.-smoothstep(.18,.5,f)); }
  col=mix(col,det,near); dn*=near; }
if(road>.002||(surf>.5&&rd<hw+1.4)){ vec2 p=vW.xz; vec3 rcol; float rr=.93; vec3 rt=texture(uGnd,vec3(p/2.6,surf>1.5?3.:5.)).rgb; float wear=fbm(p*.35); vec2 rn=texture(uGndN,vec3(p/2.6,surf>1.5?3.:5.)).xy*2.-1.;
  if(surf<1.5){ rcol=mix(vec3(.128,.120,.108),rt*1.25,.6)*vec3(1.08,1.,.88)*(.8+.45*wear); float lw=.055+dist*.0011, a=1.-smoothstep(.02,.02+dist*.0012,abs(rd-.13)-lw); if(hw>2.95){ rcol=mix(rcol,vec3(.55,.40,.07),a*.8/(1.+dist*.004)); } if(hw>3.55){ float e=1.-smoothstep(.02,.02+dist*.0012,abs(rd-(hw-.32))-lw); rcol=mix(rcol,vec3(.6),e*.75/(1.+dist*.004)); } } else rcol=mix(vec3(.30,.27,.22),rt*1.5,.55)*(.75+.4*wear);
  float sh=surf>.5?(1.-smoothstep(hw+.4,hw+1.3,rd))*(1.-road)*.6*(1.-under):0.; col=mix(col,vec3(.24,.21,.165)*(.7+.6*med),sh); col=mix(col,rcol,road); dn=mix(dn,rn*.5*near,road); rough=mix(rough,rr,road); }
float cov=max(wood,can)*uLeaf*(1.-road); col*=mix(vec3(1.),vec3(.78,.70,.52),cov); rough=mix(rough,.55,smoothstep(-1.6,-.2,wd)*(1.-under)*.8);
float snow=uSnow*(1.-under)*(1.-road*.75)*smoothstep(.1,.45,fbm(vW.xz*.35)+uSnow*.45)*(1.-.35*wood); 
#else
float tone=dot(img,vec3(.3,.6,.1)); float gr=smoothstep(.0,.05,img.g-max(img.r,img.b)), isW=smoothstep(.07,.035,tone)*step(img.r,img.g); vec3 far_=mix(mix(vec3(.17,.135,.085)*(.6+tone*2.2),vec3(.10,.08,.055),isW),mix(img*vec3(.80,.79,.72),img*vec3(.62,.82,.52),uCorn*.8),uGreen*.85+.15); far_=mix(far_,far_*vec3(1.7,1.15,.6),uTurn*gr*.6*uGreen); col=mix(cc.rgb,far_,iw); float lake=smoothstep(.3,.7,cc.a), snow=uSnow*.85*(1.-.55*isW*iw)*(1.-lake);
if(lake>.01){ vec3 V=normalize(uCam-vW); col=mix(col,vec3(.013,.026,.030),lake); bn=normalize(mix(bn,vec3(0.,1.,0.),lake)); vec3 R=reflect(-V,vec3(0.,1.,0.)); R.xz+=(vec2(vn(vW.xz*.05+uTime*.3),vn(vW.xz*.05-uTime*.3))-.5)*.05; R=normalize(vec3(R.x,abs(R.y)+.01,R.z)); gEm=skyBase(R)*(.02+.98*pow(1.-max(V.y,0.),5.))*lake; rough=mix(rough,.25,lake); }
#endif
col=mix(col,vec3(.80,.84,.90),snow); if(uOn>0.){ vec4 ov=texture2D(uOver,ruv); col=mix(mix(col,vec3(dot(col,vec3(.3,.6,.1)))*.75+.18,.62*uOn),ov.rgb,ov.a*uOn); } if(uFocus>0.){ float mk=texture2D(uMask,ruv).r; col=mix(mix(vec3(dot(col,vec3(.3,.6,.1))),col,.45)*.8,col,1.-uFocus*(1.-mk)); } gN=normalize(bn+vec3(dn.x,0.,dn.y)*.62*(1.-snow*.7)); gRough=rough; diffuseColor.rgb*=col;`;

interface Node { x: number; z: number; step: number }
export class Terrain {
  readonly group = new THREE.Group(); private geo: THREE.BufferGeometry; private pool: { pack: THREE.Mesh[]; far: THREE.Mesh[] } = { pack: [], far: [] }; private bounds = new Map<string, [number, number]>(); triangles = 0; private n = { pack: 0, far: 0 }; private noise = noiTex();
  /** Shared by every piece of ground: era colours, the dissolve between eras, map layers and the focus on the watershed. */
  readonly sh: Record<string, THREE.IUniform>;
  constructor(private land: Land, private gnd: THREE.Texture, private gndN: THREE.Texture) {
    const p = new Float32Array((N + 1) * (N + 1) * 3), ix: number[] = []; for (let j = 0, k = 0; j <= N; j++) for (let i = 0; i <= N; i++, k += 3) { p[k] = i; p[k + 2] = j; }
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const a = j * (N + 1) + i, b = a + 1, c = a + N + 1, d = c + 1; (i + j) & 1 ? ix.push(a, c, d, a, d, b) : ix.push(a, c, b, b, c, d); }
    this.geo = new THREE.BufferGeometry(); this.geo.setAttribute('position', new THREE.BufferAttribute(p, 3)); this.geo.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(p.length), 3)); this.geo.setIndex(ix); void NOI;
    this.sh = { uC: { value: null }, uC2: { value: null }, uNoi: { value: this.noise }, uMask: { value: land.mask }, uOver: { value: null }, uRoot: { value: new THREE.Vector4(land.rx, land.rz, 1 / land.S.root.size, 0) }, uMix: { value: 1 }, uIw: { value: 1 }, uIw2: { value: 1 }, uFocus: { value: 0 }, uNs: { value: 1 / 512 }, uOn: { value: 0 }, uGnd: { value: this.gnd }, uGndN: { value: this.gndN } };
  }
  private make(pack: boolean) {
    const own = { uH: { value: null }, uOff: { value: new THREE.Vector2() }, uStr: { value: 1 }, uOrg: { value: new THREE.Vector2() }, uStep: { value: 1 }, uMorph: { value: new THREE.Vector2() }, uImg: { value: null }, uSlope: { value: null }, uUv: { value: new THREE.Vector4() }, uIv: { value: new THREE.Vector4() }, uA: { value: null }, uB: { value: null }, uA2: { value: null }, uB2: { value: null }, ...this.sh };
    const m = patch(new THREE.MeshStandardMaterial({ roughness: 1, metalness: 0 }), pack ? 'landP' : 'landF', own, s => {
      s.vertexShader = s.vertexShader.replace('void main() {', VERT + '\nvoid main() {').replace('#include <beginnormal_vertex>', 'vec3 objectNormal=vec3(0.,1.,0.);').replace('#include <begin_vertex>', BEGIN);
      s.fragmentShader = s.fragmentShader.replace('void main() {', (pack ? '#define PACK\n' : '') + FRAG_HEAD + '\nvoid main() {').replace('#include <map_fragment>', FRAG).replace('#include <roughnessmap_fragment>', 'float roughnessFactor=gRough;').replace('#include <normal_fragment_maps>', 'normal=normalize((viewMatrix*vec4(gN,0.)).xyz); nonPerturbedNormal=normal;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance+=gEm;')
        .replace('#include <fog_fragment>', THREE.ShaderChunk.fog_fragment + '\nif(uFocus>0.){ vec3 bd=normalize(vW-uCam); gl_FragColor.rgb=mix(gl_FragColor.rgb,skyBase(vec3(bd.x,0.,bd.z)),uFocus*(1.-smoothstep(.04,.85,texture2D(uMask,(vW.xz-uRoot.xy)*uRoot.z).g))); }');
    });
    const o = new THREE.Mesh(this.geo, m); o.frustumCulled = false; o.receiveShadow = true; o.matrixAutoUpdate = false; (o as any).u = own; this.group.add(o); return o;
  }
  private yRange(n: Node, src: number): [number, number] {
    const k = `${n.x},${n.z},${n.step},${src}`; let r = this.bounds.get(k); if (r) return r; let a = 1e9, b = -1e9; const s = n.step * N / 8;
    for (let j = 0; j <= 8; j++) for (let i = 0; i <= 8; i++) { const h = this.land.height(n.x + i * s, n.z + j * s); a = Math.min(a, h); b = Math.max(b, h); } const m = 1.5 + n.step * .25; r = [a - m - H0, b + m - H0]; if (this.bounds.size > 6000) this.bounds.clear(); this.bounds.set(k, r); return r;
  }
  /** Choose the pieces of ground to draw. A tile is drawn with close-up detail once every era on show has its ground cover. */
  update(cam: THREE.Camera, frustum: THREE.Frustum, q: Quality, slots: Slot[], frame: number) {
    const L = this.land, ex = G.uEx.value, c = cam.position, box = new THREE.Box3(), use = { pack: 0, far: 0 }; this.triangles = 0; const scale = q.ratio < 1 ? .8 : 1;
    const visit = (x: number, z: number, step: number) => {
      const size = step * N, mx = x + size / 2, mz = z + size / 2, P: TileData | undefined = step <= 8 ? L.tiles.get(L.key(mx, mz)) : undefined, mk = step <= 32 ? L.midKey(mx, mz) : -1, src = P ? 2 : mk >= 0 && L.mids.has(mk) ? 1 : 0, y = this.yRange({ x, z, step }, src); box.min.set(x, y[0] * ex, z); box.max.set(x + size, y[1] * ex, z + size); if (!frustum.intersectsBox(box)) return;
      const d = box.distanceToPoint(c), half = step / 2; let split = half >= q.fine && d < REACH * scale * half;
      if (split) { if (half < 8) split = !!P; else if (half < 32) split = !!L.mid(mk, frame); }                // finer data must exist first
      if (split) { const s = size / 2; for (let j = 0; j < 2; j++) for (let i = 0; i < 2; i++) visit(x + i * s, z + j * s, half); return; }
      const full = !!P && slots.every(s => s.tiles.has(P.key)), kind = full ? 'pack' : 'far', list = this.pool[kind], o = list[use[kind]++] ?? (list.push(this.make(full)), list[list.length - 1]), u = (o as any).u; o.visible = true; this.triangles += N * N * 2;
      u.uOrg.value.set(x, z); u.uStep.value = step; u.uMorph.value.set(REACH * scale * step * .72, REACH * scale * step * .97); const M = mk >= 0 ? L.mids.get(mk) : undefined, ox = L.rx + (mk & 3) * 8192, oz = L.rz + (mk >> 2) * 8192;
      if (P) { u.uH.value = P.hTex; u.uOff.value.set(1 + x - P.x, 1 + z - P.z); u.uStr.value = step; u.uSlope.value = P.sTex; u.uUv.value.set(P.x, P.z, 1 / 512, 0); o.userData.k = P.key; }
      else if (M && step < 32) { u.uH.value = M.hTex; u.uOff.value.set(1 + (x - ox) / 8, 1 + (z - oz) / 8); u.uStr.value = step / 8; u.uSlope.value = M.sTex; u.uUv.value.set(ox, oz, 1 / 8192, 0); }
      else { u.uH.value = L.root.hTex; u.uOff.value.set(1 + (x - L.rx) / 32, 1 + (z - L.rz) / 32); u.uStr.value = step / 32; const S = M ?? L.root; u.uSlope.value = S.sTex; if (M) u.uUv.value.set(ox, oz, 1 / 8192, 0); else u.uUv.value.set(L.rx, L.rz, 1 / L.S.root.size, 0); }
      if (P?.pack.img) { u.uImg.value = P.pack.img; u.uIv.value.set(P.pack.x, P.pack.z, 1 / 1024, 0); } else if (M?.img && step <= 32) { u.uImg.value = M.img; u.uIv.value.set(ox, oz, 1 / 8192, 0); } else { u.uImg.value = L.root.img; u.uIv.value.set(L.rx, L.rz, 1 / L.S.root.size, 0); }
    };
    visit(L.rx, L.rz, 512); for (const k of ['pack', 'far'] as const) for (let i = use[k]; i < this.pool[k].length; i++) this.pool[k][i].visible = false; this.n = use; return use.pack + use.far;
  }
  /** Point the ground at one era, or at two while one dissolves into the other. */
  bind(a: Slot, old: Slot | null, mix: number, imagery: boolean) {
    const s = this.sh, b = old ?? a; s.uC.value = a.cls ?? b.cls ?? null; s.uC2.value = b.cls ?? null; s.uMix.value = old ? mix : 1; s.uIw.value = a.e === 4 && imagery ? 1 : 0; s.uIw2.value = b.e === 4 && imagery ? 1 : 0;
    for (let i = 0; i < this.n.pack; i++) { const o = this.pool.pack[i], u = (o as any).u, t = a.tiles.get(o.userData.k)!, w = b.tiles.get(o.userData.k)!; u.uA.value = t.aTex; u.uB.value = t.bTex; u.uA2.value = w.aTex; u.uB2.value = w.bTex; }
  }
}
