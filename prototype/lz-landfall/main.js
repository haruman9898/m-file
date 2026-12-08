import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';

// ---- params: ?mood=day|dusk|night  ?t=秒(固定フレーム)  ?bloom=0 でブルーム無効 ----
const P = new URLSearchParams(location.search);
const MOOD = ['dusk', 'night'].includes(P.get('mood')) ? P.get('mood') : 'day';
const NIGHT = MOOD === 'night';
const FIXED_T = P.has('t') ? parseFloat(P.get('t')) : null;

// ---- 乱数・ノイズ ----
function hash(ix, iy) {
  let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
const sm = (t) => t * t * (3 - 2 * t);
function vnoise(x, y) {
  const ix = Math.floor(x), iy = Math.floor(y), fx = sm(x - ix), fy = sm(y - iy);
  const a = hash(ix, iy), b = hash(ix + 1, iy), c = hash(ix, iy + 1), d = hash(ix + 1, iy + 1);
  return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
}
function fbm(x, y, o = 4) {
  let v = 0, a = 0.5, f = 1;
  for (let i = 0; i < o; i++) { v += a * vnoise(x * f, y * f); f *= 2; a *= 0.5; }
  return v / 0.9375;
}
let seed = 7;
const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
const smoothstep = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// ---- 地形高さ（着陸パッド半径14mは平ら、外側は砂丘） ----
function H(x, z) {
  const d = Math.hypot(x, z);
  const pad = smoothstep(16, 42, d);
  const dune = (fbm(x * 0.03 + 11, z * 0.03 + 4, 3) - 0.45) * 9;
  const micro = (fbm(x * 0.18, z * 0.18, 2) - 0.5) * 0.35;
  return pad * dune + micro * (0.25 + 0.75 * pad);
}

// ---- 雰囲気 ----
const MOODS = {
  day: {
    sky: 0xd9c3b0, fog: 0xdfc9b2, fogD: 0.0042,
    sun: 0xfff0d8, sunI: 3.4, sunPos: [-38, 32, -26],
    hemiS: 0xc4ceff, hemiG: 0xb09a84, hemiI: 1.05, exposure: 1.0,
    spotI: 0, sandMul: [1, 1, 1], rough: 0.96
  },
  dusk: {
    sky: 0x6f5a6a, fog: 0x7d6470, fogD: 0.0065,
    sun: 0xffb27a, sunI: 3.0, sunPos: [-40, 24, -30],
    hemiS: 0x93a3ea, hemiG: 0x7a6a78, hemiI: 1.25, exposure: 1.05,
    spotI: 900, sandMul: [0.82, 0.78, 0.9], rough: 0.96
  },
  // 夜：月明かり＋青い投光。霧は色成分ごとに減衰（赤が先に消える＝遠くほど青い）
  night: {
    sky: 0x040a14, fog: 0x07142a, fogD: 0, fogSigma: [0.0125, 0.0078, 0.0046],
    sun: 0x8fb0ff, sunI: 1.7, sunPos: [-30, 34, -22],
    hemiS: 0x3a5ca0, hemiG: 0x141c2c, hemiI: 0.95, exposure: 1.15,
    spotI: 600, sandMul: [0.3, 0.42, 0.7], rough: 0.62, bump: 0.45, hemiBoost: 1
  }
};
const M = MOODS[MOOD];
const GLOW = MOOD !== 'day'; // 夕方・夜は発光UIを加算合成にする
if (NIGHT) {
  // three 標準の fog_fragment を、色成分ごとの指数減衰に差し替える（Beer-Lambert）
  THREE.ShaderChunk.fog_fragment = `#ifdef USE_FOG
  vec3 fT = exp(-vec3(${M.fogSigma.join(',')}) * vFogDepth);
  gl_FragColor.rgb = gl_FragColor.rgb * fT + fogColor * (1.0 - fT);
#endif`;
}

// ---- レンダラ・シーン ----
const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = M.exposure;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(M.sky);
scene.fog = new THREE.FogExp2(M.fog, M.fogD || 0.001);

const camera = new THREE.PerspectiveCamera(32, 9 / 16, 1, 400);
camera.position.set(0, 76, 48);
camera.lookAt(0, 0, 3);

let composer = null;
function resize() {
  const app = document.getElementById('app');
  const w = app.clientWidth, h = app.clientHeight;
  renderer.setSize(w, h, false);
  if (composer) composer.setSize(w, h);
  camera.aspect = w / h; camera.updateProjectionMatrix();
}
addEventListener('resize', resize); resize();

// ---- ライト ----
scene.add(new THREE.HemisphereLight(M.hemiS, M.hemiG, M.hemiI));
const sun = new THREE.DirectionalLight(M.sun, M.sunI);
sun.position.set(...M.sunPos);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -32, right: 32, top: 38, bottom: -38, near: 5, far: 160 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.04;
sun.shadow.radius = 3;
scene.add(sun);

// ---- 地面テクスチャ（色＋轍＋ローター風の掃き跡） ----
const G = 110; // 地面一辺(m)
const TEX = 2048;
function w2c(x, z) { return [(x + G / 2) / G * TEX, (z + G / 2) / G * TEX]; }
function makeGroundColor() {
  const c = document.createElement('canvas'); c.width = c.height = TEX;
  const g = c.getContext('2d');
  const img = g.createImageData(TEX, TEX), d = img.data;
  const A = [236, 218, 192], B = [218, 192, 158], C = [202, 172, 138];
  const mul = M.sandMul;
  for (let py = 0; py < TEX; py++) {
    for (let px = 0; px < TEX; px++) {
      const x = px / TEX * G - G / 2, z = py / TEX * G - G / 2;
      const n = fbm(x * 0.045 + 3, z * 0.045 + 9, 4);
      const n2 = fbm(x * 0.4, z * 0.4, 2);
      const t = Math.min(1, Math.max(0, (n - 0.25) * 1.6));
      const u = Math.min(1, Math.max(0, (n2 - 0.4) * 1.2)) * 0.5;
      const i = (py * TEX + px) * 4;
      for (let k = 0; k < 3; k++) {
        let v = A[k] + (B[k] - A[k]) * t + (C[k] - B[k]) * u * 0.6;
        v += (hash(px, py + k * 77) - 0.5) * 7;
        d[i + k] = v;
      }
      d[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);

  // ローター風で掃かれた円形の跡（中心＝ヘリ位置）
  const [hx, hz] = w2c(0, 0);
  const rs = (r) => r / G * TEX;
  const grd = g.createRadialGradient(hx, hz, rs(2), hx, hz, rs(12));
  grd.addColorStop(0, `rgba(244,222,190,${NIGHT ? .3 : .55})`); grd.addColorStop(.7, `rgba(236,210,176,${NIGHT ? .12 : .25})`); grd.addColorStop(1, 'rgba(236,210,176,0)');
  g.fillStyle = grd; g.beginPath(); g.arc(hx, hz, rs(12), 0, 7); g.fill();
  g.lineCap = 'round';
  for (let i = 0; i < 520; i++) {
    const a = rnd() * 6.283, r0 = 2.5 + rnd() * 6, len = 1.5 + rnd() * 4.5;
    g.strokeStyle = `rgba(${rnd() < .5 ? '120,86,64' : '250,232,205'},${0.05 + rnd() * 0.09})`;
    g.lineWidth = rs(0.04 + rnd() * 0.05);
    g.beginPath();
    g.moveTo(hx + Math.cos(a) * rs(r0), hz + Math.sin(a) * rs(r0));
    g.lineTo(hx + Math.cos(a + 0.12) * rs(r0 + len), hz + Math.sin(a + 0.12) * rs(r0 + len));
    g.stroke();
  }

  // 轍（車両がカーブして来た跡）と徒歩の足跡
  function track(pts, width, alpha) {
    const off = width * 0.9;
    for (const s of [-1, 1]) {
      g.strokeStyle = `rgba(86,58,48,${alpha})`; g.lineWidth = rs(width);
      g.beginPath();
      pts.forEach(([x, z], i) => {
        const [nx, nz] = pts[Math.min(i + 1, pts.length - 1)], [px2, pz2] = pts[Math.max(i - 1, 0)];
        let tx = nx - px2, tz = nz - pz2; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
        const [cx, cz] = w2c(x - tz * off * s, z + tx * off * s);
        i ? g.lineTo(cx, cz) : g.moveTo(cx, cz);
      });
      g.stroke();
      g.strokeStyle = `rgba(250,234,210,${alpha * 0.55})`; g.lineWidth = rs(width * 0.5);
      g.beginPath();
      pts.forEach(([x, z], i) => {
        const [nx, nz] = pts[Math.min(i + 1, pts.length - 1)], [px2, pz2] = pts[Math.max(i - 1, 0)];
        let tx = nx - px2, tz = nz - pz2; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l;
        const [cx, cz] = w2c(x - tz * (off + width * 1.1) * s, z + tx * (off + width * 1.1) * s);
        i ? g.lineTo(cx, cz) : g.moveTo(cx, cz);
      });
      g.stroke();
    }
  }
  const curve = (p0, p1, p2, n = 40) => Array.from({ length: n + 1 }, (_, i) => { const t = i / n, a = (1 - t) ** 2, b = 2 * t * (1 - t), c = t * t; return [a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]]; });
  track(curve([14, 46], [16, 18], [8, 9]), 0.28, 0.5);
  track(curve([-30, 24], [-8, 24], [-9, 8]), 0.26, 0.42);
  track(curve([-12, 44], [-14, 22], [-5, 13]), 0.2, 0.28);
  // 足跡（点列）
  g.fillStyle = 'rgba(96,66,54,.35)';
  const walk = curve([-5.6, 16], [-6, 13], [-4.2, 9], 30);
  walk.forEach(([x, z], i) => { const [cx, cz] = w2c(x + (i % 2 ? .25 : -.25), z); g.beginPath(); g.ellipse(cx, cz, rs(.1), rs(.16), 0, 0, 7); g.fill(); });
  g.globalCompositeOperation = 'multiply';
  g.fillStyle = `rgb(${mul.map((m) => Math.round(m * 255)).join(',')})`; g.fillRect(0, 0, TEX, TEX);
  g.globalCompositeOperation = 'source-over';
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return t;
}
function makeRipple() {
  const S = 512, c = document.createElement('canvas'); c.width = c.height = S;
  const g = c.getContext('2d'), img = g.createImageData(S, S), d = img.data, N = 11;
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const u = x / S, v = y / S, TAU = 6.2831853;
    const warp = 0.22 * Math.sin(TAU * (u * 2 + 0.1)) + 0.13 * Math.sin(TAU * (u * 5 + v * 2)) + 0.07 * Math.sin(TAU * (u * 11 - v * 3));
    const ph = TAU * (v * N + warp);
    const h = 0.5 + 0.5 * Math.sin(ph + 0.7 * Math.sin(ph));
    const grain = NIGHT ? 0 : (hash(x, y) - 0.5) * 0.08;
    const val = Math.max(0, Math.min(1, h + grain)) * 255;
    const i = (y * S + x) * 4; d[i] = d[i + 1] = d[i + 2] = val; d[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(G / 11, G / 11); t.rotation = 0.55; t.center.set(.5, .5); t.anisotropy = 8;
  return t;
}

const groundGeo = new THREE.PlaneGeometry(G, G, 240, 240).rotateX(-Math.PI / 2);
{
  const p = groundGeo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, H(p.getX(i), p.getZ(i)));
  groundGeo.computeVertexNormals();
}
const ground = new THREE.Mesh(groundGeo, new THREE.MeshStandardMaterial({
  map: makeGroundColor(), bumpMap: makeRipple(), bumpScale: M.bump ?? 1.1, roughness: M.rough, metalness: 0
}));
ground.receiveShadow = true;
scene.add(ground);

// ---- ヘルパー ----
const mat = (color, o = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.8, metalness: 0.05, ...(NIGHT ? { emissive: color, emissiveIntensity: 0.1 } : {}), ...o });
function add(parent, geo, m, x = 0, y = 0, z = 0, cast = true) {
  const mesh = new THREE.Mesh(geo, m); mesh.position.set(x, y, z);
  mesh.castShadow = cast; mesh.receiveShadow = true; parent.add(mesh); return mesh;
}
function glowTex(inner = 'rgba(255,255,255,1)', outer = 'rgba(255,255,255,0)') {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d'), gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, inner); gr.addColorStop(1, outer); g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

// ---- ヘリ（機首 +x、上 +y） ----
const heli = new THREE.Group();
const olive = mat(0x4b5238, { roughness: 0.55, metalness: 0.25 });
const darkOlive = mat(0x353b28, { roughness: 0.6, metalness: 0.2 });
const glass = mat(0x1a2830, { roughness: 0.15, metalness: 0.7 });
{
  const body = add(heli, new THREE.CapsuleGeometry(1.15, 3.6, 8, 20).rotateZ(Math.PI / 2), olive, 0.1, 1.95, 0);
  body.scale.set(1, 0.92, 0.88);
  add(heli, new THREE.BoxGeometry(2.9, 0.55, 1.5), darkOlive, -0.2, 3.05, 0);
  for (const s of [-1, 1]) add(heli, new THREE.CylinderGeometry(0.32, 0.36, 2.0, 12).rotateZ(Math.PI / 2), darkOlive, -0.7, 3.25, s * 0.55);
  const nose = add(heli, new THREE.SphereGeometry(1, 20, 14), glass, 2.35, 2.1, 0); nose.scale.set(1.15, 0.8, 0.88);
  add(heli, new THREE.CylinderGeometry(0.46, 0.2, 5.4, 14).rotateZ(Math.PI / 2), olive, -4.6, 2.45, 0);
  const fin = add(heli, new THREE.BoxGeometry(0.95, 2.0, 0.16), olive, -7.1, 3.35, 0); fin.rotation.z = 0.35;
  add(heli, new THREE.BoxGeometry(0.85, 0.1, 2.3), olive, -6.7, 2.55, 0);
  for (const [x, z] of [[1.4, 0.95], [1.4, -0.95], [-2.6, 0]]) {
    add(heli, new THREE.CylinderGeometry(0.34, 0.34, 0.28, 14).rotateX(Math.PI / 2), mat(0x15171a), x, 0.38, z);
    add(heli, new THREE.BoxGeometry(0.16, 0.7, 0.16), darkOlive, x, 0.75, z * 0.85);
  }
  // 赤十字（両側）
  const cc = document.createElement('canvas'); cc.width = cc.height = 64;
  const cg = cc.getContext('2d'); cg.fillStyle = '#e8e8e0'; cg.fillRect(0, 0, 64, 64); cg.fillStyle = '#c43a30'; cg.fillRect(25, 10, 14, 44); cg.fillRect(10, 25, 44, 14);
  const crossMat = new THREE.MeshStandardMaterial({ map: new THREE.CanvasTexture(cc), roughness: 0.7 });
  for (const s of [-1, 1]) { const p = new THREE.Mesh(new THREE.PlaneGeometry(0.85, 0.85), crossMat); p.position.set(0.15, 2.2, s * 1.0); p.rotation.y = s > 0 ? 0 : Math.PI; heli.add(p); }
  // 開いたスライドドアの暗い内側
  for (const s of [1]) { const p = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 1.0), mat(0x14171a, { roughness: 1 })); p.position.set(-0.9, 2.0, s * 1.015); heli.add(p); }
}
// メインローター
const rotor = new THREE.Group(); rotor.position.set(0, 3.6, 0); heli.add(rotor);
add(rotor, new THREE.CylinderGeometry(0.22, 0.28, 0.35, 12), mat(0x23262a), 0, 0.05, 0);
const bladeMat = mat(0x1d2024, { roughness: 0.5 });
for (let i = 0; i < 4; i++) {
  const b = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.04, 0.3), bladeMat);
  b.position.set(0, 0.2, 0); const arm = new THREE.Group(); arm.rotation.y = i * Math.PI / 2; b.position.x = 2.4; arm.add(b); rotor.add(arm);
  b.castShadow = true;
}
const disc = new THREE.Mesh(new THREE.CircleGeometry(4.9, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x14161a, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide }));
disc.position.set(0, 3.7, 0); heli.add(disc);
const wash = new THREE.Mesh(new THREE.RingGeometry(4.2, 5.3, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xfff4de, transparent: true, opacity: 0.08, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide }));
wash.position.set(0, 3.75, 0); heli.add(wash);
// テールローター
const tail = new THREE.Group(); tail.position.set(-7.25, 3.5, 0.28); heli.add(tail);
const tdisc = new THREE.Mesh(new THREE.CircleGeometry(1.0, 24), new THREE.MeshBasicMaterial({ color: 0x14161a, transparent: true, opacity: 0.2, depthWrite: false, side: THREE.DoubleSide })); tail.add(tdisc);
const tb = new THREE.Mesh(new THREE.BoxGeometry(2, 0.12, 0.03), bladeMat); tail.add(tb);

