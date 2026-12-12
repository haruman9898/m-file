import * as THREE from 'three';
import { EffectComposer } from './addons/postprocessing/EffectComposer.js';
import { RenderPass } from './addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from './addons/postprocessing/ShaderPass.js';
import { OutputPass } from './addons/postprocessing/OutputPass.js';

const Q = new URLSearchParams(location.search);
const DEBUG = Q.has('debug'), NORENDER = Q.has('norender');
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
  if (renderer) { renderer.setSize(W, H); composer.setSize(W, H); cam.aspect = W / H; cam.updateProjectionMatrix(); }
}

// ================= レンダラ =================
const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 1.5));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.shadowMap.autoUpdate = false;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.85;
stage.insertBefore(renderer.domElement, stage.firstChild);
const scene = new THREE.Scene();
scene.fog = new THREE.FogExp2(0x9a7d62, 0.0042);
const cam = new THREE.PerspectiveCamera(60, 9 / 16, 0.1, 4000);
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
    c+=vec3(1.,.62,.28)*pow(s,24.)*.9 + vec3(1.,.8,.5)*pow(s,400.)*3.;
    gl_FragColor=vec4(c,1.);}`
});
scene.add(new THREE.Mesh(new THREE.SphereGeometry(3000, 24, 12), skyMat));
{
  const pm = new THREE.PMREMGenerator(renderer);
  const es = new THREE.Scene(); es.add(new THREE.Mesh(new THREE.SphereGeometry(50, 24, 12), skyMat));
  scene.environment = pm.fromScene(es, 0.02).texture; scene.environmentIntensity = 0.9;
}
const sun = new THREE.DirectionalLight(0xffb77a, 4.2);
sun.position.set(-350, 140, -900); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -90, right: 90, top: 90, bottom: -90, near: 1, far: 2400 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.5;
sun.target.position.set(0, 0, -60);
scene.add(sun, sun.target, new THREE.HemisphereLight(0x6a7f9a, 0x3a2e24, 0.7));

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
const gh = (x, z) => Math.sin(x * 0.011) * Math.cos(z * 0.013) * 1.6 + Math.sin(x * 0.05 + z * 0.03) * 0.35;
{
  const g = new THREE.PlaneGeometry(2400, 2400, 150, 150); g.rotateX(-Math.PI / 2);
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), z = pos.getZ(i); const flat = clamp(Math.hypot(x, z + 10) / 40, 0, 1); pos.setY(i, gh(x, z) * flat); }
  g.computeVertexNormals();
  const ground = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ ...pbr('aerial_mud_1', 700, 0x5d544d), roughness: 1, metalness: 0, normalScale: new THREE.Vector2(1.5, 1.5) }));
  ground.receiveShadow = true; scene.add(ground);
  // 岩（1ドローコール）
  let sd = 7; const rnd = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
  const rocks = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(1, 1), new THREE.MeshStandardMaterial({ ...pbr('rock_wall_08', 1, 0x5a524a), metalness: 0, roughness: 1 }), 70);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler();
  for (let i = 0; i < 70; i++) {
    let x = (rnd() - 0.5) * 300, z = 40 - rnd() * 300; if (Math.abs(x) < 9 && z > -8) x += 18;
    const s = 0.5 + rnd() ** 2 * 4;
    e.set(rnd() * 3, rnd() * 3, rnd() * 3); q.setFromEuler(e);
    m4.compose(new THREE.Vector3(x, gh(x, z) + s * 0.3, z), q, new THREE.Vector3(s, s * 0.6, s)); rocks.setMatrixAt(i, m4);
  }
  rocks.castShadow = rocks.receiveShadow = true; scene.add(rocks);
}

// ================= 巨大兵器 =================
const walker = new THREE.Group(); scene.add(walker);
const hitMeshes = [];
const parts = {};
function cyl(r1, r2, len, mat, seg = 16) { const g = new THREE.CylinderGeometry(r1, r2, len, seg); g.translate(0, len / 2, 0); return new THREE.Mesh(g, mat); }
function bevelBox(w, h, d, b, mat) { const s = new THREE.Shape(); const x = w / 2, y = h / 2; s.moveTo(-x, -y); s.lineTo(x, -y); s.lineTo(x, y); s.lineTo(-x, y); s.closePath(); const g = new THREE.ExtrudeGeometry(s, { depth: d - b * 2, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 2 }); g.translate(0, 0, -(d - b * 2) / 2); return new THREE.Mesh(g, mat); }
function addTo(parent, m, part) { m.castShadow = true; m.receiveShadow = true; parent.add(m); m.userData.part = part; m.userData.mat0 = m.material; hitMeshes.push(m); return m; }

const legs = [];
function makeLeg(idx, sx, sz, yaw) {
  const leg = new THREE.Group(); leg.position.set(sx, 0, sz); leg.rotation.y = yaw; walker.add(leg); legs.push(leg);
  const P = 'leg' + idx;
  const hip = new THREE.Vector3(0, 52, 0), knee = new THREE.Vector3(26, 36, 0), foot = new THREE.Vector3(38, 0, 0);
  const seg = (a, b, r1, r2, mat) => { const d = b.clone().sub(a), len = d.length(); const m = cyl(r1, r2, len, mat, 8); m.position.copy(a); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return addTo(leg, m, P); };
  seg(hip, knee, 4.2, 3.4, armorMat2); seg(knee, foot.clone().setY(3), 3.2, 2.6, armorMat);
  for (const p of [hip, knee]) {
    const j = addTo(leg, new THREE.Mesh(new THREE.SphereGeometry(5.2, 20, 14), darkMetal), P); j.position.copy(p);
    const ring = addTo(leg, new THREE.Mesh(new THREE.TorusGeometry(5.6, 0.9, 8, 28), hazardMat), P); ring.position.copy(p); ring.rotation.y = Math.PI / 2;
  }
  for (const k of [-1, 1]) {
    const a = new THREE.Vector3(2, 56, k * 5), b = new THREE.Vector3(24, 42, k * 5.5); const d = b.clone().sub(a);
    const sl = seg(a, b, 0.7, 0.7, pistonMat);
    const outer = cyl(1.3, 1.3, d.length() * 0.55, darkMetal, 10); outer.position.copy(a); outer.quaternion.copy(sl.quaternion); addTo(leg, outer, P);
  }
  for (let i = 0; i < 5; i++) {
    const t = (i + 0.5) / 5, p = hip.clone().lerp(knee, t);
    for (const sgn of [-1, 1]) { const pl = addTo(leg, bevelBox(5, 5.4, 0.7, 0.18, armorMat), P); pl.position.copy(p).add(new THREE.Vector3(0, 0, sgn * (3.6 - t))); }
  }
  const pad = addTo(leg, bevelBox(18, 3, 18, 0.9, armorMat2), P); pad.rotation.x = Math.PI / 2; pad.position.set(foot.x, 2.2, 0);
  const pad2 = addTo(leg, bevelBox(14, 2, 14, 0.7, hazardMat), P); pad2.rotation.x = Math.PI / 2; pad2.position.set(foot.x, 0.8, 0);
}
makeLeg(0, -38, -22, Math.PI); makeLeg(1, 40, -20, 0); makeLeg(2, -38, 22, Math.PI); makeLeg(3, 40, 20, 0);

const hull = new THREE.Group(); hull.position.y = 58; walker.add(hull);
const turretG = new THREE.Group(); turretG.position.set(0, 17, 0); turretG.rotation.y = 0.15; hull.add(turretG);
const hatches = [];
let coreMesh, coreLight, turretEye;
{
  const sh = new THREE.Shape(); const R = 34; for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + Math.PI / 6; (i ? sh.lineTo : sh.moveTo).call(sh, Math.cos(a) * R * 1.25, Math.sin(a) * R); } sh.closePath();
  const g = new THREE.ExtrudeGeometry(sh, { depth: 12, bevelEnabled: true, bevelSize: 2, bevelThickness: 2, bevelSegments: 3 }); g.rotateX(Math.PI / 2); g.translate(0, 8, 0);
  addTo(hull, new THREE.Mesh(g, armorMat2), 'hull');
  const top = addTo(hull, bevelBox(46, 10, 40, 1.2, armorMat), 'hull'); top.rotation.x = Math.PI / 2; top.position.set(0, 12, 0);
  for (let i = 0; i < 14; i++) { const a = i / 14 * Math.PI * 2; const b = addTo(hull, bevelBox(9, 5, 5, 0.5, i % 3 ? armorMat : hazardMat), 'hull'); b.rotation.x = Math.PI / 2; b.position.set(Math.cos(a) * 41, 7, Math.sin(a) * 33); b.rotation.z = -a; }
  const tb = addTo(turretG, bevelBox(26, 12, 24, 1.4, armorMat), 'turret'); tb.rotation.x = Math.PI / 2; tb.position.y = 5;
  const cannon = addTo(turretG, cyl(3.4, 2.8, 70, darkMetal, 20), 'turret'); cannon.rotation.x = -Math.PI / 2 + 0.05; cannon.position.set(0, 6, -10);
  for (let i = 0; i < 4; i++) { const ring = addTo(turretG, new THREE.Mesh(new THREE.TorusGeometry(3.9, 0.6, 8, 20), armorMat2), 'turret'); ring.position.set(0, 6.2, -24 - i * 12); }
  addTo(turretG, bevelBox(8, 6, 10, 0.6, darkMetal), 'turret').position.set(0, 6.4, -78);
  turretEye = addTo(turretG, new THREE.Mesh(new THREE.SphereGeometry(1.7, 14, 10), redGlow.clone()), 'turret'); turretEye.position.set(0, 7, -13.5);
  const cav = addTo(hull, new THREE.Mesh(new THREE.CylinderGeometry(15, 12, 7, 6), darkMetal), 'hull'); cav.position.y = -4;
  coreMesh = addTo(hull, new THREE.Mesh(new THREE.SphereGeometry(5.5, 28, 18), coreMat.clone()), 'core'); coreMesh.position.y = -6.8;
  coreLight = new THREE.PointLight(0xff7a2a, 0, 90, 2); coreLight.position.set(0, -9, 0); hull.add(coreLight);
  // 動力部のハッチ（見た目のみ・開閉）
  for (let i = 0; i < 4; i++) { const a = i / 4 * Math.PI * 2; const h = new THREE.Mesh(bevelBox(9, 1.4, 8, 0.3, armorMat2).geometry, armorMat2); h.castShadow = true; h.userData.a = a; h.position.set(Math.cos(a) * 4, -12.2, Math.sin(a) * 4); h.rotation.y = -a; hull.add(h); hatches.push(h); }
  for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + 0.3; const l = addTo(hull, new THREE.Mesh(new THREE.SphereGeometry(0.9, 8, 6), redGlow), 'hull'); l.position.set(Math.cos(a) * 44, 11, Math.sin(a) * 36); }
}
const WALKER_Z = -92, WS = 0.55;
walker.position.set(0, 0, WALKER_Z); walker.rotation.y = 0.35; walker.scale.setScalar(WS);
const smokeTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'); const gr = g.createRadialGradient(32, 32, 2, 32, 32, 31); gr.addColorStop(0, 'rgba(255,255,255,.9)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();

// ================= 自機ロボット（仮造形・後ろ姿） =================
const robot = new THREE.Group(); scene.add(robot);
const rig = new THREE.Group(); rig.position.y = 1.7; robot.add(rig);
let muzzleObj;
{
  const add = (geo, mat, x, y, z) => { const o = new THREE.Mesh(geo, mat); o.position.set(x, y - 1.7 / 1.25, z); o.castShadow = true; o.receiveShadow = true; rig.add(o); return o; };
  const bx = (w, h, d) => new THREE.BoxGeometry(w, h, d);
  for (const s of [-1, 1]) { add(bx(0.42, 1.0, 0.5), armorMat2, s * 0.4, 0.5, 0); add(bx(0.55, 0.22, 0.85), darkMetal, s * 0.4, 0.11, -0.1); }
  add(bevelBox(1.4, 0.95, 0.9, 0.1, armorMat).geometry, armorMat, 0, 1.45, 0);
  add(bx(1.0, 0.85, 0.5), armorMat2, 0, 1.5, 0.65);
  add(new THREE.SphereGeometry(0.36, 14, 10), armorMat, 0, 2.08, 0);
  add(bx(0.5, 0.1, 0.05), amberMat, 0, 2.08, 0.34);
  add(new THREE.CylinderGeometry(0.025, 0.025, 1.1, 6), darkMetal, 0.35, 2.4, 0.72);
  add(new THREE.SphereGeometry(0.06, 8, 6), redGlow, 0.35, 2.97, 0.72);
  add(bx(0.3, 0.3, 0.8), armorMat2, 0.88, 1.55, -0.2);
  add(bx(0.26, 0.32, 1.2), darkMetal, 0.88, 1.55, -1.05);
  const barrel = add(new THREE.CylinderGeometry(0.06, 0.06, 0.9, 8), pistonMat, 0.88, 1.55, -1.95); barrel.rotation.x = Math.PI / 2;
  for (const s of [-1, 1]) add(bx(0.18, 0.1, 0.3), amberMat, s * 0.5, 1.95, 0.1);
  muzzleObj = new THREE.Object3D(); muzzleObj.position.set(0.88, 1.55 - 1.7 / 1.25, -2.45); rig.add(muzzleObj);
  rig.scale.setScalar(1.25);
}
const robotLight = new THREE.PointLight(0xff9a5a, 18, 12, 2); robotLight.position.set(0, 3, -2); robot.add(robotLight);

// ================= エフェクト =================
const fxScene = scene;
const flashPool = Array.from({ length: 28 }, () => { const m = new THREE.SpriteMaterial({ map: smokeTex, color: 0xffa050, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false }); const s = new THREE.Sprite(m); s.visible = false; fxScene.add(s); return { s, t: 1, life: 0.2, size: 1, grow: 1 }; });
let flashIdx = 0;
function flash(pos, size, life, color = 0xffa050, grow = 2) { const f = flashPool[flashIdx++ % flashPool.length]; f.s.position.copy(pos); f.s.material.color.setHex(color); f.t = 0; f.life = life; f.size = size; f.grow = grow; f.s.visible = true; }
const tracers = Array.from({ length: 16 }, () => { const mesh = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.05, 1), new THREE.MeshBasicMaterial({ color: 0xffb050, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false })); mesh.visible = false; fxScene.add(mesh); return { mesh, t: 1, life: 0.1, from: new THREE.Vector3(), to: new THREE.Vector3() }; });
let trIdx = 0;
function tracer(from, to) { const t = tracers[trIdx++ % tracers.length]; t.from.copy(from); t.to.copy(to); t.t = 0; t.mesh.visible = true; }
const discGeo = new THREE.CircleGeometry(1, 40).rotateX(-Math.PI / 2), ringGeo = new THREE.RingGeometry(0.93, 1, 48).rotateX(-Math.PI / 2);
const bombFx = Array.from({ length: 4 }, () => {
  const g = new THREE.Group();
  const d = new THREE.Mesh(discGeo, new THREE.MeshBasicMaterial({ color: 0xff2a10, transparent: true, opacity: 0.25, depthWrite: false, fog: false }));
  const r = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: 0xff5a30, transparent: true, opacity: 0.95, depthWrite: false, fog: false }));
  const b = new THREE.Mesh(new THREE.SphereGeometry(0.5, 10, 8), redGlow); const tr = cyl(0.12, 0.12, 6, new THREE.MeshBasicMaterial({ color: 0xff8040, transparent: true, opacity: 0.6, fog: false }), 6); tr.position.y = 0.4;
  b.add(tr); g.add(d, r); scene.add(g, b); g.visible = false; b.visible = false;
  return { g, d, r, b };
});
const laserBeam = new THREE.Mesh(new THREE.BoxGeometry(0.7, 24, 0.7), new THREE.MeshBasicMaterial({ color: 0xffd8b0, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
const laserHalo = new THREE.Mesh(new THREE.BoxGeometry(2.2, 24, 2.2), new THREE.MeshBasicMaterial({ color: 0xff3010, transparent: true, opacity: 0.35, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
const laserWarn = new THREE.Mesh(new THREE.BoxGeometry(26, 0.06, 0.9), new THREE.MeshBasicMaterial({ color: 0xff3a1a, transparent: true, opacity: 0.5, depthWrite: false, fog: false }));
const laserArrow = new THREE.Mesh(new THREE.ConeGeometry(0.9, 2.2, 3), new THREE.MeshBasicMaterial({ color: 0xff6a3a, fog: false }));
laserArrow.rotation.z = -Math.PI / 2;
laserBeam.visible = laserHalo.visible = laserWarn.visible = laserArrow.visible = false;
scene.add(laserBeam, laserHalo, laserWarn, laserArrow);
const boomLight = new THREE.PointLight(0xff8a3a, 0, 60, 2); scene.add(boomLight);
let boomT = 0;
function explosion(pos, size = 5) { for (let i = 0; i < 4; i++) flash(pos.clone().add(new THREE.Vector3((Math.random() - 0.5) * size * 0.6, Math.random() * size * 0.5, (Math.random() - 0.5) * size * 0.6)), size * (0.8 + Math.random() * 0.8), 0.5 + Math.random() * 0.3, i % 2 ? 0xff8a30 : 0xffd090, 2.2); boomLight.position.copy(pos).add(new THREE.Vector3(0, 3, 0)); boomLight.intensity = 900; boomT = 0.35; }

// ================= ゲーム状態 =================
const LANES = [-5, -2.5, 0, 2.5, 5];
const ROLL_DUR = 0.34;
const PART_MAX = { leg0: 250, leg1: 250, leg2: 250, leg3: 250, turret: 350, core: 800 };
const PART_NAME = { leg0: '脚', leg1: '脚', leg2: '脚', leg3: '脚', turret: '砲塔', core: '動力部', hull: '装甲' };
const S = {};
let E;
function reset() {
  Object.assign(S, {
    phase: 'title', t: 0, lane: 2, x: 0, rollT: -1, rollDir: 0, rollFrom: 0, rollTo: 0, rollCd: 0, inv: 0,
    hp: 100, unit: 0, units: 3, respawn: 0, alive: true, heat: 0, overheat: false, fireAcc: 0,
    aim: { on: false, x: 0, y: 0 }, cd: { air: 6, rail: 10 }, shake: 0, hurtFlash: 0, endT: 0, result: null,
    hitInfo: '', hitInfoT: 0, stats: { shots: 0, hits: 0, rolls: 0 }
  });
  E = { state: 'idle', t: -1.2, seq: 0, vol: 0, circles: [], laser: { dir: 1, hit: false, x: 0 }, exposed: false, exposeDur: 3, open: 0, dead: false, deadT: 0, bombDone: false };
  for (const k in PART_MAX) parts[k] = { hp: PART_MAX[k], max: PART_MAX[k], broken: false };
  turretG.traverse(o => { if (o.userData && o.userData.part === 'turret' && !hitMeshes.includes(o)) hitMeshes.push(o); });
  for (const m of hitMeshes) m.material = m.userData.mat0;
  turretG.visible = true; walker.position.y = 0; walker.rotation.z = 0;
  coreMesh.material.emissiveIntensity = 2;
  robot.visible = true; rig.rotation.z = 0; robot.position.set(0, gh(0, 0), 0);
  laserBeam.visible = laserHalo.visible = laserWarn.visible = laserArrow.visible = false;
  for (const b of bombFx) { b.g.visible = false; b.b.visible = false; }
}
reset();

// ---- 入力：ローリング ----
function roll(dir) {
  if (S.phase !== 'play' || !S.alive || S.rollT >= 0 || S.rollCd > 0 || S.respawn > 0) return false;
  const nl = clamp(S.lane + dir, 0, LANES.length - 1);
  S.rollFrom = S.x; S.rollTo = LANES[nl]; S.lane = nl; S.rollDir = dir; S.rollT = 0; S.stats.rolls++;
  return true;
}
const easeIO = u => u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;

// ---- 入力：ポインタ ----
const G_ = { pid: null, mode: null, sx: 0, sy: 0, st: 0, timer: 0 };
const SWIPE_PX = 40, SWIPE_MS = 200, HOLD_MS = 120, HOLD_MOVE = 10;
function localXY(e) { const r = stage.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
function setAim(x, y, on) { S.aim.x = clamp(x, 0, W); S.aim.y = clamp(y, 0, H); S.aim.on = on; }
const pend = new Map(); // pointerId -> {sx,sy,st,swiped}
stage.addEventListener('pointerdown', e => {
  if (e.target.closest('.btn') || e.target.closest('.go')) return;
  if (S.phase !== 'play') return;
  try { stage.setPointerCapture(e.pointerId); } catch (_) {}
  const [x, y] = localXY(e);
  if (e.pointerType === 'mouse') { G_.pid = e.pointerId; setAim(x, y, true); return; }
  const p = { sx: x, sy: y, st: performance.now(), swiped: false, aim: false };
  pend.set(e.pointerId, p);
  p.timer = setTimeout(() => { if (pend.get(e.pointerId) === p && !p.swiped && G_.pid === null) { p.aim = true; G_.pid = e.pointerId; setAim(p.sx, p.sy, true); } }, HOLD_MS);
});
stage.addEventListener('pointermove', e => {
  const [x, y] = localXY(e);
  if (e.pointerType === 'mouse') { if (G_.pid === e.pointerId) setAim(x, y, true); return; }
  const p = pend.get(e.pointerId); if (!p) return;
  if (p.aim) { setAim(x, y, true); return; }
  if (p.swiped) return;
  const dx = x - p.sx, dy = y - p.sy, dt = performance.now() - p.st;
  if (Math.abs(dx) >= SWIPE_PX && Math.abs(dx) > Math.abs(dy) * 1.2 && dt <= SWIPE_MS) { p.swiped = true; clearTimeout(p.timer); roll(Math.sign(dx)); }
  else if (G_.pid === null && Math.hypot(dx, dy) >= HOLD_MOVE && dt > SWIPE_MS) { clearTimeout(p.timer); p.aim = true; G_.pid = e.pointerId; setAim(x, y, true); }
});
function endPointer(e) {
  const p = pend.get(e.pointerId);
  if (p) { clearTimeout(p.timer); pend.delete(e.pointerId); }
  if (G_.pid === e.pointerId) { G_.pid = null; S.aim.on = false; }
}
stage.addEventListener('pointerup', endPointer); stage.addEventListener('pointercancel', endPointer);
addEventListener('keydown', e => {
  if (e.repeat) return;
  const k = e.key.toLowerCase();
  if (k === 'a' || k === 'arrowleft') roll(-1); else if (k === 'd' || k === 'arrowright') roll(1);
  else if (k === 'q') useSupport('air'); else if (k === 'w') useSupport('rail');
});
for (const [id, k] of [['bAir', 'air'], ['bRail', 'rail']]) $(id).addEventListener('pointerdown', e => { e.stopPropagation(); e.preventDefault(); useSupport(k); });
$('btnStart').addEventListener('click', () => { startGame(); });
$('btnRetry').addEventListener('click', () => { startGame(); });
function startGame() { reset(); S.phase = 'play'; $('ovTitle').style.display = 'none'; $('ovEnd').style.display = 'none'; }

// ================= 射撃・ヒット =================
const ray = new THREE.Raycaster(); ray.far = 1000;
const ndc = new THREE.Vector2();
function aimRay(px, py) { ndc.set(px / W * 2 - 1, -(py / H) * 2 + 1); cam.updateMatrixWorld(); ray.setFromCamera(ndc, cam); return ray; }
function raycastPart(px, py, jitter = 0) {
  aimRay(px, py);
  if (jitter) { const d = ray.ray.direction; d.x += (Math.random() - 0.5) * jitter; d.y += (Math.random() - 0.5) * jitter; d.normalize(); }
  const hits = ray.intersectObjects(hitMeshes, false);
  return hits.length ? hits[0] : null;
}
function damagePart(name, dmg, point) {
  const p = parts[name]; if (!p) { return 'armor'; }
  if (name === 'core' && !E.exposed) return 'blocked';
  if (p.broken || E.dead) return 'armor';
  p.hp = Math.max(0, p.hp - dmg);
  if (p.hp <= 0) breakPart(name, point);
  return 'ok';
}
function breakPart(name, point) {
  const p = parts[name]; p.broken = true;
  if (name.startsWith('leg')) {
    const idx = +name[3]; legs[idx].traverse(o => { if (o.isMesh) o.material = brokenMat; });
    walker.position.y -= 1.6; walker.rotation.z += (idx % 2 ? -1 : 1) * 0.012;
    explosion(legs[idx].getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 14, 0)), 9); S.shake = 1.2;
  } else if (name === 'turret') {
    turretG.visible = false; for (let i = hitMeshes.length - 1; i >= 0; i--) if (hitMeshes[i].userData.part === 'turret') hitMeshes.splice(i, 1); explosion(turretG.getWorldPosition(new THREE.Vector3()), 12); S.shake = 1.5;
  } else if (name === 'core') {
    E.dead = true; E.deadT = 0; S.shake = 2;
    for (const m of hitMeshes) if (m.userData.part === 'turret' || m.userData.part === 'hull') m.material = m.userData.mat0;
    explosion(coreMesh.getWorldPosition(new THREE.Vector3()), 22);
  }
}
const aimPoint = { x: 0, y: 0 };
function fireTick(dt) {
  const canFire = S.aim.on && S.phase === 'play' && S.alive && S.respawn <= 0 && !S.overheat;
  if (canFire) {
    S.fireAcc += dt * 14;
    while (S.fireAcc >= 1) {
      S.fireAcc -= 1; S.stats.shots++; S.heat = Math.min(100, S.heat + 2);
      const h = raycastPart(S.aim.x, S.aim.y, 0.004);
      const muzzle = muzzleObj.getWorldPosition(new THREE.Vector3());
      const target = h ? h.point : ray.ray.origin.clone().add(ray.ray.direction.clone().multiplyScalar(160));
      tracer(muzzle, target);
      if (h) {
        S.stats.hits++;
        const part = h.object.userData.part, r = damagePart(part, 7, h.point); S.stats.by = S.stats.by || {}; S.stats.by[part + ':' + r] = (S.stats.by[part + ':' + r] || 0) + 1;
        flash(h.point, 2.2, 0.16, r === 'ok' ? 0xffa050 : 0x9aa0a8, 1.6);
        S.hitInfo = r === 'blocked' ? '動力部：装甲で弾かれた' : r === 'armor' ? '装甲' : PART_NAME[part] + (part === 'core' ? '　命中！' : ''); S.hitInfoT = 0.4;
      }
    }
    if (S.heat >= 100) { S.overheat = true; }
  } else { S.fireAcc = 0; }
  S.heat = Math.max(0, S.heat - (S.aim.on && canFire ? 0 : 1) * dt * 38);
  if (S.overheat && S.heat <= 35) S.overheat = false;
}
function useSupport(k) {
  if (S.phase !== 'play' || !S.alive || S.respawn > 0 || S.cd[k] > 0) return false;
  const px = S.aim.on ? S.aim.x : W * 0.5, py = S.aim.on ? S.aim.y : H * 0.42;
  const h = raycastPart(px, py);
  const point = h ? h.point : ray.ray.origin.clone().add(ray.ray.direction.clone().multiplyScalar(110));
  if (k === 'air') {
    S.cd.air = 18;
    for (let i = 0; i < 5; i++) setTimeout(() => { if (S.phase !== 'play') return; explosion(point.clone().add(new THREE.Vector3((Math.random() - 0.5) * 16, (Math.random() - 0.3) * 10, (Math.random() - 0.5) * 8)), 8); }, i * 120);
    if (h) { for (let i = 0; i < 4; i++) damagePart('leg' + i, 70, point); damagePart(h.object.userData.part, 140, point); }
    S.hitInfo = '爆撃要請'; S.hitInfoT = 1; S.shake = 0.8;
  } else {
    S.cd.rail = 28;
    const from = muzzleObj.getWorldPosition(new THREE.Vector3());
    for (let i = 0; i < 5; i++) tracer(from, point);
    explosion(point, 12);
    if (h) { const r = damagePart(h.object.userData.part, 380, point); S.hitInfo = r === 'blocked' ? 'レールガン：動力部は装甲で閉じている' : 'レールガン命中'; S.hitInfoT = 1.2; }
    S.shake = 1.2;
  }
  return true;
}

// ================= 敵AI =================
function brokenLegs() { return [0, 1, 2, 3].filter(i => parts['leg' + i].broken).length; }
function startBombVolley() {
  const lanes = [0, 1, 2, 3, 4].sort(() => Math.random() - 0.5);
  const n = 3;
  const pick = lanes.slice(0, n);
  if (E.vol === 0 && !pick.includes(S.lane)) pick[0] = S.lane; // 最初の1発目は今いる場所を狙う
  E.circles = pick.map(l => ({ x: LANES[l], r: 1.5 }));
  E.circles.forEach((c, i) => { const b = bombFx[i]; b.g.visible = true; b.g.position.set(c.x, gh(c.x, 0) + 0.06, 0); b.g.scale.set(c.r, 1, c.r); b.b.visible = false; });
  E.state = 'bomb_warn'; E.t = 0; E.bombDone = false;
}
function startLaser() {
  E.laser.dir = Math.random() < 0.5 ? 1 : -1; E.laser.hit = false; E.laser.x = -10 * E.laser.dir;
  laserWarn.visible = true; laserWarn.position.set(0, gh(0, 0) + 0.1, 0);
  laserArrow.visible = true; laserArrow.position.set(-10 * E.laser.dir, 1.5, 0); laserArrow.rotation.z = E.laser.dir > 0 ? -Math.PI / 2 : Math.PI / 2;
  E.state = 'laser_warn'; E.t = 0;
}
function endAttack() { E.state = 'expose'; E.t = 0; E.exposed = true; E.exposeDur = 3 + brokenLegs() * 1.0; }
function robotHurt(n) {
  if (!S.alive || S.respawn > 0) return false;
  const rolling = S.rollT >= 0 && S.rollT / ROLL_DUR > 0.08 && S.rollT / ROLL_DUR < 0.88;
  if (rolling || S.inv > 0) return false;
  S.hp -= n; S.inv = 0.7; S.hurtFlash = 1; S.shake = 1;
  explosion(robot.position.clone().add(new THREE.Vector3(0, 1.2, 0)), 3);
  if (S.hp <= 0) {
    S.hp = 0; S.alive = false; robot.visible = false; S.units--; explosion(robot.position.clone().add(new THREE.Vector3(0, 1.3, 0)), 6);
    if (S.units <= 0) { S.endT = 0; S.phase = 'lose_anim'; } else S.respawn = 1.6;
  }
  return true;
}
function enemyUpdate(dt) {
  if (E.dead) return;
  E.t += dt;
  const turretOk = !parts.turret.broken;
  switch (E.state) {
    case 'idle':
      if (E.t > 1.6) { const seq = turretOk ? ['bomb', 'laser'] : ['bomb', 'bomb']; E.cur = seq[E.seq++ % seq.length]; E.vol = 0; if (E.cur === 'bomb') startBombVolley(); else startLaser(); }
      break;
    case 'bomb_warn': {
      const t = E.t;
      E.circles.forEach((c, i) => { const b = bombFx[i]; const k = Math.min(1, t / 1.5); b.d.material.opacity = 0.18 + 0.25 * Math.abs(Math.sin(t * 12)); b.r.material.opacity = 0.6 + 0.4 * (t > 1.0 ? Math.abs(Math.sin(t * 20)) : 1);
        if (t > 1.0) { b.b.visible = true; const u = clamp((t - 1.0) / 0.5, 0, 1); b.b.position.set(c.x, lerp(46, gh(c.x, 0) + 0.5, u * u), 0); } });
      if (t >= 1.5 && !E.bombDone) {
        E.bombDone = true;
        E.circles.forEach((c, i) => { const b = bombFx[i]; b.b.visible = false; b.g.visible = false; explosion(new THREE.Vector3(c.x, gh(c.x, 0) + 1, 0), 6); if (Math.abs(S.x - c.x) < c.r + 0.6) robotHurt(34); });
        E.t = 0; E.state = 'bomb_after';
      }
      break;
    }
    case 'bomb_after':
      if (E.t > 0.55) { E.vol++; if (E.vol < 2) startBombVolley(); else endAttack(); }
      break;
    case 'laser_warn':
      laserWarn.material.opacity = 0.25 + 0.35 * Math.abs(Math.sin(E.t * 14)); turretEye.material.emissiveIntensity = 8 + 14 * (E.t / 1.35);
      if (E.t >= 1.35) { E.state = 'laser_sweep'; E.t = 0; laserBeam.visible = laserHalo.visible = true; laserArrow.visible = false; }
      break;
    case 'laser_sweep': {
      const u = clamp(E.t / 1.0, 0, 1); E.laser.x = lerp(-10, 10, u) * E.laser.dir;
      laserBeam.position.set(E.laser.x, gh(E.laser.x, 0) + 12, 0); laserHalo.position.copy(laserBeam.position);
      if (!E.laser.hit && Math.abs(S.x - E.laser.x) < 0.95) { if (robotHurt(44)) E.laser.hit = true; }
      if (E.t >= 1.05) { laserBeam.visible = laserHalo.visible = laserWarn.visible = false; turretEye.material.emissiveIntensity = 8; E.t = 0; E.state = 'laser_after'; }
      break;
    }
    case 'laser_after': if (E.t > 0.3) endAttack(); break;
    case 'expose':
      if (E.t >= E.exposeDur) { E.exposed = false; E.state = 'idle'; E.t = 0; }
      break;
  }
}

// ================= 毎フレーム更新 =================
function step(dt) {
  if (NORENDER) scene.updateMatrixWorld();
  S.t += dt;
  E.open = lerp(E.open, E.exposed ? 1 : 0, clamp(dt * 7, 0, 1));
  if (S.phase === 'play' || S.phase === 'win_anim' || S.phase === 'lose_anim') {
    // ロボット移動・ロール
    S.inv = Math.max(0, S.inv - dt); S.rollCd = Math.max(0, S.rollCd - dt);
    if (S.rollT >= 0) {
      S.rollT += dt; const u = clamp(S.rollT / ROLL_DUR, 0, 1);
      S.x = lerp(S.rollFrom, S.rollTo, easeIO(u)); rig.rotation.z = -S.rollDir * u * Math.PI * 2;
      if (u >= 1) { S.rollT = -1; S.rollCd = 0.08; rig.rotation.z = 0; S.x = S.rollTo; }
    }
    if (S.respawn > 0) { S.respawn -= dt; if (S.respawn <= 0) { S.alive = true; S.hp = 100; S.lane = 2; S.x = 0; S.inv = 1.6; S.rollT = -1; robot.visible = true; S.heat = 0; S.overheat = false; } }
    robot.position.set(S.x, gh(S.x, 0), 0);
    robot.visible = S.alive && (S.inv <= 0 || Math.floor(S.t * 20) % 2 === 0 || S.rollT >= 0);
  }
  if (S.phase === 'play') {
    fireTick(dt);
    S.cd.air = Math.max(0, S.cd.air - dt); S.cd.rail = Math.max(0, S.cd.rail - dt);
    enemyUpdate(dt);
    if (E.dead) { S.phase = 'win_anim'; S.endT = 0; }
  }
  if (S.phase === 'win_anim') {
    S.endT += dt; E.deadT += dt;
    if (Math.random() < dt * 9) explosion(hull.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3((Math.random() - 0.5) * 30, (Math.random() - 0.5) * 12, (Math.random() - 0.5) * 20)), 10 + Math.random() * 8);
    walker.position.y = Math.max(-9, walker.position.y - dt * 3.2); S.shake = Math.max(S.shake, 0.6);
    if (S.endT > 3.2) finish('win');
  }
  if (S.phase === 'lose_anim') { S.endT += dt; if (S.endT > 1.6) finish('lose'); }
  S.shake = Math.max(0, S.shake - dt * 2.2); S.hurtFlash = Math.max(0, S.hurtFlash - dt * 2.5); S.hitInfoT = Math.max(0, S.hitInfoT - dt);
  // ハッチ・動力部の見た目
  for (const h of hatches) { const a = h.userData.a; const r = lerp(4, 14, E.open); h.position.x = Math.cos(a) * r; h.position.z = Math.sin(a) * r; }
  const ce = lerp(2, 16, E.open) * (E.dead ? 2 : 1); coreMesh.material.emissiveIntensity = ce; coreLight.intensity = lerp(300, 9000, E.open);
  if (E.dead) coreLight.intensity = 14000;
  // エフェクト
  for (const f of flashPool) if (f.s.visible) { f.t += dt; const u = f.t / f.life; if (u >= 1) { f.s.visible = false; continue; } f.s.scale.setScalar(f.size * (1 + u * f.grow)); f.s.material.opacity = 1 - u; }
  for (const t of tracers) if (t.mesh.visible) { t.t += dt; const u = t.t / t.life; if (u >= 1) { t.mesh.visible = false; continue; } const dir = t.to.clone().sub(t.from); const len = dir.length(); dir.normalize(); const head = t.from.clone().addScaledVector(dir, Math.min(len, len * u * 1.6)); const tail = Math.min(len * 0.25, 14); const mid = head.clone().addScaledVector(dir, -tail / 2); t.mesh.position.copy(mid); t.mesh.lookAt(head); t.mesh.scale.set(1, 1, tail); }
  if (boomT > 0) { boomT -= dt; boomLight.intensity = Math.max(0, boomLight.intensity - dt * 3000); }
  // カメラ
  const cx = S.x * 0.45 + (Math.random() - 0.5) * S.shake * 0.5, cy = 4.5 + (Math.random() - 0.5) * S.shake * 0.4;
  cam.position.set(cx, cy, 19); cam.lookAt(S.x * 0.1, 17, -95);
}
function finish(kind) {
  if (S.phase === 'end') return; S.phase = 'end';
  const legsB = brokenLegs();
  let title, desc;
  if (kind === 'win') { title = '任務成功'; desc = `巨大兵器ガルムを撃破！<br><br>獲得経験：300<br>素材：冷却コア ×1　多層装甲板 ×${2 + legsB}<br>命中率：${S.stats.shots ? Math.round(S.stats.hits / S.stats.shots * 100) : 0}%　使用機体：${3 - S.units + (S.alive ? 1 : 0)}機`; }
  else { title = '任務失敗'; desc = `予備機が尽きた…<br><br>持ち帰り：経験 ${60 + legsB * 30}　素材：多層装甲板 ×${legsB}<br>動力部の残り耐久：${Math.round(parts.core.hp / parts.core.max * 100)}%`; }
  S.result = kind; $('endT').textContent = title; $('endT').style.color = kind === 'win' ? '#e8b94f' : '#c85a3a'; $('endD').innerHTML = desc; $('ovEnd').style.display = 'flex';
}

// ================= HUD =================
const partsEl = $('parts');
const barIds = ['core', 'turret', 'leg0', 'leg1', 'leg2', 'leg3'];
partsEl.innerHTML = barIds.map(k => `<div style="display:flex;align-items:center;gap:calc(var(--u)*6);font-size:calc(var(--u)*11);color:#9a9484"><span style="width:calc(var(--u)*44)">${k.startsWith('leg') ? '脚' + (+k[3] + 1) : PART_NAME[k]}</span><div class="bar" style="flex:1"><i id="pb_${k}" style="width:100%;background:${k === 'core' ? '#e8a030' : '#c85a3a'}"></i></div></div>`).join('');
const els = { hp: $('hpBar'), unit: $('unitLab'), res: $('resLab'), heat: $('heatBar'), warn: $('warn'), sub: $('sub'), hit: $('hitlab'), scope: $('scope'), hint: $('scopeHint'), mark: $('aimMark'), flash: $('flash'), cdA: $('cdAir'), cdR: $('cdRail'), bA: $('bAir'), bR: $('bRail') };
function hud() {
  els.hp.style.width = S.hp + '%'; els.hp.style.background = S.hp > 50 ? '#9fb07a' : S.hp > 25 ? '#c9a35a' : '#c85a3a';
  const idx = Math.min(2, 3 - Math.max(S.units, 1) + (S.alive || S.respawn > 0 ? 0 : 0));
  els.unit.textContent = `機体 ${'ABC'[clamp(3 - S.units + (S.units === 3 ? 0 : 0), 0, 2)]}　${clamp(3 - S.units + 1, 1, 3)}/3`;
  els.res.textContent = '予備 ' + '▮'.repeat(Math.max(0, S.units - 1)) + '▯'.repeat(Math.max(0, 3 - Math.max(S.units, 1)));
  for (const k of barIds) $('pb_' + k).style.width = (parts[k].hp / parts[k].max * 100) + '%';
  els.heat.style.width = S.heat + '%'; els.heat.style.background = S.overheat ? '#c85a3a' : '#c9a35a';
  let w = '', c = '#ff6a4a', sub = '';
  if (S.phase === 'play') {
    if (E.state.startsWith('bomb')) { w = '▲ 上空爆撃 ▲'; sub = '赤い円から離れろ'; }
    else if (E.state.startsWith('laser')) { w = '▲ レーザー薙ぎ払い ▲'; sub = '光が通る瞬間にローリング！'; }
    else if (E.state === 'expose') { w = '動力部 露出！ 撃て！'; c = '#ffc860'; sub = `あと ${(E.exposeDur - E.t).toFixed(1)} 秒`; }
    if (S.respawn > 0) { w = '予備機 起動中…'; c = '#c9c3b3'; sub = ''; }
    if (S.overheat) sub = '過熱！ 冷却中…';
  }
  els.warn.textContent = w; els.warn.style.color = c; els.sub.textContent = sub;
  els.hit.textContent = S.hitInfoT > 0 ? S.hitInfo : '';
  els.scope.style.display = S.aim.on ? 'block' : 'none'; els.hint.style.display = (S.aim.on || S.phase !== 'play') ? 'none' : 'flex';
  els.mark.style.display = S.aim.on ? 'block' : 'none'; if (S.aim.on) { els.mark.style.left = S.aim.x + 'px'; els.mark.style.top = S.aim.y + 'px'; }
  els.flash.style.opacity = S.hurtFlash;
  for (const [cd, k, b] of [[els.cdA, 'air', els.bA], [els.cdR, 'rail', els.bR]]) { const max = k === 'air' ? 18 : 28; cd.style.height = (S.cd[k] > 0 ? S.cd[k] / max * 100 : 0) + '%'; b.classList.toggle('rdy', S.cd[k] <= 0); }
}

// ================= スコープ描画（本編の後処理なし・低コスト） =================
function renderScope() {
  if (!S.aim.on) return;
  const size = Math.floor(250 * (W / 720)), left = Math.floor((W - size) / 2), top = Math.floor(56 * (W / 720));
  aimRay(S.aim.x, S.aim.y);
  scopeCam.position.copy(cam.position); scopeCam.lookAt(cam.position.clone().add(ray.ray.direction)); scopeCam.fov = 8; scopeCam.updateProjectionMatrix();
  renderer.setScissorTest(true); renderer.setViewport(left, H - top - size, size, size); renderer.setScissor(left, H - top - size, size, size);
  renderer.render(scene, scopeCam);
  renderer.setScissorTest(false); renderer.setViewport(0, 0, W, H);
}

// ================= 後処理 =================
function initComposer() {
  composer = new EffectComposer(renderer); composer.setPixelRatio(renderer.getPixelRatio());
  composer.addPass(new RenderPass(scene, cam));
  composer.addPass(new UnrealBloomPass(new THREE.Vector2(W / 2, H / 2), 0.5, 0.8, 0.85));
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
}
initComposer(); layout(); addEventListener('resize', layout);

let last = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  step(dt); hud();
  if (!NORENDER) {
    renderer.shadowMap.needsUpdate = true; composer.render(); renderScope();
  }
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

// ================= デバッグ用 =================
if (DEBUG) {
  const wp = new THREE.Vector3();
  window.G = {
    S, get E() { return E; }, parts, LANES, roll, useSupport, startGame, step, hud,
    setAim: (x, y, on = true) => setAim(x, y, on),
    partScreen(name) { const m = hitMeshes.find(o => o.userData.part === name); m.getWorldPosition(wp); cam.updateMatrixWorld(); const v = wp.clone().project(cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; },
    aimAt(name) { const [x, y] = this.partScreen(name); setAim(x, y, true); },
    gestureTest: null
  };
}
