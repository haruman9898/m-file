// 荒野ジオラマの地形と小物(すべてコード生成・InstancedMesh)
import * as THREE from 'three';
import { mergeGeometries } from './addons/utils/BufferGeometryUtils.js';

export function mulberry(seed) { let a = seed >>> 0; return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
const hash2 = (x, y) => { let h = Math.imul(x | 0, 374761393) + Math.imul(y | 0, 668265263); h = Math.imul(h ^ h >>> 13, 1274126177); return ((h ^ h >>> 16) >>> 0) / 4294967296; };
const sm = t => t * t * (3 - 2 * t);
export function vnoise(x, y) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
  const a = hash2(xi, yi), b = hash2(xi + 1, yi), c = hash2(xi, yi + 1), d = hash2(xi + 1, yi + 1);
  const u = sm(xf), v = sm(yf);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
const fbm = (x, y) => vnoise(x, y) * 0.55 + vnoise(x * 2.1 + 7, y * 2.1 + 3) * 0.3 + vnoise(x * 4.3 + 1, y * 4.3 + 9) * 0.15;

// ---- 乾いた川跡の中心線 ----
export const riverX = z => 8.5 + 0.30 * z + 2.6 * Math.sin(0.11 * z + 0.6);
export const riverDist = (x, z) => Math.abs(x - riverX(z)) * 0.92;   // 概算距離
const RIVER_W = 3.4;
export function terrainH(x, z) {
  let h = (fbm(x * 0.045, z * 0.045) - 0.5) * 1.6 + (fbm(x * 0.15 + 20, z * 0.15) - 0.5) * 0.22;
  const d = riverDist(x, z);
  const rv = 1 - THREE.MathUtils.smoothstep(d, RIVER_W * 0.6, RIVER_W * 1.6);
  h -= rv * 0.55;
  // 中央の戦闘エリアは平坦に
  const cd = Math.hypot(x, z * 0.8);
  const flat = 1 - THREE.MathUtils.smoothstep(cd, 10, 24);
  h = h * (1 - flat * 0.85);
  return h;
}

const C = (hex) => new THREE.Color(hex);
const mixc = (a, b, t) => a.clone().lerp(b, t);


export const GROUND_SIZE = 130;
function groundTexture(size) {
  const N = 512, small = document.createElement('canvas'); small.width = small.height = N;
  const sx = small.getContext('2d'), im = sx.createImageData(N, N);
  const dirt = C(0xcaa078), dirt2 = C(0xbb9068), pink = C(0xc4958a), purple = C(0xa98a9c), pale = C(0xdac4b4), dry = C(0xcf9d62), dark = C(0x8f6a56);
  for (let py = 0; py < N; py++) for (let px = 0; px < N; px++) {
    const x = (px / N - 0.5) * size, z = (py / N - 0.5) * size;
    const n1 = fbm(x * 0.07 + 3, z * 0.07), n2 = fbm(x * 0.19 + 9, z * 0.19 + 2), n3 = vnoise(x * 0.9, z * 0.9);
    let c = mixc(dirt, dirt2, n1);
    c = mixc(c, pink, THREE.MathUtils.smoothstep(n2, 0.5, 0.75) * 0.45);
    c = mixc(c, purple, THREE.MathUtils.smoothstep(fbm(x * 0.05 + 40, z * 0.05), 0.55, 0.8) * 0.35);
    c = mixc(c, dry, THREE.MathUtils.smoothstep(fbm(x * 0.1 + 80, z * 0.1), 0.58, 0.8) * 0.4);
    c = mixc(c, dark, THREE.MathUtils.smoothstep(fbm(x * 0.33 + 5, z * 0.33 + 50), 0.6, 0.85) * 0.35);
    const d = riverDist(x, z);
    const rv = 1 - THREE.MathUtils.smoothstep(d, RIVER_W * 0.5, RIVER_W * 1.3);
    c = mixc(c, mixc(pale, C(0xc2aaa4), n3), rv * 0.9);
    c.multiplyScalar(0.94 + n3 * 0.1);
    const k = (py * N + px) * 4; const hx = c.getHex(); im.data[k] = hx >> 16 & 255; im.data[k + 1] = hx >> 8 & 255; im.data[k + 2] = hx & 255; im.data[k + 3] = 255;
  }
  sx.putImageData(im, 0, 0);
  const T = 2048, cv = document.createElement('canvas'); cv.width = cv.height = T; const x = cv.getContext('2d');
  x.imageSmoothingEnabled = true; x.imageSmoothingQuality = 'high'; x.drawImage(small, 0, 0, T, T);
  const rnd = mulberry(321), w2p = v => (v / size + 0.5) * T;
  // 粒状ノイズ
  for (let i = 0; i < 90000; i++) { const l = rnd() < 0.5; x.fillStyle = l ? 'rgba(255,230,210,0.10)' : 'rgba(60,30,40,0.12)'; x.fillRect(rnd() * T, rnd() * T, 1 + rnd() * 2, 1 + rnd() * 2); }
  // 小石 (川跡は密、影を右下に落とす)
  const pebble = (px, py, r, tone) => {
    x.fillStyle = 'rgba(70,40,60,0.45)'; x.beginPath(); x.ellipse(px + r * 0.7, py + r * 0.5, r * 1.1, r * 0.8, 0.5, 0, 6.3); x.fill();
    const l = 105 + tone * 100; x.fillStyle = `rgb(${l * 1.05 | 0},${l * 0.86 | 0},${l * 0.78 | 0})`;
    x.beginPath(); x.ellipse(px, py, r, r * 0.8, rnd() * 3, 0, 6.3); x.fill();
    x.fillStyle = 'rgba(255,235,215,0.20)'; x.beginPath(); x.ellipse(px - r * 0.25, py - r * 0.25, r * 0.5, r * 0.35, 0, 0, 6.3); x.fill();
  };
  let placed = 0;
  for (let i = 0; i < 60000 && placed < 22000; i++) {
    const wx = (rnd() - 0.5) * size, wz = (rnd() - 0.5) * size, d = riverDist(wx, wz);
    const pr = d < RIVER_W * 1.1 ? 0.9 : d < RIVER_W * 2.2 ? 0.25 : 0.05;
    if (rnd() > pr) continue;
    pebble(w2p(wx), w2p(wz), 1.0 + rnd() * rnd() * 3.6, rnd()); placed++;
  }
  // 川跡の石畳: 輪郭付きの丸石を敷き詰める
  for (let i = 0; i < 90000 && placed < 52000; i++) {
    const wx = (rnd() - 0.5) * size, wz = (rnd() - 0.5) * size;
    if (riverDist(wx, wz) > RIVER_W * 1.25) continue; if (Math.abs(wz) > 48) continue;
    const px = w2p(wx), py = w2p(wz), r = 2 + rnd() * 5, l = 150 + rnd() * 90;
    x.fillStyle = 'rgba(70,45,65,0.38)'; x.beginPath(); x.ellipse(px + r * 0.3, py + r * 0.3, r * 1.1, r * 0.9, rnd() * 3, 0, 6.3); x.fill();
    x.fillStyle = `rgb(${l * 1.0 | 0},${l * 0.86 | 0},${l * 0.82 | 0})`; x.beginPath(); x.ellipse(px, py, r, r * 0.8, rnd() * 3, 0, 6.3); x.fill(); placed++;
  }
  // 乾いた草の筆跡・ひび・暗い土の点
  for (let i = 0; i < 60000; i++) {
    const wx = (rnd() - 0.5) * size, wz = (rnd() - 0.5) * size; if (riverDist(wx, wz) < RIVER_W * 1.1) continue;
    const px = w2p(wx), py = w2p(wz), a = -1.2 + rnd() * 0.6, L = 3 + rnd() * 9;
    const dry = rnd() < 0.55; x.strokeStyle = dry ? `rgba(${200 + rnd() * 40 | 0},${160 + rnd() * 40 | 0},${90 + rnd() * 30 | 0},0.7)` : `rgba(${90 + rnd() * 40 | 0},${60 + rnd() * 30 | 0},${60 + rnd() * 30 | 0},0.6)`;
    x.lineWidth = 1 + rnd(); x.beginPath(); x.moveTo(px, py); x.lineTo(px + Math.cos(a) * L, py + Math.sin(a) * L); x.stroke();
  }
  x.strokeStyle = 'rgba(70,40,55,0.5)'; x.lineWidth = 1.2;
  for (let i = 0; i < 1800; i++) { let px = rnd() * T, py = rnd() * T; x.beginPath(); x.moveTo(px, py); for (let k = 0; k < 6; k++) { px += (rnd() - 0.5) * 22; py += (rnd() - 0.5) * 22; x.lineTo(px, py); } x.stroke(); }
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter;
  return t;
}
function detailTex() {
  const n = 256, cv = document.createElement('canvas'); cv.width = cv.height = n; const x = cv.getContext('2d'), r = mulberry(555);
  x.fillStyle = '#9a9a9a'; x.fillRect(0, 0, n, n);
  const im = x.getImageData(0, 0, n, n); for (let i = 0; i < n * n; i++) { const v = 130 + (r() - 0.5) * 70; im.data[i * 4] = v; im.data[i * 4 + 1] = v; im.data[i * 4 + 2] = v; } x.putImageData(im, 0, 0);
  const wrap = (fn) => { for (const ox of [-n, 0, n]) for (const oy of [-n, 0, n]) fn(ox, oy); };
  for (let i = 0; i < 260; i++) { const px = r() * n, py = r() * n, rr = 1.5 + r() * 4.5, l = 60 + r() * 150;
    wrap((ox, oy) => { x.fillStyle = 'rgba(20,10,20,0.45)'; x.beginPath(); x.ellipse(px + ox + rr * 0.4, py + oy + rr * 0.4, rr, rr * 0.8, 0, 0, 6.3); x.fill(); x.fillStyle = `rgb(${l},${l},${l})`; x.beginPath(); x.ellipse(px + ox, py + oy, rr, rr * 0.8, r() * 3, 0, 6.3); x.fill(); }); }
  x.strokeStyle = 'rgba(30,15,25,0.55)'; for (let i = 0; i < 60; i++) { let px = r() * n, py = r() * n; x.beginPath(); x.moveTo(px, py); for (let k = 0; k < 5; k++) { px += (r() - 0.5) * 24; py += (r() - 0.5) * 24; x.lineTo(px, py); } x.stroke(); }
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; return t;
}
export function buildGround(size = GROUND_SIZE, seg = 72) {
  const g = new THREE.PlaneGeometry(size, size, seg, seg);
  g.rotateX(-Math.PI / 2);
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) pos.setY(i, terrainH(pos.getX(i), pos.getZ(i)));
  // uv: テクスチャは z 軸を上から下へ描いている
  const uv = g.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i) / size + 0.5, 1 - (pos.getZ(i) / size + 0.5));
  g.computeVertexNormals();
  const det = detailTex();
  const mat = new THREE.MeshLambertMaterial({ map: groundTexture(size) });
  mat.onBeforeCompile = sh => {
    sh.uniforms.tDetail = { value: det };
    sh.fragmentShader = 'uniform sampler2D tDetail;\n' + sh.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>\n float dl = texture2D(tDetail, vMapUv * 15.0).r * 0.75 + texture2D(tDetail, vMapUv * 4.0 + 0.37).r * 0.5; vec2 hc = floor(vMapUv * 1500.0); float hn = fract(sin(dot(hc, vec2(12.9898, 78.233))) * 43758.5453); diffuseColor.rgb *= clamp(dl * 1.65, 0.3, 2.2) * (0.82 + hn * 0.36);');
  };
  const m = new THREE.Mesh(g, mat);
  m.receiveShadow = true; m.name = 'ground';
  return m;
}