heli.rotation.y = -Math.PI * 0.86;
scene.add(heli);
heli.updateMatrixWorld(true);

// 着陸灯（機首から前下方）
const noseW = new THREE.Vector3(3.3, 1.6, 0.0).applyMatrix4(heli.matrixWorld);
const fwd = new THREE.Vector3(1, 0, 0).transformDirection(heli.matrixWorld);
const aim = noseW.clone().addScaledVector(fwd, 13); aim.y = 0;
{
  const spot = new THREE.SpotLight(0xffe2a8, GLOW ? M.spotI : 380, 40, 0.34, 0.65, 1.4);
  spot.position.copy(noseW); spot.target.position.copy(aim); spot.castShadow = false;
  scene.add(spot, spot.target);
  const L = noseW.distanceTo(aim), dir = aim.clone().sub(noseW).normalize();
  const cone = new THREE.Mesh(new THREE.ConeGeometry(3.4, L, 28, 1, true).translate(0, -L / 2, 0),
    new THREE.MeshBasicMaterial({ color: 0xffe2a8, transparent: true, opacity: NIGHT ? 0.11 : GLOW ? 0.16 : 0.06, blending: THREE.AdditiveBlending, fog: false, depthWrite: false, side: THREE.DoubleSide }));
  cone.position.copy(noseW); cone.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir); scene.add(cone);
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(10, 8).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: glowTex('rgba(255,236,190,.9)'), transparent: true, opacity: NIGHT ? 0.28 : GLOW ? 0.5 : 0.18, blending: THREE.AdditiveBlending, fog: false, depthWrite: false }));
  pool.position.set(aim.x, 0.06, aim.z); pool.rotation.y = Math.atan2(-dir.z, dir.x) ; scene.add(pool);
  const lamp = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex('rgba(255,244,214,1)'), color: 0xffffff, blending: THREE.AdditiveBlending, fog: false, depthWrite: false, transparent: true }));
  lamp.scale.set(2.6, 2.6, 1); lamp.position.copy(noseW); scene.add(lamp);
}

