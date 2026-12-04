import * as THREE from 'three';
import { buildHeli } from './heli.js';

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
  scene.environmentIntensity = 0.75;
}

// ---- 太陽（低め・長い影） ----
const sun = new THREE.DirectionalLight(0xfff0d8, 4.2);
sun.position.set(-22, 17, -14);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 90 });
sun.shadow.bias = -0.0003; sun.shadow.normalBias = 0.03; sun.shadow.radius = 2;
scene.add(sun);

// ---- 雪の地面（仮：起伏のない雪面。段階2で作り込む） ----
{
  const c = document.createElement('canvas'); c.width = c.height = 1024; const g = c.getContext('2d');
  const img = g.createImageData(1024, 1024);
  const h = (x, y) => { let v = (Math.imul(x, 374761393) + Math.imul(y, 668265263)) | 0; v = Math.imul(v ^ (v >>> 13), 1274126177); return ((v ^ (v >>> 16)) >>> 0) / 4294967296; };
  for (let y = 0; y < 1024; y++) for (let x = 0; x < 1024; x++) {
    const n = 0.5 * h(x >> 3, y >> 3) + 0.3 * h(x >> 1, y >> 1) + 0.2 * h(x, y); const i = (y * 1024 + x) * 4; const v = 150 + n * 105;
    img.data[i] = v; img.data[i + 1] = v; img.data[i + 2] = v; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const bump = new THREE.CanvasTexture(c); bump.wrapS = bump.wrapT = THREE.RepeatWrapping; bump.repeat.set(24, 24);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(200, 200).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0xf1f5f9, bumpMap: bump, bumpScale: 0.6, roughness: 0.92 }));
  ground.receiveShadow = true; scene.add(ground);
}

const heli = buildHeli();
heli.rotation.y = (VIEW.startsWith('hero')) ? 0 : -0.55;
scene.add(heli);
heli.userData.rotor.rotation.y = T * 25; heli.userData.tail.rotation.z = T * 30;

// ---- カメラ ----
const cam = new THREE.PerspectiveCamera(30, innerWidth / innerHeight, 0.5, 400);
if (VIEW === 'hero') { cam.position.set(8, 4.6, 19); cam.lookAt(-0.3, 2.3, 0); cam.fov = 28; }
else if (VIEW === 'hero2') { cam.position.set(-11, 5.5, 17); cam.lookAt(-0.3, 2.4, 0); cam.fov = 28; }
else if (VIEW === 'top') { cam.position.set(0, 60, 30); cam.lookAt(0, 0, 0); cam.fov = 18; }
else { cam.position.set(-24, 27, 22); cam.lookAt(0, 0.5, 0); cam.fov = 22; }   // ゲーム視点（Defilade風の斜め見下ろし）
cam.updateProjectionMatrix();
renderer.render(scene, cam); renderer.render(scene, cam);
window.__ready = true;