// ---- 岩: 頂点ジッターした角ばったブロック ----
function jitter(geo, amt, rnd, seedScale = 1) {
  const g = geo.index ? geo.toNonIndexed() : geo;
  const p = g.attributes.position; const map = new Map();
  for (let i = 0; i < p.count; i++) {
    const k = p.getX(i).toFixed(3) + ',' + p.getY(i).toFixed(3) + ',' + p.getZ(i).toFixed(3);
    if (!map.has(k)) map.set(k, [(rnd() - 0.5) * amt, (rnd() - 0.5) * amt, (rnd() - 0.5) * amt]);
    const j = map.get(k); p.setXYZ(i, p.getX(i) + j[0], p.getY(i) + j[1], p.getZ(i) + j[2]);
  }
  g.computeVertexNormals(); return g;
}
function tintByHeight(g, bottom, top) {
  g.computeBoundingBox(); const bb = g.boundingBox; const p = g.attributes.position;
  const col = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    const t = THREE.MathUtils.clamp((p.getY(i) - bb.min.y) / (bb.max.y - bb.min.y), 0, 1);
    const c = bottom.clone().lerp(top, t);
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3)); return g;
}
function rockGeos() {
  const rnd = mulberry(5), gs = [];
  const bot = C(0x84665a), top = C(0xe2bc9e);
  const box = new THREE.BoxGeometry(1, 1, 1); box.translate(0, 0.5, 0);
  gs.push(tintByHeight(jitter(box, 0.30, rnd), bot, top));
  const box2 = new THREE.BoxGeometry(0.8, 1.3, 0.9); box2.translate(0, 0.65, 0);
  gs.push(tintByHeight(jitter(box2, 0.28, rnd), bot, top));
  const ico = new THREE.IcosahedronGeometry(0.62, 0); ico.translate(0, 0.42, 0); ico.scale(1.1, 0.8, 1);
  gs.push(tintByHeight(jitter(ico, 0.22, rnd), bot, top));
  const oct = new THREE.OctahedronGeometry(0.6, 0); oct.translate(0, 0.45, 0); oct.scale(1, 0.9, 0.8);
  gs.push(tintByHeight(jitter(oct, 0.2, rnd), bot, top));
  return gs;
}