// ---- 隊員・民間人 ----
function person({ suit = 0x555b3d, vest = 0x40452e, skin = 0xc9a07a, helmet = true, rifle = true, kneel = false, hair = 0x2a211c } = {}) {
  const g = new THREE.Group();
  const legH = kneel ? 0.5 : 0.85;
  add(g, new THREE.BoxGeometry(0.26, legH, 0.3), mat(suit), 0.14, legH / 2, 0);
  add(g, new THREE.BoxGeometry(0.26, legH, 0.3), mat(suit), -0.14, legH / 2, kneel ? 0.15 : 0);
  const torso = add(g, new THREE.CapsuleGeometry(0.26, 0.42, 4, 10), mat(vest), 0, legH + 0.42, 0);
  torso.scale.set(1.15, 1, 0.8);
  add(g, new THREE.BoxGeometry(0.46, 0.5, 0.2), mat(0x2c2f22), 0, legH + 0.5, -0.24);
  add(g, new THREE.SphereGeometry(0.17, 12, 10), mat(skin), 0, legH + 0.98, 0.02);
  if (helmet) { const h = add(g, new THREE.SphereGeometry(0.21, 12, 8, 0, 6.283, 0, 1.7), mat(0x3a3f2a), 0, legH + 1.02, 0.0); h.scale.set(1, 0.85, 1.1); }
  else add(g, new THREE.SphereGeometry(0.18, 12, 8, 0, 6.283, 0, 1.6), mat(hair), 0, legH + 1.03, -0.01);
  if (rifle) { const r = add(g, new THREE.BoxGeometry(0.1, 0.12, 1.0), mat(0x16181a), 0.2, legH + 0.62, 0.45); r.rotation.x = 0.1; add(g, new THREE.BoxGeometry(0.12, 0.3, 0.12), mat(suit), 0.2, legH + 0.62, 0.0); }
  g.scale.setScalar(1.15);
  return g;
}
function place(obj, x, z, ry = 0, y = 0) { obj.position.set(x, H(x, z) + y, z); obj.rotation.y = ry; scene.add(obj); return obj; }
// 兵士（rotation.y=0 のとき +z を向く）
const heading = (dx, dz) => Math.atan2(dx, dz);
const s1 = place(person({ kneel: true }), -7.0, -5.4, heading(-1, -1));
const s2 = place(person({ kneel: true }), 7.4, -8.6, heading(1, -0.5));
const s3 = place(person(), 5.6, 5.4, heading(1, 0.8));
const s4 = place(person({ kneel: true }), -4.8, 3.6, heading(-1, 0.6));
const s5 = place(person(), 3.0, -6.0, heading(0.3, -1));
// 担架と救助対象
const stretcher = new THREE.Group();
add(stretcher, new THREE.BoxGeometry(0.7, 0.07, 1.9), mat(0x6b6a58), 0, 0.88, 0);
const body = add(stretcher, new THREE.CapsuleGeometry(0.22, 1.0, 4, 10).rotateX(Math.PI / 2), mat(0xc8b79a), 0, 1.02, 0.05); body.scale.set(1.1, 1, 1);
add(stretcher, new THREE.BoxGeometry(0.72, 0.1, 1.0), mat(0xb35a2d), 0, 1.08, 0.2);
place(stretcher, -5.0, 10.2, heading(0.4, -1));
place(person({ suit: 0x6b5a48, vest: 0x8a6f54, helmet: false, rifle: false }), -5.5, 12.2, heading(0.4, -1));
place(person({ suit: 0x4a4f36, vest: 0x40452e, rifle: false }), -4.2, 8.3, heading(0.4, -1));
place(person({ suit: 0x5a6070, vest: 0x8d8d88, helmet: false, rifle: false, hair: 0x1a1612 }), -7.2, 9.6, heading(0.6, -1));
place(person({ suit: 0x70604a, vest: 0xa09070, helmet: false, rifle: false, hair: 0x3a2c20 }), -6.4, 11.4, heading(0.5, -1));

