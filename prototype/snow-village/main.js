import * as THREE from 'three';
import { buildHeli } from './heli.js';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import { EffectComposer } from './addons/postprocessing/EffectComposer.js';
import { RenderPass } from './addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from './addons/postprocessing/ShaderPass.js';
import { OutputPass } from './addons/postprocessing/OutputPass.js';
import { buildBaked } from './baked.js';
import { buildGround, buildSnowSwirl, groundH } from './ground.js';

const P = new URLSearchParams(window.__QS ?? location.search);
const VIEW = P.get('view') || 'game';          // hero | game | top
const MOOD = P.get('mood') || 'day';           // day | storm
const BAKED = P.has('baked');
const STORM = MOOD === 'storm', NIGHT = MOOD === 'night';
const T = P.has('t') ? parseFloat(P.get('t')) : 0;

const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.25;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xdfe6ee);

// ---- 空の環境光（コードで描いた空 → 反射と環境光に使う） ----
{
  const c = document.createElement('canvas'); c.width = 512; c.height = 256; const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, 256);
  gr.addColorStop(0, '#6f93c4'); gr.addColorStop(0.45, '#cfdcea'); gr.addColorStop(0.5, '#f4f6f8'); gr.addColorStop(1, '#eef2f6');
  g.fillStyle = gr; g.fillRect(0, 0, 512, 256);
  const sun = g.createRadialGradient(150, 70, 0, 150, 70, 60); sun.addColorStop(0, 'rgba(255,248,230,1)'); sun.addColorStop(1, 'rgba(255,248,230,0)'); g.fillStyle = sun; g.fillRect(0, 0, 512, 256);
  const tex = new THREE.CanvasTexture(c); tex.mapping = THREE.EquirectangularReflectionMapping; tex.colorSpace = THREE.SRGBColorSpace;
  scene.environment = new THREE.PMREMGenerator(renderer).fromEquirectangular(tex).texture;
  scene.environmentIntensity = 0.55;
}

// ---- 太陽（低め・長い影） ----
const sun = new THREE.DirectionalLight(0xfff0d8, 5.0);
sun.position.set(-22, 17, -14);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 90 });
sun.shadow.bias = -0.0003; sun.shadow.normalBias = 0.03; sun.shadow.radius = 2;
scene.add(sun);
if (NIGHT) {
  // 夜：青一色の暗がりに、暖色の光を点で置く
  scene.background = new THREE.Color(0x04070c); scene.fog = new THREE.FogExp2(0x060b13, 0.034);
  sun.color.set(0x5f84bd); sun.intensity = 1.1; sun.position.set(-26, 14, -18);
  renderer.toneMappingExposure = 1.15; scene.environmentIntensity = 0.1;
  scene.add(new THREE.HemisphereLight(0x3a5a88, 0x0a0d12, 0.5));
}
if (STORM) {
  // 吹雪の夕暮れ：低く冷たい光・濃い霧・暗い空
  scene.background = new THREE.Color(0x4a5560); scene.fog = new THREE.FogExp2(0x56626e, 0.021);
  sun.color.set(0xa9bcd6); sun.intensity = 1.5; sun.position.set(-30, 9, -20);
  renderer.toneMappingExposure = 0.85; scene.environmentIntensity = 0.22;
  const hemi = new THREE.HemisphereLight(0x6f86a6, 0x2b3038, 0.55); scene.add(hemi);
}

// ---- 雪の地面（手続き生成）----
let baked = null;
if (BAKED) { baked = await buildBaked(); if (!P.has('nobake')) scene.add(baked.mesh); renderer.toneMapping = THREE.NoToneMapping; }
if (!BAKED) scene.add(buildGround());
const swirl = buildSnowSwirl(); swirl.userData.update(T); swirl.visible = !NIGHT && !BAKED; scene.add(swirl);