// ---- 枯れ木 ----
function deadTreeGeo(seed, scale) {
  const rnd = mulberry(seed), parts = [];
  const add = (base, dir, len, r0, depth) => {
    const r1 = r0 * 0.55;
    const g = new THREE.CylinderGeometry(r1, r0, len, 3, 1, true);
    g.translate(0, len / 2, 0);
    const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
    g.applyQuaternion(q); g.translate(base.x, base.y, base.z);
    parts.push(g.index ? g.toNonIndexed() : g);
    const end = base.clone().addScaledVector(dir, len);
    if (depth > 0) {
      const nb = depth === 3 ? 3 : 2 + (rnd() < 0.3 ? 1 : 0);
      for (let i = 0; i < nb; i++) {
        const d2 = dir.clone().add(new THREE.Vector3((rnd() - 0.5) * 1.6, 0.25 + rnd() * 0.5, (rnd() - 0.5) * 1.6)).normalize();
        add(end.clone().addScaledVector(dir, -len * rnd() * 0.25), d2, len * (0.62 + rnd() * 0.2), r1 * 0.8, depth - 1);
      }
    }
  };
  add(new THREE.Vector3(0, 0, 0), new THREE.Vector3((rnd() - 0.5) * 0.15, 1, (rnd() - 0.5) * 0.15).normalize(), 1.5 * scale, 0.13 * scale, 3);
  const g = mergeGeometries(parts); g.computeVertexNormals();
  return tintByHeight(g, C(0x3a2622), C(0x7a5a4c));
}

