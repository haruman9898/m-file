import * as THREE from 'three';
import { buildHeli } from './heli.js';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import { buildGround, buildSnowSwirl, groundH } from './ground.js';

const P = new URLSearchParams(location.search);
const VIEW = P.get('view') || 'game';          // hero | game | top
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
// ---- カメラ ----
const cam = new THREE.PerspectiveCamera(30, innerWidth / innerHeight, 0.5, 400);
if (VIEW === 'hero') { cam.position.set(8, 4.6, 19); cam.lookAt(-0.3, 2.3, 0); cam.fov = 28; }
else if (VIEW === 'front') { cam.position.set(12, 3.4, 11); cam.lookAt(1.5, 2.2, 0); cam.fov = 30; }
else if (VIEW === 'hero2') { cam.position.set(-11, 5.5, 17); cam.lookAt(-0.3, 2.4, 0); cam.fov = 28; }
else if (VIEW === 'top') { cam.position.set(0, 60, 30); cam.lookAt(0, 0, 0); cam.fov = 18; }
else if (VIEW === 'village') { cam.position.set(-24, 22, 52); cam.lookAt(-2, 1, 22); cam.fov = 32; }
else { cam.position.set(-31, 35, 29); cam.lookAt(2, 0, 2); cam.fov = 24; }   // ゲーム視点（Defilade風の斜め見下ろし）
cam.updateProjectionMatrix();
renderer.render(scene, cam); renderer.render(scene, cam);
window.__ready = true;
