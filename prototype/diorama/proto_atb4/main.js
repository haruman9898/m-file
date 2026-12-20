import * as THREE from 'three';
import { buildGround, buildProps, terrainH, mulberry } from './world.js';
import { createGarm } from './garm.js';
import { loadPlayer } from './player.js';
import { TiltShift } from './post.js';
import { createGame } from './game.js';

const Q = new URLSearchParams(location.search);
const SPEED = Math.max(0.1, +(Q.get('speed') || 1));   // 検証用: ゲーム内時間の加速
const MOBILE = /iPhone|iPad|Android|Mobile/i.test(navigator.userAgent);
const stage = document.getElementById('stage');
const $stats = document.getElementById('stats');

const renderer = new THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: Q.has('shot') });
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.info.autoReset = false;
stage.insertBefore(renderer.domElement, stage.firstChild);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xb07a60);
scene.fog = new THREE.Fog(0xb98a88, 140, 230);

// ---- カメラ: 縦画面・高い俯瞰・狭い画角(望遠でミニチュア感) ----
const CAM_PITCH = THREE.MathUtils.degToRad(+(Q.get('pitch') || 52));
let CAM_DIST = +(Q.get('dist') || 140);
const CAM_YAW = THREE.MathUtils.degToRad(+(Q.get('yaw') || 18));
const cam = new THREE.PerspectiveCamera(+(Q.get('fov') || 24), 9 / 16, 20, 400);
const camTarget = new THREE.Vector3(0, 0, +(Q.get('tz') || 1.5));
if (Q.has('look')) { const l = Q.get('look').split(',').map(Number); camTarget.set(l[0], 0, l[1]); CAM_DIST = l[2]; cam.near = 2; }
function placeCamera() {
  const hd = Math.cos(CAM_PITCH) * CAM_DIST;
  cam.position.set(camTarget.x + Math.sin(CAM_YAW) * hd, camTarget.y + Math.sin(CAM_PITCH) * CAM_DIST, camTarget.z + Math.cos(CAM_YAW) * hd);
  cam.lookAt(camTarget);
}

// ---- ライト: 低い夕日(長い影) + 紫の空環境光 ----
const sun = new THREE.DirectionalLight(0xffd8a8, 2.8);
const SUN_DIR = new THREE.Vector3(-0.62, 0.40, -0.55).normalize();   // 太陽の方向(原点から)
sun.castShadow = true; sun.shadow.mapSize.set(MOBILE ? 2048 : 3072, MOBILE ? 2048 : 3072);
{ const c = sun.shadow.camera; c.left = -30; c.right = 30; c.top = 42; c.bottom = -42; c.near = 1; c.far = 200; }
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.04; sun.shadow.radius = 2.2;
scene.add(sun, sun.target);
const hemi = new THREE.HemisphereLight(0xa08ad8, 0x9a6a90, 1.7); scene.add(hemi);
function placeSun() { sun.target.position.copy(camTarget); sun.position.copy(camTarget).addScaledVector(SUN_DIR, 100); }

// ---- 配置 ----
const GARM_POS = new THREE.Vector3(-1.5, 0, -9.5);
const PLAYER_POS = new THREE.Vector3(-1.5, 0, 9.5);
const STARTS = [new THREE.Vector3(-1.5, 0, 10.0), new THREE.Vector3(-6.5, 0, 8.2), new THREE.Vector3(3.6, 0, 8.6)];
const prints = [];
{ // 足跡: 左下から現在位置へ。左右交互
  const rnd = mulberry(77); const n = 22;
  for (let i = 0; i < n; i++) {
    const t = i / n, back = (1 - t);
    const x = PLAYER_POS.x - 9 * back * back - 1.2 * back, z = PLAYER_POS.z + 14 * back + 0.5;
    const a = Math.atan2(PLAYER_POS.x - x + 0.01, PLAYER_POS.z - z) * 0 + (-0.55 * back);
    const side = (i % 2 ? 1 : -1) * 0.22;
    prints.push({ x: x + side * Math.cos(a), z: z - side * Math.sin(a) + (rnd() - 0.5) * 0.08, a: a + (rnd() - 0.5) * 0.2 });
  }
}
const ground = buildGround(); scene.add(ground);
{ const apron = new THREE.Mesh(new THREE.PlaneGeometry(700, 700).rotateX(-Math.PI / 2), new THREE.MeshLambertMaterial({ color: 0xb48862 })); apron.position.y = -0.6; apron.receiveShadow = false; scene.add(apron); }  // 横画面で地面の端が見えないよう外側に敷く
const propStats = buildProps(scene, { keepOut: [{ x: GARM_POS.x, z: GARM_POS.z, r: 11 }, ...STARTS.map(s => ({ x: s.x, z: s.z, r: 1.6 }))], footprints: prints });

