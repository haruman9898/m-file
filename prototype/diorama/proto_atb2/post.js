// 自前ティルトシフト(ハーフ解像度ぼかし): シーン(線形HDR)
//  -> 1/2解像度へ縮小+横ぼかし -> 縦ぼかし(1/2) -> 最終: シャープ画像とぼけ画像を上下マスクで合成 + 調色/ビネット/sRGB
import * as THREE from 'three';

const VERT = `varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }`;
const MASK = `
uniform float uFocus, uBandTop, uBandBot, uFall;
float blurMask(vec2 uv){
  float y = 1.0 - uv.y;               // 上=0
  float d = y < uFocus ? (uFocus - y) - uBandTop : (y - uFocus) - uBandBot;
  float m = smoothstep(0.0, uFall, d);
  return m * m * (3.0 - 2.0 * m) * 0.2 + m * 0.8;
}`;
const BLUR = (dir) => `
precision highp float;
uniform sampler2D tDiffuse; uniform vec2 uRes; uniform float uMaxR;   // uRes=ぼかしバッファの画素数 uMaxR=その画素単位の最大半径
varying vec2 vUv;
${MASK}
void main(){
  float r = blurMask(vUv) * uMaxR;
  vec3 acc = texture2D(tDiffuse, vUv).rgb; float wsum = 1.0;
  const int N = 7; float sig = float(N) * 0.55;
  if (r > 0.3) for (int i = 1; i <= N; i++) {
    float fi = float(i), w = exp(-0.5 * fi * fi / (sig * sig));
    vec2 o = ${dir} * (r * fi / float(N)) / uRes;
    acc += (texture2D(tDiffuse, vUv + o).rgb + texture2D(tDiffuse, vUv - o).rgb) * w; wsum += 2.0 * w;
  }
  gl_FragColor = vec4(acc / wsum, 1.0);
}`;
const FINAL = `
precision highp float;
uniform sampler2D tSharp, tBlur; uniform float uSat, uCon, uExp, uVig; uniform vec3 uTint;
varying vec2 vUv;
${MASK}
vec3 aces(vec3 x){ return clamp((x*(2.51*x+0.03))/(x*(2.43*x+0.59)+0.14),0.,1.); }
void main(){
  float m = blurMask(vUv);
  vec3 s = texture2D(tSharp, vUv).rgb, b = texture2D(tBlur, vUv).rgb;
  vec3 c = mix(s, b, clamp(m * 4.0, 0.0, 1.0));
  float l = dot(c, vec3(.299,.587,.114));
  c += c * smoothstep(0.9, 2.0, l) * m * 0.35;
  c *= uExp * uTint;
  c = aces(c); c = pow(c, vec3(1.0/2.2));
  float g = dot(c, vec3(.299,.587,.114));
  c = mix(vec3(g), c, uSat);
  c = (c - 0.5) * uCon + 0.5;
  vec2 q = vUv - 0.5; c *= clamp(1.0 - dot(q,q) * uVig, 0., 1.);
  gl_FragColor = vec4(clamp(c,0.,1.), 1.0);
}`;

export class TiltShift {
  constructor(renderer) {
    this.renderer = renderer;
    this.cam = new THREE.Camera();
    const mk = (frag, extra = {}) => new THREE.ShaderMaterial({
      vertexShader: VERT, fragmentShader: frag, depthTest: false, depthWrite: false,
      uniforms: Object.assign({ uFocus: { value: 0.46 }, uBandTop: { value: 0.225 }, uBandBot: { value: 0.27 }, uFall: { value: 0.30 } }, extra),
    });
    const bu = () => ({ tDiffuse: { value: null }, uRes: { value: new THREE.Vector2(1, 1) }, uMaxR: { value: 7 } });
    this.matH = mk(BLUR('vec2(1.,0.)'), bu()); this.matV = mk(BLUR('vec2(0.,1.)'), bu());
    this.matF = mk(FINAL, { tSharp: { value: null }, tBlur: { value: null }, uSat: { value: 1.0 }, uCon: { value: 1.08 }, uExp: { value: 1.3 }, uVig: { value: 0.55 }, uTint: { value: new THREE.Vector3(1.05, 0.99, 0.96) } });
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), this.matH); this.quad.frustumCulled = false;
    this.scn = new THREE.Scene(); this.scn.add(this.quad);
    this.enabled = true;
  }
  setSize(w, h) {
    const o = { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: false };
    for (const r of [this.rtScene, this.rtA, this.rtB]) r && r.dispose();
    this.rtScene = new THREE.WebGLRenderTarget(w, h, Object.assign({}, o, { depthBuffer: true, samples: 4 }));
    const hw = Math.max(1, w >> 1), hh = Math.max(1, h >> 1);
    this.rtA = new THREE.WebGLRenderTarget(hw, hh, o); this.rtB = new THREE.WebGLRenderTarget(hw, hh, o);
    for (const m of [this.matH, this.matV]) { m.uniforms.uRes.value.set(hw, hh); m.uniforms.uMaxR.value = h * 0.0125 * 0.5; }
  }
  render(scene, camera) {
    const r = this.renderer;
    if (!this.enabled) { r.setRenderTarget(null); r.render(scene, camera); return; }
    r.setRenderTarget(this.rtScene); r.render(scene, camera);
    this.quad.material = this.matH; this.matH.uniforms.tDiffuse.value = this.rtScene.texture; r.setRenderTarget(this.rtA); r.render(this.scn, this.cam);
    this.quad.material = this.matV; this.matV.uniforms.tDiffuse.value = this.rtA.texture; r.setRenderTarget(this.rtB); r.render(this.scn, this.cam);
    this.quad.material = this.matF; this.matF.uniforms.tSharp.value = this.rtScene.texture; this.matF.uniforms.tBlur.value = this.rtB.texture;
    r.setRenderTarget(null); r.render(this.scn, this.cam);
  }
}