// ---- 地物：建物・岩・木箱 ----
function boulder(x, z, s, c = 0x7b6652) {
  const g = new THREE.IcosahedronGeometry(1, 1), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) { const k = 0.78 + 0.45 * hash(Math.round(p.getX(i) * 40) + (x * 7 | 0), Math.round(p.getZ(i) * 40) + (z * 5 | 0)); p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.8, p.getZ(i) * k); }
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: c, roughness: 0.95, flatShading: true }));
  m.scale.set(s, s * (0.7 + rnd() * 0.3), s * (0.8 + rnd() * 0.4)); m.rotation.y = rnd() * 6;
  m.position.set(x, H(x, z) + s * 0.2, z); m.castShadow = m.receiveShadow = true; scene.add(m);
}
for (let i = 0; i < 30; i++) {
  const a = rnd() * 6.283, r = 14 + rnd() * 22;
  const x = Math.cos(a) * r * 0.65, z = Math.sin(a) * r * 1.15 - 2;
  if (Math.abs(x) < 20 && z > -30 && z < 30) boulder(x, z, 0.5 + rnd() * rnd() * 2.2, rnd() < 0.5 ? 0x7b6652 : 0x8a7360);
}
boulder(-11.5, 3.5, 1.6); boulder(10.6, 1.2, 1.2); boulder(-3, -15, 1.9); boulder(12, 10, 1.4);