const USE_GLB = P.get('model') === 'glb';
let heli;
if (USE_GLB) {
  const gltf = await new GLTFLoader().loadAsync('./models/heli.glb');
  heli = gltf.scene;
  heli.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  heli.userData.rotor = heli.getObjectByName('rotor_main'); heli.userData.tail = heli.getObjectByName('rotor_tail');
} else heli = buildHeli();
heli.rotation.y = (VIEW.startsWith('hero') || VIEW === 'front') ? 0 : -0.55;
scene.add(heli);
if (BAKED) {
  heli.position.y = 0.25;
  // 焼き込み背景の上のヘリ：冷たい補助光＋窓明かり側の暖色リム、足元に影
  const fill = new THREE.DirectionalLight(0x86a6dc, 2.2); fill.position.set(-14, 10, 14); scene.add(fill);
  const rim = new THREE.PointLight(0xffa866, 120, 40, 1.6); rim.position.set(-12, 4, 18); scene.add(rim);
  scene.environmentIntensity = 0.55; scene.fog.density = 0.0045; scene.fog.color.set(0x141c2e);
  const sh = new THREE.Mesh(new THREE.PlaneGeometry(50, 50), new THREE.ShadowMaterial({ opacity: 0.55, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  sh.rotation.x = -Math.PI / 2; sh.position.y = 0.34; sh.receiveShadow = true; if (!P.has('noshadow')) scene.add(sh);
}
if (USE_GLB) { heli.userData.rotor.rotation.y = T * 25; heli.userData.tail.rotation.z = T * 30; }
else { heli.userData.rotor.rotation.y = T * 25; heli.userData.tail.rotation.z = T * 30; }

// ---- 村の建物（Blender製GLB）?village=1 ----
if (P.has('village') && !BAKED) {
  const L = new GLTFLoader();
  const put = async (f, x, z, ry, sc = 1) => {
    const g = (await L.loadAsync('./models/' + f + '.glb')).scene;
    g.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    g.position.set(x, groundH(x, z) , z); g.rotation.y = ry; g.scale.setScalar(sc); scene.add(g);
  };
  await Promise.all([
    put('house', -16, 21, Math.PI), put('house', 2, 27, Math.PI + 0.2, 0.9), put('barn', 24, 35, Math.PI - 0.15),
    put('tower', -30, -6, 0.4), put('well', -4, 17, 0),
    put('fence', -30, 24, 0), put('fence', 33, 14, 0.25),
  ]);
}
// ---- 兵士（Blender製GLB）?soldier=1：焼き込み背景の上でも同じ光で当たる ----
if (P.has('soldier')) {
  const sg = (await new GLTFLoader().loadAsync('./models/soldier.glb')).scene;
  sg.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  const sx = -8.5, sz = 24.5; sg.position.set(sx, BAKED ? 0.28 : groundH(sx, sz), sz); sg.rotation.y = Math.PI - 0.6; sg.scale.setScalar(1.15);
  scene.add(sg);
}
// ---- 嵐の演出：ヘリのサーチライト・窓明かり・吹雪粒子・周辺減光 ----
if (STORM) {
  const sp = new THREE.SpotLight(0xfff0cf, 900, 70, 0.32, 0.55, 1.6);
  sp.position.set(2.6, 1.4, 0); sp.target.position.set(18, -2, 6); heli.add(sp); heli.add(sp.target);
  const warm = [[-16, 3.2, 19.5], [-11.5, 3, 19.5], [2, 3, 25.5], [5, 3, 25.8]];
  for (const [x, y, z] of warm) { const l = new THREE.PointLight(0xff9a45, 60, 14, 1.8); l.position.set(x, y, z); scene.add(l); }
  const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d');
  const gr = g.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64);
  const N = 5000, pos = new Float32Array(N * 3), vel = new Float32Array(N * 2);
  let r = 7; const rr = () => (r = (r * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < N; i++) { pos[i * 3] = (rr() - 0.5) * 90; pos[i * 3 + 1] = rr() * 28; pos[i * 3 + 2] = (rr() - 0.5) * 90; vel[i * 2] = 0.8 + rr() * 0.8; vel[i * 2 + 1] = 1.2 + rr() * 1.4; }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(geo, new THREE.PointsMaterial({ size: 0.16, map: new THREE.CanvasTexture(c), transparent: true, opacity: 0.85, depthWrite: false, color: 0xe8f0ff }));
  const tt = T + 3, P0 = pos.slice(), cx = -6, cz = 22;
  for (let i = 0; i < N; i++) {          // 風（+X方向へ斜めに流れる）と落下をTから決定
    const x = P0[i * 3] + tt * vel[i * 2] * 9, y = P0[i * 3 + 1] - tt * vel[i * 2 + 1] * 2.2, z = P0[i * 3 + 2] + tt * 0.8 * 4;
    pos[i * 3] = cx + ((((x - cx + 45) % 90) + 90) % 90) - 45; pos[i * 3 + 1] = ((y % 28) + 28) % 28; pos[i * 3 + 2] = cz + ((((z - cz + 45) % 90) + 90) % 90) - 45;
  }
  geo.attributes.position.needsUpdate = true; scene.add(pts);
  const v = document.createElement('div');
  v.style.cssText = 'position:fixed;inset:0;pointer-events:none;background:radial-gradient(ellipse at 50% 55%,rgba(0,0,0,0) 38%,rgba(6,10,16,.78) 100%)';
  document.body.appendChild(v);
}
// ---- カメラ ----
const cam = new THREE.PerspectiveCamera(30, innerWidth / innerHeight, 0.5, 400);
if (VIEW === 'hero') { cam.position.set(8, 4.6, 19); cam.lookAt(-0.3, 2.3, 0); cam.fov = 28; }
else if (VIEW === 'front') { cam.position.set(12, 3.4, 11); cam.lookAt(1.5, 2.2, 0); cam.fov = 30; }
else if (VIEW === 'hero2') { cam.position.set(-11, 5.5, 17); cam.lookAt(-0.3, 2.4, 0); cam.fov = 28; }
else if (VIEW === 'top') { cam.position.set(0, 60, 30); cam.lookAt(0, 0, 0); cam.fov = 18; }
else if (VIEW === 'baked') { const m = baked.meta, sw = parseFloat(P.get('sway') || 0); cam.position.set(m.cam[0] + sw * 0.9, m.cam[1] + parseFloat(P.get('rise') || 0), m.cam[2] - sw * 0.43); cam.lookAt(...m.target); cam.fov = m.fov; }
else if (VIEW === 'night') { cam.position.set(4, 3.2, -15); cam.lookAt(10, 1.8, 6); cam.fov = 40; }
else if (VIEW === 'storm') { cam.position.set(-3, 5.5, 41); cam.lookAt(-6, 2.2, 20); cam.fov = 38; }
else if (VIEW === 'village') { cam.position.set(-24, 22, 52); cam.lookAt(-2, 1, 22); cam.fov = 32; }
else { cam.position.set(-31, 35, 29); cam.lookAt(2, 0, 2); cam.fov = 24; }   // ゲーム視点（Defilade風の斜め見下ろし）
// 縦持ち対応：横幅が足りない画面では縦FOVを広げ、16:9の構図がそのまま収まるようにする
const BASE_FOV = cam.fov, fit = () => {
  const asp = innerWidth / innerHeight; cam.aspect = asp;
  cam.fov = asp < 16 / 9 ? THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(BASE_FOV) / 2) * (16 / 9) / asp)) : BASE_FOV;
  cam.updateProjectionMatrix();
};
fit();

