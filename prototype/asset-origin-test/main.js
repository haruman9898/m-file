// グラフィック判定テスト（本制作とは分離）。?mode=before|after  &dof=1  &dpr=1.5  &view=test|close|top  &still=1
import * as THREE from 'three';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import { EffectComposer } from './addons/postprocessing/EffectComposer.js';
import { RenderPass } from './addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from './addons/postprocessing/ShaderPass.js';
import { OutputPass } from './addons/postprocessing/OutputPass.js';
import { buildGround, groundH } from './ground_old.js';

const P = new URLSearchParams(window.__QS ?? location.search);
const MODE = P.get('mode') === 'before' ? 'before' : 'after';
const AFTER = MODE === 'after';
const VIEW = P.get('view') || 'test';
const T = parseFloat(P.get('t') || '0');
let DOF = P.has('dof');
const DPR = Math.min(devicePixelRatio, parseFloat(P.get('dpr') || '2'));
const STILL = (P.has('still') || navigator.webdriver) && !P.has('live');

const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(DPR); renderer.setSize(innerWidth, innerHeight, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;   // 柔らかい影
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.55; renderer.info.autoReset = false; renderer.outputColorSpace = THREE.SRGBColorSpace;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x04070c); scene.fog = new THREE.FogExp2(AFTER ? 0x0a1220 : 0x060b13, AFTER ? 0.011 : 0.034);
scene.environment = (() => {   // 夜空の環境光（弱い）
  const c = document.createElement('canvas'); c.width = 256; c.height = 128; const g = c.getContext('2d');
  const gr = g.createLinearGradient(0, 0, 0, 128); gr.addColorStop(0, '#1b2c4a'); gr.addColorStop(0.5, '#2a3d5c'); gr.addColorStop(1, '#0d1420'); g.fillStyle = gr; g.fillRect(0, 0, 256, 128);
  const t = new THREE.CanvasTexture(c); t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.PMREMGenerator(renderer).fromEquirectangular(t).texture;
})();
scene.environmentIntensity = 0.7;
scene.add(new THREE.HemisphereLight(0x4a6a9a, 0x10141c, 1.1));

// ---- 月明かり＋柔らかい影（影カメラを狭くして解像度を稼ぐ） ----
const sun = new THREE.DirectionalLight(0x86a8e0, 3.4); sun.position.set(-18, 22, 12);
sun.castShadow = true; const SM = P.get('q') === 'low' ? 2048 : (AFTER ? 4096 : 2048); sun.shadow.mapSize.set(SM, SM);   // ?q=low でスマホ向けに軽量化
Object.assign(sun.shadow.camera, { left: -22, right: 22, top: 22, bottom: -22, near: 5, far: 70 });
sun.shadow.bias = -0.0002; sun.shadow.normalBias = 0.04; sun.shadow.radius = AFTER ? 4 : 1.5;
scene.add(sun);

// ---- テクスチャ読み込み（Poly Haven CC0。出典は textures/SOURCES.txt）----
const TL = new THREE.TextureLoader(); const aniso = renderer.capabilities.getMaxAnisotropy();
const tex = (f, srgb = false, rep = 1) => { const t = TL.load('./textures/' + f); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = Math.min(8, aniso); if (srgb) t.colorSpace = THREE.SRGBColorSpace; t.repeat.set(rep, rep); return t; };
const set = (n, rep = 1) => ({ map: tex(n + '_Diffuse.jpg', true, rep), roughnessMap: tex(n + '_Rough.jpg', false, rep), normalMap: tex(n + '_nor_gl.jpg', false, rep) });