function building(x, z, w, d, h, ry) {
  const g = new THREE.Group();
  const wall = mat(0xbf9f7c, { roughness: 1 }), roof = mat(0xa2856a, { roughness: 1 });
  add(g, new THREE.BoxGeometry(w, h, d), wall, 0, h / 2, 0);
  add(g, new THREE.BoxGeometry(w + 0.5, 0.28, d + 0.5), roof, 0, h + 0.14, 0);
  add(g, new THREE.BoxGeometry(w * 0.4, 0.5, d * 0.35), wall, -w * 0.15, h + 0.5, -d * 0.1);
  add(g, new THREE.BoxGeometry(1.1, 2.0, 0.1), mat(0x2a211c, { roughness: 1 }), -w * 0.2, 1.0, d / 2 + 0.03, false);
  add(g, new THREE.BoxGeometry(0.9, 0.8, 0.1), mat(0x2a211c, { roughness: 1 }), w * 0.2, 1.8, d / 2 + 0.03, false);
  return place(g, x, z, ry);
}
building(-10.5, -10.5, 7.5, 5.5, 3.2, 0.25);
building(10.5, -14.5, 8.5, 6.0, 3.5, -0.3);
building(-17, 9, 5.5, 5.0, 2.9, 0.6);
// 低い壁と土のう
function wallSeg(x, z, len, ry) { const g = new THREE.Group(); add(g, new THREE.BoxGeometry(len, 1.1, 0.5), mat(0xb59878, { roughness: 1 }), 0, 0.55, 0); place(g, x, z, ry); }
wallSeg(6.6, -9.6, 5.5, 0.15); wallSeg(-5.8, -6.6, 4.2, -0.5);
// 木箱
function crate(x, z, ry, s = 1, c = 0x5c5a3e) { const g = new THREE.Group(); add(g, new THREE.BoxGeometry(1.1 * s, 0.9 * s, 0.9 * s), mat(c, { roughness: 0.9 }), 0, 0.45 * s, 0); place(g, x, z, ry); }
crate(-8.9, -4.4, 0.3); crate(-8.7, -3.2, 0.1, 0.9, 0x6a5a3a); crate(-7.8, -3.9, 0.5, 1.1, 0x4f5238); crate(9.1, -6.9, 0.2); crate(10.2, -6.3, 0.7, 0.9, 0x6a5a3a);
// 土のう
for (let i = 0; i < 6; i++) { const b = new THREE.Mesh(new THREE.SphereGeometry(0.4, 8, 6), mat(0xb7a98a, { roughness: 1 })); b.scale.set(1.3, 0.55, 0.8); b.position.set(-6 + i * 0.7, H(-6, -6) + 0.22, -7.6 + Math.sin(i) * 0.15); b.castShadow = b.receiveShadow = true; scene.add(b); }