// ---- 夜の演出：サーチライト（光の柱）・窓明かり・舞う雪・ローター風圧・後処理 ----
let composer = null, spotRef = null;
if (NIGHT) {
  // サーチライト本体
  const sp = new THREE.SpotLight(0xffe9c4, 2600, 80, 0.28, 0.6, 1.5);
  sp.position.set(2.8, 1.2, 0.3); sp.target.position.set(22, -3, 7); heli.add(sp); heli.add(sp.target);
  sp.castShadow = true; sp.shadow.mapSize.set(1024, 1024); sp.shadow.bias = -0.0004;
  // 光の柱（加算合成の円錐。頂点→底面で減衰・縁はなめらか）
  const L = 34, Rr = Math.tan(0.28) * L;
  const cg = new THREE.ConeGeometry(Rr, L, 40, 1, true); cg.translate(0, -L / 2, 0);
  const cone = new THREE.Mesh(cg, new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false,
    uniforms: { c: { value: new THREE.Color(0xffe2b0) }, L: { value: L }, t: { value: T } },
    vertexShader: 'varying float vT; varying vec3 vN; varying vec3 vV; varying vec3 vW; uniform float L; void main(){ vT=-position.y/L; vN=normalize(normalMatrix*normal); vec4 mv=modelViewMatrix*vec4(position,1.); vV=normalize(-mv.xyz); vW=(modelMatrix*vec4(position,1.)).xyz; gl_Position=projectionMatrix*mv; }',
    fragmentShader: `varying float vT; varying vec3 vN; varying vec3 vV; varying vec3 vW; uniform vec3 c; uniform float t;
      float h(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
      float n(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.-2.*f);
        return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),
                   mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z); }
      void main(){
        float e=pow(abs(dot(vN,vV)),2.6);
        vec3 q=vW*.28+vec3(t*.35,-t*.15,t*.25);
        float d=.5*n(q)+.3*n(q*2.1+7.)+.2*n(q*4.3+3.);          // 空気中の粒子のむら
        float a=pow(1.-vT,1.6)*smoothstep(0.,.06,vT)*e*(.25+1.15*d)*.9;
        gl_FragColor=vec4(c,a); }` }));
  spotRef = sp;
  const dir = sp.target.position.clone().sub(sp.position).normalize();
  if (P.has('dbg')) cone.material = new THREE.MeshBasicMaterial({ color: 0xff00ff, wireframe: true });
  cone.position.copy(sp.position); cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir); heli.add(cone);
  // 光の中で舞う粒（ビーム内だけ明るく見える埃・雪）
  let r0 = 29; const q0 = () => (r0 = (r0 * 16807) % 2147483647) / 2147483647;
  {
    const N = 1100, pos = new Float32Array(N * 3), tg = Math.tan(0.28);
    for (let i = 0; i < N; i++) {
      const tt = 0.04 + Math.pow(q0(), 1.3) * 0.9, a = q0() * Math.PI * 2, rad = tg * L * tt * Math.sqrt(q0()) * 0.92;
      const drift = ((tt + T * 0.02 * (0.5 + q0())) % 0.94) + 0.04;
      pos[i * 3] = Math.cos(a) * rad; pos[i * 3 + 1] = -drift * L; pos[i * 3 + 2] = Math.sin(a) * rad;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const c2 = document.createElement('canvas'); c2.width = c2.height = 32; const x2 = c2.getContext('2d');
    const g2 = x2.createRadialGradient(16, 16, 0, 16, 16, 16); g2.addColorStop(0, 'rgba(255,255,255,1)'); g2.addColorStop(1, 'rgba(255,255,255,0)'); x2.fillStyle = g2; x2.fillRect(0, 0, 32, 32);
    cone.add(new THREE.Points(g, new THREE.PointsMaterial({ size: 0.075, map: new THREE.CanvasTexture(c2), transparent: true, opacity: 0.85, depthWrite: false, blending: THREE.AdditiveBlending, color: 0xffeccc, fog: false })));
  }
  // 窓明かり
  for (const [x, y, z, k] of [[-16, 3, 19.2, 1], [-11.8, 3, 19.2, 1], [2.3, 2.9, 25.4, 0.9], [5, 2.9, 25.6, 0.9]]) {
    const l = new THREE.PointLight(0xff8a35, 38 * k, 11, 2); l.position.set(x, y, z); scene.add(l);
  }
  // 舞う雪（光に当たって見える粒）
  const dot = document.createElement('canvas'); dot.width = dot.height = 64; const dg = dot.getContext('2d');
  const gg = dg.createRadialGradient(32, 32, 0, 32, 32, 32); gg.addColorStop(0, 'rgba(255,255,255,1)'); gg.addColorStop(0.35, 'rgba(255,255,255,.5)'); gg.addColorStop(1, 'rgba(255,255,255,0)'); dg.fillStyle = gg; dg.fillRect(0, 0, 64, 64);
  const dotTex = new THREE.CanvasTexture(dot);
  let r = 13; const rr = () => (r = (r * 16807) % 2147483647) / 2147483647;
  const flakes = (N, box, size, op, wind) => {
    const pos = new Float32Array(N * 3), v = new Float32Array(N);
    for (let i = 0; i < N; i++) { pos[i * 3] = (rr() - 0.5) * box; pos[i * 3 + 1] = rr() * 20; pos[i * 3 + 2] = (rr() - 0.5) * box; v[i] = 0.6 + rr() * 0.9; }
    const P0 = pos.slice(), tt = T + 4;
    for (let i = 0; i < N; i++) {
      const x = P0[i * 3] + tt * v[i] * wind, y = P0[i * 3 + 1] - tt * v[i] * 1.6, z = P0[i * 3 + 2] + tt * wind * 0.35;
      pos[i * 3] = ((x % box) + box) % box - box / 2; pos[i * 3 + 1] = ((y % 20) + 20) % 20; pos[i * 3 + 2] = ((z % box) + box) % box - box / 2;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    const m = new THREE.Points(g, new THREE.PointsMaterial({ size: size > 0.1 ? size : 2.4, sizeAttenuation: size > 0.1, map: dotTex, transparent: true, opacity: op, depthWrite: false, blending: THREE.AdditiveBlending, color: 0xb9ccff }));
    m.position.set(0, 0, 14); scene.add(m);
  };
  flakes(2500, 70, 0.07, 0.6, 6);   // 細かい雪＋手前の大粒（ボケ）
  // ローター風圧：地面を這って外へ広がる雪煙（ノイズ付きのやわらかい塊）
  {
    const pc = document.createElement('canvas'); pc.width = pc.height = 128; const px = pc.getContext('2d');
    for (let i = 0; i < 70; i++) {
      const x = 64 + (rr() - 0.5) * 70, y = 64 + (rr() - 0.5) * 70, rad = 10 + rr() * 26;
      const gg2 = px.createRadialGradient(x, y, 0, x, y, rad); gg2.addColorStop(0, 'rgba(255,255,255,.16)'); gg2.addColorStop(1, 'rgba(255,255,255,0)'); px.fillStyle = gg2; px.fillRect(0, 0, 128, 128);
    }
    px.globalCompositeOperation = 'destination-in'; const mk = px.createRadialGradient(64, 64, 8, 64, 64, 64); mk.addColorStop(0, 'rgba(0,0,0,1)'); mk.addColorStop(1, 'rgba(0,0,0,0)'); px.fillStyle = mk; px.fillRect(0, 0, 128, 128);
    const N = 380, pos = new Float32Array(N * 3), tt = T + 2;
    for (let i = 0; i < N; i++) {
      const a = rr() * Math.PI * 2, ph = (rr() + tt * (0.12 + rr() * 0.1)) % 1, rad = 4 + ph * 15;
      pos[i * 3] = Math.cos(a) * rad; pos[i * 3 + 1] = 0.25 + ph * 1.4 + rr() * 0.6; pos[i * 3 + 2] = Math.sin(a) * rad;
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    scene.add(new THREE.Points(g, new THREE.PointsMaterial({ size: 5.5, map: new THREE.CanvasTexture(pc), transparent: true, opacity: BAKED ? 0.1 : 0.2, depthWrite: false, color: 0x8da4cc })));
  }
  // 後処理：ブルーム → 色調・周辺減光・粒子ノイズ・色収差 → トーンマップ
  composer = new EffectComposer(renderer);
  composer.addPass(new RenderPass(scene, cam));
  composer.addPass(new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.85, 0.75, BAKED ? 0.85 : 0.62));
  composer.addPass(new ShaderPass({
    uniforms: { tDiffuse: { value: null }, t: { value: T } },
    vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    fragmentShader: `uniform sampler2D tDiffuse; uniform float t; varying vec2 vUv;
      float h(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
      void main(){ vec2 d=vUv-.5; float rr=dot(d,d);
        vec3 c=vec3(texture2D(tDiffuse,vUv+d*rr*0.012).r, texture2D(tDiffuse,vUv).g, texture2D(tDiffuse,vUv-d*rr*0.012).b);
        float l=dot(c,vec3(.299,.587,.114));
        c=mix(c*vec3(.82,.94,1.18), c, smoothstep(.02,.5,l));          // 影を青へ
        c*=1.-smoothstep(.22,.82,length(d)*1.25)*.78;                    // 周辺減光
        c+=(h(vUv*vec2(1280.,720.)+t)-.5)*.03;                          // フィルムノイズ
        gl_FragColor=vec4(c,1.); }` }));
  composer.addPass(new OutputPass());
  composer.setSize(innerWidth, innerHeight);
}
if (baked && spotRef) {            // ヘリのサーチライトを、焼き込み背景の法線で当て直す
  scene.updateMatrixWorld(true);
  const sp0 = new THREE.Vector3(), tg0 = new THREE.Vector3(); spotRef.getWorldPosition(sp0); spotRef.target.getWorldPosition(tg0);
  baked.mat.uniforms.sPos.value.copy(sp0); baked.mat.uniforms.sDir.value.copy(tg0.sub(sp0).normalize()); baked.mat.uniforms.sOn.value = 1;
}
if (composer) { composer.render(); composer.render(); } else { renderer.render(scene, cam); renderer.render(scene, cam); }
window.__s = scene; window.__ready = true;
addEventListener('resize', () => { renderer.setSize(innerWidth, innerHeight, false); if (composer) composer.setSize(innerWidth, innerHeight); fit(); });
// ---- アニメーション（スマホ実機での確認用）：ローター回転・焼き込み背景のカメラ揺れ・FPS表示。?still=1 や自動撮影では止める ----
if (!P.has('still') && !navigator.webdriver) {
  const fps = Object.assign(document.createElement('div'), { textContent: '' });
  fps.style.cssText = 'position:fixed;right:8px;top:8px;color:#fff;background:#000a;padding:4px 8px;border-radius:10px;font:12px monospace;z-index:5';
  document.body.appendChild(fps);
  const base = cam.position.clone(), t0 = performance.now(); let last = t0, acc = 0, n = 0;
  const loop = (now) => {
    const t = (now - t0) / 1000;
    if (heli.userData.rotor) heli.userData.rotor.rotation.y = (T + t) * 25;
    if (heli.userData.tail) heli.userData.tail.rotation.z = (T + t) * 30;
    if (baked) { const sw = Math.sin(t * 0.5) * 3; cam.position.set(base.x + sw * 0.9, base.y + (Math.cos(t * 0.35) - 1) * 0.8, base.z - sw * 0.43); cam.lookAt(...baked.meta.target); }
    if (composer) composer.render(); else renderer.render(scene, cam);
    acc += now - last; last = now; n++;
    if (acc > 500) { fps.textContent = (1000 * n / acc).toFixed(0) + ' fps'; acc = 0; n = 0; }
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
}
