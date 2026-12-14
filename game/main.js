import * as THREE from 'three';
import { EffectComposer } from './addons/postprocessing/EffectComposer.js';
import { RenderPass } from './addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from './addons/postprocessing/ShaderPass.js';
import { OutputPass } from './addons/postprocessing/OutputPass.js';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import { loadVoxelPart, addVoxelProxy, VX, setVariant } from './voxel.js';

const Q = new URLSearchParams(location.search);
const DEBUG = Q.has('debug'), NORENDER = Q.has('norender');
if (DEBUG) window.THREE_ = THREE;
const $ = id => document.getElementById(id);
const stage = $('stage');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const lerp = (a, b, t) => a + (b - a) * t;

// ================= レイアウト（縦画面 9:16、PCはレターボックス） =================
let W = 360, H = 640;
function layout() {
  W = Math.floor(Math.min(innerWidth, innerHeight * 0.5625)); H = innerHeight;
  stage.style.width = W + 'px'; stage.style.height = H + 'px';
  stage.style.setProperty('--u', (W / 720) + 'px');
  if (renderer) { renderer.setSize(W, H); composer.setSize(W, H); if (window.__toonPass) window.__toonPass.uniforms.res.value.set(renderer.domElement.width, renderer.domElement.height);
  if (window.__pixPass) window.__pixPass.uniforms.res.value.set(renderer.domElement.width, renderer.domElement.height); cam.aspect = W / H; cam.updateProjectionMatrix(); }
}

// ================= レンダラ =================
const renderer = new THREE.WebGLRenderer({ antialias: !/iPhone|iPad|Android|Mobile/i.test(navigator.userAgent), powerPreference: 'high-performance' });
renderer.info.autoReset = false;
const MOBILE = /iPhone|iPad|Android|Mobile/i.test(navigator.userAgent);
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, MOBILE ? 1.25 : 1.5));
renderer.domElement.addEventListener('webglcontextlost', e => { e.preventDefault(); });
renderer.domElement.addEventListener('webglcontextrestored', () => location.reload());
renderer.shadowMap.enabled = !MOBILE; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.85;
stage.insertBefore(renderer.domElement, stage.firstChild);
const SIL = Q.has('sil');   // 影絵表現（試験）
const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(SIL ? 0xc9885a : 0x9a7d62, SIL ? 0.0075 : 0.0042);
const cam = new THREE.PerspectiveCamera(54, 9 / 16, 0.1, 4000);
const scopeCam = new THREE.PerspectiveCamera(8, 1, 0.1, 4000);
let composer;