// ---- 地面 ----
if (!AFTER) scene.add(buildGround());
else {
  const SN = set('snow_02'), MUD = set('aerial_mud_1'), ASP = set('asphalt_snow');
  // 路面・泥の分布マスク（R=道路 G=泥/荒れ地）。120m四方を1024pxで
  const S = 1024, G = 120, mc = document.createElement('canvas'); mc.width = mc.height = S; const g = mc.getContext('2d');
  g.fillStyle = '#000'; g.fillRect(0, 0, S, S);
  const W = (x, z) => [((x + G / 2) / G) * S, ((z + G / 2) / G) * S], Rm = (m) => (m / G) * S;
  const ROAD = [[-62, 18], [-40, 14], [-22, 8], [-8, 11], [6, 20], [24, 24], [48, 20], [62, 14]];
  const curve = (pts, n = 120) => { const out = []; for (let k = 0; k <= n; k++) { const t = (k / n) * (pts.length - 1), i = Math.min(Math.floor(t), pts.length - 2), f = t - i; const p0 = pts[Math.max(i - 1, 0)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(i + 2, pts.length - 1)]; const cr = (a, b, c, e) => 0.5 * ((2 * b) + (-a + c) * f + (2 * a - 5 * b + 4 * c - e) * f * f + (-a + 3 * b - 3 * c + e) * f * f * f); out.push([cr(p0[0], p1[0], p2[0], p3[0]), cr(p0[1], p1[1], p2[1], p3[1])]); } return out; };
  const road = curve(ROAD);
  g.lineCap = g.lineJoin = 'round';
  for (let k = 7; k >= 1; k--) {                    // 泥の帯（G）：縁を徐々に薄くして柔らかく
    g.strokeStyle = `rgba(0,255,0,${0.16})`; g.lineWidth = Rm(4.2 + k * 1.1); g.beginPath(); road.forEach(([x, z], i) => { const [px, pz] = W(x, z); i ? g.lineTo(px, pz) : g.moveTo(px, pz); }); g.stroke();
  }
  g.globalCompositeOperation = 'lighter';
  for (let k = 5; k >= 1; k--) {                    // 路面（R）
    g.strokeStyle = `rgba(255,0,0,${0.22})`; g.lineWidth = Rm(1.6 + k * 0.5); g.beginPath(); road.forEach(([x, z], i) => { const [px, pz] = W(x, z); i ? g.lineTo(px, pz) : g.moveTo(px, pz); }); g.stroke();
  }
  let sd = 11; const rnd = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 70; i++) {                    // 泥の荒れ地
    const x = (rnd() - 0.5) * 100, z = (rnd() - 0.5) * 100, r = Rm(1.5 + rnd() * 5), [px, pz] = W(x, z);
    const gr = g.createRadialGradient(px, pz, 0, px, pz, r); gr.addColorStop(0, `rgba(0,255,0,${0.25 + rnd() * 0.3})`); gr.addColorStop(1, 'rgba(0,255,0,0)'); g.fillStyle = gr; g.beginPath(); g.arc(px, pz, r, 0, 7); g.fill();
  }
  // ヘリ周辺（吹き飛ばされて地面が覗く）
  { const [px, pz] = W(0, 0), r = Rm(9); const gr = g.createRadialGradient(px, pz, 0, px, pz, r); gr.addColorStop(0, 'rgba(0,255,0,.55)'); gr.addColorStop(1, 'rgba(0,255,0,0)'); g.fillStyle = gr; g.beginPath(); g.arc(px, pz, r, 0, 7); g.fill(); }
  const maskTex = new THREE.CanvasTexture(mc); maskTex.colorSpace = THREE.NoColorSpace; maskTex.flipY = false;
  const geo = new THREE.PlaneGeometry(G, G, 200, 200).rotateX(-Math.PI / 2);
  const p = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) { p.setY(i, groundH(p.getX(i), p.getZ(i))); uv.setXY(i, p.getX(i) / 2.4, p.getZ(i) / 2.4); }   // 3.2mごとに繰り返し
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({ map: SN.map, roughnessMap: SN.roughnessMap, normalMap: SN.normalMap, normalScale: new THREE.Vector2(1.8, 1.8), roughness: 1, metalness: 0, color: 0xc8d4e6 });
  mat.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, { uMask: { value: maskTex }, uMudM: { value: MUD.map }, uMudR: { value: MUD.roughnessMap }, uMudN: { value: MUD.normalMap }, uAspM: { value: ASP.map }, uAspR: { value: ASP.roughnessMap }, uAspN: { value: ASP.normalMap } });
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvWP=(modelMatrix*vec4(position,1.)).xyz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP; uniform sampler2D uMask,uMudM,uMudR,uMudN,uAspM,uAspR,uAspN;')
      .replace('#include <map_fragment>', `vec4 mk=texture2D(uMask,vWP.xz/120.+.5);
        float nz=texture2D(uMudR,vMapUv*.13).g; float mudW=clamp(mk.g*(.7+.6*nz),0.,1.); float aspW=clamp(mk.r*1.4,0.,1.);
        vec3 cS=texture2D(map,vMapUv).rgb, cM=texture2D(uMudM,vMapUv*.8).rgb, cA=texture2D(uAspM,vMapUv*.9).rgb;
        vec3 col=mix(cS,cM,mudW); col=mix(col,cA,aspW); diffuseColor.rgb*=col;`)
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor=roughness*mix(mix(texture2D(roughnessMap,vRoughnessMapUv).g,texture2D(uMudR,vRoughnessMapUv*.8).g,mudW),texture2D(uAspR,vRoughnessMapUv*.9).g,aspW);`)
      .replace('vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;', `vec3 nA=texture2D(normalMap,vNormalMapUv).xyz, nM=texture2D(uMudN,vNormalMapUv*.8).xyz, nB=texture2D(uAspN,vNormalMapUv*.9).xyz;
        vec3 mapN = mix(mix(nA,nM,mudW),nB,aspW)*2.0-1.0;`);
  };
  const gm = new THREE.Mesh(geo, mat); gm.receiveShadow = true; scene.add(gm);
}

// ---- ヘリ（既存のBlenderモデルをそのまま）----
const GL = new GLTFLoader();
const heli = (await GL.loadAsync(P.get('heli') === 'v11' ? './models/heli_v11_lite.glb' : './models/heli.glb')).scene;
heli.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } });
heli.rotation.y = -0.55; scene.add(heli);
const rotor = heli.getObjectByName('rotor_main'), tail = heli.getObjectByName('rotor_tail');
if (rotor) rotor.rotation.y = T * 25; if (tail) tail.rotation.z = T * 30;
const SPOT_LOCAL = new THREE.Vector3(2.8, 1.2, 0.3), TGT_LOCAL = new THREE.Vector3(22, -3, 7);
const spot = new THREE.SpotLight(0xffe9c4, 2600, 80, 0.28, 0.6, 1.5); spot.position.copy(SPOT_LOCAL); spot.target.position.copy(TGT_LOCAL);
spot.castShadow = true; spot.shadow.mapSize.set(1024, 1024); spot.shadow.bias = -0.0004; spot.shadow.radius = AFTER ? 3 : 1; heli.add(spot, spot.target);

// 光の円錐：before=従来、after=縁をふわっと溶かす二重円錐＋地面に落ちる光だまり
const coneMat = (c, aMul, edgePow, L, baseFade) => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false,
  uniforms: { c: { value: new THREE.Color(c) }, L: { value: L }, t: { value: T }, aMul: { value: aMul }, ep: { value: edgePow }, bf: { value: baseFade } },
  vertexShader: 'varying float vT; varying vec3 vN; varying vec3 vV; varying vec3 vW; uniform float L; void main(){ vT=-position.y/L; vN=normalize(normalMatrix*normal); vec4 mv=modelViewMatrix*vec4(position,1.); vV=normalize(-mv.xyz); vW=(modelMatrix*vec4(position,1.)).xyz; gl_Position=projectionMatrix*mv; }',
  fragmentShader: `varying float vT; varying vec3 vN; varying vec3 vV; varying vec3 vW; uniform vec3 c; uniform float t,aMul,ep,bf;
    float h(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
    float n(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.-2.*f);
      return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y), mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z); }
    void main(){ float e=pow(abs(dot(vN,vV)),ep);
      vec3 q=vW*.28+vec3(t*.35,-t*.15,t*.25); float d=.5*n(q)+.3*n(q*2.1+7.)+.2*n(q*4.3+3.);
      float tail=bf>0.?(1.-smoothstep(1.-bf,1.,vT)):pow(1.-vT,1.6);
      float a=pow(1.-vT,1.2)*tail*smoothstep(0.,.08,vT)*e*(.25+1.15*d)*aMul; gl_FragColor=vec4(c,a); }` });
{
  const L = 34, Rr = Math.tan(0.28) * L, dir = TGT_LOCAL.clone().sub(SPOT_LOCAL).normalize();
  const mk = (scale, mat) => { const cg = new THREE.ConeGeometry(Rr * scale, L, 40, 1, true); cg.translate(0, -L / 2, 0); const m = new THREE.Mesh(cg, mat); m.position.copy(SPOT_LOCAL); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir); heli.add(m); return m; };
  if (!AFTER) mk(1, coneMat(0xffe2b0, 0.9, 2.6, L, 0));
  else { mk(0.78, coneMat(0xffe2b0, 0.55, 1.5, L, 0.35)); mk(1.12, coneMat(0xffd9a0, 0.16, 0.9, L, 0.5)); }
}
if (AFTER) {   // 光だまり（地面に落ちる円の縁をぼかす）
  const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, 'rgba(255,225,170,.14)'); gr.addColorStop(0.5, 'rgba(255,215,160,.05)'); gr.addColorStop(1, 'rgba(255,210,150,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  heli.updateMatrixWorld(true);
  const o = SPOT_LOCAL.clone().applyMatrix4(heli.matrixWorld), tg = TGT_LOCAL.clone().applyMatrix4(heli.matrixWorld), d = tg.clone().sub(o).normalize();
  const hit = o.clone().add(d.clone().multiplyScalar((0.05 - o.y) / d.y)); pool.position.set(hit.x, 0.06, hit.z);
  pool.rotation.x = -Math.PI / 2; pool.rotation.z = Math.atan2(d.x, d.z) * 0; pool.scale.set(8, 6, 1); pool.rotation.z = -Math.atan2(d.z, d.x) + Math.PI; scene.add(pool);
}

// ---- 建物 ----
const hutMat = (name) => {
  const vc = { vertexColors: true };
  switch (name) {
    case 'wall': return new THREE.MeshStandardMaterial({ ...set('brown_planks_04', 0.5), color: 0xbfa890, ...vc });
    case 'trim': return new THREE.MeshStandardMaterial({ ...set('brown_planks_04', 0.5), color: 0x6c7d8c, ...vc });
    case 'door': return new THREE.MeshStandardMaterial({ ...set('brown_planks_04', 0.5), color: 0x8f6a4c, ...vc });
    case 'roof': return new THREE.MeshStandardMaterial({ ...set('bitumen', 0.5), color: 0x9a9a9a, ...vc });
    case 'stone': return new THREE.MeshStandardMaterial({ ...set('rock_wall_08', 0.7), color: 0xb8b8b8, ...vc });
    case 'chim': return new THREE.MeshStandardMaterial({ ...set('rock_wall_08', 0.7), color: 0x9a8f88, ...vc });
    case 'snow': return new THREE.MeshStandardMaterial({ color: 0xe6eeff, roughness: 0.88, ...vc });
    case 'iron': return new THREE.MeshStandardMaterial({ color: 0x15161a, roughness: 0.5, metalness: 0.8, ...vc });
    case 'glass': return new THREE.MeshStandardMaterial({ color: 0x05080c, roughness: 0.05, metalness: 0.2 });
    case 'glow': return new THREE.MeshStandardMaterial({ color: 0x201005, emissive: 0xff9a45, emissiveIntensity: 1.5 });
  }
  return null;
};
const put = async (f, x, z, ry, sc = 1, retex = false) => {
  const g = (await GL.loadAsync('./models/' + f)).scene;
  g.traverse(o => {
    if (!o.isMesh) return; o.castShadow = o.receiveShadow = true;
    if (retex) { const m = hutMat(o.material.name); if (m) { o.material = m; if (o.material.vertexColors && !o.geometry.attributes.color) o.material.vertexColors = false; } }
    if (o.material.name === 'snow') o.castShadow = false;
  });
  g.position.set(x, groundH(x, z), z); g.rotation.y = ry; g.scale.setScalar(sc); scene.add(g); g.updateMatrixWorld(true); return g;
};
const lamp = (g, lx, ly, lz, k = 1) => { const l = new THREE.PointLight(0xff8a35, 26 * k, 12, 2); l.position.copy(g.localToWorld(new THREE.Vector3(lx, ly, lz))); scene.add(l); };
const HUT_POS = [-14, -4, 0.38];
if (AFTER) {
  const hut = await put('hut.glb', HUT_POS[0], HUT_POS[1], HUT_POS[2], 1, true);
  lamp(hut, -1.35, 1.6, 3.2); lamp(hut, 1.4, 1.6, -3.2, 0.8); lamp(hut, 1.2, 2.3, 3.2, 0.6);
  const old = await put('house_old.glb', 14, -7, Math.PI - 0.3);       // 旧小屋（比較用）
  lamp(old, -1.5, 3, -3, 0.9);
} else {
  const old = await put('house_old.glb', HUT_POS[0], HUT_POS[1], Math.PI + 0.38);
  lamp(old, -1.5, 3, -3, 0.9);
}

// ---- 兵士（AFTER：新規 / 旧を並べて比較、BEFORE：旧のみ）----
const SX = -4.4, SZ = 8.5;
{ const l = new THREE.PointLight(0xffb070, 22, 9, 2); l.position.set(SX + 1.2, 2.4, SZ + 2.2); scene.add(l); const r = new THREE.DirectionalLight(0x9ab8ff, 1.2); r.position.set(-6, 5, -6); r.target.position.set(SX, 1, SZ); scene.add(r, r.target); }
if (AFTER) {
  const s = await put('soldier.glb', SX, SZ, -0.35); s.scale.setScalar(1.0);
  const o = await put('soldier_old.glb', SX + 1.5, SZ + 0.2, -0.45, 1.15);
  await put('soldier_tex.glb', SX - 1.5, SZ - 0.1, -0.3, 1.0);
  // TRELLIS 生成の兵士（骨入り・ライフルを構えて歩く）。高さ1.8m・足元が原点
  { const gl = await GL.loadAsync('./models/soldier_trellis_rifle.glb'); const g = gl.scene;
    g.traverse(o => { if (!o.isMesh) return; o.castShadow = o.receiveShadow = true; o.frustumCulled = false; if (o.material && o.material.map) { o.material.metalness = 0; o.material.roughness = 0.85; } });
    g.position.set(SX + 3.0, groundH(SX + 3.0, SZ), SZ); g.rotation.y = -0.7; scene.add(g); g.updateMatrixWorld(true);
    window.__mix = new THREE.AnimationMixer(g); const clip = gl.animations[0]; if (clip) { const a = window.__mix.clipAction(clip); a.play(); } }
  // 敵キャラ（Museの三面図→Blender→骨入り・AK-47を構えて歩く）
  { const gl = await GL.loadAsync('./models/enemy_rifle.glb'); const g = gl.scene;
    g.traverse(o => { if (!o.isMesh) return; o.castShadow = o.receiveShadow = true; o.frustumCulled = false; if (o.material && o.material.map) { o.material.metalness = 0; o.material.roughness = 0.85; } });
    g.position.set(SX + 4.4, groundH(SX + 4.4, SZ - 0.4), SZ - 0.4); g.rotation.y = -0.6; scene.add(g); g.updateMatrixWorld(true);
    window.__mix2 = new THREE.AnimationMixer(g); const clip = gl.animations[0]; if (clip) { const a = window.__mix2.clipAction(clip); a.play(); } }
  // 2Dスプライト版（同じモデルを俯瞰42°・8方向×歩き8コマで焼いた絵）。3D版の隣に置いて比較
  { const tex = await new THREE.TextureLoader().loadAsync('./models/enemy_sprite_sheet.png'); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4; tex.repeat.set(1 / 8, 1 / 8);
    const px = SX + 3.4, pz = SZ + 1.0, FY = -0.6, py = groundH(px, pz);
    const mat = new THREE.MeshBasicMaterial({ map: tex, transparent: true, fog: false, depthWrite: false, alphaTest: 0.02 });
    const spr = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 2.6), mat); spr.position.set(px, py + 0.9, pz); spr.renderOrder = 5; scene.add(spr);
    const sh = new THREE.Mesh(new THREE.CircleGeometry(0.45, 24), new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.45, depthWrite: false })); sh.rotation.x = -Math.PI / 2; sh.position.set(px, py + 0.03, pz); sh.scale.set(1, 0.7, 1); scene.add(sh);
    // Museが描いた8方向の立ち絵（静止）。向きだけ切り替わる
    { const t2 = await new THREE.TextureLoader().loadAsync('./models/enemy_muse_static8.png'); t2.colorSpace = THREE.SRGBColorSpace; t2.anisotropy = 4; t2.repeat.set(1 / 4, 1 / 2);
      const qx = SX + 4.9, qz = SZ + 1.4, qy = groundH(qx, qz), SZE = 2.5, QF = -0.6;
      const m2 = new THREE.MeshBasicMaterial({ map: t2, transparent: true, fog: false, depthWrite: false, alphaTest: 0.02, color: 0x93a4cc });
      const q = new THREE.Mesh(new THREE.PlaneGeometry(SZE, SZE), m2); q.renderOrder = 5; scene.add(q);
      const sh2 = new THREE.Mesh(new THREE.CircleGeometry(0.45, 24), new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.45, depthWrite: false })); sh2.rotation.x = -Math.PI / 2; sh2.position.set(qx, qy + 0.03, qz); sh2.scale.set(1, 0.7, 1); scene.add(sh2);
      window.__spr2 = () => {
        q.quaternion.copy(cam.quaternion); const up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion);
        q.position.set(qx, qy, qz).addScaledVector(up, 0.246 * SZE);
        const dx = qx - cam.position.x, dz = qz - cam.position.z, L = Math.hypot(dx, dz) || 1;
        const R = [-dz / L, dx / L], Tw = [-dx / L, -dz / L], F = [Math.sin(QF), Math.cos(QF)];
        const phi = Math.atan2(F[0] * R[0] + F[1] * R[1], F[0] * Tw[0] + F[1] * Tw[1]);
        const d = ((Math.round(phi / (Math.PI / 4)) % 8) + 8) % 8; t2.offset.set((d % 4) / 4, 1 - (Math.floor(d / 4) + 1) / 2);
      }; }
    // Museが描いた歩き（右向き8コマ）。画面の右へ歩いて見せる
    { const t3 = await new THREE.TextureLoader().loadAsync('./models/enemy_muse_walk_right.png'); t3.colorSpace = THREE.SRGBColorSpace; t3.anisotropy = 4; t3.repeat.set(1 / 8, 1);
      const bx = SX + 3.0, bz = SZ + 2.4, SZ3 = 2.5;
      const m3 = new THREE.MeshBasicMaterial({ map: t3, transparent: true, fog: false, depthWrite: false, alphaTest: 0.02, color: 0x93a4cc });
      const w3 = new THREE.Mesh(new THREE.PlaneGeometry(SZ3, SZ3), m3); w3.renderOrder = 5; scene.add(w3);
      const sh3 = new THREE.Mesh(new THREE.CircleGeometry(0.45, 24), new THREE.MeshBasicMaterial({ color: 0x000000, transparent: true, opacity: 0.45, depthWrite: false })); sh3.rotation.x = -Math.PI / 2; sh3.scale.set(1, 0.7, 1); scene.add(sh3);
      window.__spr3 = (t) => {
        w3.quaternion.copy(cam.quaternion); const up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion);
        const dx = bx - cam.position.x, dz = bz - cam.position.z, L = Math.hypot(dx, dz) || 1, Rx = -dz / L, Rz = dx / L;
        const u = ((t * 1.1) % 4) - 2, x = bx + Rx * u, z = bz + Rz * u, y = groundH(x, z);
        w3.position.set(x, y, z).addScaledVector(up, 0.246 * SZ3); sh3.position.set(x, y + 0.03, z);
        t3.offset.set((Math.floor(t * 8) % 8) / 8, 0);
      }; }
    window.__spr = (t) => {
      spr.quaternion.copy(cam.quaternion);
      const dx = px - cam.position.x, dz = pz - cam.position.z, L = Math.hypot(dx, dz) || 1;
      const R = [-dz / L, dx / L], Tw = [-dx / L, -dz / L], F = [Math.sin(FY), Math.cos(FY)];
      const phi = Math.atan2(F[0] * R[0] + F[1] * R[1], F[0] * Tw[0] + F[1] * Tw[1]);
      const d = ((Math.round(phi / (Math.PI / 4)) % 8) + 8) % 8, f = Math.floor(t * 8) % 8;
      tex.offset.set(f / 8, 1 - (d + 1) / 8);
    }; }
}
// ---- 散らかり・生活感（AFTER のみ。10点以上）----
const props = [];
if (AFTER) {
  const cv = (w, h, fn) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); fn(g, w, h); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; return t; };
  let sd = 5; const rnd = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
  const cardboard = cv(256, 256, (g, w, h) => { g.fillStyle = '#9b7a52'; g.fillRect(0, 0, w, h); for (let i = 0; i < 1800; i++) { g.fillStyle = `rgba(${60 + rnd() * 60},${40 + rnd() * 40},20,${rnd() * 0.18})`; g.fillRect(rnd() * w, rnd() * h, 1 + rnd() * 3, 1 + rnd() * 2); } g.fillStyle = '#c8b898'; g.fillRect(0, h / 2 - 14, w, 28); g.fillStyle = '#6a5438'; g.font = '16px sans-serif'; g.fillText('THIS SIDE UP  ▲', 18, h / 2 + 5); });
  const paper = cv(128, 128, (g, w, h) => { g.fillStyle = '#d8d6cc'; g.fillRect(0, 0, w, h); g.fillStyle = '#8a8a86'; for (let y = 18; y < h; y += 10) g.fillRect(10, y, w - 20 - rnd() * 40, 2); });
  const track = cv(256, 1024, (g, w, h) => { g.clearRect(0, 0, w, h); for (const x of [58, 198]) for (let y = 0; y < h; y += 6) { const a = 0.35 + rnd() * 0.3; g.fillStyle = `rgba(20,16,12,${a})`; g.fillRect(x - 22 + rnd() * 4, y, 44, 4); g.fillStyle = `rgba(20,16,12,${a * 0.8})`; g.fillRect(x - 22, y + (y % 12 ? 0 : 2), 44, 1.5); } });
  const feet = cv(256, 1024, (g, w, h) => { g.clearRect(0, 0, w, h); for (let i = 0; i < 22; i++) { const x = i % 2 ? 150 : 100, y = 30 + i * 44; g.fillStyle = 'rgba(30,34,44,.55)'; g.beginPath(); g.ellipse(x, y, 17, 32, 0.05 * (i % 3 - 1), 0, 7); g.fill(); g.fillStyle = 'rgba(30,34,44,.35)'; g.beginPath(); g.ellipse(x, y - 4, 10, 20, 0, 0, 7); g.fill(); } });
  const addP = (m, x, z, ry = 0, y = 0) => { m.position.set(x, groundH(x, z) + y, z); m.rotation.y = ry; m.castShadow = m.receiveShadow = true; scene.add(m); props.push(m); return m; };
  const lam = (o) => new THREE.MeshStandardMaterial(o);
  const boxM = new THREE.MeshStandardMaterial({ map: cardboard, roughness: 0.95 });
  const wood = new THREE.MeshStandardMaterial({ ...set('brown_planks_04', 0.6), color: 0x8a7258 });
  // 1-3 段ボール箱（積み＋倒れ）
  addP(new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.6, 0.65), boxM), -6.2, 3.2, 0.3, 0.3);
  addP(new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.5, 0.55), boxM), -6.1, 3.15, -0.2, 0.85);
  addP(new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.5, 0.6), boxM), -7.4, 3.9, 1.2, 0.25).rotation.z = 0.1;
  // 4-5 木箱（ひとつは傾いている）
  addP(new THREE.Mesh(new THREE.BoxGeometry(1.0, 0.7, 0.7), wood), 6.2, 4.6, 0.5, 0.35);
  addP(new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.55, 0.6), wood), 7.3, 5.4, -0.4, 0.27).rotation.z = 0.18;
  // 6-7 ドラム缶（立て＋転がり）
  const drum = lam({ color: 0x3c4a3a, roughness: 0.55, metalness: 0.6 });
  addP(new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.29, 0.88, 20), drum), 8.8, 3.4, 0, 0.44);
  const d2 = addP(new THREE.Mesh(new THREE.CylinderGeometry(0.29, 0.29, 0.88, 20), drum), 9.6, 4.4, 0, 0.3); d2.rotation.z = Math.PI / 2; d2.rotation.y = 0.5;
  // 8 倒れた柵
  for (let i = 0; i < 7; i++) addP(new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.1, 1.2), wood), -2.6 + i * 0.26, 11.5 + Math.sin(i) * 0.1, 0.08 * i, 0.07).rotation.set(0.1, 0.3 + i * 0.02, 0.05);
  addP(new THREE.Mesh(new THREE.BoxGeometry(2.0, 0.08, 0.08), wood), -1.9, 11.7, 0.3, 0.2); addP(new THREE.Mesh(new THREE.BoxGeometry(2.0, 0.08, 0.08), wood), -1.9, 11.35, 0.3, 0.12);
  // 9 紙くず（小片をばらまく）
  for (let i = 0; i < 9; i++) { const m = addP(new THREE.Mesh(new THREE.PlaneGeometry(0.3, 0.21), lam({ map: paper, roughness: 0.9, side: THREE.DoubleSide })), -9 + rnd() * 16, 6 + rnd() * 9, rnd() * 6, 0.02); m.rotation.x = -Math.PI / 2 + (rnd() - 0.5) * 0.3; m.castShadow = false; }
  // 10 防水シート（垂れる布）
  const tg = new THREE.PlaneGeometry(2.2, 1.6, 12, 8); const tp = tg.attributes.position; for (let i = 0; i < tp.count; i++) tp.setZ(i, Math.sin(tp.getX(i) * 3.2) * 0.07 + Math.abs(tp.getY(i)) * 0.0);
  tg.computeVertexNormals(); const tarp = addP(new THREE.Mesh(tg, lam({ color: 0x3f5a6b, roughness: 0.85, side: THREE.DoubleSide })), 6.1, 4.6, 0.6, 0.76); tarp.rotation.set(-Math.PI / 2 + 0.2, 0, 0.1);
  // 11 土嚢
  const bag = lam({ color: 0x6a644f, roughness: 1 });
  for (let i = 0; i < 6; i++) { const m = addP(new THREE.Mesh(new THREE.SphereGeometry(0.28, 12, 8), bag), 3.2 + (i % 3) * 0.55 + Math.floor(i / 3) * 0.28, 9.3, 0.1, 0.12 + Math.floor(i / 3) * 0.19); m.scale.set(1.5, 0.55, 0.85); }
  // 12 パレット
  for (let i = 0; i < 4; i++) addP(new THREE.Mesh(new THREE.BoxGeometry(1.2, 0.04, 0.2), wood), -9.5, 8.5 + i * 0.28, 0.2, 0.09);
  // 13 ダッフルバッグ
  const dm = addP(new THREE.Mesh(new THREE.CapsuleGeometry(0.19, 0.6, 6, 12), lam({ color: 0x4a4a38, roughness: 0.95 })), -3.2, 10.2, 0.5, 0.2); dm.rotation.z = Math.PI / 2;
  // 14-15 タイヤ痕・足跡（デカール）
  const decal = (map, w, l, x, z, ry, op = 1) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, l), new THREE.MeshStandardMaterial({ map, transparent: true, opacity: op, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, roughness: 0.9 })); m.rotation.x = -Math.PI / 2; m.rotation.z = ry; m.position.set(x, groundH(x, z) + 0.03, z); m.receiveShadow = true; scene.add(m); props.push(m); return m; };
  decal(track, 2.6, 14, 2, 13, 1.1); decal(track, 2.6, 10, 14, 17, 0.9); decal(feet, 1.1, 7, -4.2, 5.4, 0.15, 0.9); decal(feet, 1.1, 6, 1.2, 6.4, -0.6, 0.8);
}

// ---- カメラ ----
const cam = new THREE.PerspectiveCamera(40, innerWidth / innerHeight, 0.3, 300);
const VIEWS = { test: [[3, 6.5, 26], [-3, 1.6, 0], 40], close: [[-4, 3.2, 17], [-7.5, 1.0, 5], 34], top: [[-25, 38, 30], [0, 0, 2], 24], hut: [[-22, 4.2, 12], [-14, 2.0, -4], 34], spr: [[SX + 10.5, 11.6, SZ + 10.8], [SX + 4.3, 0.9, SZ + 0.6], 22], enemy: [[SX + 5.6, 1.9, SZ + 3.2], [SX + 4.4, 1.0, SZ - 0.4], 34], game: [[-12, 15, 23], [-4.4, 0.8, 8.5], 20], sold: [[-4.4, 2.4, 14.5], [-4.4, 1.0, 8.5], 26], cmp: [[-2.6, 2.1, 14.2], [-2.6, 1.0, 8.5], 34] };
const V = VIEWS[VIEW] || VIEWS.test; cam.position.set(...V[0]); cam.lookAt(...V[1]); const BASE_FOV = V[2];
const fit = () => { const a = innerWidth / innerHeight; cam.aspect = a; cam.fov = a < 16 / 9 ? THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(BASE_FOV) / 2) * (16 / 9) / a)) : BASE_FOV; cam.updateProjectionMatrix(); };
fit();

// ---- 舞う雪 ----
{
  const dot = document.createElement('canvas'); dot.width = dot.height = 64; const dg = dot.getContext('2d');
  const gg = dg.createRadialGradient(32, 32, 0, 32, 32, 32); gg.addColorStop(0, 'rgba(255,255,255,1)'); gg.addColorStop(0.35, 'rgba(255,255,255,.5)'); gg.addColorStop(1, 'rgba(255,255,255,0)'); dg.fillStyle = gg; dg.fillRect(0, 0, 64, 64);
  let r = 13; const rr = () => (r = (r * 16807) % 2147483647) / 2147483647; const N = 1800, box = 60, pos = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) { const v = 0.6 + rr() * 0.9, tt = T + 4; pos[i * 3] = (((rr() * box + tt * v * 3) % box) + box) % box - box / 2; pos[i * 3 + 1] = (((rr() * 20 - tt * v * 1.2) % 20) + 20) % 20; pos[i * 3 + 2] = (((rr() * box) % box) + box) % box - box / 2; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const f = new THREE.Points(g, new THREE.PointsMaterial({ size: 0.07, map: new THREE.CanvasTexture(dot), transparent: true, opacity: 0.6, depthWrite: false, blending: THREE.AdditiveBlending, color: 0xb9ccff })); f.position.set(0, 0, 4); scene.add(f);
}

// ---- 後処理：ブルーム → 色調統一（彩度ダウン・寒色・粒子）→（任意）被写界深度 → トーンマップ ----
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, cam));
const dofRT = new THREE.WebGLRenderTarget(innerWidth * DPR, innerHeight * DPR);
const dofPass = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, tDepth: { value: dofRT.texture }, focus: { value: 20 }, aperture: { value: 0.0009 }, maxBlur: { value: 0.014 }, near: { value: cam.near }, far: { value: cam.far }, asp: { value: innerWidth / innerHeight } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
  fragmentShader: `#include <packing>
    uniform sampler2D tDiffuse,tDepth; uniform float focus,aperture,maxBlur,near,far,asp; varying vec2 vUv;
    float vz(vec2 uv){ return -perspectiveDepthToViewZ(unpackRGBAToDepth(texture2D(tDepth,uv)),near,far); }
    void main(){ float z=vz(vUv); float coc=clamp(aperture*abs(z-focus)/max(z,.1)*40.,0.,maxBlur);
      vec4 acc=texture2D(tDiffuse,vUv); float w=1.;
      for(int i=0;i<24;i++){ float fi=float(i); float a=fi*2.39996, r=sqrt((fi+.5)/24.)*coc; vec2 o=vec2(cos(a)/asp,sin(a))*r;
        float zs=vz(vUv+o); float cs=clamp(aperture*abs(zs-focus)/max(zs,.1)*40.,0.,maxBlur); float k=step(r,cs+.0015)*smoothstep(0.,1.,1.);
        acc+=texture2D(tDiffuse,vUv+o)*k; w+=k; }
      gl_FragColor=acc/w; }` });
dofPass.enabled = DOF; composer.addPass(dofPass);
composer.addPass(new UnrealBloomPass(new THREE.Vector2(innerWidth, innerHeight), 0.8, 0.7, AFTER ? 0.66 : 0.62));
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, t: { value: T }, aft: { value: AFTER ? 1 : 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
  fragmentShader: `uniform sampler2D tDiffuse; uniform float t,aft; varying vec2 vUv;
    float h(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
    void main(){ vec2 d=vUv-.5; float rr=dot(d,d);
      vec3 c=vec3(texture2D(tDiffuse,vUv+d*rr*0.012).r, texture2D(tDiffuse,vUv).g, texture2D(tDiffuse,vUv-d*rr*0.012).b);
      float l=dot(c,vec3(.299,.587,.114));
      if(aft>.5){
        c=mix(vec3(l),c,.72);                                              // 彩度を落とす
        c=mix(c*vec3(.80,.93,1.16), c*vec3(1.04,1.0,.94), smoothstep(.04,.55,l));   // 影は青緑・光は少しだけ暖色
        c=(c-.5)*1.06+.5;                                                  // わずかにコントラスト
        c*=1.-smoothstep(.25,.9,length(d)*1.2)*.62;
        c+=(h(vUv*vec2(1280.,720.)+t)-.5)*.032*(1.-l*.6);                     // フィルム粒子
      } else {
        c=mix(c*vec3(.82,.94,1.18), c, smoothstep(.02,.5,l)); c*=1.-smoothstep(.22,.82,length(d)*1.25)*.78; c+=(h(vUv*vec2(1280.,720.)+t)-.5)*.03;
      }
      gl_FragColor=vec4(c,1.); }` });
composer.addPass(grade); composer.addPass(new OutputPass()); composer.setSize(innerWidth, innerHeight);

// 被写界深度用：深度だけ別描画
const depthMat = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
const renderDepth = () => {
  const bg = scene.background, fog = scene.fog; scene.background = null; scene.fog = null; scene.overrideMaterial = depthMat;
  const hid = []; scene.traverse(o => { if ((o.isPoints || (o.material && o.material.blending === THREE.AdditiveBlending)) && o.visible) { o.visible = false; hid.push(o); } });
  renderer.setRenderTarget(dofRT); renderer.clear(); renderer.render(scene, cam); renderer.setRenderTarget(null);
  hid.forEach(o => o.visible = true); scene.overrideMaterial = null; scene.background = bg; scene.fog = fog;
  dofPass.uniforms.focus.value = cam.position.distanceTo((VIEW === 'close' || VIEW === 'test') ? new THREE.Vector3(SX + 0.7, 1, SZ) : new THREE.Vector3(...V[1]));   // ピントは兵士（他は注視点）
};

// ---- UI（切替・計測）----
const ui = document.getElementById('ui'), st = document.getElementById('st'), lg = document.getElementById('lg');
const qs = (o) => { const p = new URLSearchParams(location.search); for (const k in o) { if (o[k] === null) p.delete(k); else p.set(k, o[k]); } return '?' + p.toString(); };
ui.innerHTML = `<a href="${qs({ mode: 'before' })}" class="${AFTER ? '' : 'on'}">適用前</a><a href="${qs({ mode: 'after' })}" class="${AFTER ? 'on' : ''}">適用後</a>` +
  ['test', 'close', 'game', 'sold', 'enemy', 'spr', 'hut', 'top'].map(v => `<a href="${qs({ view: v })}" class="${VIEW === v ? 'on' : ''}">${v}</a>`).join('') + '<button id="dofb"></button>';
const dofb = document.getElementById('dofb'); const upd = () => { dofb.textContent = '被写界深度 ' + (DOF ? 'ON' : 'OFF'); dofb.className = DOF ? 'on' : ''; dofPass.enabled = DOF; };
dofb.onclick = () => { DOF = !DOF; upd(); }; upd();
lg.textContent = AFTER ? '適用後：中央=新小屋(左奥) / 旧小屋(右奥)・兵士=左から 三面図テクスチャ版 / 新(単色) / 旧' : '適用前：現行シーン（旧小屋・旧兵士・手続き地面）';
const info = renderer.info;
if (window.__mix) window.__mix.setTime(0.25);
if (window.__mix2) window.__mix2.setTime(0.25);
if (window.__spr) window.__spr(0.25);
if (window.__spr2) window.__spr2();
if (window.__spr3) window.__spr3(0.9);
if (STILL) { composer.render(); info.reset(); composer.render(); }
window.__ready = true; window.__fpsRead = () => st.textContent; window.__stat = () => ({ tris: info.render.triangles, calls: info.render.calls, geo: info.memory.geometries, tex: info.memory.textures });
addEventListener('resize', () => { renderer.setSize(innerWidth, innerHeight, false); composer.setSize(innerWidth, innerHeight); dofRT.setSize(innerWidth * DPR, innerHeight * DPR); dofPass.uniforms.asp.value = innerWidth / innerHeight; fit(); });
let last = performance.now(), acc = 0, n = 0; const t0 = last;
const loop = (now) => {
  const t = (now - t0) / 1000;
  if (!STILL) { if (rotor) rotor.rotation.y = (T + t) * 25; if (tail) tail.rotation.z = (T + t) * 30; grade.uniforms.t.value = t; }
  if (window.__mix) window.__mix.setTime(STILL ? 0.25 : t);
  if (window.__mix2) window.__mix2.setTime(STILL ? 0.25 : t + 0.5);
  if (window.__spr) window.__spr(STILL ? 0.25 : t);
  if (window.__spr2) window.__spr2();
  if (window.__spr3) window.__spr3(STILL ? 0.9 : t);
  if (DOF) renderDepth();
  info.reset(); composer.render();
  acc += now - last; last = now; n++;
  if (acc > 500) { st.textContent = `${(1000 * n / acc).toFixed(0)} fps  dpr ${DPR}\n${(info.render.triangles / 1000).toFixed(0)}k tris  ${info.render.calls} calls\n${innerWidth}x${innerHeight}`; acc = 0; n = 0; }
  if (!STILL) requestAnimationFrame(loop);
};
if (!STILL) requestAnimationFrame(loop); else { window.__stats = { tris: info.render.triangles, calls: info.render.calls, geos: info.memory.geometries, texs: info.memory.textures }; st.textContent = `${(info.render.triangles / 1000).toFixed(0)}k tris  ${info.render.calls} calls`; }