const garm = createGarm(); garm.group.position.copy(GARM_POS).setY(terrainH(GARM_POS.x, GARM_POS.z)); garm.group.rotation.y = 0.12; garm.group.scale.setScalar(1.6); scene.add(garm.group);
if (Q.has('static')) garm.turret.rotation.y = 0.9;

const tilt = new TiltShift(renderer);
function resize() {
  const W = Math.floor(Math.min(innerWidth, innerHeight * (innerWidth > innerHeight ? 20 / 9 : 9 / 16))), H = innerHeight;
  stage.style.width = W + 'px';
  const dpr = Math.min(window.devicePixelRatio || 1, +(Q.get('dprcap') || 1.5));
  renderer.setPixelRatio(dpr); renderer.setSize(W, H);
  tilt.setSize(Math.floor(W * dpr), Math.floor(H * dpr));
  cam.fov = (+(Q.get('fov') || 24)) * (innerWidth > innerHeight ? 0.9 : 1); cam.aspect = W / H; cam.updateProjectionMatrix();
}
addEventListener('resize', resize); resize();
if (Q.has('notilt')) tilt.enabled = false;

let players = []; let game = null; let last = performance.now();
const UCOL = [{ marker: 0x4aa8ff, tint: [0.92, 1.0, 1.12] }, { marker: 0x66e07a, tint: [0.95, 1.1, 0.92] }, { marker: 0xff6ad0, tint: [1.1, 0.92, 1.05] }];
Promise.all(UCOL.map(c => loadPlayer(4.2, c))).then(ps => {
  players = ps; ps.forEach((p, i) => { p.root.position.copy(STARTS[i]).setY(terrainH(STARTS[i].x, STARTS[i].z)); p.root.rotation.y = Math.PI + 0.3; scene.add(p.root); });
  if (!Q.has('static')) { game = createGame({ scene, cam, camTarget, camYaw: CAM_YAW, garm, players, stage, garmStart: GARM_POS, starts: STARTS }); window.__game = game; }
  window.__ready = true;
}).catch(e => { console.error(e); window.__ready = true; });

let t0 = performance.now(), frames = 0, fpsT = t0, fps = 0;
function frame(now) {
  const t = now / 1000;
  const dt = Math.min((now - last) / 1000, 0.1); last = now;
  if (game) { let tot = (window.__fixedDt || dt) * SPEED; while (tot > 1e-6) { const c = Math.min(tot, 0.04); game.update(c); tot -= c; } } else garm.update(t, 0.016);
  placeCamera(); placeSun();
  renderer.info.reset();
  tilt.render(scene, cam);
  frames++; if (now - fpsT > 500) { fps = frames * 1000 / (now - fpsT); frames = 0; fpsT = now; }
  const i = renderer.info.render;
  window.__stats = { tris: i.triangles, calls: i.calls, fps, geos: renderer.info.memory.geometries };
  if (Q.has('hud')) $stats.textContent = `tris ${i.triangles}\ncalls ${i.calls}\nfps ${fps.toFixed(0)}`;
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
window.__dbg = { THREE, scene, cam, garm, tilt, renderer, camTarget, get players() { return players; } };
