import * as THREE from 'three';
import { buildHeli } from './heli.js';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import { buildGround, buildSnowSwirl, groundH } from './ground.js';

const P = new URLSearchParams(location.search);
const VIEW = P.get('view') || 'game';          // hero | game | top
const MOOD = P.get('mood') || 'day';           // day | storm
const STORM = MOOD === 'storm';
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
if (STORM) {
  // 吹雪の夕暮れ：低く冷たい光・濃い霧・暗い空
  scene.background = new THREE.Color(0x4a5560); scene.fog = new THREE.FogExp2(0x56626e, 0.021);
  sun.color.set(0xa9bcd6); sun.intensity = 1.5; sun.position.set(-30, 9, -20);
  renderer.toneMappingExposure = 0.85; scene.environmentIntensity = 0.22;
  const hemi = new THREE.HemisphereLight(0x6f86a6, 0x2b3038, 0.55); scene.add(hemi);
}

// ---- 雪の地面（手続き生成）----
scene.add(buildGround());
const swirl = buildSnowSwirl(); swirl.userData.update(T); scene.add(swirl);

const USE_GLB = new URLSearchParams(location.search).get('model') === 'glb';
let heli;
if (USE_GLB) {
  const gltf = await new GLTFLoader().loadAsync('./models/heli.glb');
  heli = gltf.scene;
  heli.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  heli.userData.rotor = heli.getObjectByName('rotor_main'); heli.userData.tail = heli.getObjectByName('rotor_tail');
} else heli = buildHeli();
heli.rotation.y = (VIEW.startsWith('hero') || VIEW === 'front') ? 0 : -0.55;
scene.add(heli);
if (USE_GLB) { heli.userData.rotor.rotation.y = T * 25; heli.userData.tail.rotation.z = T * 30; }
else { heli.userData.rotor.rotation.y = T * 25; heli.userData.tail.rotation.z = T * 30; }

// ---- 村の建物（Blender製GLB）?village=1 ----
if (P.has('village')) {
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
else if (VIEW === 'storm') { cam.position.set(-3, 5.5, 41); cam.lookAt(-6, 2.2, 20); cam.fov = 38; }
else if (VIEW === 'village') { cam.position.set(-24, 22, 52); cam.lookAt(-2, 1, 22); cam.fov = 32; }
else { cam.position.set(-31, 35, 29); cam.lookAt(2, 0, 2); cam.fov = 24; }   // ゲーム視点（Defilade風の斜め見下ろし）
cam.updateProjectionMatrix();
renderer.render(scene, cam); renderer.render(scene, cam);
window.__ready = true;