// ---- 選択リング・警戒方向の扇形（足元に貼る発光UI） ----
const addGlow = (m) => { m.material.blending = GLOW ? THREE.AdditiveBlending : THREE.NormalBlending; m.material.depthWrite = false; m.material.transparent = true; if (GLOW) m.material.fog = false; return m; };
const rings = [];
function ring(obj, color, op, r = 1.15) {
  const m = addGlow(new THREE.Mesh(new THREE.RingGeometry(r, r + 0.1, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color, opacity: op })));
  m.position.copy(obj.position); m.position.y += 0.07; scene.add(m);
  const m2 = addGlow(new THREE.Mesh(new THREE.RingGeometry(r + 0.1, r + 0.55, 48).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color, opacity: op * 0.2 })));
  m2.position.copy(m.position); scene.add(m2); rings.push(m, m2);
}
const RC = GLOW ? [0x9fd0ff, 0x7aa8e8] : [0x2f7dff, 0x4a86e8];
ring(s1, RC[0], 1.0); [s2, s3, s4, s5].forEach((s) => ring(s, RC[1], 0.7));
// 扇形（dx,dz = ワールドでの向き）。rotateX(-90°) で (cosφ, sinφ)→(cosφ, 0, -sinφ) なので φ = atan2(-dz, dx)
function fan(obj, dx, dz, spread, R, color = GLOW ? 0xa8ffc0 : 0x1fd28a) {
  const cx = obj.position.x, cz = obj.position.z, y = obj.position.y + 0.09;
  const phi = Math.atan2(-dz, dx), a0 = phi - spread / 2;
  const mk = (geo, op) => { const m = addGlow(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ color, opacity: op, side: THREE.DoubleSide }))); m.position.set(cx, y, cz); scene.add(m); return m; };
  mk(new THREE.CircleGeometry(R, 40, a0, spread).rotateX(-Math.PI / 2), GLOW ? 0.12 : 0.16);
  mk(new THREE.RingGeometry(R - 0.16, R, 40, 1, a0, spread).rotateX(-Math.PI / 2), 0.95);
  for (const a of [a0, a0 + spread]) {
    const line = mk(new THREE.PlaneGeometry(R, 0.16).translate(R / 2, 0, 0).rotateX(-Math.PI / 2), 0.9);
    line.rotation.y = a;
  }
}
fan(s1, -1, 0.75, 1.2, 8.5);
fan(s2, 1, 0.9, 1.1, 8.0);

