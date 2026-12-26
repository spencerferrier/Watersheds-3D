import * as THREE from 'three';
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js';
import type { Quality } from './shared';
import type { Water } from './water';

/** Draw the land, then the water on top of a copy (so it can bend and mirror what is behind it), then convert to screen colours. */
export class Pipeline {
  a!: THREE.WebGLRenderTarget; b!: THREE.WebGLRenderTarget; private copy: FullScreenQuad; private out: FullScreenQuad; readonly wet = new THREE.Scene();
  constructor(readonly gl: THREE.WebGLRenderer, private water: Water) {
    this.copy = new FullScreenQuad(new THREE.ShaderMaterial({ depthTest: true, depthWrite: true, depthFunc: THREE.AlwaysDepth, uniforms: { t: { value: null }, d: { value: null } }, vertexShader: 'varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }', fragmentShader: 'uniform sampler2D t,d; varying vec2 v; void main(){ gl_FragColor=texture2D(t,v); gl_FragDepth=texture2D(d,v).r; }' }));
    this.out = new FullScreenQuad(new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, uniforms: { t: { value: null }, e: { value: 1 }, px: { value: new THREE.Vector2() }, fx: { value: 0 } }, vertexShader: 'varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }', fragmentShader: /* glsl */`
uniform sampler2D t; uniform float e, fx; uniform vec2 px; varying vec2 v;
vec3 tm(vec3 c){ c*=e; c=mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777)*c; vec3 a=c*(c+.0245786)-.000090537, b=c*(.983729*c+.4329510)+.238081; c=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*(a/b); c=clamp(c,0.,1.); return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c)); }
void main(){ vec3 c=tm(texture2D(t,v).rgb*1.55);
 if(fx>.5){ vec3 n=tm(texture2D(t,v+vec2(0.,px.y)).rgb*1.55), s=tm(texture2D(t,v-vec2(0.,px.y)).rgb*1.55), w=tm(texture2D(t,v-vec2(px.x,0.)).rgb*1.55), o=tm(texture2D(t,v+vec2(px.x,0.)).rgb*1.55); vec3 L=vec3(.3,.6,.1); float a=dot(n,L),b=dot(s,L),g=dot(w,L),h=dot(o,L),m=dot(c,L), r=max(max(a,b),max(g,max(h,m)))-min(min(a,b),min(g,min(h,m))); if(r>.09) c=mix(c,(n+s+w+o)*.25,clamp(r*1.6,0.,.55)); }
 c+=(fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5)/255.; gl_FragColor=vec4(c,1.); }` }));
  }
  size(w: number, h: number, q: Quality) {
    this.a?.depthTexture?.dispose(); this.a?.dispose(); this.b?.dispose(); const d = new THREE.DepthTexture(w, h, THREE.UnsignedIntType); this.a = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, samples: q.msaa, depthTexture: d, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter }); this.b = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, depthBuffer: true, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    const o = this.water.own; o.uRes.value.set(w, h); o.uScene.value = this.a.texture; o.uDepth.value = d; o.uSteps.value = q.ssr; const c = (this.copy.material as THREE.ShaderMaterial).uniforms, m = (this.out.material as THREE.ShaderMaterial).uniforms; c.t.value = this.a.texture; c.d.value = d; m.t.value = this.b.texture; m.px.value.set(1 / w, 1 / h); m.fx.value = q.msaa ? 0 : 1;
  }
  /** split below 0 draws one picture; from 0 to 1 it draws two eras, meeting at that part of the width. apply() sets up each side. */
  render(scene: THREE.Scene, cam: THREE.PerspectiveCamera, exposure: number, split = -1, apply: (side: number, water: boolean) => void) {
    const gl = this.gl, o = this.water.own, w = this.a.width, h = this.a.height, x = Math.round(w * split), n = split < 0 ? 1 : 2; o.uNF.value.set(cam.near, cam.far); o.uProj.value.copy(cam.projectionMatrix); o.uInvP.value.copy(cam.projectionMatrixInverse);
    const cut = (t: THREE.WebGLRenderTarget, i: number) => { t.scissorTest = n > 1; if (n > 1) t.scissor.set(i ? x : 0, 0, i ? w - x : x, h); else t.scissor.set(0, 0, w, h); gl.setRenderTarget(t); };
    for (let i = 0; i < n; i++) { apply(i, false); cut(this.a, i); gl.clear(); gl.render(scene, cam); }
    this.b.scissorTest = false; gl.setRenderTarget(this.b); gl.clear(); this.copy.render(gl); for (let i = 0; i < n; i++) { if (n > 1) apply(i, true); cut(this.b, i); gl.render(this.wet, cam); }
    (this.out.material as THREE.ShaderMaterial).uniforms.e.value = exposure; gl.setRenderTarget(null); this.out.render(gl);
  }
}