// ---- 空と環境光 ----
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  vertexShader: 'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec3 p;void main(){
    float h=clamp(p.y,-0.1,1.);
    vec3 top=vec3(.06,.08,.11), mid=vec3(.42,.33,.27), low=vec3(.92,.58,.28);
    vec3 c=mix(low,mid,smoothstep(0.,.28,h)); c=mix(c,top,smoothstep(.22,.9,h));
    vec3 sd=normalize(vec3(-.35,.16,-.9)); float s=max(dot(p,sd),0.);
    c+=vec3(1.,.62,.28)*pow(s,24.)*.9*${SIL?'1.8':'1.'} + vec3(1.,.8,.5)*pow(s,400.)*3.;
    gl_FragColor=vec4(c,1.);}`
});
const skyMesh = new THREE.Mesh(new THREE.SphereGeometry(3000, 24, 12), skyMat); scene.add(skyMesh);
{
  const pm = new THREE.PMREMGenerator(renderer);
  const es = new THREE.Scene(); es.add(new THREE.Mesh(new THREE.SphereGeometry(50, 24, 12), skyMat));
  scene.environment = pm.fromScene(es, 0.02).texture; scene.environmentIntensity = SIL ? 0.10 : 0.9;
}
const sun = new THREE.DirectionalLight(0xffb77a, SIL ? 9 : 4.2);
sun.position.set(-350, 140, -900); sun.castShadow = true; sun.shadow.mapSize.set(MOBILE ? 1024 : 2048, MOBILE ? 1024 : 2048);
Object.assign(sun.shadow.camera, { left: -105, right: 105, top: 105, bottom: -105, near: 1, far: 2400 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.5;
sun.target.position.set(0, 0, -60);
scene.add(sun, sun.target, new THREE.HemisphereLight(0x6a7f9a, 0x3a2e24, SIL ? 0.08 : 0.7));

// ---- 素材 ----
const tl = new THREE.TextureLoader();
function pbr(name, rep, color = 0xffffff) {
  const set = (t, srgb) => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); t.anisotropy = 4; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
  return { map: set(tl.load(`textures/${name}_Diffuse.jpg`), true), roughnessMap: set(tl.load(`textures/${name}_Rough.jpg`)), normalMap: set(tl.load(`textures/${name}_nor_gl.jpg`)), color };
}
const armorMat = new THREE.MeshStandardMaterial({ ...pbr('bitumen', 2, 0x6a6e70), metalness: 0.85, roughness: 1, normalScale: new THREE.Vector2(1.4, 1.4) });
const armorMat2 = new THREE.MeshStandardMaterial({ ...pbr('rock_wall_08', 3, 0x5a5d5e), metalness: 0.75, roughness: 1, normalScale: new THREE.Vector2(1.2, 1.2) });
const darkMetal = new THREE.MeshStandardMaterial({ color: 0x15171a, metalness: 0.9, roughness: 0.45 });
const pistonMat = new THREE.MeshStandardMaterial({ color: 0xa8aaa8, metalness: 1, roughness: 0.22 });
const hazardTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'); g.fillStyle = '#2a2a28'; g.fillRect(0, 0, 128, 128); g.fillStyle = '#b8902c'; for (let i = -2; i < 6; i++) { g.beginPath(); g.moveTo(i * 32, 128); g.lineTo(i * 32 + 16, 128); g.lineTo(i * 32 + 144, 0); g.lineTo(i * 32 + 128, 0); g.fill(); } const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t; })();
const hazardMat = new THREE.MeshStandardMaterial({ map: hazardTex, metalness: 0.6, roughness: 0.6 });
const coreMat = new THREE.MeshStandardMaterial({ color: 0x220800, emissive: 0xff5a10, emissiveIntensity: 2 });
const redGlow = new THREE.MeshStandardMaterial({ color: 0x300000, emissive: 0xff2a1a, emissiveIntensity: 8 });
const brokenMat = new THREE.MeshStandardMaterial({ color: 0x0c0c0c, metalness: 0.6, roughness: 0.9, emissive: 0x401000, emissiveIntensity: 0.6 });
const amberMat = new THREE.MeshStandardMaterial({ color: 0x221400, emissive: 0xffa030, emissiveIntensity: 5 });

// ---- 地面 ----
const gh = (x, z) => { const k = clamp((Math.hypot(x, z) - 170) / 120, 0, 1); return (Math.sin(x * 0.011) * Math.cos(z * 0.013) * 5 + Math.sin(x * 0.05 + z * 0.03) * 1.2) * k; };
{
  const g = new THREE.PlaneGeometry(2400, 2400, 150, 150); g.rotateX(-Math.PI / 2);
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), z = pos.getZ(i); pos.setY(i, gh(x, z)); }
  g.computeVertexNormals();
  const ground = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ ...pbr('aerial_mud_1', 700, 0x5d544d), roughness: 1, metalness: 0, normalScale: new THREE.Vector2(1.5, 1.5) }));
  ground.receiveShadow = true; scene.add(ground);
  // 岩（1ドローコール）
  let sd = 7; const rnd = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
  const rocks = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(1, 1), new THREE.MeshStandardMaterial({ ...pbr('rock_wall_08', 1, 0x5a524a), metalness: 0, roughness: 1 }), 70);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler();
  for (let i = 0; i < 70; i++) {
    const a = rnd() * Math.PI * 2, rr = 150 + rnd() * 140; let x = Math.cos(a) * rr, z = Math.sin(a) * rr;
    const s = 0.5 + rnd() ** 2 * 4;
    e.set(rnd() * 3, rnd() * 3, rnd() * 3); q.setFromEuler(e);
    m4.compose(new THREE.Vector3(x, gh(x, z) + s * 0.3, z), q, new THREE.Vector3(s, s * 0.6, s)); rocks.setMatrixAt(i, m4);
  }
  rocks.castShadow = rocks.receiveShadow = true; scene.add(rocks);
}

// ================= 巨大兵器 =================
const walker = new THREE.Group(); scene.add(walker); walker.scale.setScalar(1.3);
const hitMeshes = [];
let GLB = null;
if (!Q.has('oldwalker')) {
  const note = document.createElement('div'); note.style.cssText = 'position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#e8b94f;font:600 15px sans-serif;letter-spacing:.3em;z-index:50;background:#000c'; note.textContent = 'LOADING'; stage.appendChild(note);
  try {
    const L = new GLTFLoader(), OLDLEG = Q.has('oldleg') || Q.has('voxel'), names = ['torso', 'turret', 'core', ...(OLDLEG ? ['upper-leg', 'lower-leg'] : [])];
    const b64buf = s => { const bin = atob(s), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i); return u.buffer; };
    const res = await Promise.all(names.map(async n => L.parseAsync(b64buf((await import(`./models/garm-${n}.js`)).default), '')));
    GLB = {}; names.forEach((n, i) => { let m = null; res[i].scene.traverse(o => { if (o.isMesh && !m) m = o; }); m.updateWorldMatrix(true, false); const g = m.geometry.clone().applyMatrix4(m.matrixWorld); GLB[n] = { geometry: g, material: m.material }; });
    if (!Q.has('oldleg')) {   // Blender製の脚（garm-leg2）：全パーツを2つのジオメトリ(アトラス素材/発光)に結合
      const r = await L.parseAsync(b64buf((await import('./models/garm-leg2.js')).default), ''); r.scene.updateMatrixWorld(true);
      const by = { atlas: [], glow: [] }, ms = {};
      r.scene.traverse(o => { if (!o.isMesh) return; const g = o.geometry.clone(); g.applyMatrix4(o.matrixWorld); g.deleteAttribute('uv1'); const k = o.material.name === 'glow' ? 'glow' : 'atlas'; by[k].push(g); ms[k] = ms[k] || o.material; });
      GLB.leg2 = { atlas: mergeGeometries(by.atlas), glow: by.glow.length ? mergeGeometries(by.glow) : null, matA: ms.atlas, matG: ms.glow };
    }
  } catch (e) { console.warn('GLB load failed; using fallback walker', e); GLB = null; }
  note.remove();
}
const legThigh = [], legShinG = [], legs = [], legKnee = [], legFoot = [], hatches = [];
const hull = new THREE.Group(), turretG = new THREE.Group(), gfrm = new THREE.Group(); walker.add(gfrm);
let coreMesh, coreLight, turretEye, HULL_Y = 58, SHUTTER_X0 = 4, SHUTTER_X1 = 14;
const KNEE_L = new THREE.Vector3(9, 33, 0), FOOT_L = new THREE.Vector3(2.4, 0, 0);
const parts = {};
function cyl(r1, r2, len, mat, seg = 16) { const g = new THREE.CylinderGeometry(r1, r2, len, seg); g.translate(0, len / 2, 0); return new THREE.Mesh(g, mat); }
function bevelBox(w, h, d, b, mat) { const s = new THREE.Shape(); const x = w / 2, y = h / 2; s.moveTo(-x, -y); s.lineTo(x, -y); s.lineTo(x, y); s.lineTo(-x, y); s.closePath(); const g = new THREE.ExtrudeGeometry(s, { depth: d - b * 2, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 2 }); g.translate(0, 0, -(d - b * 2) / 2); return new THREE.Mesh(g, mat); }
function addTo(parent, m, part) { m.castShadow = true; m.receiveShadow = true; parent.add(m); m.userData.part = part; m.userData.mat0 = m.material; hitMeshes.push(m); return m; }

// ---- ガルム：Muse案の画像を手作りの形に貼る ----
const gt = (n, srgb = true) => { const t = tl.load(`textures/garm/${n}.jpg`); t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
const gNormal = armorMat.normalMap;
function gm(n, o = {}) {
  const m = new THREE.MeshStandardMaterial({ map: o.tex || gt(n), color: o.color ?? 0xcfcfcf, metalness: o.metal ?? 0.75, roughness: o.rough ?? 0.7, normalMap: gNormal, normalScale: new THREE.Vector2(0.5, 0.5) });
  if (o.emi) { m.emissiveMap = gt(n + '_e'); m.emissive = new THREE.Color(0xffffff); m.emissiveIntensity = o.emi; }
  return m;
}
// 三角形ごとに投影面を選んでUV・マテリアルグループを作る
function projGeo(geo, keyFn, uvFn, nKeys, multi = true) {
  const g = geo.index ? geo.toNonIndexed() : geo; const pos = g.attributes.position, nor = g.attributes.normal, nt = pos.count / 3;
  const A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3(), N = new THREE.Vector3();
  const buckets = Array.from({ length: nKeys }, () => []);
  for (let i = 0; i < nt; i++) { A.fromBufferAttribute(pos, i * 3); B.fromBufferAttribute(pos, i * 3 + 1); C.fromBufferAttribute(pos, i * 3 + 2); N.subVectors(B, A).cross(C.clone().sub(A)).normalize(); buckets[keyFn(N)].push(i); }
  const P = [], Nn = [], U = [], groups = []; let start = 0;
  buckets.forEach((arr, k) => { for (const t of arr) for (let v = 0; v < 3; v++) { const j = t * 3 + v; P.push(pos.getX(j), pos.getY(j), pos.getZ(j)); Nn.push(nor.getX(j), nor.getY(j), nor.getZ(j)); const uv = uvFn(k, pos.getX(j), pos.getY(j), pos.getZ(j)); U.push(uv[0], uv[1]); } if (multi && arr.length) groups.push({ start, count: arr.length * 3, materialIndex: k }); start += arr.length * 3; });
  const o = new THREE.BufferGeometry(); o.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); o.setAttribute('normal', new THREE.Float32BufferAttribute(Nn, 3)); o.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2));
  if (multi) groups.forEach(gr => o.addGroup(gr.start, gr.count, gr.materialIndex));
  return o;
}
const HX = 48, HZ = 31, HY0 = -6, HT = 16;
// ---- Muse製の3Dモデル（TRELLIS）でガルムを組み立てる ----
function buildGarmGLB() {
  const SKIN = (g, o, nm) => { const m = new THREE.Mesh(g, o); m.userData.vname = nm; m.castShadow = true; m.receiveShadow = true; m.userData.mat0 = m.material; return m; };
  const tune = (mat, e = 0) => { const m = mat.clone(); m.metalness = 0.55; m.roughness = 0.72; m.envMapIntensity = 1.1; if (m.emissiveMap) { m.emissive = new THREE.Color(0xffffff); m.emissiveIntensity = e; } return m; };
  const PROXY = (geo, part, parent, x, y, z) => { const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ visible: false })); m.position.set(x, y, z); m.visible = false; parent.add(m); m.userData.part = part; m.userData.mat0 = m.material; hitMeshes.push(m); return m; };
  const mats = { torso: tune(GLB.torso.material, 2), turret: tune(GLB.turret.material, 3), core: tune(GLB.core.material, 2), up: GLB['upper-leg'] && tune(GLB['upper-leg'].material, 1.5), low: GLB['lower-leg'] && tune(GLB['lower-leg'].material, 1.5) };
  // 設計空間は「前が +z」。ゲームでは前が -z なので、半回転させて載せる
  const D = gfrm; D.rotation.y = Math.PI;
  // ---- 寸法（4面図v14のシルエット比から） ----
  const SU = 35, SL = 38, THIGH = 0.68 * SU, SHIN = 0.84 * SL, PHI1 = 0.38, PHI2 = 0.2;
  const HIP_H = THIGH * Math.cos(PHI1) + SHIN * Math.cos(PHI2);
  const HX = 11.5, HZ = 14, TW = 30, TH = 13, TL = 46;
  HULL_Y = HIP_H + 3 + TH / 2;
  // ---- 脚 ----
  const legDefs = [[-1, -1], [1, -1], [-1, 1], [1, 1]];          // ゲーム座標の(x,z)。設計空間では符号が反転する
  legDefs.forEach(([gx, gz], i) => {
    const dx = -gx, dz = -gz, front = dz > 0;
    const leg = new THREE.Group(); leg.position.set(dx * HX, 0, dz * HZ); leg.rotation.y = front ? -Math.PI / 2 : Math.PI / 2; D.add(leg); legs.push(leg);
    if (GLB.leg2) {   // Blender製の脚（剛体）。モデル高さ105（股関節）→ゲームの股関節高さ HIP_H に合わせ、股関節まわりで少し外へ開き前へ傾ける
      const L2 = GLB.leg2, s2 = HIP_H / 105;
      const pv = new THREE.Group(); pv.position.y = HIP_H + 0.5; pv.rotation.x = (front ? 1 : -1) * Math.sign(dx) * 0.1; pv.rotation.z = 0.09; leg.add(pv);
      const mA = L2.matA.clone(); mA.envMapIntensity = 1.1; const lm = SKIN(L2.atlas, mA, 'leg2'); lm.scale.setScalar(s2); lm.rotation.y = Math.PI; lm.position.y = -HIP_H; pv.add(lm);
      if (L2.glow) { const gm2 = SKIN(L2.glow, L2.matG.clone(), 'leg2g'); gm2.castShadow = false; gm2.scale.setScalar(s2); gm2.rotation.y = Math.PI; gm2.position.y = -HIP_H; pv.add(gm2); }
      const k = new THREE.Object3D(); k.position.set(0, (56 - 105) * s2, 0); pv.add(k); legKnee.push(k);
      const f = new THREE.Object3D(); f.position.set(-3.5 * s2, (3 - 105) * s2, 0); pv.add(f); legFoot.push(f);
      PROXY(new THREE.BoxGeometry(11, 28, 12), 'leg' + i, pv, 0, (80 - 105) * s2, 0);
      PROXY(new THREE.BoxGeometry(8, 24, 9), 'leg' + i, pv, -2.5 * s2, (31 - 105) * s2, 0);
      return;
    }
    const hipG = new THREE.Group(); hipG.position.y = HIP_H; hipG.rotation.x = (front ? 1 : -1) * Math.sign(dx) * 0.1; leg.add(hipG);
    const thighP = new THREE.Group(); thighP.rotation.z = PHI1; hipG.add(thighP);
    const up = SKIN(GLB['upper-leg'].geometry, mats.up, 'upper-leg'); up.scale.setScalar(SU); up.rotation.y = Math.PI / 2; up.position.y = -0.34 * SU; thighP.add(up);
    const kneeG = new THREE.Group(); kneeG.position.y = -THIGH; kneeG.rotation.z = -(PHI1 + PHI2); thighP.add(kneeG); legThigh.push(thighP); legShinG.push(kneeG);
    const lo = SKIN(GLB['lower-leg'].geometry, mats.low, 'lower-leg'); lo.scale.setScalar(SL); lo.rotation.y = Math.PI / 2; lo.position.y = -0.34 * SL; kneeG.add(lo);
    const foot = new THREE.Object3D(); foot.position.y = -SHIN; kneeG.add(foot); legKnee.push(kneeG); legFoot.push(foot);
    PROXY(new THREE.BoxGeometry(13.6, THIGH + 5, 9.2), 'leg' + i, thighP, 0, -THIGH / 2, 0);
    PROXY(new THREE.BoxGeometry(11.4, SHIN + 3, 10.6), 'leg' + i, kneeG, 0, -SHIN / 2 + 1, 0);
  });
  // ---- 胴体 ----
  hull.position.y = HULL_Y; D.add(hull);
  const tor = SKIN(GLB.torso.geometry, mats.torso, 'torso'); tor.scale.set(TW / 0.478, TH / 0.288, TL); hull.add(tor);
  PROXY(new THREE.BoxGeometry(TW, TH + 1, TL), 'hull', hull, 0, 0, 0);
  // ---- 砲塔・主砲 ----
  const TS = 18; turretG.position.set(0, TH / 2 + 0.43 * TS - 0.4, 0); hull.add(turretG);
  const tur = SKIN(GLB.turret.geometry, mats.turret, 'turret'); tur.scale.setScalar(TS); turretG.add(tur);
  const barrelG = new THREE.Group(); barrelG.position.set(0, 1.3, 8.6); turretG.add(barrelG); turretG.userData.barrel = barrelG;
  const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 22, 18).rotateX(Math.PI / 2), pistonMat); bar.position.z = 12; bar.castShadow = true; barrelG.add(bar);
  const col = new THREE.Mesh(new THREE.CylinderGeometry(1.9, 1.9, 6, 20).rotateX(Math.PI / 2), darkMetal); col.position.z = 3; col.castShadow = true; barrelG.add(col);
  const brake = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2.6, 3.2), darkMetal); brake.position.z = 23; brake.castShadow = true; barrelG.add(brake);
  PROXY(new THREE.BoxGeometry(17, 13, 17), 'turret', turretG, 0, 0, 0);
  PROXY(new THREE.CylinderGeometry(1.8, 1.8, 24, 8).rotateX(Math.PI / 2), 'turret', barrelG, 0, 0, 12);
  turretEye = new THREE.Mesh(new THREE.SphereGeometry(0.9, 12, 8), redGlow.clone()); turretEye.position.set(4.5, 7.3, -3); turretG.add(turretEye);
  // ---- 動力部：球体＋開閉するシャッター板 ----
  const CS = 15.4, coreY = -TH / 2 - 0.5 * CS + 0.6;
  coreMesh = SKIN(GLB.core.geometry, mats.core, 'core'); coreMesh.scale.setScalar(CS); coreMesh.position.y = coreY; hull.add(coreMesh);
  PROXY(new THREE.SphereGeometry(9.5, 20, 14), 'core', hull, 0, coreY - 1.1, 0);
  coreLight = new THREE.PointLight(0xff7a2a, 0, 90, 2); coreLight.position.set(0, coreY - 1.1, 0); hull.add(coreLight);
  const plateM = gm('plate', { metal: 0.8 }); plateM.color.set(0x9a9a9a);
  for (const sgn of [-1, 1]) { const h = new THREE.Mesh(new THREE.BoxGeometry(5, 16, 11), plateM); h.castShadow = true; h.receiveShadow = true; h.userData.sx = sgn; h.userData.y = coreY - 1.1; h.position.set(sgn * 8.6, coreY - 1.1, 0); hull.add(h); hatches.push(h); }
  SHUTTER_X0 = 8.6; SHUTTER_X1 = 16.5;
}
if (GLB) buildGarmGLB();
if (GLB && Q.has('voxel')) {   // ガルムをボクセル描画に置き換え（試験）
  const vv = Q.get('voxel'); if (vv === 'c' || vv === 'a') { setVariant('-c'); VX.smooth = 0.0; VX.bands = 3; }
  const VP = {}; for (const n of ['torso', 'turret', 'core', 'upper-leg', 'lower-leg']) VP[n] = await loadVoxelPart(n, vv === 'a' && n.endsWith('leg') ? '-a' : undefined);
  const skins = []; walker.traverse(o => { if (o.isMesh && o.userData.vname) skins.push(o); });
  for (const sk of skins) if (VP[sk.userData.vname]) addVoxelProxy(sk, VP[sk.userData.vname]);
}
if (!GLB) {
const LS = 0.0857, LP = (px, py) => new THREE.Vector3((px - 65) * LS, 52 - (py - 55) * LS, 0);
const L_HIP = LP(65, 55), L_KNEE = LP(170, 275), L_ANK = LP(95, 540);
KNEE_L.copy(L_KNEE); FOOT_L.set((119 - 65) * LS, 0, 0);
const legM = { thigh: gm('leg_thigh'), shin: gm('leg_shin'), thighF: gm('leg_thigh_f'), shinF: gm('leg_shin_f'), foot: gm('leg_foot') };
const discM = n => [darkMetal, gm(n, { metal: 0.85 }), gm(n, { metal: 0.85 })];
const discMats = { hip: discM('disc_hip'), knee: discM('disc_knee'), ank: discM('disc_ankle') };
function makeLeg(idx, sx, sz, yaw) {
  const leg = new THREE.Group(); leg.position.set(sx, 0, sz); leg.rotation.y = yaw; walker.add(leg); legs.push(leg); { const k = new THREE.Object3D(); k.position.copy(KNEE_L); leg.add(k); legKnee.push(k); const f = new THREE.Object3D(); f.position.copy(FOOT_L); leg.add(f); legFoot.push(f); }
  const P = 'leg' + idx;
  const disc = (p, r, len, mats) => { const g = new THREE.CylinderGeometry(r, r, len, 28).rotateX(Math.PI / 2); const m = addTo(leg, new THREE.Mesh(g, mats), P); m.position.copy(p); return m; };
  const seg = (a, b, thick, depth, side, front) => {
    const d = a.clone().sub(b), len = d.length();
    const m = addTo(leg, new THREE.Mesh(new THREE.BoxGeometry(thick, len, depth), [front, front, darkMetal, darkMetal, side, side]), P);
    m.position.copy(a).add(b).multiplyScalar(0.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return m;
  };
  seg(L_HIP, L_KNEE, 7.2, 8, legM.thigh, legM.thighF);
  seg(L_KNEE, L_ANK, 6.9, 7.6, legM.shin, legM.shinF);
  disc(L_HIP, 5.1, 11.9, discMats.hip); disc(L_KNEE, 5.2, 12.3, discMats.knee); disc(L_ANK, 2.7, 7.4, discMats.ank);
  const foot = addTo(leg, new THREE.Mesh(new THREE.BoxGeometry(16, 6.6, 10), [darkMetal, darkMetal, darkMetal, darkMetal, legM.foot, legM.foot]), P); foot.position.set(FOOT_L.x, 3.3, 0);
}
makeLeg(0, -39, -23, Math.PI); makeLeg(1, 39, -23, 0); makeLeg(2, -39, 23, Math.PI); makeLeg(3, 39, 23, 0);

hull.position.y = 58; walker.add(hull);
turretG.position.set(0, 13, 0); turretG.scale.setScalar(1.2); turretG.rotation.y = 0.15; hull.add(turretG);
{
  // 胴体：面取りした板状。4方向の画像を投影
  const ch = 11, sh = new THREE.Shape();
  sh.moveTo(-HX + ch, -HZ); sh.lineTo(HX - ch, -HZ); sh.lineTo(HX, -HZ + ch); sh.lineTo(HX, HZ - ch); sh.lineTo(HX - ch, HZ); sh.lineTo(-HX + ch, HZ); sh.lineTo(-HX, HZ - ch); sh.lineTo(-HX, -HZ + ch); sh.closePath();
  const eg = new THREE.ExtrudeGeometry(sh, { depth: HT, bevelEnabled: false }); eg.rotateX(-Math.PI / 2); eg.translate(0, HY0, 0);
  const hg = projGeo(eg, n => Math.abs(n.y) > 0.7 ? (n.y > 0 ? 4 : 5) : (Math.abs(n.z) >= Math.abs(n.x) ? (n.z > 0 ? 0 : 1) : (n.x > 0 ? 2 : 3)), (k, x, y, z) => {
    const vy = clamp((y - HY0) / HT, 0, 1);
    switch (k) { case 0: return [(x + HX) / (2 * HX), vy]; case 1: return [(HX - x) / (2 * HX), vy]; case 2: return [(HZ - z) / (2 * HZ), vy]; case 3: return [(z + HZ) / (2 * HZ), vy];
      case 4: return [(x + HX) / (2 * HX), (HZ - z) / (2 * HZ)]; default: return [(x + HX) / (2 * HX), (z + HZ) / (2 * HZ)]; }
  }, 6);
  const hullMats = [gm('hull_side'), gm('hull_side2'), gm('hull_end'), gm('hull_end'), gm('hull_top'), gm('hull_bot')];
  addTo(hull, new THREE.Mesh(hg, hullMats), 'hull');
  const mount = addTo(hull, new THREE.Mesh(new THREE.CylinderGeometry(19, 20, 3, 36), armorMat2), 'hull'); mount.position.y = 11.5;
  // 砲塔
  const ring = addTo(turretG, new THREE.Mesh(new THREE.CylinderGeometry(15, 15, 5, 36), [gm('tur_ring'), darkMetal, darkMetal]), 'turret'); ring.position.y = 2.5; ring.material[0].map.wrapS = THREE.RepeatWrapping; ring.material[0].map.repeat.x = 2;
  const sideR = gm('tur_side', { emi: 3 }); sideR.map.wrapS = THREE.RepeatWrapping; sideR.map.repeat.x = -1; sideR.map.offset.x = 1;
  const tb = addTo(turretG, new THREE.Mesh(new THREE.BoxGeometry(34, 14, 32), [sideR, gm('tur_side', { emi: 3 }), armorMat, darkMetal, gm('tur_back', { emi: 3 }), gm('tur_front', { emi: 3 })]), 'turret'); tb.position.y = 12;
  const hatch = addTo(turretG, new THREE.Mesh(new THREE.CylinderGeometry(3.6, 4, 1.6, 20), armorMat2), 'turret'); hatch.position.set(0, 19.8, 6);
  const barrel = addTo(turretG, new THREE.Mesh(new THREE.CylinderGeometry(1.9, 1.9, 30, 20), [gm('tur_barrel', { metal: 0.9 }), darkMetal, darkMetal]), 'turret'); barrel.rotation.x = -Math.PI / 2; barrel.position.set(0, 12, -29);
  const base = addTo(turretG, new THREE.Mesh(new THREE.CylinderGeometry(3.3, 3.3, 7, 16), darkMetal), 'turret'); base.rotation.x = -Math.PI / 2; base.position.set(0, 12, -18);
  addTo(turretG, bevelBox(5, 5, 6, 0.5, darkMetal), 'turret').position.set(0, 12, -44);
  turretEye = addTo(turretG, new THREE.Mesh(new THREE.SphereGeometry(1.2, 14, 10), redGlow.clone()), 'turret'); turretEye.position.set(6, 20.2, -9);
  // 動力部：球体（4方向画像）＋開閉する装甲板
  const CR = 7;
  const cg = projGeo(new THREE.SphereGeometry(CR, 36, 24), n => Math.abs(n.z) >= Math.abs(n.x) ? (n.z > 0 ? 0 : 1) : (n.x > 0 ? 2 : 3), (k, x, y, z) => {
    const t = (y / CR + 1) / 2; let s, c, r;
    if (k === 0) { s = (x / CR + 1) / 2; c = 0; r = 0; } else if (k === 1) { s = (-x / CR + 1) / 2; c = 0; r = 1; } else if (k === 2) { s = (-z / CR + 1) / 2; c = 1; r = 0; } else { s = (z / CR + 1) / 2; c = 1; r = 1; }
    return [(c + clamp(s, 0, 1)) / 2, 0.5 * (1 - r) + 0.5 * t];
  }, 4, false);
  const coreM = new THREE.MeshStandardMaterial({ map: gt('core'), color: 0xd0d0d0, metalness: 0.65, roughness: 0.55, normalMap: gNormal, normalScale: new THREE.Vector2(0.4, 0.4), emissiveMap: gt('core_e'), emissive: new THREE.Color(0xffffff), emissiveIntensity: 2 });
  coreMesh = addTo(hull, new THREE.Mesh(cg, coreM), 'core'); coreMesh.position.y = -12.6;
  const neck = addTo(hull, new THREE.Mesh(new THREE.CylinderGeometry(3.4, 3.4, 3, 16), darkMetal), 'hull'); neck.position.y = -5.6;
  coreLight = new THREE.PointLight(0xff7a2a, 0, 90, 2); coreLight.position.set(0, -14, 0); hull.add(coreLight);
  const plateM = gm('plate', { metal: 0.8 });
  for (const sgn of [-1, 1]) { const h = new THREE.Mesh(new THREE.BoxGeometry(9, 26, 13), plateM); h.castShadow = true; h.receiveShadow = true; h.userData.sx = sgn; h.position.set(sgn * 8.5, -14, 0); hull.add(h); hatches.push(h); }
  SHUTTER_X0 = 8.5; SHUTTER_X1 = 16;
  for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + 0.3; const l = addTo(hull, new THREE.Mesh(new THREE.SphereGeometry(0.8, 8, 6), redGlow), 'hull'); l.position.set(Math.cos(a) * 42, 10.4, Math.sin(a) * 27); }
}
}
turretG.rotation.y = 0.15;
const WS = 0.55;
walker.scale.setScalar(WS);
const smokeTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'); const gr = g.createRadialGradient(32, 32, 2, 32, 32, 31); gr.addColorStop(0, 'rgba(255,255,255,.9)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();


// ================= 自機ロボット（仮造形・後ろ姿） =================
const robot = new THREE.Group(); scene.add(robot);
const rig = new THREE.Group(); rig.position.y = 1.7; robot.add(rig);
let muzzleObj; const robotLegs = []; let robotBody;
{
  const add = (geo, mat, x, y, z) => { const o = new THREE.Mesh(geo, mat); o.position.set(x, y - 1.7 / 1.25, z); o.castShadow = true; o.receiveShadow = true; rig.add(o); return o; };
  const bx = (w, h, d) => new THREE.BoxGeometry(w, h, d);
  for (const s of [-1, 1]) { const l = new THREE.Group(); l.position.set(s * 0.4, 0.95 - 1.7 / 1.25, 0); rig.add(l); robotLegs.push(l);
    const m1 = new THREE.Mesh(bx(0.42, 1.0, 0.5), armorMat2), m2 = new THREE.Mesh(bx(0.55, 0.22, 0.85), darkMetal); m1.position.y = -0.45; m2.position.set(0, -0.84, -0.1); m1.castShadow = m2.castShadow = true; l.add(m1, m2); }
  robotBody = new THREE.Group(); rig.add(robotBody);
  const addB = (geo, mat, x, y, z) => { const o = new THREE.Mesh(geo, mat); o.position.set(x, y - 1.7 / 1.25, z); o.castShadow = true; o.receiveShadow = true; robotBody.add(o); return o; };
  addB(bevelBox(1.4, 0.95, 0.9, 0.1, armorMat).geometry, armorMat, 0, 1.45, 0);
  addB(bx(1.0, 0.85, 0.5), armorMat2, 0, 1.5, 0.65);
  addB(new THREE.SphereGeometry(0.36, 14, 10), armorMat, 0, 2.08, 0);
  addB(bx(0.5, 0.1, 0.05), amberMat, 0, 2.08, 0.34);
  addB(new THREE.CylinderGeometry(0.025, 0.025, 1.1, 6), darkMetal, 0.35, 2.4, 0.72);
  addB(new THREE.SphereGeometry(0.06, 8, 6), redGlow, 0.35, 2.97, 0.72);
  addB(bx(0.3, 0.3, 0.8), armorMat2, 0.88, 1.55, -0.2);
  addB(bx(0.26, 0.32, 1.2), darkMetal, 0.88, 1.55, -1.05);
  const barrel = addB(new THREE.CylinderGeometry(0.06, 0.06, 0.9, 8), pistonMat, 0.88, 1.55, -1.95); barrel.rotation.x = Math.PI / 2;
  for (const s of [-1, 1]) addB(bx(0.18, 0.1, 0.3), amberMat, s * 0.5, 1.95, 0.1);
  muzzleObj = new THREE.Object3D(); muzzleObj.position.set(0.88, 1.55 - 1.7 / 1.25, -2.45); robotBody.add(muzzleObj);
  rig.scale.setScalar(1.25);
}
const robotLight = new THREE.PointLight(0xff9a5a, 26, 14, 2); robotLight.position.set(0, 3, 4); robot.add(robotLight);

// ================= エフェクト =================
const flashPool = Array.from({ length: 36 }, () => { const m = new THREE.SpriteMaterial({ map: smokeTex, color: 0xffa050, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false }); const s = new THREE.Sprite(m); s.visible = false; scene.add(s); return { s, t: 1, life: 0.2, size: 1, grow: 1 }; });
let flashIdx = 0;
function flash(pos, size, life, color = 0xffa050, grow = 2) { const f = flashPool[flashIdx++ % flashPool.length]; f.s.position.copy(pos); f.s.material.color.setHex(color); f.t = 0; f.life = life; f.size = size; f.grow = grow; f.s.visible = true; }
const dustPool = Array.from({ length: 24 }, () => { const m = new THREE.SpriteMaterial({ map: smokeTex, color: 0xa08868, transparent: true, depthWrite: false, opacity: 0.4 }); const s = new THREE.Sprite(m); s.visible = false; scene.add(s); return { s, t: 1, life: 1, size: 1, vy: 0 }; });
let dustIdx = 0;
function dust(pos, size, life = 1.1) { const d = dustPool[dustIdx++ % dustPool.length]; d.s.position.copy(pos); d.t = 0; d.life = life; d.size = size; d.vy = size * 0.25; d.s.visible = true; }
const tracers = Array.from({ length: 18 }, () => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 1), new THREE.MeshBasicMaterial({ color: 0xffb050, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false })); mesh.visible = false; scene.add(mesh); return { mesh, t: 1, life: 0.1, from: new THREE.Vector3(), to: new THREE.Vector3() }; });
let trIdx = 0;
function tracer(from, to, life = 0.1, color = 0xffb050) { const t = tracers[trIdx++ % tracers.length]; t.from.copy(from); t.to.copy(to); t.t = 0; t.life = life; t.mesh.material.color.setHex(color); t.mesh.visible = true; }
const discGeo = new THREE.CircleGeometry(1, 40).rotateX(-Math.PI / 2), ringGeo = new THREE.RingGeometry(0.93, 1, 48).rotateX(-Math.PI / 2);
const bombFx = Array.from({ length: 4 }, () => {
  const g = new THREE.Group();
  const d = new THREE.Mesh(discGeo, new THREE.MeshBasicMaterial({ color: 0xff2a10, transparent: true, opacity: 0.25, depthWrite: false, fog: false }));
  const r = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0xff5a30, transparent: true, opacity: 0.95, depthWrite: false, fog: false }));
  const b = new THREE.Mesh(new THREE.SphereGeometry(0.5, 10, 8), redGlow); const tr = cyl(0.12, 0.12, 6, new THREE.MeshBasicMaterial({ color: 0xff8040, transparent: true, opacity: 0.6, fog: false }), 6); tr.position.y = 0.4;
  b.add(tr); g.add(d, r); scene.add(g, b); g.visible = false; b.visible = false;
  return { g, d, r, b, c: new THREE.Vector3() };
});
const laserBeam = new THREE.Mesh(new THREE.BoxGeometry(0.7, 24, 0.7), new THREE.MeshBasicMaterial({ color: 0xffd8b0, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
const laserHalo = new THREE.Mesh(new THREE.BoxGeometry(2.4, 24, 2.4), new THREE.MeshBasicMaterial({ color: 0xff3010, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
laserBeam.visible = laserHalo.visible = false; scene.add(laserBeam, laserHalo);
let laserArc = null; const arcMat = new THREE.MeshBasicMaterial({ color: 0xff3a1a, transparent: true, opacity: 0.45, depthWrite: false, side: THREE.DoubleSide, fog: false });
const boomLight = new THREE.PointLight(0xff8a3a, 0, 60, 2); scene.add(boomLight);
let boomT = 0;
// ================= 煙・爆発・衝撃波 =================
const FXDEMO = Q.has('fxdemo'); if (FXDEMO) { const st = document.createElement('style'); st.textContent = '#ovTitle{display:none!important}'; document.head.appendChild(st); }
const smokeNoiseTex = (() => {
  const N = 128, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d'), img = g.createImageData(N, N);
  const G = 9, lat = Array.from({ length: (G + 1) * (G + 1) }, () => Math.random());
  const vn = (x, y) => { const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, sm = t => t * t * (3 - 2 * t), L = (i, j) => lat[((j % (G + 1) + G + 1) % (G + 1)) * (G + 1) + ((i % (G + 1) + G + 1) % (G + 1))];
    const a = L(xi, yi), b = L(xi + 1, yi), c2 = L(xi, yi + 1), d = L(xi + 1, yi + 1), u = sm(xf), v = sm(yf); return a + (b - a) * u + (c2 - a) * v + (a - b - c2 + d) * u * v; };
  const fbm = (x, y) => { let s = 0, a = 0.5, f = 1; for (let o = 0; o < 4; o++) { s += a * vn(x * f, y * f); f *= 2; a *= 0.5; } return s; };
  const H = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const u = x / N, v = y / N, dx = u - 0.5, dy = v - 0.5, r = Math.hypot(dx, dy) * 2;
    const wx = fbm(u * 3 + 5, v * 3) * 0.6, wy = fbm(u * 3, v * 3 + 9) * 0.6;
    const n = fbm(u * 3.2 + wx, v * 3.2 + wy), fall = Math.max(0, 1 - Math.pow(r, 1.6));
    H[y * N + x] = Math.max(0, (n - 0.28) * 2.1) * fall;
  }
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const i = y * N + x, h = H[i], hx = H[y * N + Math.min(N - 1, x + 2)] - H[y * N + Math.max(0, x - 2)], hy = H[Math.min(N - 1, y + 2) * N + x] - H[Math.max(0, y - 2) * N + x];
    const sh = clamp(0.62 - (hx * -0.9 + hy * -1.2) * 1.8, 0.25, 1) * (0.7 + 0.3 * Math.min(1, h * 1.5));   // 左上から光が当たる陰影
    const a = clamp(h * 1.25, 0, 1), o = i * 4; img.data[o] = img.data[o + 1] = img.data[o + 2] = sh * 255; img.data[o + 3] = a * 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
})();
const NSM = 560;
const smA = { pos: new Float32Array(NSM * 3), size: new Float32Array(NSM), alpha: new Float32Array(NSM), rot: new Float32Array(NSM), col: new Float32Array(NSM * 3) };
const smGeo = new THREE.BufferGeometry();
smGeo.setAttribute('position', new THREE.BufferAttribute(smA.pos, 3)); smGeo.setAttribute('aSize', new THREE.BufferAttribute(smA.size, 1)); smGeo.setAttribute('aAlpha', new THREE.BufferAttribute(smA.alpha, 1));
smGeo.setAttribute('aRot', new THREE.BufferAttribute(smA.rot, 1)); smGeo.setAttribute('aCol', new THREE.BufferAttribute(smA.col, 3));
const smMat = new THREE.ShaderMaterial({
  uniforms: { uMap: { value: smokeNoiseTex }, uScale: { value: 500 } }, transparent: true, depthWrite: false, depthTest: true,
  vertexShader: 'attribute float aSize; attribute float aAlpha; attribute float aRot; attribute vec3 aCol; uniform float uScale; varying float vA; varying float vR; varying vec3 vC;\nvoid main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv; gl_PointSize = clamp(aSize * uScale / max(0.1, -mv.z), 0.0, 700.0); vA = aAlpha; vR = aRot; vC = aCol; }',
  fragmentShader: 'uniform sampler2D uMap; varying float vA; varying float vR; varying vec3 vC;\nvoid main(){ vec2 p = gl_PointCoord - 0.5; float c = cos(vR), s = sin(vR); p = vec2(c * p.x - s * p.y, s * p.x + c * p.y) + 0.5; vec4 t = texture2D(uMap, p); float a = t.a * vA; if (a < 0.004) discard; gl_FragColor = vec4(vC * (0.35 + 1.0 * t.r), a); }',
});
const smPts = new THREE.Points(smGeo, smMat); smPts.frustumCulled = false; smPts.renderOrder = 5; scene.add(smPts);
const sm = Array.from({ length: NSM }, () => ({ t: 1, life: 1, p: new THREE.Vector3(), v: new THREE.Vector3(), s0: 1, s1: 2, a: 0.5, rot: 0, vr: 0, c0: [1, 1, 1], c1: [1, 1, 1], drag: 1, buoy: 0 }));
let smIdx = 0;
function puff(p, vx, vy, vz, s0, s1, life, a, c0, c1, drag = 1, buoy = 0) {
  const o = sm[smIdx++ % NSM]; o.t = 0; o.life = life; o.p.copy(p); o.v.set(vx, vy, vz); o.s0 = s0; o.s1 = s1; o.a = a; o.rot = Math.random() * 6.28; o.vr = (Math.random() - 0.5) * 0.8; o.c0 = c0; o.c1 = c1; o.drag = drag; o.buoy = buoy;
}
function smokeUpdate(dt) {
  smMat.uniforms.uScale.value = (renderer.domElement.height || H) * 0.5 / Math.tan(THREE.MathUtils.degToRad(cam.fov / 2));
  for (let i = 0; i < NSM; i++) {
    const o = sm[i];
    if (o.t >= 1) { smA.alpha[i] = 0; continue; }
    o.t += dt / o.life; const u = Math.min(o.t, 1);
    o.v.multiplyScalar(Math.exp(-o.drag * dt)); o.v.y += o.buoy * dt; o.p.addScaledVector(o.v, dt); o.rot += o.vr * dt;
    const fi = Math.min(1, u / 0.06), fo = Math.pow(1 - u, 1.35), k = Math.min(1, u * 3);
    smA.pos[i * 3] = o.p.x; smA.pos[i * 3 + 1] = o.p.y; smA.pos[i * 3 + 2] = o.p.z;
    smA.size[i] = lerp(o.s0, o.s1, Math.sqrt(u)); smA.alpha[i] = o.a * fi * fo; smA.rot[i] = o.rot;
    smA.col[i * 3] = lerp(o.c0[0], o.c1[0], k); smA.col[i * 3 + 1] = lerp(o.c0[1], o.c1[1], k); smA.col[i * 3 + 2] = lerp(o.c0[2], o.c1[2], k);
  }
  smGeo.attributes.position.needsUpdate = smGeo.attributes.aSize.needsUpdate = smGeo.attributes.aAlpha.needsUpdate = smGeo.attributes.aRot.needsUpdate = smGeo.attributes.aCol.needsUpdate = true;
}
const SMOKE_DARK = [0.035, 0.03, 0.027], SMOKE_GREY = [0.13, 0.115, 0.1], FIRE = [1.0, 0.42, 0.12], DUSTC = [0.3, 0.23, 0.16], WHITE = [0.95, 0.95, 0.97];
const _sp = new THREE.Vector3();
function explosionSmoke(pos, size = 5) {
  const ground = pos.y < 4;
  const n = Math.round(7 + size * 1.1);
  for (let i = 0; i < n; i++) {                                    // 黒煙：炎色から始まって黒く、立ちのぼる
    const a = Math.random() * 6.283, sp = (1 + Math.random() * size * 0.28), up = 2 + Math.random() * size * 0.32;
    _sp.set(pos.x + (Math.random() - 0.5) * size * 0.4, pos.y + Math.random() * size * 0.2, pos.z + (Math.random() - 0.5) * size * 0.4);
    puff(_sp, Math.cos(a) * sp, up, Math.sin(a) * sp, size * 0.5, size * (2.0 + Math.random() * 1.2), 2.8 + Math.random() * 2.4 + size * 0.05, 0.95, FIRE, i % 3 ? SMOKE_DARK : SMOKE_GREY, 0.9, 1.2);
  }
  for (let i = 0; i < Math.round(3 + size * 0.3); i++) {          // 灰色の遅い煙（尾を引く）
    _sp.set(pos.x + (Math.random() - 0.5) * size, pos.y + Math.random() * size * 0.5, pos.z + (Math.random() - 0.5) * size);
    puff(_sp, (Math.random() - 0.5) * 2, 1 + Math.random() * 2, (Math.random() - 0.5) * 2, size * 0.5, size * 2.2, 4 + Math.random() * 3, 0.5, SMOKE_GREY, [0.32, 0.3, 0.28], 0.5, 0.6);
  }
  if (ground) for (let i = 0; i < 7; i++) {                         // 地面の土煙が輪になって広がる
    const a = i / 7 * 6.283 + Math.random() * 0.5; _sp.set(pos.x, 0.8, pos.z);
    puff(_sp, Math.cos(a) * size * 1.4, 0.6, Math.sin(a) * size * 1.4, size * 0.5, size * 1.8, 1.8 + Math.random(), 0.5, DUSTC, [0.22, 0.18, 0.14], 1.6, 0.3);
  }
  if (size >= 5) for (let i = 0; i < 8 + size * 0.8; i++) spark(pos, (Math.random() - 0.5) * size * 2.4, 3 + Math.random() * size * 0.9, (Math.random() - 0.5) * size * 2.4, 0.5 + Math.random() * 0.5, [1, 0.6, 0.22]);
}
// 衝撃波リング
const shocks = Array.from({ length: 4 }, () => { const m = new THREE.Mesh(new THREE.RingGeometry(0.8, 1, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffd8a0, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, fog: false })); m.visible = false; scene.add(m); return { m, t: 1, size: 1 }; });
let shIdx = 0;
function shockwave(pos, size) { const s = shocks[shIdx++ % shocks.length]; s.m.position.set(pos.x, 0.3, pos.z); s.t = 0; s.size = size * 3.2; s.m.visible = true; }
function shocksUpdate(dt) { for (const s of shocks) if (s.m.visible) { s.t += dt / 0.55; if (s.t >= 1) { s.m.visible = false; continue; } const e = 1 - Math.pow(1 - s.t, 3); s.m.scale.setScalar(Math.max(0.01, s.size * e)); s.m.material.opacity = 0.55 * (1 - s.t); } }
// 壊れた部位から出続ける煙
const smokers = [];
function smokersUpdate(dt) {
  for (const k of smokers) {
    k.acc += dt * k.rate; while (k.acc >= 1) { k.acc -= 1; k.fn(_sp);
      puff(_sp, (Math.random() - 0.5) * 1.5, 3 + Math.random() * 3, (Math.random() - 0.5) * 1.5, k.size * 0.5, k.size * 2.4, 2.8 + Math.random() * 1.6, 0.7, k.fire && Math.random() < 0.35 ? FIRE : SMOKE_GREY, SMOKE_DARK, 0.5, 1.4); }
  }
}
function explosion(pos, size = 5, quiet = false) {
  if (!quiet) sfx('boom');
  for (let i = 0; i < 4; i++) flash(pos.clone().add(new THREE.Vector3((Math.random() - 0.5) * size * 0.6, Math.random() * size * 0.5, (Math.random() - 0.5) * size * 0.6)), size * (0.8 + Math.random() * 0.8), 0.5 + Math.random() * 0.3, i % 2 ? 0xff8a30 : 0xffd090, 2.2);
  explosionSmoke(pos, size); if (size >= 6 && pos.y < 6) shockwave(pos, size);
  boomLight.position.copy(pos).add(new THREE.Vector3(0, 3, 0)); boomLight.intensity = 900; boomT = 0.35;
  if (!quiet) { const d = Math.hypot(pos.x - RP.x, pos.z - RP.z); S.shake = Math.max(S.shake, clamp(size * 0.07 * (1.1 - d / 160), 0, 1.3)); }
}
// ミサイル
const missileGeo = new THREE.CylinderGeometry(0.28, 0.28, 2.6, 8).rotateX(Math.PI / 2);
const missiles = Array.from({ length: 6 }, () => {
  const g = new THREE.Group(); const body = new THREE.Mesh(missileGeo, new THREE.MeshStandardMaterial({ color: 0x8a8a84, metalness: 0.8, roughness: 0.4, emissive: 0x401000, emissiveIntensity: 0.6 }));
  const nose = new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.8, 8).rotateX(Math.PI / 2), redGlow); nose.position.z = 1.6;
  const fl = new THREE.Sprite(new THREE.SpriteMaterial({ map: smokeTex, color: 0xffa040, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false })); fl.scale.setScalar(5); fl.position.z = -1.6;
  g.add(body, nose, fl); g.visible = false; scene.add(g);
  return { g, pos: new THREE.Vector3(), vel: new THREE.Vector3(), hp: 0, alive: false, age: 0 };
});

// ================= ゲーム状態 =================
const R = 85;                    // 周回半径
const V_ORBIT = 4.2;             // 周回速度 m/s
const DASH_V = 17;               // ローリング時の加速
const ROLL_DUR = 0.34;
const PART_MAX = { leg0: 420, leg1: 420, leg2: 420, leg3: 420, turret: 500, core: 3600 };
const WEAPON = { ar: { dmg: 6, rate: 12, mag: 60, reload: 1.0, spread: 0.004, core: 0.2 }, sn: { dmg: 70, reload: 0.5, spread: 0.0003, core: 2.6, others: 1.2 } };
const AIM_OFF = 120;   // タッチ時、照準を指の上にずらす量（720基準のpx）
const S = {}; let E;
const RP = new THREE.Vector3();       // ロボットの位置
const angDiff = (a, b) => Math.atan2(Math.sin(a - b), Math.cos(a - b));
const orbitPos = (th, out = new THREE.Vector3()) => out.set(E.pos.x + Math.sin(th) * R, 0, E.pos.z + Math.cos(th) * R);
function reset() {
  Object.assign(S, {
    phase: 'title', t: 0, theta: 0, thetaC: 0, dir: 1, rollT: -1, rollDir: 1, rollCd: 0, inv: 0, gait: 0, dustT: 0,
    hp: 100, units: 3, respawn: 0, alive: true, ammo: 60, reloadT: 0, fireAcc: 0, weapon: 'ar', snT: 0, kick: 0, scopeFlash: 0,
    aim: { on: false, x: 0, y: 0 }, cd: { air: 6, rail: 10 }, shake: 0, hurtFlash: 0, endT: 0, result: null,
    hit: { kind: '', t: 0 }, stats: { shots: 0, hits: 0, rolls: 0, missilesDown: 0, missileHits: 0, missileDodged: 0, by: {} }
  });
  E = { pos: new THREE.Vector3(35, 0, 0), walk: 0, step: 0, lift: [0, 0, 0, 0], state: 'idle', t: -1.2, seq: 0, vol: 0, circles: [], laser: { dir: 1, phi: 0, phi0: 0, phi1: 0, hit: false }, missilesLeft: 0, spawnT: 0, exposed: false, exposeDur: 3, open: 0, dead: false, deadT: 0, bombDone: false, sink: 0, turretYaw: 0 };
  for (const k in PART_MAX) parts[k] = { hp: PART_MAX[k], max: PART_MAX[k], broken: false };
  turretG.traverse(o => { if (o.userData && o.userData.part === 'turret' && !hitMeshes.includes(o)) hitMeshes.push(o); });
  walker.traverse(o => { if (o.userData.voxel) o.userData.voxel.uDark.value = 1; if (o.isMesh && o.userData.mat0) o.material = o.userData.mat0; });
  smokers.length = 0; for (const o of sm) o.t = 1;
  turretG.visible = true; if (turretEye) turretEye.visible = true; if (turretG.userData.barrel) turretG.userData.barrel.rotation.x = 0; turretG.traverse(o => { if (o.isMesh && o.userData.orig) o.material = o.userData.orig; }); walker.rotation.z = 0; legs.forEach(l => { l.position.y = 0; });
  coreMesh.material.emissiveIntensity = 2;
  robot.visible = true; rig.rotation.z = 0;
  laserBeam.visible = laserHalo.visible = false; if (laserArc) { scene.remove(laserArc); laserArc.geometry.dispose(); laserArc = null; }
  for (const b of bombFx) { b.g.visible = false; b.b.visible = false; }
  for (const m of missiles) { m.alive = false; m.g.visible = false; }
  walkerUpdate(0.001, true);
}

// ---- ローリング ----
const LOCK_ROLL_AIM = !/[?&]freeroll/.test(location.search);
function roll(dir) {
  if (S.phase !== 'play' || !S.alive || S.rollT >= 0 || S.rollCd > 0 || S.respawn > 0) return false;
  if (LOCK_ROLL_AIM && S.aim.on) { S.lockFlash = 0.25; sfx('empty'); return false; }   // 照準中は回避できない（撃ち続けるか、離して避けるか）
  S.dir = dir; S.rollDir = dir; S.rollT = 0; S.stats.rolls++; return true;
}

// ---- 入力：ポインタ ----
const G_ = { pid: null };
const SWIPE_PX = 40, SWIPE_MS = 200, HOLD_MS = 120, HOLD_MOVE = 10;
function localXY(e) { const r = stage.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
function tAim(x, y) { setAim(x, y - AIM_OFF * W / 720, true); }
function setAim(x, y, on) { S.aim.x = clamp(x, 0, W); S.aim.y = clamp(y, 0, H); S.aim.on = on; }
const pend = new Map();
const isUI = e => e.target.closest && (e.target.closest('.btn') || e.target.closest('.go'));
stage.addEventListener('pointerdown', e => {
  if (isUI(e) || S.phase !== 'play') return;
  try { stage.setPointerCapture(e.pointerId); } catch (_) {}
  const [x, y] = localXY(e);
  if (e.pointerType === 'mouse') { G_.pid = e.pointerId; setAim(x, y, true); return; }
  const p = { sx: x, sy: y, st: performance.now(), swiped: false, aim: false };
  pend.set(e.pointerId, p);
  p.timer = setTimeout(() => { if (pend.get(e.pointerId) === p && !p.swiped && G_.pid === null) { p.aim = true; G_.pid = e.pointerId; tAim(p.sx, p.sy); } }, HOLD_MS);
});
stage.addEventListener('pointermove', e => {
  const [x, y] = localXY(e);
  if (e.pointerType === 'mouse') { if (G_.pid === e.pointerId) setAim(x, y, true); return; }
  const p = pend.get(e.pointerId); if (!p) return;
  if (p.aim) { tAim(x, y); return; }
  if (p.swiped) return;
  const dx = x - p.sx, dy = y - p.sy, dt = performance.now() - p.st;
  if (Math.abs(dx) >= SWIPE_PX && Math.abs(dx) > Math.abs(dy) * 1.2 && dt <= SWIPE_MS) { p.swiped = true; clearTimeout(p.timer); roll(Math.sign(dx)); }
  else if (G_.pid === null && Math.hypot(dx, dy) >= HOLD_MOVE && dt > SWIPE_MS) { clearTimeout(p.timer); p.aim = true; G_.pid = e.pointerId; tAim(x, y); }
});
function endPointer(e) {
  const p = pend.get(e.pointerId); if (p) { clearTimeout(p.timer); pend.delete(e.pointerId); }
  if (G_.pid === e.pointerId) { if (e.type === 'pointerup') releaseFire(); G_.pid = null; S.aim.on = false; }
}
stage.addEventListener('pointerup', endPointer); stage.addEventListener('pointercancel', endPointer);
addEventListener('keydown', e => {
  if (e.repeat) return; const k = e.key.toLowerCase();
  if (k === 'a' || k === 'arrowleft') roll(-1); else if (k === 'd' || k === 'arrowright') roll(1);
  else if (k === 'q') useSupport('air'); else if (k === 'w') useSupport('rail');
  else if (k === '1') setWeapon('ar'); else if (k === '2') setWeapon('sn'); else if (k === 'e' || k === ' ') setWeapon(S.weapon === 'ar' ? 'sn' : 'ar');
});
function setWeapon(w) { if (S.phase !== 'play') return; if (S.weapon === w) { if (w === 'ar') startReload(); return; } S.weapon = w; S.fireAcc = 0; }
const bindBtn = (id, fn) => $(id).addEventListener('pointerdown', e => { e.stopPropagation(); e.preventDefault(); fn(); });
bindBtn('bAR', () => setWeapon('ar')); bindBtn('bSN', () => setWeapon('sn')); bindBtn('bAir', () => useSupport('air')); bindBtn('bRail', () => useSupport('rail'));
$('btnStart').addEventListener('click', () => startGame()); $('btnRetry').addEventListener('click', () => startGame());
function startGame() { audioInit(); reset(); S.phase = 'play'; $('ovTitle').style.display = 'none'; $('ovEnd').style.display = 'none'; }

// ================= 効果音（WebAudio合成） =================
let AC = null; function audioInit() { try { if (!AC) AC = new (window.AudioContext || window.webkitAudioContext)(); if (AC.resume) AC.resume(); } catch (_) { AC = null; } }
function noise(dur, freq, gain, type = 'lowpass', to) { if (!AC) return; const n = Math.floor(AC.sampleRate * dur), b = AC.createBuffer(1, n, AC.sampleRate), d = b.getChannelData(0); for (let i = 0; i < n; i++) d[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / n, 2); const src = AC.createBufferSource(); src.buffer = b; const f = AC.createBiquadFilter(); f.type = type; f.frequency.value = freq; if (to) f.frequency.exponentialRampToValueAtTime(to, AC.currentTime + dur); const g = AC.createGain(); g.gain.value = gain; src.connect(f); f.connect(g); g.connect(AC.destination); src.start(); }
function tone(f0, f1, dur, gain, type = 'square') { if (!AC) return; const o = AC.createOscillator(); o.type = type; o.frequency.setValueAtTime(f0, AC.currentTime); o.frequency.exponentialRampToValueAtTime(Math.max(20, f1), AC.currentTime + dur); const g = AC.createGain(); g.gain.setValueAtTime(gain, AC.currentTime); g.gain.exponentialRampToValueAtTime(0.001, AC.currentTime + dur); o.connect(g); g.connect(AC.destination); o.start(); o.stop(AC.currentTime + dur); }
const SFX = { ar: () => noise(0.05, 2200, 0.16, 'bandpass'), sn: () => { noise(0.4, 1400, 0.7, 'lowpass', 120); tone(160, 40, 0.35, 0.5, 'sawtooth'); },
  reload: () => { tone(420, 220, 0.06, 0.15); setTimeout(() => tone(300, 160, 0.06, 0.15), 120); }, reload2: () => { tone(200, 520, 0.05, 0.18); noise(0.04, 3000, 0.1, 'highpass'); }, empty: () => tone(180, 120, 0.05, 0.12),
  alarm: () => { tone(880, 880, 0.12, 0.22, 'square'); setTimeout(() => tone(660, 660, 0.12, 0.22, 'square'), 150); }, boom: () => { noise(0.5, 500, 0.5, 'lowpass', 80); }, hurt: () => { tone(120, 50, 0.25, 0.4, 'sawtooth'); noise(0.2, 800, 0.3, 'lowpass', 100); } };
let voiceT = 0;
function warn(txt) { if (!AC) return; sfx('alarm'); const now = performance.now(); if (now - voiceT < 1500 || !window.speechSynthesis) return; voiceT = now; setTimeout(() => { try { const u = new SpeechSynthesisUtterance(txt); u.lang = 'ja-JP'; u.rate = 1.2; u.pitch = 0.5; u.volume = 0.9; speechSynthesis.cancel(); speechSynthesis.speak(u); } catch (e) {} }, 330); }
let sfxT = 0; function sfx(k) { if (!AC) return; const now = performance.now(); if (k === 'boom') { if (now - sfxT < 70) return; sfxT = now; } SFX[k] && SFX[k](); }

// ================= 射撃・ヒット =================
const ray = new THREE.Raycaster(); ray.far = 1000;
const ndc = new THREE.Vector2();
function aimRay(px, py) { ndc.set(px / W * 2 - 1, -(py / H) * 2 + 1); cam.updateMatrixWorld(); ray.setFromCamera(ndc, cam); return ray; }
function raycastPart(px, py, jitter = 0) {
  aimRay(px, py);
  if (jitter) { const d = ray.ray.direction; d.x += (Math.random() - 0.5) * jitter; d.y += (Math.random() - 0.5) * jitter; d.z += (Math.random() - 0.5) * jitter; d.normalize(); }
  if (E.exposed && !E.dead && parts.core && !parts.core.broken) { const ch = ray.intersectObjects(hitMeshes.filter(o => o.userData.part === 'core'), false); if (ch.length) return ch[0]; }
  const hits = ray.intersectObjects(hitMeshes, false);
  return hits.length ? hits[0] : null;
}
const tmpV = new THREE.Vector3();
function raycastMissile(maxT = Infinity) {
  let best = null, bt = maxT;
  for (const m of missiles) { if (!m.alive) continue; tmpV.copy(m.pos).sub(ray.ray.origin); const t = tmpV.dot(ray.ray.direction); if (t < 0 || t > bt) continue; if (ray.ray.distanceToPoint(m.pos) < 1.8 + t * 0.012) { best = m; bt = t; } }
  return best ? { m: best, t: bt } : null;
}
function damagePart(name, dmg) {
  const p = parts[name]; if (!p) return 'armor';
  if (name === 'core' && !E.exposed) return 'blocked';
  if (p.broken || E.dead) return 'armor';
  p.hp = Math.max(0, p.hp - dmg); if (p.hp <= 0) breakPart(name); return 'ok';
}
function brokenLegs() { return [0, 1, 2, 3].filter(i => parts['leg' + i].broken).length; }
function breakPart(name) {
  const p = parts[name]; p.broken = true;
  if (name.startsWith('leg')) {
    const idx = +name[3]; legs[idx].traverse(o => { if (o.userData.voxel) { o.userData.voxel.uDark.value = 0.4; return; } if (o.isMesh && o.material !== o.userData.mat0 || o.isMesh) { const m = (o.material.clone ? o.material.clone() : brokenMat); if (m.color) m.color.multiplyScalar(0.4); if (m.emissive) { m.emissive.setHex(0x301000); m.emissiveIntensity = 0.4; } if ('emissiveMap' in m) m.emissiveMap = null; o.material = m; } });
    explosion(legKnee[idx].getWorldPosition(new THREE.Vector3()), 9); S.shake = 1.2; shockwave(legFoot[idx].getWorldPosition(new THREE.Vector3()), 9); smokers.push({ fn: o => legKnee[idx].getWorldPosition(o), rate: 7, size: 4.5, fire: true, acc: 0 });
  } else if (name === 'turret') {
    turretG.traverse(o => { if (o.userData.voxel) { o.userData.voxel.uDark.value = 0.4; return; } if (o.isMesh && o.material && o.material.clone && o.visible && o !== turretEye) { const m = o.material.clone(); o.userData.orig = o.userData.orig || o.material; if (m.color) m.color.multiplyScalar(0.4); if (m.emissive) { m.emissive.setHex(0x301000); m.emissiveIntensity = 0.4; } if ('emissiveMap' in m) m.emissiveMap = null; o.material = m; } }); if (turretEye) turretEye.visible = false; if (turretG.userData.barrel) turretG.userData.barrel.rotation.x = 0.35;
    explosion(turretG.getWorldPosition(new THREE.Vector3()), 12); S.shake = 1.5; smokers.push({ fn: o => turretG.localToWorld(o.set(0, 14, 0)), rate: 8, size: 5, fire: true, acc: 0 });
  } else if (name === 'core') { E.dead = true; E.deadT = 0; S.shake = 2; explosion(coreMesh.getWorldPosition(new THREE.Vector3()), 22); shockwave(coreMesh.getWorldPosition(new THREE.Vector3()), 22); smokers.push({ fn: o => hull.localToWorld(o.set((Math.random() - 0.5) * 30, 4, (Math.random() - 0.5) * 20)), rate: 14, size: 8, fire: true, acc: 0 }); }
}
function killMissile(m, big = false) { m.alive = false; m.g.visible = false; explosion(m.pos.clone(), big ? 6 : 4); E.missilesLeft = Math.max(0, E.missilesLeft); }
function shoot(kind) {
  const W_ = WEAPON[kind];
  S.stats.shots++;
  const h = raycastPart(S.aim.x, S.aim.y, W_.spread);
  const mh = raycastMissile(h ? h.distance : Infinity);
  const muzzle = muzzleObj.getWorldPosition(new THREE.Vector3());
  if (mh) {
    const m = mh.m; m.hp -= kind === 'sn' ? 99 : W_.dmg;
    tracer(muzzle, m.pos, 0.09, 0xffe0a0); flash(m.pos, 3, 0.15, 0xffe0a0, 1.6); S.hit = { kind: 'missile', t: 0.25 };
    if (m.hp <= 0) { killMissile(m); S.stats.missilesDown++; S.hit = { kind: 'kill', t: 0.35 }; }
    S.stats.hits++; return;
  }
  const target = h ? h.point : ray.ray.origin.clone().add(ray.ray.direction.clone().multiplyScalar(160));
  tracer(muzzle, target, kind === 'sn' ? 0.18 : 0.1, kind === 'sn' ? 0xfff0c0 : 0xffb050);
  if (!h) return;
  S.stats.hits++;
  const part = h.object.userData.part; let dmg = W_.dmg;
  if (part === 'core') dmg *= W_.core; else if (part !== 'hull' && W_.others) dmg *= W_.others;
  const r = damagePart(part, dmg); const key = kind + ':' + part + ':' + r; S.stats.by[key] = (S.stats.by[key] || 0) + 1;
  flash(h.point, kind === 'sn' ? 5 : 2.2, kind === 'sn' ? 0.3 : 0.16, r === 'ok' ? (part === 'core' ? 0xffd070 : 0xffa050) : 0x9aa0a8, 1.6);
  S.hit = { kind: r === 'blocked' ? 'block' : r === 'armor' ? 'armor' : part === 'core' ? 'core' : 'hit', t: 0.25 };
  if (kind === 'sn') S.shake = Math.max(S.shake, 0.5);
}
function startReload() { if (S.reloadT > 0 || S.ammo >= WEAPON.ar.mag) return; S.reloadT = WEAPON.ar.reload; sfx('reload'); }
function releaseFire() {   // スナイパー：指を離した瞬間に発射
  if (S.weapon !== 'sn' || !S.aim.on || S.phase !== 'play' || !S.alive || S.respawn > 0) return;
  if (S.snT > 0) { sfx('empty'); return; }
  shoot('sn'); S.snT = WEAPON.sn.reload; S.kick = 1; S.scopeFlash = 1; sfx('sn');
}
function fireTick(dt) {
  S.snT = Math.max(0, S.snT - dt);
  if (S.reloadT > 0) { S.reloadT -= dt; if (S.reloadT <= 0) { S.reloadT = 0; S.ammo = WEAPON.ar.mag; sfx('reload2'); } }
  const can = S.aim.on && S.phase === 'play' && S.alive && S.respawn <= 0;
  if (S.weapon === 'ar' && can && S.reloadT <= 0) {
    S.fireAcc = Math.min(S.fireAcc + dt * WEAPON.ar.rate, 3);
    while (S.fireAcc >= 1 && S.ammo > 0) { S.fireAcc -= 1; S.ammo--; shoot('ar'); sfx('ar'); }
    if (S.ammo <= 0) startReload();
  } else S.fireAcc = 0;
}
function useSupport(k) {
  if (S.phase !== 'play' || !S.alive || S.respawn > 0 || S.cd[k] > 0) return false;
  const px = S.aim.on ? S.aim.x : W * 0.5, py = S.aim.on ? S.aim.y : H * 0.42;
  const h = raycastPart(px, py);
  const point = h ? h.point : ray.ray.origin.clone().add(ray.ray.direction.clone().multiplyScalar(110));
  if (k === 'air') {
    S.cd.air = 18;
    for (let i = 0; i < 5; i++) setTimeout(() => { if (S.phase !== 'play') return; explosion(point.clone().add(new THREE.Vector3((Math.random() - 0.5) * 16, (Math.random() - 0.3) * 10, (Math.random() - 0.5) * 8)), 8); }, i * 120);
    for (const m of missiles) if (m.alive) { killMissile(m, true); S.stats.missilesDown++; }   // 対空弾幕でミサイルも一掃
    if (h) { for (let i = 0; i < 4; i++) damagePart('leg' + i, 45); damagePart(h.object.userData.part, 100); }
    S.shake = 0.8;
  } else {
    S.cd.rail = 28; const from = muzzleObj.getWorldPosition(new THREE.Vector3());
    for (let i = 0; i < 5; i++) tracer(from, point, 0.25, 0xa0d0ff);
    explosion(point, 12); if (h) damagePart(h.object.userData.part, 300); S.shake = 1.2;
  }
  return true;
}

// ================= 巨大兵器の歩行 =================
const WALK_R = 34; let dipX = 0, dipV = 0;
function walkerUpdate(dt, force) {
  const slow = E.exposed ? 0.35 : 1, brk = 1 - brokenLegs() * 0.15;
  E.walk += dt * 0.032 * slow * brk;
  const w = E.walk; E.pos.set(Math.cos(w) * WALK_R, 0, Math.sin(w) * WALK_R);
  const tx = -Math.sin(w), tz = Math.cos(w);
  walker.rotation.y = Math.atan2(-tx, -tz);
  const prevStep = E.step; E.step += dt * 1.2 * slow * brk;
  for (let i = 0; i < 4; i++) {
    const ph = E.step + (i === 0 || i === 3 ? 0 : Math.PI), s = Math.sin(ph), u = (((ph % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) / Math.PI, lift = parts['leg' + i].broken ? -0.8 : (u < 1 ? Math.sin(Math.PI * Math.pow(u, 1.6)) * 3.6 : 0);
    const was = E.lift[i]; E.lift[i] = lift; legs[i].position.y = lift;
    if (!force && !parts['leg' + i].broken && was > 0.5 && lift <= 0.5) { // 着地
      const foot = legFoot[i].getWorldPosition(new THREE.Vector3()); foot.y = 0.5; dust(foot, 20, 2.0); dust(foot.clone().add(new THREE.Vector3(3, 1, 2)), 12, 1.6); dust(foot.clone().add(new THREE.Vector3(-3, 1, -2)), 10, 1.5); S.shake = Math.max(S.shake, 0.55); dipV -= 13;
    }
  }
  dipV += (-dipX * 36 - dipV * 4) * dt; dipX += dipV * dt; dipX = clamp(dipX, -3, 1.5);
  const bob = Math.sin(E.step * 2) * 0.5 + dipX, sink = brokenLegs() * 1.6 + E.sink;
  hull.position.y = HULL_Y + bob; walker.position.set(E.pos.x, -sink, E.pos.z);
  // 砲塔は自機の方を向く
  const dx = RP.x - E.pos.x, dz = RP.z - E.pos.z; const want = Math.atan2(-dx, -dz) - walker.rotation.y;
  E.turretYaw += angDiff(want, E.turretYaw) * clamp(dt * 1.0, 0, 1); turretG.rotation.y = E.turretYaw;
}

// ================= 敵AI =================
function startBombVolley() {
  const lead = V_ORBIT * 1.55, sgn = Math.random() < 0.65 ? 1 : -1;   // 65%：進行方向の先に落とす／35%：後ろに落とす
  const pick = [-1, 0, 1].map(i => S.theta + S.dir * sgn * (lead + i * 4.6) / R);
  if (sgn === 1) pick[0] = S.theta - S.dir * 17 / R;                   // 後ろにも1つ置き、反転ダッシュで抜ける形にする
  E.circles = pick.map((a, i) => { const c = orbitPos(a); return { x: c.x, z: c.z, r: 3.6 }; });
  E.circles.forEach((c, i) => { const b = bombFx[i]; b.g.visible = true; b.g.position.set(c.x, 0.08, c.z); b.g.scale.set(c.r, 1, c.r); b.b.visible = false; });
  E.state = 'bomb_warn'; E.t = 0; E.bombDone = false; warn('警告。爆撃');
}
function startLaser() {
  const L = E.laser; L.dir = Math.random() < 0.5 ? 1 : -1; L.hit = false;
  L.phi0 = S.theta - L.dir * 22 / R; L.phi1 = S.theta + L.dir * 34 / R; L.phi = L.phi0;
  // 掃射ルートの予告（地面の赤い帯）
  const N = 36, pos = [], idx = [];
  for (let i = 0; i <= N; i++) { const a = lerp(L.phi0, L.phi1, i / N); for (const rr of [R - 0.9, R + 0.9]) pos.push(E.pos.x + Math.sin(a) * rr, 0.09, E.pos.z + Math.cos(a) * rr); if (i < N) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx);
  if (laserArc) { scene.remove(laserArc); laserArc.geometry.dispose(); } laserArc = new THREE.Mesh(g, arcMat); scene.add(laserArc);
  E.state = 'laser_warn'; E.t = 0; warn('警告。レーザー');
}
function startMissiles() { E.state = 'missile_warn'; E.t = 0; E.missilesLeft = 5; E.spawnT = 0; E.launched = 0; warn('警告。ミサイル'); }
function launchMissile() {
  const m = missiles.find(x => !x.alive); if (!m) return;
  const from = turretG.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3((Math.random() - 0.5) * 8, 4, (Math.random() - 0.5) * 8));
  // 垂直に打ち上げてから、自機めがけて追尾する
  m.pos.copy(from); m.vel.set((Math.random() - 0.5) * 14, 24, (Math.random() - 0.5) * 14);
  m.trailD = 0; m.hp = 10; m.alive = true; m.age = 0; m.g.visible = true; m.g.position.copy(from);
}
function robotHurt(n, ignoreInv = false) {
  if (!S.alive || S.respawn > 0) return false;
  const rolling = S.rollT >= 0 && S.rollT / ROLL_DUR > 0.08 && S.rollT / ROLL_DUR < 0.88;
  if (rolling || (S.inv > 0 && !ignoreInv)) return false;
  S.hp -= n; S.inv = 0.7; S.hurtFlash = 1; S.shake = 1; sfx('hurt');
  explosion(RP.clone().add(new THREE.Vector3(0, 1.2, 0)), 3);
  if (S.hp <= 0) {
    S.hp = 0; S.alive = false; S.units--; explosion(RP.clone().add(new THREE.Vector3(0, 1.3, 0)), 6);
    if (S.units <= 0) { S.endT = 0; S.phase = 'lose_anim'; } else S.respawn = 1.6;
  }
  return true;
}
function endAttack() { E.state = 'expose'; E.t = 0; E.exposed = true; warn('動力部、露出'); E.exposeDur = 2.6 + brokenLegs() * 0.6; }
const MISSILE_SPEED = 27;
function missilesUpdate(dt) {
  for (const m of missiles) {
    if (!m.alive) continue;
    m.age += dt;
    if (m.age < 0.55) { m.vel.y += 6 * dt; }                         // 打ち上げ
    else {                                                            // 追尾：向きを自機へ旋回
      const want = new THREE.Vector3(RP.x - m.pos.x, 1.2 - m.pos.y, RP.z - m.pos.z).normalize().multiplyScalar(MISSILE_SPEED);
      m.vel.lerp(want, clamp(dt * 2.4, 0, 1)); const sp = m.vel.length(); if (sp > 0.01) m.vel.multiplyScalar(MISSILE_SPEED / sp);
    }
    m.pos.addScaledVector(m.vel, dt); m.g.position.copy(m.pos);
    m.trailD += m.vel.length() * dt; while (m.trailD > 0.9) { m.trailD -= 0.9; _sp.copy(m.pos).addScaledVector(m.vel, -0.03 * m.trailD); puff(_sp, (Math.random() - 0.5) * 0.8, 0.2 + Math.random() * 0.6, (Math.random() - 0.5) * 0.8, 0.9, 3.4 + Math.random() * 1.2, 1.3 + Math.random() * 0.5, 0.6, [1, 0.85, 0.6], WHITE, 1.6, 0.0); }
    m.g.lookAt(m.pos.clone().add(m.vel)); if (Math.random() < dt * 30) flash(m.pos, 1.6, 0.35, 0xffb070, 1.5);
    const d3 = Math.hypot(RP.x - m.pos.x, 1.2 - m.pos.y, RP.z - m.pos.z);
    if (m.age > 0.55 && d3 < 2.8 && S.alive) { killMissile(m, true); if (robotHurt(22, true)) S.stats.missileHits++; else S.stats.missileDodged++; continue; }
    if (m.pos.y < 0.4 || m.age > 7) { killMissile(m); continue; }
  }
}
function enemyUpdate(dt) {
  if (E.dead) return;
  E.t += dt;
  const turretOk = !parts.turret.broken;
  switch (E.state) {
    case 'idle':
      if (E.t > 1.5) { const seq = turretOk ? ['bomb', 'missile', 'laser', 'bomb', 'missile', 'laser'] : ['bomb', 'missile', 'bomb', 'missile']; E.cur = seq[E.seq++ % seq.length]; E.vol = 0; if (E.cur === 'bomb') startBombVolley(); else if (E.cur === 'laser') startLaser(); else startMissiles(); }
      break;
    case 'bomb_warn': {
      const t = E.t;
      E.circles.forEach((c, i) => { const b = bombFx[i]; b.d.material.opacity = 0.18 + 0.25 * Math.abs(Math.sin(t * 12)); b.r.material.opacity = 0.6 + 0.4 * (t > 1.0 ? Math.abs(Math.sin(t * 20)) : 1);
        if (t > 1.0) { b.b.visible = true; const u = clamp((t - 1.0) / 0.5, 0, 1); b.b.position.set(c.x, lerp(46, 0.5, u * u), c.z); } });
      if (t >= 1.5 && !E.bombDone) {
        E.bombDone = true;
        E.circles.forEach((c, i) => { const b = bombFx[i]; b.b.visible = false; b.g.visible = false; explosion(new THREE.Vector3(c.x, 1, c.z), 6); allyBlast(c.x, c.z); if (Math.hypot(RP.x - c.x, RP.z - c.z) < c.r + 0.7) robotHurt(34); });
        E.t = 0; E.state = 'bomb_after';
      }
      break;
    }
    case 'bomb_after': if (E.t > 0.55) { E.vol++; if (E.vol < 2) startBombVolley(); else endAttack(); } break;
    case 'laser_warn':
      arcMat.opacity = 0.2 + 0.3 * Math.abs(Math.sin(E.t * 14)); turretEye.material.emissiveIntensity = 8 + 14 * (E.t / 1.35);
      if (E.t >= 1.35) { E.state = 'laser_sweep'; E.t = 0; laserBeam.visible = laserHalo.visible = true; }
      break;
    case 'laser_sweep': {
      const L = E.laser, dur = Math.abs(L.phi1 - L.phi0) * R / 20; const u = clamp(E.t / dur, 0, 1); const prev = L.phi; L.phi = lerp(L.phi0, L.phi1, u);
      const bp = orbitPos(L.phi); laserBeam.position.set(bp.x, 12, bp.z); laserHalo.position.copy(laserBeam.position); laserBeam.lookAt(camPosFlat()); laserHalo.rotation.y = laserBeam.rotation.y;
      // 取りこぼし防止のため、前フレームから今フレームの間に自機を跨いだかを判定
      if (!L.hit) { const d0 = angDiff(prev, S.theta), d1 = angDiff(L.phi, S.theta); if (Math.abs(d1) * R < 1.0 || (d0 * d1 < 0 && Math.abs(d0) < 0.3)) { robotHurt(44); L.hit = true; } }
      if (u >= 1) { laserBeam.visible = laserHalo.visible = false; if (laserArc) { scene.remove(laserArc); laserArc.geometry.dispose(); laserArc = null; } turretEye.material.emissiveIntensity = 8; E.t = 0; E.state = 'laser_after'; }
      break;
    }
    case 'laser_after': if (E.t > 0.3) endAttack(); break;
    case 'missile_warn':
      turretEye.material.emissiveIntensity = 8 + 10 * Math.abs(Math.sin(E.t * 10));
      if (E.t >= 0.9) { E.state = 'missile_fly'; E.t = 0; E.spawnT = 0; E.launched = 0; }
      break;
    case 'missile_fly':
      E.spawnT += dt; if (E.launched < 5 && E.spawnT >= 0.32 * E.launched) { launchMissile(); E.launched++; }
      missilesUpdate(dt);
      if (E.launched >= 5 && !missiles.some(m => m.alive)) { turretEye.material.emissiveIntensity = 8; E.t = 0; E.state = 'missile_after'; }
      if (E.t > 9) { for (const m of missiles) if (m.alive) killMissile(m); }
      break;
    case 'missile_after': if (E.t > 0.4) endAttack(); break;
    case 'expose': if (E.t >= E.exposeDur) { E.exposed = false; E.state = 'idle'; E.t = 0; } break;
  }
  if (E.state !== 'missile_fly') missilesUpdate(dt);
}
const camFlat = new THREE.Vector3(); function camPosFlat() { return camFlat.set(cam.position.x, 12, cam.position.z); }

// ================= 味方ロボット（演出のみ・本体へのダメージなし） =================
import { mergeGeometries } from './addons/utils/BufferGeometryUtils.js';
const NALLY = Q.has('noallies') ? 0 : 8;
const allyGeo = (() => {
  const parts = [];
  const bx = (x, y, z, w, h, d, c) => { const g = new THREE.BoxGeometry(w, h, d).translate(x, y, z); const col = new THREE.Color(c), n = g.attributes.position.count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) { a[i * 3] = col.r; a[i * 3 + 1] = col.g; a[i * 3 + 2] = col.b; } g.setAttribute('color', new THREE.BufferAttribute(a, 3)); parts.push(g); };
  for (const s of [-1, 1]) { bx(s * 0.4, 0.5, 0, 0.42, 1, 0.5, 0x4a4e50); bx(s * 0.4, 0.11, -0.1, 0.55, 0.22, 0.85, 0x15171a); bx(s * 0.5, 1.95, 0.1, 0.18, 0.1, 0.3, 0xffa030); }
  bx(0, 1.45, 0, 1.4, 0.95, 0.9, 0x6a6e70); bx(0, 1.5, 0.65, 1, 0.85, 0.5, 0x5a5d5e); bx(0, 2.08, 0, 0.6, 0.6, 0.6, 0x6a6e70); bx(0, 2.08, 0.32, 0.5, 0.1, 0.06, 0xffa030);
  bx(0.35, 2.4, 0.72, 0.05, 1.1, 0.05, 0x15171a); bx(0.35, 2.97, 0.72, 0.12, 0.12, 0.12, 0xff2a1a);
  bx(0.88, 1.55, -0.2, 0.3, 0.3, 0.8, 0x5a5d5e); bx(0.88, 1.55, -1.05, 0.26, 0.32, 1.2, 0x15171a); bx(0.88, 1.55, -1.95, 0.12, 0.12, 0.9, 0xa8aaa8);
  return mergeGeometries(parts);
})();
const allyMesh = new THREE.InstancedMesh(allyGeo, new THREE.MeshStandardMaterial({ vertexColors: true, metalness: 0.7, roughness: 0.55 }), Math.max(1, NALLY));
allyMesh.castShadow = true; allyMesh.frustumCulled = false; allyMesh.count = NALLY; scene.add(allyMesh);
const NTR = 64;
const atrMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(0.28, 0.28, 1), new THREE.MeshBasicMaterial({ color: 0xffc070, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }), NTR);
atrMesh.frustumCulled = false; scene.add(atrMesh);
const atr = Array.from({ length: NTR }, () => ({ t: 1, life: 0.2, from: new THREE.Vector3(), to: new THREE.Vector3() }));
let atrIdx = 0;
const NSP = 96;
const spPos = new Float32Array(NSP * 3), spCol = new Float32Array(NSP * 3);
const spGeo = new THREE.BufferGeometry(); spGeo.setAttribute('position', new THREE.BufferAttribute(spPos, 3)); spGeo.setAttribute('color', new THREE.BufferAttribute(spCol, 3));
const spPts = new THREE.Points(spGeo, new THREE.PointsMaterial({ map: smokeTex, size: 2.4, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
spPts.frustumCulled = false; scene.add(spPts);
const sp = Array.from({ length: NSP }, () => ({ t: 1, life: 0.3, p: new THREE.Vector3(), v: new THREE.Vector3(), c: [1, 0.65, 0.3] }));
let spIdx = 0;
function spark(p, vx, vy, vz, life, c) { const s = sp[spIdx++ % NSP]; s.t = 0; s.life = life; s.p.copy(p); s.v.set(vx, vy, vz); s.c = c; }
const allies = Array.from({ length: NALLY }, (_, i) => ({ th: i / NALLY * Math.PI * 2 + Math.random(), R: 52 + (i % 4) * 8 + Math.random() * 3, dir: i % 2 ? 1 : -1, v: 3.4 + Math.random() * 1.6, rollT: -1, flipT: 2 + Math.random() * 5, fireOn: Math.random() < 0.5, fireT: Math.random() * 1.5, shotT: 0, dead: 0, boomT: 14 + Math.random() * 22, gait: Math.random() * 6, pos: new THREE.Vector3() }));
const _o = new THREE.Object3D(), _a = new THREE.Vector3(), _b = new THREE.Vector3(), _m = new THREE.Vector3();
const atTargets = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
function allyBoom(a) { explosionSmoke(_a.copy(a.pos).setY(1.5), 4); for (let i = 0; i < 3; i++) flash(_a.copy(a.pos).add(_b.set((Math.random() - 0.5) * 3, 1.5 + Math.random() * 2, (Math.random() - 0.5) * 3)), 6 + Math.random() * 3, 0.5, 0xffa050, 2.2); dust(_a.copy(a.pos).setY(1), 5, 1.2); for (let i = 0; i < 8; i++) spark(a.pos, (Math.random() - 0.5) * 14, 4 + Math.random() * 8, (Math.random() - 0.5) * 14, 0.6, [1, 0.7, 0.35]); a.dead = 3.5 + Math.random() * 2; a.boomT = 16 + Math.random() * 24; }
function hideAlly(i) { _o.scale.setScalar(0); _o.updateMatrix(); allyMesh.setMatrixAt(i, _o.matrix); }
function allyUpdate(dt) {
  if (!NALLY) return;
  hull.getWorldPosition(atTargets[0]); turretG.getWorldPosition(atTargets[1]);
  for (let i = 0; i < 4; i++) legKnee[i].getWorldPosition(atTargets[2 + i]);
  const fighting = !E.dead;
  for (let i = 0; i < NALLY; i++) {
    const a = allies[i];
    if (a.dead > 0) { a.dead -= dt; if (a.dead <= 0) { a.th = Math.random() * Math.PI * 2; a.R = 52 + Math.random() * 26; a.dir = Math.random() < 0.5 ? 1 : -1; } hideAlly(i); continue; }
    a.boomT -= dt; if (a.boomT <= 0 && S.phase === 'play') { allyBoom(a); hideAlly(i); continue; }
    let v = a.v;
    if ((a.flipT -= dt) <= 0) { a.flipT = 3 + Math.random() * 6; a.dir = -a.dir; a.rollT = 0; }
    let spin = 0;
    if (a.rollT >= 0) { a.rollT += dt; const u = clamp(a.rollT / 0.34, 0, 1); v += 12 * Math.sin(Math.PI * u); spin = -a.dir * u * Math.PI * 2; if (u >= 1) a.rollT = -1; }
    a.th += a.dir * v / a.R * dt; a.gait += dt * a.v * 1.4;
    a.pos.set(E.pos.x + Math.sin(a.th) * a.R, 0, E.pos.z + Math.cos(a.th) * a.R);
    if (a.rollT < 0) spin = -a.dir * 0.14;
    _o.position.copy(a.pos); _o.position.y = Math.abs(Math.sin(a.gait)) * 0.12; _o.rotation.set(0, a.th, spin, 'YXZ'); _o.scale.setScalar(1.25); _o.updateMatrix(); allyMesh.setMatrixAt(i, _o.matrix);
    // 射撃（バースト）
    if ((a.fireT -= dt) <= 0) { a.fireOn = !a.fireOn; a.fireT = a.fireOn ? 0.8 + Math.random() * 1.0 : 0.5 + Math.random() * 1.0; }
    if (fighting && a.fireOn && a.rollT < 0 && (a.shotT -= dt) <= 0) {
      a.shotT = 0.11;
      const sn = Math.sin(a.th), cs = Math.cos(a.th);
      _a.set(a.pos.x - sn * 2.8 + cs * 1.1, 2.0, a.pos.z - cs * 2.8 - sn * 1.1);
      const tg = atTargets[Math.random() < 0.4 ? 0 : (Math.random() * 6) | 0];
      _b.set(tg.x + (Math.random() - 0.5) * 8, tg.y + (Math.random() - 0.5) * 6, tg.z + (Math.random() - 0.5) * 8);
      const t = atr[atrIdx++ % NTR]; t.t = 0; t.life = 0.16 + Math.random() * 0.06; t.from.copy(_a); t.to.copy(_b);
      spark(_a, 0, 0, 0, 0.07, [1, 0.8, 0.5]);
    }
  }
  allyMesh.instanceMatrix.needsUpdate = true;
  // 弾道
  for (let i = 0; i < NTR; i++) {
    const t = atr[i];
    if (t.t >= 1) { _o.scale.setScalar(0); _o.updateMatrix(); atrMesh.setMatrixAt(i, _o.matrix); continue; }
    const prev = t.t; t.t += dt / t.life;
    if (t.t >= 1) { spark(t.to, (Math.random() - 0.5) * 10, 2 + Math.random() * 7, (Math.random() - 0.5) * 10, 0.3, [1, 0.6, 0.25]); _o.scale.setScalar(0); _o.updateMatrix(); atrMesh.setMatrixAt(i, _o.matrix); continue; }
    _a.lerpVectors(t.from, t.to, t.t); _b.lerpVectors(t.from, t.to, Math.max(0, t.t - 0.12));
    _o.position.copy(_a).add(_b).multiplyScalar(0.5); _o.lookAt(_a); _o.scale.set(1, 1, Math.max(0.1, _a.distanceTo(_b))); _o.updateMatrix(); atrMesh.setMatrixAt(i, _o.matrix);
  }
  atrMesh.instanceMatrix.needsUpdate = true;
  // 火花
  for (let i = 0; i < NSP; i++) {
    const s = sp[i];
    if (s.t >= 1) { spCol[i * 3] = spCol[i * 3 + 1] = spCol[i * 3 + 2] = 0; continue; }
    s.t += dt / s.life; s.v.y -= 22 * dt; s.p.addScaledVector(s.v, dt);
    const f = Math.max(0, 1 - s.t); spPos[i * 3] = s.p.x; spPos[i * 3 + 1] = s.p.y; spPos[i * 3 + 2] = s.p.z;
    spCol[i * 3] = s.c[0] * f; spCol[i * 3 + 1] = s.c[1] * f; spCol[i * 3 + 2] = s.c[2] * f;
  }
  spGeo.attributes.position.needsUpdate = true; spGeo.attributes.color.needsUpdate = true;
}
// 爆撃に巻き込まれた味方
function allyBlast(x, z) { for (const a of allies) if (a.dead <= 0 && Math.hypot(a.pos.x - x, a.pos.z - z) < 12) { allyBoom(a); } }

// ================= 毎フレーム更新 =================
const sunBase = SIL ? new THREE.Vector3(-120, 60, -900) : new THREE.Vector3(-350, 140, -900);
function step(dt) {
  if (NORENDER) scene.updateMatrixWorld();
  S.t += dt;
  E.open = lerp(E.open, E.exposed ? 1 : 0, clamp(dt * 7, 0, 1));
  const moving = S.phase === 'play' || S.phase === 'win_anim' || S.phase === 'lose_anim';
  // --- 周回移動 ---
  if (moving) {
    S.inv = Math.max(0, S.inv - dt); S.rollCd = Math.max(0, S.rollCd - dt);
    const scoped = S.aim.on && S.weapon === 'sn' && S.phase === 'play';
    S.slow = lerp(S.slow ?? 1, scoped ? 0.4 : 1, clamp(dt * 8, 0, 1));
    let v = V_ORBIT * S.slow;
    if (S.rollT >= 0) { S.rollT += dt; const u = clamp(S.rollT / ROLL_DUR, 0, 1); v += DASH_V * Math.sin(Math.PI * u); rig.rotation.z = -S.rollDir * u * Math.PI * 2; if (u >= 1) { S.rollT = -1; S.rollCd = 0.08; rig.rotation.z = 0; } }
    if (S.alive && S.respawn <= 0 || S.phase !== 'play') S.theta += S.dir * v / R * dt;
    S.gait += dt * v * 1.4;
    if (S.respawn > 0) { S.respawn -= dt; if (S.respawn <= 0) { S.alive = true; S.hp = 100; S.inv = 1.6; S.rollT = -1; S.ammo = WEAPON.ar.mag; S.reloadT = 0; } }
  }
  orbitPos(S.theta, RP);
  robot.position.copy(RP); robot.rotation.y = S.theta;
  if (S.rollT < 0) rig.rotation.z = -S.dir * 0.14;      // 進行方向へ傾く
  rig.position.y = 1.7 + Math.abs(Math.sin(S.gait)) * 0.12;
  robotLegs[0].rotation.x = Math.sin(S.gait) * 0.5; robotLegs[1].rotation.x = -Math.sin(S.gait) * 0.5;
  robotBody.rotation.y = -S.dir * 0.1 * (S.rollT < 0 ? 1 : 0);
  robot.visible = S.alive && (S.inv <= 0 || Math.floor(S.t * 20) % 2 === 0 || S.rollT >= 0);
  if (S.alive && moving && (S.dustT -= dt) <= 0) { S.dustT = 0.22; dust(RP.clone().add(new THREE.Vector3(0, 0.4, 0)), 2.2, 0.9); }
  // --- 敵 ---
  walkerUpdate(dt);
  allyUpdate(dt);
  if (S.phase === 'play') {
    fireTick(dt);
    S.cd.air = Math.max(0, S.cd.air - dt); S.cd.rail = Math.max(0, S.cd.rail - dt);
    enemyUpdate(dt);
    if (E.dead) { S.phase = 'win_anim'; S.endT = 0; for (const m of missiles) if (m.alive) killMissile(m); }
  }
  if (S.phase === 'win_anim') {
    S.endT += dt; E.deadT += dt;
    if (Math.random() < dt * 9) explosion(hull.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3((Math.random() - 0.5) * 30, (Math.random() - 0.5) * 12, (Math.random() - 0.5) * 20)), 10 + Math.random() * 8);
    E.sink = Math.min(9, E.sink + dt * 3.2); S.shake = Math.max(S.shake, 0.6);
    if (S.endT > 3.2) finish('win');
  }
  if (S.phase === 'lose_anim') { S.endT += dt; if (S.endT > 1.6) finish('lose'); }
  S.lockFlash = Math.max(0, (S.lockFlash || 0) - dt); S.kick = Math.max(0, S.kick - dt * 5); S.scopeFlash = Math.max(0, S.scopeFlash - dt * 6); S.shake = Math.max(0, S.shake - dt * (0.7 + S.shake * 1.6)); S.hurtFlash = Math.max(0, S.hurtFlash - dt * 2.5); S.hit.t = Math.max(0, S.hit.t - dt);
  // --- 動力部ハッチ ---
  for (const h of hatches) { const sx = h.userData.sx; h.position.x = sx * lerp(SHUTTER_X0, SHUTTER_X0 + 4, E.open); if (h.userData.y !== undefined) h.position.y = h.userData.y + E.open * 15; h.rotation.z = -sx * E.open * 0.32; }
  coreMesh.material.emissiveIntensity = lerp(2, 16, E.open) * (E.dead ? 2 : 1); coreLight.intensity = E.dead ? 14000 : lerp(300, 9000, E.open);
  // --- エフェクト ---
  for (const f of flashPool) if (f.s.visible) { f.t += dt; const u = f.t / f.life; if (u >= 1) { f.s.visible = false; continue; } f.s.scale.setScalar(f.size * (1 + u * f.grow)); f.s.material.opacity = 1 - u; }
  for (const d of dustPool) if (d.s.visible) { d.t += dt; const u = d.t / d.life; if (u >= 1) { d.s.visible = false; continue; } d.s.position.y += d.vy * dt; d.s.scale.setScalar(d.size * (0.6 + u * 1.2)); d.s.material.opacity = 0.38 * (1 - u); }
  for (const t of tracers) if (t.mesh.visible) { t.t += dt; const u = t.t / t.life; if (u >= 1) { t.mesh.visible = false; continue; } const dir = t.to.clone().sub(t.from); const len = dir.length(); dir.normalize(); const head = t.from.clone().addScaledVector(dir, Math.min(len, len * u * 1.6)); const tail = Math.min(len * 0.25, 14); const mid = head.clone().addScaledVector(dir, -tail / 2); t.mesh.position.copy(mid); t.mesh.lookAt(head); t.mesh.scale.set(1, 1, tail); }
  if (FXDEMO) { fxT -= dt; if (fxT <= 0) { fxT = 3.2; const i = (Math.random() * 4) | 0, pp = legKnee[i].getWorldPosition(new THREE.Vector3()); const big = Math.random() < 0.5; if (big) { explosion(pp, 14); shockwave(pp, 14); } else explosion(new THREE.Vector3(E.pos.x + (Math.random() - 0.5) * 70, 1, E.pos.z + (Math.random() - 0.5) * 70), 9, true); S.shake = Math.max(S.shake, big ? 1.3 : 0.9); } }
  smokeUpdate(dt); shocksUpdate(dt); smokersUpdate(dt);
  if (boomT > 0) { boomT -= dt; boomLight.intensity = Math.max(0, boomLight.intensity - dt * 3000); }
  // --- カメラ（自機の真後ろ。太陽が常に敵の背後になるよう空ごと回す） ---
  { const df = angDiff(S.theta, S.thetaC), ad = Math.abs(df), LAG = 0.05; S.thetaC += df * clamp(dt * (1.2 + ad * 40), 0, 1); const d2 = angDiff(S.theta, S.thetaC); if (Math.abs(d2) > LAG) S.thetaC = S.theta - Math.sign(d2) * LAG; }   // 遅れは持たせるが、画面外に出ない範囲(約±0.05rad)で必ず追いつく   // 追従に遅れを持たせ、自機が画面上を左右に動いて見えるようにする
  const sx = Math.sin(S.thetaC), cz = Math.cos(S.thetaC), CD = R + 24;
  shT += dt; const tr = clamp(S.shake / 1.5, 0, 1), am = tr * tr;           // トラウマ方式：大きい衝撃ほど強く、すぐ収まる
  const n = (f, p) => Math.sin(shT * f + p) + 0.55 * Math.sin(shT * f * 2.3 + p * 1.7);
  cam.position.set(E.pos.x + sx * CD + n(31, 0.3) * am * 1.5, 5.8 + n(43, 1.1) * am * 1.1 - am * 0.6, E.pos.z + cz * CD);
  cam.lookAt(E.pos.x, 30, E.pos.z);
  cam.rotateZ(n(27, 2.1) * am * 0.05); cam.rotateX(n(37, 0.7) * am * 0.025); cam.rotateY(n(33, 1.9) * am * 0.025);
  const fov = 54 + am * 2.2; if (Math.abs(cam.fov - fov) > 0.01) { cam.fov = fov; cam.updateProjectionMatrix(); }
  skyMesh.rotation.y = S.thetaC; scene.environmentRotation.y = S.thetaC;
  sun.position.copy(sunBase).applyAxisAngle(YAXIS, S.thetaC).add(E.pos); sun.target.position.copy(E.pos);
}
let shT = 0, fxT = 1.5;
const YAXIS = new THREE.Vector3(0, 1, 0);
function finish(kind) {
  if (S.phase === 'end') return; S.phase = 'end';
  const lb = brokenLegs(); let title, desc;
  if (kind === 'win') { title = '任務成功'; desc = `ガルム撃破！<br><br>経験 +300<br>素材：冷却コア ×1　多層装甲板 ×${2 + lb}<br>撃墜したミサイル ${S.stats.missilesDown}`; }
  else { title = '任務失敗'; desc = `予備機が尽きた<br><br>持ち帰り：経験 +${60 + lb * 30}　多層装甲板 ×${lb}<br>動力部の残り ${Math.round(parts.core.hp / parts.core.max * 100)}%`; }
  S.result = kind; $('endT').textContent = title; $('endT').style.color = kind === 'win' ? '#e8b94f' : '#c85a3a'; $('endD').innerHTML = desc; $('ovEnd').style.display = 'flex';
}

// ================= ピクトグラム（塗りつぶし・48グリッド・単色） =================
const IC = {
  robot: '<path d="M21 3h6v5h10a3 3 0 0 1 3 3v21a3 3 0 0 1-3 3H11a3 3 0 0 1-3-3V11a3 3 0 0 1 3-3h10z"/><rect x="12" y="15" width="24" height="6" class="cut"/><rect x="10" y="37" width="10" height="8"/><rect x="28" y="37" width="10" height="8"/>',
  ar: '<path d="M2 21h8v-3h28v6h8v5H38l-3 2H24l-2 12h-8l2-12H10v6l-8 2z"/><rect x="16" y="11" width="12" height="5"/>',
  sn: '<path d="M1 24h44v4H33v3H20l-1 4h-6l1-4H8l-7 4z"/><rect x="14" y="14" width="22" height="7"/><circle cx="14" cy="17.5" r="4.5"/><circle cx="36" cy="17.5" r="4"/>',
  bomb: '<circle cx="22" cy="28" r="14"/><rect x="28" y="8" width="5" height="12" transform="rotate(35 30 14)"/><path d="M38 4l2 5 5 1-4 3 1 5-4-3-5 2 2-5-3-4 5 0z"/>',
  missile: '<path d="M24 2l7 12v22H17V14z"/><path d="M17 26L8 40l9-2zM31 26l9 14-9-2z"/><path d="M19 38h10l-5 9z"/>',
  laser: '<rect x="2" y="21" width="44" height="6"/><rect x="8" y="14" width="32" height="3"/><rect x="8" y="31" width="32" height="3"/><rect x="14" y="8" width="20" height="2"/><rect x="14" y="38" width="20" height="2"/>',
  warn: '<path d="M24 3l23 41H1z"/><rect x="21.5" y="16" width="5" height="15" class="cut"/><circle cx="24" cy="37" r="3" class="cut"/>',
  target: '<path fill-rule="evenodd" d="M24 4a20 20 0 1 0 0 40a20 20 0 0 0 0-40zm0 7a13 13 0 1 1 0 26a13 13 0 0 1 0-26z"/><circle cx="24" cy="24" r="6"/><rect x="22" y="0" width="4" height="9"/><rect x="22" y="39" width="4" height="9"/><rect x="0" y="22" width="9" height="4"/><rect x="39" y="22" width="9" height="4"/>',
  core: '<path fill-rule="evenodd" d="M24 4a20 20 0 1 0 0 40a20 20 0 0 0 0-40zm0 9a11 11 0 1 1 0 22a11 11 0 0 1 0-22z"/><circle cx="24" cy="24" r="6"/>',
  turret: '<path d="M8 38h32l-5-14H13z"/><rect x="22" y="6" width="5" height="20"/>',
  rail: '<path d="M30 2L10 28h12l-4 18 22-28H27z"/>',
  air: '<path d="M24 2l4 14 18 10v5l-18-4-2 10 7 5v3l-9-2-9 2v-3l7-5-2-10-18 4v-5l18-10z"/>',
  chevR: '<path d="M10 6l22 18-22 18v-9l12-9-12-9zM26 6l20 18-20 18v-9l10-9-10-9z"/>',
  hitX: '<path d="M6 6l6-4 12 12 12-12 6 4-12 12 12 12-6 4-12-12-12 12-6-4 12-12z"/>',
  shield: '<path d="M24 3l18 6v14c0 10-8 18-18 22C14 41 6 33 6 23V9z"/>',
  star: '<path d="M24 2l5 15 15-1-12 9 5 15-13-9-13 9 5-15-12-9 15 1z"/>',
  swipe: '<path d="M2 24l12-10v7h20v-7l12 10-12 10v-7H14v7z"/>',
  hold: '<circle cx="24" cy="24" r="8"/><path fill-rule="evenodd" d="M24 4a20 20 0 1 0 0 40a20 20 0 0 0 0-40zm0 5a15 15 0 1 1 0 30a15 15 0 0 1 0-30z"/>'
};
const ic = (n, cls = '') => `<svg class="ic ${cls}" viewBox="0 0 48 48" fill="currentColor">${IC[n]}</svg>`;
const walkerSvg = `<svg viewBox="0 0 48 48" class="wsil"><polygon id="p_turret" points="18,12 30,12 28,19 20,19"/><rect id="p_barrel" x="22" y="3" width="4" height="10"/><polygon id="p_hull" points="8,19 40,19 36,29 12,29"/><circle id="p_core" cx="24" cy="31.5" r="4.6"/><polygon id="p_l0" points="10,27 15,27 8,45 3,45"/><polygon id="p_l1" points="33,27 38,27 45,45 40,45"/><polygon id="p_l2" points="16,28 21,28 18,45 13,45"/><polygon id="p_l3" points="27,28 32,28 35,45 30,45"/></svg>`;

// ================= HUD =================
$('hud-robot').innerHTML = ic('robot', 'big');
$('hud-res').innerHTML = [0, 1, 2].map(i => `<span id="ru${i}">${ic('robot')}</span>`).join('');
$('hud-enemy').innerHTML = walkerSvg;

$('bAR').innerHTML = ic('ar') + '<div class="ring" id="rAR"></div>'; $('bSN').innerHTML = ic('sn') + '<div class="ring" id="rSN"></div>';
$('bAir').innerHTML = ic('air') + '<div class="cd" id="cdAir"></div><em>Q</em>'; $('bRail').innerHTML = ic('rail') + '<div class="cd" id="cdRail"></div><em>W</em>';
$('dirL').innerHTML = ic('chevR'); $('dirR').innerHTML = ic('chevR');
$('howIcons').innerHTML = `<div>${ic('swipe')}<span>ローリング</span></div><div>${ic('hold')}<span>長押し 射撃</span></div><div>${ic('ar')}${ic('sn')}<span>武器切替</span></div><div>${ic('core', 'amber')}<span>露出を狙え</span></div>`;
const els = { rl: $('rlMark'), hp: $('hpBar'), heat: $('heatBar'), scope: $('scope'), mark: $('aimMark'), hm: $('hm'), flash: $('flash'), cdA: $('cdAir'), cdR: $('cdRail'), bA: $('bAir'), bR: $('bRail'), bAR: $('bAR'), bSN: $('bSN'), rAR: $('rAR'), rSN: $('rSN'), core: $('coreBar'), dirL: $('dirL'), dirR: $('dirR'), wr: $('worldIcons') };
const pidIds = ['hull', 'turret', 'barrel', 'l0', 'l1', 'l2', 'l3', 'core'].map(k => $('p_' + k));
const pEl = { hull: $('p_hull'), turret: $('p_turret'), barrel: $('p_barrel'), l0: $('p_l0'), l1: $('p_l1'), l2: $('p_l2'), l3: $('p_l3'), core: $('p_core') };
const hpColor = (r, broken) => broken ? '#2a2a2a' : `hsl(${Math.round(r * 110)},62%,${44 + (r < 0.4 ? 6 : 0)}%)`;
const wIcons = []; // 世界に貼るアイコン（DOM）
function worldIcon(id, html, cls = '') { let e = document.getElementById(id); if (!e) { e = document.createElement('div'); e.id = id; e.className = 'wi ' + cls; e.innerHTML = html; els.wr.appendChild(e); } return e; }
const projV = new THREE.Vector3();
function placeWorld(el, wx, wy, wz, scaleByDist = false, clampEdge = false) {
  projV.set(wx, wy, wz).project(cam); let x = (projV.x + 1) / 2 * W, y = (1 - projV.y) / 2 * H; const behind = projV.z > 1;
  if (clampEdge) { x = clamp(x, W * 0.1, W * 0.9); y = clamp(y, H * 0.12, H * 0.8); }
  if (behind) { el.style.display = 'none'; return; }
  el.style.display = 'block'; el.style.left = x + 'px'; el.style.top = y + 'px';
  if (scaleByDist) { const d = Math.hypot(wx - cam.position.x, wz - cam.position.z); el.style.setProperty('--s', clamp(70 / d * 1.4, 0.45, 1.4)); }
}
let wiOn = {};
function hud() {
  els.hp.style.width = S.hp + '%'; els.hp.style.background = S.hp > 50 ? '#e8f1f0' : S.hp > 25 ? '#f2b24a' : '#ff6a4a'; $('frNum').textContent = String(Math.round(S.hp * 84.58)).padStart(4, '0');
  { let a = 0, b = 0; for (const k of ['leg0', 'leg1', 'leg2', 'leg3', 'turret']) { a += parts[k].hp; b += parts[k].max; } $('enHp').style.width = (a / b * 100) + '%'; }
  const cur = clamp(3 - S.units, 0, 2);
  for (let i = 0; i < 3; i++) { const e = $('ru' + i); e.className = i < cur ? 'lost' : i === cur ? 'now' : ''; }
  // 敵のシルエット：部位ごとのHPで色分け
  for (const k of [0, 1, 2, 3]) { const p = parts['leg' + k]; pEl['l' + k].style.fill = hpColor(p.hp / p.max, p.broken); }
  pEl.turret.style.fill = pEl.barrel.style.fill = hpColor(parts.turret.hp / parts.turret.max, parts.turret.broken); pEl.hull.style.fill = '#6c6f70';
  pEl.core.style.fill = E.exposed ? '#ffc860' : '#e8a030';
  els.core.style.width = (parts.core.hp / parts.core.max * 100) + '%';
  const sn = S.weapon === 'sn';
  const snP = 100 - clamp(S.snT / WEAPON.sn.reload, 0, 1) * 100, arP = S.reloadT > 0 ? (1 - S.reloadT / WEAPON.ar.reload) * 100 : 100;
  els.heat.style.width = (sn ? snP : arP) + '%'; els.heat.style.background = sn ? '#8fd0ff' : S.reloadT > 0 ? '#6fb8ff' : S.ammo < 12 ? '#c85a3a' : '#c9a35a'; $('heat').classList.toggle('sn', sn);
  els.bAR.classList.toggle('on', !sn); els.bSN.classList.toggle('on', sn);
  els.rSN.style.setProperty('--p', snP); els.rAR.style.setProperty('--p', arP);
  const rl = S.aim.on;
  els.rl.style.filter = S.lockFlash > 0 ? 'hue-rotate(-45deg) saturate(2) brightness(1.7)' : ''; els.mark.style.opacity = S.lockFlash > 0 ? 0.35 : 1;
  els.rl.style.display = rl ? 'block' : 'none'; if (rl) { els.rl.style.left = S.aim.x + 'px'; els.rl.style.top = S.aim.y + 'px'; els.rl.style.setProperty('--p', sn ? snP : arP); }
  els.scope.style.setProperty('--f', S.scopeFlash);
  if (sn && S.aim.on) { const sz = 250 * W / 720; els.scope.style.left = clamp(S.aim.x - sz / 2, 0, W - sz) + 'px'; els.scope.style.top = clamp(S.aim.y - sz / 2, 0, H - sz) + 'px'; els.scope.style.transform = 'none'; els.scope.style.width = els.scope.style.height = sz + 'px'; }
  els.scope.style.display = (S.aim.on && sn) ? 'block' : 'none';
  els.mark.style.display = S.aim.on ? 'block' : 'none'; els.mark.className = 'abs ' + (sn ? 'mk sn' : 'mk');
  if (S.aim.on) { els.mark.style.left = S.aim.x + 'px'; els.mark.style.top = S.aim.y + 'px'; }
  // ヒットマーカー
  if (S.hit.t > 0 && S.aim.on) { const k = S.hit.kind; els.hm.style.display = 'block'; els.hm.style.left = S.aim.x + 'px'; els.hm.style.top = S.aim.y + 'px'; els.hm.dataset.k = k; if (els.hm._k !== k) { els.hm._k = k; els.hm.innerHTML = ic(k === 'block' ? 'shield' : k === 'core' || k === 'kill' ? 'star' : k === 'armor' ? 'hitX' : 'hitX'); } els.hm.style.opacity = clamp(S.hit.t / 0.25, 0, 1); } else els.hm.style.display = 'none';
  els.flash.style.opacity = S.hurtFlash;
  for (const [cd, k, b] of [[els.cdA, 'air', els.bA], [els.cdR, 'rail', els.bR]]) { const max = k === 'air' ? 18 : 28; cd.style.height = (S.cd[k] > 0 ? S.cd[k] / max * 100 : 0) + '%'; b.classList.toggle('rdy', S.cd[k] <= 0); }
  els.dirL.style.opacity = S.dir < 0 ? 0.9 : 0.15; els.dirR.style.opacity = S.dir > 0 ? 0.9 : 0.15;
  // --- 世界に貼る警告アイコン ---
  const show = {};
  if (S.phase === 'play') {
    if (E.state === 'bomb_warn') E.circles.forEach((c, i) => { const e = worldIcon('wb' + i, ic('warn', 'red') + ic('bomb', 'sm')); placeWorld(e, c.x, 4, c.z, true); show['wb' + i] = 1; });
    if (E.state === 'laser_warn' || E.state === 'laser_sweep') {
      const L = E.laser; const e = worldIcon('wl', ic('warn', 'red') + ic('laser', 'sm')); const a = E.state === 'laser_warn' ? L.phi0 : L.phi; const p = orbitPos(a);
      placeWorld(e, p.x, 6, p.z, false, true); show.wl = 1;
      const ar = worldIcon('wla', ic('chevR', 'red'), 'arrow'); placeWorld(ar, p.x, 6, p.z, false, true); ar.style.transform = `translate(-50%,-50%) scale(${1}) scaleX(${(L.phi1 > L.phi0 ? 1 : -1) * (S.thetaC !== undefined ? 1 : 1)})`; show.wla = 1;
      // 画面上の進行方向に合わせて矢印を反転（ワールドの角度増加＝画面右）
      ar.style.transform = `translate(-50%,-50%) scaleX(${L.phi1 > L.phi0 ? 1 : -1})`; ar.style.marginTop = '70px';
    }
    if (E.state === 'missile_warn') { const e = worldIcon('wm0', ic('warn', 'red') + ic('missile', 'sm')); const tp = turretG.getWorldPosition(projV.clone()); placeWorld(e, tp.x, tp.y + 6, tp.z, true); show.wm0 = 1; }
    missiles.forEach((m, i) => { if (m.alive) { const e = worldIcon('wmi' + i, ic('warn', 'red'), 'tiny'); placeWorld(e, m.pos.x, m.pos.y + 3, m.pos.z, true); show['wmi' + i] = 1; } });
    if (E.exposed) { const e = worldIcon('wx', ic('target', 'amber') + '<div class="timer" id="wxT"></div>'); const cp = coreMesh.getWorldPosition(projV.clone()); placeWorld(e, cp.x, cp.y, cp.z, true); show.wx = 1; $('wxT').style.setProperty('--p', 100 - clamp(E.t / E.exposeDur, 0, 1) * 100); }
  }
  for (const id of Object.keys(wiOn)) if (!show[id]) { const e = document.getElementById(id); if (e) e.style.display = 'none'; }
  wiOn = show;
}

// ================= スコープ描画（本編の後処理なし・低コスト） =================
const scopeRT = new THREE.WebGLRenderTarget(256, 256, { colorSpace: THREE.SRGBColorSpace });
const scopeScene = new THREE.Scene(), scopeQuadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
scopeScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: { t: { value: scopeRT.texture } }, depthTest: false, depthWrite: false, toneMapped: false,
  vertexShader: 'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}',
  fragmentShader: 'uniform sampler2D t;varying vec2 v;void main(){if(length(v-.5)>.5)discard;gl_FragColor=texture2D(t,v);gl_FragColor.rgb*=.85;\n#include <colorspace_fragment>\n}' })));
function renderScope() {
  if (!(S.aim.on && S.weapon === 'sn')) return;
  const u = W / 720, size = Math.floor(250 * u), left = Math.floor(clamp(S.aim.x - size / 2, 0, W - size)), top = Math.floor(clamp(S.aim.y - size / 2, 0, H - size));
  aimRay(S.aim.x, S.aim.y);
  const kd = ray.ray.direction.clone(); kd.y += S.kick * 0.006; scopeCam.position.copy(cam.position); scopeCam.lookAt(cam.position.clone().add(kd)); scopeCam.fov = 4.5; scopeCam.updateProjectionMatrix();
  const px = Math.max(64, Math.floor(size * renderer.getPixelRatio()));
  if (scopeRT.width !== px) scopeRT.setSize(px, px);
  const bs = renderer.shadowMap.autoUpdate; renderer.setRenderTarget(scopeRT); renderer.render(scene, scopeCam); renderer.setRenderTarget(null);
  renderer.setScissorTest(true); renderer.setViewport(left, H - top - size, size, size); renderer.setScissor(left, H - top - size, size, size);
  const ac = renderer.autoClear; renderer.autoClear = false; renderer.render(scopeScene, scopeQuadCam); renderer.autoClear = ac;
  renderer.setScissorTest(false); renderer.setViewport(0, 0, W, H);
}

// ================= 後処理 =================
function initComposer() {
  composer = new EffectComposer(renderer); composer.setPixelRatio(renderer.getPixelRatio());
  if (Q.has('toon')) {   // 深度付きでシーンを描いてから合成チェーンへコピー（線の対象を判定するため）
    const sz = renderer.getDrawingBufferSize(new THREE.Vector2());
    const sceneRT = new THREE.WebGLRenderTarget(sz.x, sz.y, { type: THREE.HalfFloatType, depthTexture: new THREE.DepthTexture(sz.x, sz.y) });
    window.__sceneRT = sceneRT;
    composer.addPass({ enabled: true, needsSwap: false, clear: false, renderToScreen: false, isPass: true,
      setSize() { const v = renderer.getDrawingBufferSize(new THREE.Vector2()); sceneRT.setSize(v.x, v.y); },
      render(r) { r.setRenderTarget(sceneRT); r.clear(); r.render(scene, cam); }, dispose() {} });
    const cp = new ShaderPass({ uniforms: { src: { value: sceneRT.texture } }, vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: 'uniform sampler2D src;varying vec2 vUv;void main(){gl_FragColor=texture2D(src,vUv);}' }, 'none');
    cp.uniforms.src.value = sceneRT.texture; composer.addPass(cp);
  } else composer.addPass(new RenderPass(scene, cam));
  if (!MOBILE) composer.addPass(new UnrealBloomPass(new THREE.Vector2(W / 2, H / 2), 0.5, 0.8, 0.85));
  composer.addPass(new ShaderPass({
    uniforms: { tDiffuse: { value: null } },
    vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
    fragmentShader: `uniform sampler2D tDiffuse;varying vec2 vUv;
      float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
      void main(){vec2 uv=vUv;vec2 d=uv-.5;float r=dot(d,d);vec3 c=texture2D(tDiffuse,uv).rgb;
        float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,.82);c=c*vec3(1.04,1.0,.94)+vec3(.0,.004,.012);
        c*=1.-smoothstep(.12,.62,r)*.6;c+=(h(uv*vec2(720.,1280.)+fract(c.r*7.))-.5)*.03;gl_FragColor=vec4(c,1.);}`
  }));
  composer.addPass(new OutputPass());
  if (Q.has('toon')) {   // トゥーン+輪郭線（試験）: ?toon=4&line=1.2&ink=1&cool=1 ／ 線はガルム・味方・飛翔体のみ（空と地面は除外）
    const tp = new ShaderPass({
      uniforms: { tDiffuse: { value: null }, tDepth: { value: null }, res: { value: new THREE.Vector2(W, H) }, bands: { value: 4 }, lw: { value: 1.2 }, ink: { value: 1 }, cool: { value: 1 },
        pInv: { value: cam.projectionMatrixInverse }, cW: { value: cam.matrixWorld } },
      vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `uniform sampler2D tDiffuse,tDepth;uniform vec2 res;uniform float bands,lw,ink,cool;uniform mat4 pInv,cW;varying vec2 vUv;
        float lum(vec3 c){return dot(c,vec3(.3,.59,.11));}
        float L(vec2 u){return lum(texture2D(tDiffuse,u).rgb);}
        float obj(vec2 u){float d=texture2D(tDepth,u).r;if(d>=.99999)return 0.;
          vec4 v=pInv*vec4(u*2.-1.,d*2.-1.,1.);v/=v.w;float wy=(cW*v).y;float dd=length(v.xyz);return step(.45+.012*dd,wy)*step(dd,700.);}
        void main(){vec3 c=texture2D(tDiffuse,vUv).rgb;vec2 o=lw/res;
          float tl=L(vUv+vec2(-o.x,o.y)),t=L(vUv+vec2(0.,o.y)),tr=L(vUv+vec2(o.x,o.y)),l=L(vUv+vec2(-o.x,0.)),r=L(vUv+vec2(o.x,0.)),bl=L(vUv+vec2(-o.x,-o.y)),b=L(vUv+vec2(0.,-o.y)),br=L(vUv+vec2(o.x,-o.y));
          float gx=-tl-2.*l-bl+tr+2.*r+br,gy=-tl-2.*t-tr+bl+2.*b+br;float e=smoothstep(.10,.28,length(vec2(gx,gy)));
          float m=max(max(obj(vUv),max(obj(vUv+vec2(o.x,0.)),obj(vUv-vec2(o.x,0.)))),max(obj(vUv+vec2(0.,o.y)),obj(vUv-vec2(0.,o.y))));
          float y=lum(c)+1e-4;float q=(floor(y*bands)+smoothstep(.35,.65,fract(y*bands)))/bands;
          q=mix(y,q,.85);c*=q/y;
          // 冷色・低彩度・やや暗く
          float g=lum(c);c=mix(vec3(g),c,mix(1.,.45,cool));c*=mix(vec3(1.),vec3(.80,.93,1.12),cool);c*=mix(1.,.82,cool);
          c=mix(c,vec3(.01,.012,.016),e*m*ink);gl_FragColor=vec4(c,1.);}`
    });
    tp.uniforms.bands.value = +Q.get('toon') || 4; tp.uniforms.lw.value = (+Q.get('line') || 1.2) * renderer.getPixelRatio(); if (Q.has('ink')) tp.uniforms.ink.value = +Q.get('ink'); if (Q.has('cool')) tp.uniforms.cool.value = +Q.get('cool');
    composer.addPass(tp); window.__toonPass = tp;
  }
  if (Q.has('pixel')) {   // ドット絵風（試験）: ?pixel=1.5&levels=7&edge=1
    const pp = new ShaderPass({
      uniforms: { tDiffuse: { value: null }, res: { value: new THREE.Vector2(W, H) }, pix: { value: 2 }, lv: { value: 7 }, edge: { value: 1 }, dth: { value: 1 } },
      vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
      fragmentShader: `uniform sampler2D tDiffuse;uniform vec2 res;uniform float pix,lv,edge,dth;varying vec2 vUv;
        float lum(vec3 c){return dot(c,vec3(.3,.59,.11));}
        float bayer(vec2 p){vec2 q=mod(p,4.);float a=mod(q.x,2.),b=mod(q.y,2.);float v=(a*2.+b*3.-a*b*2.)*4.;float x=floor(q.x/2.),y=floor(q.y/2.);v+=(x*2.+y*3.-x*y*2.);return (v+.5)/16.;}
        void main(){vec2 p=floor(vUv*res/pix);vec2 uv=(p+.5)*pix/res;vec3 c=texture2D(tDiffuse,uv).rgb;vec2 o=pix/res;
          float l=lum(c),e=max(max(abs(l-lum(texture2D(tDiffuse,uv+vec2(o.x,0.)).rgb)),abs(l-lum(texture2D(tDiffuse,uv-vec2(o.x,0.)).rgb))),max(abs(l-lum(texture2D(tDiffuse,uv+vec2(0.,o.y)).rgb)),abs(l-lum(texture2D(tDiffuse,uv-vec2(0.,o.y)).rgb))));
          c*=1.-smoothstep(.07,.2,e)*edge*.5;
          float L=lv-1.;if(dth<.5){float y=lum(c)+1e-4;float yq=floor(y*L+.5)/L;c=clamp(c*(yq/y),0.,1.);vec3 cq=floor(c*(L*.6)+.5)/(L*.6);c=mix(c,cq,.35);}else c=floor(c*L+bayer(p))/L;gl_FragColor=vec4(c,1.);}`
    });
    pp.uniforms.pix.value = (+Q.get('pixel') || 2) * renderer.getPixelRatio(); pp.uniforms.lv.value = +Q.get('levels') || 7; pp.uniforms.edge.value = Q.has('edge') ? +Q.get('edge') : 1; if (Q.has('dither')) pp.uniforms.dth.value = +Q.get('dither');
    composer.addPass(pp); window.__pixPass = pp;
  }
}
reset(); initComposer(); layout(); addEventListener('resize', layout);
let last = performance.now();
let errShown = 0, shF = 0;
function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  try {
    step(dt); hud();
    if (DEBUG && window.__camFn) window.__camFn(cam, E, hull, turretG, coreMesh, scene);
    if (!NORENDER) { if ((shF++ & 1) === 0) renderer.shadowMap.needsUpdate = true; if (DEBUG) renderer.info.reset(); if (window.__toonPass) { const u = window.__toonPass.uniforms; u.tDepth.value = window.__sceneRT.depthTexture; u.pInv.value.copy(cam.projectionMatrixInverse); u.cW.value.copy(cam.matrixWorld); } { const d = sun.position.clone().sub(sun.target.position).normalize(); VX.sunDir.copy(d); const k = sun.intensity / Math.PI; VX.sunCol.set(sun.color.r * k, sun.color.g * k, sun.color.b * k); VX.fogCol.set(scene.fog.color.r, scene.fog.color.g, scene.fog.color.b); VX.fogD = scene.fog.density; } composer.render(); if (DEBUG) window.__info = { calls: renderer.info.render.calls, tris: renderer.info.render.triangles }; renderScope(); }
  } catch (e) {
    console.error(e);
    if (errShown++ < 1) { const d = document.createElement('div'); d.style.cssText = 'position:absolute;left:8px;right:8px;bottom:120px;color:#f96;font:11px monospace;z-index:99;pointer-events:none;word-break:break-all'; d.textContent = 'ERR ' + (e && e.stack || e).toString().slice(0, 300); stage.appendChild(d); }
  }
}
requestAnimationFrame(frame);

// ================= デバッグ用 =================
if (DEBUG) {
  const wp = new THREE.Vector3();
  const toScreen = v => { cam.updateMatrixWorld(); const p = v.clone().project(cam); return [(p.x + 1) / 2 * W, (1 - p.y) / 2 * H]; };
  window.G = {
    S, get E() { return E; }, breakPart, footY: i => legFoot[i].getWorldPosition(new THREE.Vector3()).y, footXZ: i => { const v = legFoot[i].getWorldPosition(new THREE.Vector3()); return [v.x, v.z]; }, explosion, shockwave, legs, KNEE_L, smokers, parts, missiles, R, RP, roll, useSupport, startGame, step, hud, setWeapon: w => { if (S.weapon !== w) setWeapon(w); }, releaseFire, WEAPON, ROLL_DUR, V_ORBIT,
    setAim: (x, y, on = true) => setAim(x, y, on), toScreen, orbitPos, angDiff,
    robotScreen() { return toScreen(RP.clone().add(new THREE.Vector3(0, 1.5, 0))); },
    partScreen(name) { const m = hitMeshes.find(o => o.userData.part === name) || coreMesh; if (name.startsWith('leg')) { const i = +name[3]; legKnee[i].getWorldPosition(wp); } else if (name === 'core') coreMesh.getWorldPosition(wp); else m.getWorldPosition(wp); return toScreen(wp); },
    aimAt(name) { const [x, y] = this.partScreen(name); setAim(x, y, true); },
    aimMissile(m) { const [x, y] = toScreen(m.pos); setAim(x, y, true); },
    pick: (x, y) => { const h = raycastPart(x, y); return h ? h.object.userData.part : null; },
    walkerPos: () => E.pos.clone()
  };
}