// ---- 土煙 ----
const N = 1500, dpos = new Float32Array(N * 3), dpar = [];
for (let i = 0; i < N; i++) dpar.push({ a: rnd() * 6.283, r: 2.5 + Math.pow(rnd(), 0.8) * 10, y: rnd() * 1.6, w: (0.6 + rnd() * 0.6), s: rnd() });
const dgeo = new THREE.BufferGeometry(); dgeo.setAttribute('position', new THREE.BufferAttribute(dpos, 3));
const dust = new THREE.Points(dgeo, new THREE.PointsMaterial({ map: NIGHT ? glowTex('rgba(110,150,225,1)', 'rgba(110,150,225,0)') : glowTex('rgba(236,214,184,1)', 'rgba(236,214,184,0)'), size: NIGHT ? 6 : 3.4, transparent: true, opacity: NIGHT ? 0.05 : GLOW ? 0.16 : 0.2, depthWrite: false, sizeAttenuation: true }));
dust.frustumCulled = false; scene.add(dust);
const dust2 = new THREE.Points(dgeo, new THREE.PointsMaterial({ color: NIGHT ? 0x9fc0ff : 0xfff0d6, size: 0.12, transparent: true, opacity: NIGHT ? 0.22 : 0.55, depthWrite: false, sizeAttenuation: true }));
dust2.frustumCulled = false; scene.add(dust2);


// ---- 夜：投光の光の筋（円錐＋ノイズ）、足元の光だまり、ランタン、漂う粒子 ----
const beams = [];
const beamMat = (color) => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false,
  uniforms: { uColor: { value: new THREE.Color(color) }, uTime: { value: 0 } },
  vertexShader: `varying vec3 vW; varying vec3 vN; varying float vT;
    void main(){ vec4 w = modelMatrix * vec4(position,1.); vW = w.xyz; vN = normalize(mat3(modelMatrix)*normal); vT = -position.y; gl_Position = projectionMatrix * viewMatrix * w; }`,
  fragmentShader: `uniform vec3 uColor; uniform float uTime; varying vec3 vW; varying vec3 vN; varying float vT;
    void main(){
      vec3 v = normalize(cameraPosition - vW);
      float f = pow(abs(dot(normalize(vN), v)), 0.9);          // 筒の中心ほど濃く、縁は薄く
      float t = clamp(vT / 34., 0., 1.);
      float a = smoothstep(0., .10, t) * (1. - .55 * t);        // 光源付近はにじませ、下へ向かって薄く
      float ang = atan(vW.x, vW.z);
      float n = .72 + .28 * sin(ang * 6. + uTime * .35 + vW.y * .18) * sin(ang * 11. - uTime * .22 + vW.y * .1);
      a *= smoothstep(0., 2.5, vW.y);                           // 地面で消える
      gl_FragColor = vec4(uColor * f * a * n * .5, 1.);
    }`
});
function floodlight(x, z, h = 34, R = 4.4, color = 0x78b4ff, I = 800) {
  const spot = new THREE.SpotLight(color, I, 90, Math.atan(R / h), 0.75, 2);
  spot.position.set(x, h, z); spot.target.position.set(x, 0, z); scene.add(spot, spot.target);
  const cone = new THREE.Mesh(new THREE.ConeGeometry(R * 1.05, h, 40, 1, true).translate(0, -h / 2, 0), beamMat(color));
  cone.position.set(x, h, z); scene.add(cone); beams.push(cone);
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(R * 3.4, R * 3.4).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ map: glowTex('rgba(140,190,255,.8)'), transparent: true, opacity: 0.1, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  pool.position.set(x, H(x, z) + 0.08, z); scene.add(pool);
  // 光の中を漂う粒子
  const n = 220, pos = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const r = Math.sqrt(rnd()) * R * 0.95, a = rnd() * 6.283, y = rnd() * h * 0.8; const rr = r * (1 - y / h * 0.0 + 0) * (0.35 + 0.65 * (1 - y / h)); pos[i * 3] = x + Math.cos(a) * rr; pos[i * 3 + 1] = 1 + y; pos[i * 3 + 2] = z + Math.sin(a) * rr; }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const pts = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xcfe4ff, size: 0.2, transparent: true, opacity: 0.8, depthWrite: false, blending: THREE.AdditiveBlending, sizeAttenuation: true, fog: false }));
  pts.frustumCulled = false; scene.add(pts); beams.push({ pts, base: pos.slice() });
}
function lantern(x, y, z, color = 0xff8a3a) {
  const l = new THREE.PointLight(color, 55, 16, 2); l.position.set(x, y, z); scene.add(l);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex('rgba(255,170,90,1)'), color: 0xffffff, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, fog: false }));
  s.scale.set(1.9, 1.9, 1); s.material.opacity = 0.75; s.position.set(x, y, z); scene.add(s);
  const pool = new THREE.Mesh(new THREE.PlaneGeometry(9, 9).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ map: glowTex('rgba(255,150,70,.7)'), transparent: true, opacity: 0.28, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
  pool.position.set(x, H(x, z) + 0.08, z); scene.add(pool);
}
if (NIGHT) {
  floodlight(-11, -1); floodlight(12, 5); floodlight(2, -17, 34, 4.4, 0x78b4ff, 300);
  lantern(-8.0, 2.4, -7.0); lantern(8.2, 2.4, -11.2);
  // ブルーム（半解像度）。?bloom=0 で無効
  if (P.get('bloom') !== '0') {
    const sz = renderer.getSize(new THREE.Vector2()), pr = renderer.getPixelRatio();
    const rt = new THREE.WebGLRenderTarget(sz.x * pr, sz.y * pr, { type: THREE.HalfFloatType, samples: 4 });
    composer = new EffectComposer(renderer, rt);
    composer.addPass(new RenderPass(scene, camera));
    composer.addPass(new UnrealBloomPass(new THREE.Vector2(sz.x / 2, sz.y / 2), 0.55, 0.65, 0.92));
    composer.addPass(new OutputPass());
    composer.setSize(sz.x, sz.y);
  }
}