// ---- 草 ----
function tuftGeo(blades, h, spread, rnd) {
  const parts = [];
  for (let i = 0; i < blades; i++) {
    const g = new THREE.BufferGeometry();
    const a = rnd() * 6.28, lean = 0.2 + rnd() * 0.5, w = 0.05 + rnd() * 0.04, hh = h * (0.6 + rnd() * 0.6);
    const bx = Math.cos(a) * spread * rnd(), bz = Math.sin(a) * spread * rnd();
    const tx = bx + Math.cos(a) * lean * hh, tz = bz + Math.sin(a) * lean * hh;
    const px = -Math.sin(a) * w, pz = Math.cos(a) * w;
    g.setAttribute('position', new THREE.Float32BufferAttribute([bx - px, 0, bz - pz, bx + px, 0, bz + pz, tx, hh, tz], 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute([0.55, 0.5, 0.45, 0.55, 0.5, 0.45, 1.15, 1.1, 1.0], 3));
    parts.push(g);
  }
  const g = mergeGeometries(parts); g.computeVertexNormals(); return g;
}

export function buildProps(scene, opt = {}) {
  const rnd = mulberry(1234);
  const stats = { rocks: 0, trees: 0, grass: 0, prints: 0 };
  const dummy = new THREE.Object3D();
  const keepOut = opt.keepOut || [];
  const inKeep = (x, z, pad = 0) => keepOut.some(k => Math.hypot(x - k.x, z - k.z) < k.r + pad);
  const place = (mesh, i, x, z, sx, sy, sz, ry, sink = 0, tilt = 0) => {
    dummy.position.set(x, terrainH(x, z) - sink, z); dummy.rotation.set((rnd() - 0.5) * tilt, ry, (rnd() - 0.5) * tilt); dummy.scale.set(sx, sy, sz);
    dummy.updateMatrix(); mesh.setMatrixAt(i, dummy.matrix);
  };
  const lamb = (extra = {}) => new THREE.MeshLambertMaterial(Object.assign({ vertexColors: true, flatShading: true }, extra));

  // -- 岩: 川の縁に石の列 + 野に小さな塊を大量に --
  const rg = rockGeos();
  const clusters = [];
  for (let z = -42; z < 40; z += 1.3) for (const side of [-1, 1]) {
    if (rnd() < 0.7) clusters.push({ x: riverX(z) + side * (RIVER_W * (0.9 + rnd() * 0.7)), z: z + rnd(), n: 1 + (rnd() * 3 | 0), r: 0.9, s: 0.55 });
  }
  for (let i = 0; i < 70; i++) clusters.push({ x: (rnd() - 0.5) * 40, z: -40 + rnd() * 76, n: 4 + (rnd() * 8 | 0), r: 1.0 + rnd() * 1.1, s: 0.72 });
  for (let i = 0; i < 90; i++) clusters.push({ x: (rnd() - 0.5) * 40, z: -40 + rnd() * 76, n: 3 + (rnd() * 5 | 0), r: 0.9, s: 0.3 });
  const per = rg.map(() => []);
  for (const c of clusters) {
    if (inKeep(c.x, c.z, 1)) continue;
    for (let k = 0; k < c.n; k++) {
      const a = rnd() * 6.28, d = Math.sqrt(rnd()) * c.r, x = c.x + Math.cos(a) * d, z = c.z + Math.sin(a) * d;
      if (inKeep(x, z, 0.5)) continue;
      per[rnd() < 0.55 ? 0 : (rnd() * 4 | 0)].push({ x, z, s: c.s * (0.4 + rnd() * rnd() * 1.4), ry: rnd() * 6.28 });
    }
  }
  per.forEach((arr, v) => {
    if (!arr.length) return;
    const m = new THREE.InstancedMesh(rg[v], lamb(), arr.length);
    arr.forEach((it, i) => {
      place(m, i, it.x, it.z, it.s * (0.9 + rnd() * 0.5), it.s * (0.7 + rnd() * 0.8), it.s * (0.9 + rnd() * 0.5), it.ry, 0.04 * it.s, 0.3);
      m.setColorAt(i, new THREE.Color().setHSL(0.02 + rnd() * 0.05, 0.16 + rnd() * 0.12, 0.44 + rnd() * 0.18));
    });
    m.castShadow = true; m.receiveShadow = true; m.instanceMatrix.needsUpdate = true; scene.add(m); stats.rocks += arr.length;
  });

  // -- 川跡の敷石(小さな扁平岩を帯状に) --
  {
    const pv = rg[0], N = 520, m = new THREE.InstancedMesh(pv, lamb(), N); let n = 0;
    for (let i = 0; i < N * 3 && n < N; i++) {
      const z = -40 + rnd() * 78, x = riverX(z) + (rnd() - 0.5) * RIVER_W * 2.2;
      if (inKeep(x, z, 0.3)) continue; const k = 0.16 + rnd() * 0.22;
      place(m, n, x, z, k * (1 + rnd()), k * 0.7, k * (1 + rnd()), rnd() * 6.28, 0.02);
      m.setColorAt(n, new THREE.Color().setHSL(0.04 + rnd() * 0.05, 0.1 + rnd() * 0.1, 0.55 + rnd() * 0.2)); n++;
    }
    m.count = n; m.castShadow = false; scene.add(m); stats.rocks += n;
  }
  // -- 枯れ木 / 低木の群生 --
  {
    const variants = [deadTreeGeo(7, 1.0), deadTreeGeo(19, 1.25), deadTreeGeo(31, 0.85), deadTreeGeo(43, 1.5)];
    const spots = [];
    const clump = (cx, cz, n, r, k0) => { for (let i = 0; i < n; i++) { const a = rnd() * 6.28, d = Math.sqrt(rnd()) * r; spots.push([cx + Math.cos(a) * d, cz + Math.sin(a) * d, k0 * (0.7 + rnd() * 0.6)]); } };
    for (const [x, z, n, r, k] of [[-4, 17, 6, 2.0, 0.8], [-10, 12, 4, 1.6, 0.9], [8, 21, 4, 1.8, 0.8], [-12, -4, 3, 1.5, 1.0], [10, -16, 4, 1.8, 0.8], [-8, -19, 4, 1.6, 0.8], [3, 30, 5, 2.4, 0.9], [-9, 29, 4, 2, 0.9], [6, -34, 4, 2, 0.9], [-4, -38, 3, 1.5, 0.9], [14, 5, 3, 1.4, 0.8]]) clump(x, z, n, r, k);
    for (let i = 0; i < 14; i++) clump((rnd() - 0.5) * 36, -38 + rnd() * 72, 1 + (rnd() * 3 | 0), 1.2, 0.8);
    const per = variants.map(() => []);
    for (const s of spots) { if (inKeep(s[0], s[1], 1)) continue; per[rnd() * 4 | 0].push(s); }
    per.forEach((arr, v) => {
      if (!arr.length) return;
      const m = new THREE.InstancedMesh(variants[v], lamb({ side: THREE.DoubleSide }), arr.length);
      arr.forEach((s, i) => { place(m, i, s[0], s[1], s[2], s[2] * (0.8 + rnd() * 0.5), s[2], rnd() * 6.28, 0.05); m.setColorAt(i, new THREE.Color().setHSL(0.02 + rnd() * 0.04, 0.3, 0.5 + rnd() * 0.25)); });
      m.castShadow = true; scene.add(m); stats.trees += arr.length;
    });
  }

  // -- 草(黄土 / 赤紫 / くすんだ緑) --
  {
    const tg = [tuftGeo(4, 0.5, 0.3, mulberry(2)), tuftGeo(6, 0.75, 0.5, mulberry(8))];
    const palettes = [[0xb89a4c, 0xd2b560, 0x9c8a46], [0x8a3c3a, 0xa04a46, 0x70343a], [0x7c8444, 0x95923f, 0x6a7040]];
    const per = [[], []];
    for (let i = 0; i < 640; i++) {
      let x, z; if (rnd() < 0.3) { const zc = (rnd() - 0.5) * 90; x = riverX(zc) + (rnd() - 0.5) * 10; z = zc; } else { x = (rnd() - 0.5) * 60; z = (rnd() - 0.5) * 85; }
      if (inKeep(x, z, 0.5)) continue; per[rnd() < 0.6 ? 0 : 1].push([x, z]);
    }
    for (const c of [[-9, 8, 2.0], [9.5, -3, 1.6], [-4, 19, 1.6], [-10, 25, 2.2], [8, 27, 1.8], [12, -20, 2.0], [-13, -12, 1.6]]) for (let i = 0; i < 26; i++) { const a = rnd() * 6.28, d = Math.sqrt(rnd()) * c[2]; per[1].push([c[0] + Math.cos(a) * d, c[1] + Math.sin(a) * d]); }
    per.forEach((arr, v) => {
      const m = new THREE.InstancedMesh(tg[v], new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }), arr.length);
      arr.forEach((s, i) => { const k = 0.7 + rnd() * 0.7; place(m, i, s[0], s[1], k, k * (0.8 + rnd() * 0.5), k, rnd() * 6.28, 0.02); const pal = palettes[rnd() < 0.18 ? 1 : (rnd() < 0.22 ? 2 : 0)]; m.setColorAt(i, C(pal[rnd() * 3 | 0])); });
      scene.add(m); stats.grass += arr.length;
    });
  }

  if (opt.footprints) {
    const fg = new THREE.CircleGeometry(0.17, 6); fg.rotateX(-Math.PI / 2); fg.scale(0.75, 1, 1.25);
    const pts = opt.footprints;
    const m = new THREE.InstancedMesh(fg, new THREE.MeshLambertMaterial({ color: 0x6a4a44, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }), pts.length);
    pts.forEach((p, i) => { dummy.position.set(p.x, terrainH(p.x, p.z) + 0.03, p.z); dummy.rotation.set(0, p.a, 0); dummy.scale.set(1, 1, 1); dummy.updateMatrix(); m.setMatrixAt(i, dummy.matrix); });
    m.receiveShadow = true; scene.add(m); stats.prints = pts.length;
  }
  return stats;
}