// ---- ミニマップ ----
function drawMini() {
  const c = document.getElementById('mini'), g = c.getContext('2d'), S = c.width;
  g.fillStyle = '#242820'; g.fillRect(0, 0, S, S);
  const gg = g.createRadialGradient(S / 2, S / 2, 10, S / 2, S / 2, S * 0.6); gg.addColorStop(0, 'rgba(170,150,110,.5)'); gg.addColorStop(1, 'rgba(60,56,44,.2)');
  g.fillStyle = gg; g.fillRect(0, 0, S, S);
  const m = (x, z) => [S / 2 + x * 4.4, S / 2 + z * 3.4];
  g.strokeStyle = 'rgba(255,255,255,.7)'; g.lineWidth = 2; const [vx, vz] = m(-13, -26); g.strokeRect(vx, vz, 26 * 4.4, 52 * 3.4 * 0.62);
  g.fillStyle = '#e8e4d4'; for (const o of [s1, s2, s3, s4, s5]) { const [x, z] = m(o.position.x, o.position.z); g.beginPath(); g.arc(x, z, 5, 0, 7); g.fill(); }
  g.fillStyle = '#9fd0ff'; { const [x, z] = m(s1.position.x, s1.position.z); g.beginPath(); g.arc(x, z, 6, 0, 7); g.fill(); }
  g.fillStyle = '#ffb43a'; { const [x, z] = m(-5, 10); g.beginPath(); g.arc(x, z, 5, 0, 7); g.fill(); }
  const [hx, hz] = m(0, 0); g.fillStyle = '#9ad28a'; g.fillRect(hx - 12, hz - 4, 24, 8); g.fillRect(hx - 3, hz - 11, 6, 22);
}
drawMini();

// ---- ループ ----
const clock = new THREE.Clock();
function frame(tt) {
  rotor.rotation.y = tt * 24; tail.rotation.z = tt * 30;
  for (let i = 0; i < N; i++) {
    const p = dpar[i], a = p.a + tt * p.w * (2.2 / Math.max(2, p.r * 0.35));
    const r = p.r + Math.sin(tt * 0.8 + p.s * 9) * 0.5;
    dpos[i * 3] = Math.cos(a) * r; dpos[i * 3 + 1] = 0.15 + p.y * (0.6 + 0.4 * Math.sin(tt * 1.3 + p.s * 7)); dpos[i * 3 + 2] = Math.sin(a) * r;
  }
  dgeo.attributes.position.needsUpdate = true;
  const pulse = 1 + 0.04 * Math.sin(tt * 3);
  rings.forEach((m) => m.scale.setScalar(pulse));
  wash.scale.setScalar(1 + 0.05 * Math.sin(tt * 9));
  for (const b of beams) { if (b.material) b.material.uniforms.uTime.value = tt; else { const p = b.pts.geometry.attributes.position, o = b.base; for (let i = 0; i < p.count; i++) { p.setY(i, o[i * 3 + 1] + Math.sin(tt * 0.4 + i) * 0.35); p.setX(i, o[i * 3] + Math.sin(tt * 0.3 + i * 1.7) * 0.25); } p.needsUpdate = true; } }
  if (composer) composer.render(); else renderer.render(scene, camera);
}
if (FIXED_T !== null) { frame(FIXED_T); frame(FIXED_T); window.__ready = true; }
else { renderer.setAnimationLoop(() => frame(clock.getElapsedTime())); window.__ready = true; }
