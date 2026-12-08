// 手続き生成の雪面（画像ファイルなし）：雪・泥・畝・道の轍・足跡・砲弾穴・ローターで掃かれた跡
import * as THREE from 'three';

const sm = (t) => t * t * (3 - 2 * t);
const lerp = (a, b, t) => a + (b - a) * t;
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return sm(t); };
function hh(ix, iy) { let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
function vn(x, y) { const ix = Math.floor(x), iy = Math.floor(y), fx = sm(x - ix), fy = sm(y - iy); return lerp(lerp(hh(ix, iy), hh(ix + 1, iy), fx), lerp(hh(ix, iy + 1), hh(ix + 1, iy + 1), fx), fy); }
function fbm(x, y, o = 4) { let v = 0, a = 0.5, f = 1; for (let i = 0; i < o; i++) { v += a * vn(x * f, y * f); f *= 2.02; a *= 0.5; } return v / 0.9375; }
let seed = 5; const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

export const GSIZE = 120;
export function groundH(x, z) {
  const r = Math.hypot(x, z), pad = ss(10, 30, r);
  return pad * (fbm(x * 0.025 + 4, z * 0.025 + 9, 3) - 0.5) * 1.6 + (fbm(x * 0.2, z * 0.2, 2) - 0.5) * 0.12 * (0.3 + pad);
}
// 道（ワールド座標の折れ線）
export const ROAD = [[-62, 18], [-40, 14], [-22, 8], [-8, 11], [6, 20], [24, 24], [48, 20], [62, 14]];
export const ROAD2 = [[-6, -62], [-4, -40], [-12, -26], [-18, -14], [-8, 10]];

export function buildGround() {
  const S = 2048, G = GSIZE;
  const mk = () => { const c = document.createElement('canvas'); c.width = c.height = S; return c; };
  const cc = mk(), cb = mk(), gc = cc.getContext('2d'), gb = cb.getContext('2d');
  const W = (x, z) => [((x + G / 2) / G) * S, ((z + G / 2) / G) * S], R = (m) => (m / G) * S;
  const img = gc.createImageData(S, S), d = img.data, imb = gb.createImageData(S, S), db = imb.data;
  for (let py = 0; py < S; py++) for (let px = 0; px < S; px++) {
    const x = (px / S) * G - G / 2, z = (py / S) * G - G / 2;
    const low = fbm(x * 0.03 + 2, z * 0.03 + 7, 3), mid = fbm(x * 0.2, z * 0.2, 2), fine = hh(px, py);
    let r = 247, g = 250, b = 253;
    const hol = ss(0.52, 0.28, low); r -= hol * 14; g -= hol * 9; b -= hol * 2;          // くぼみは青みを帯びる
    r -= mid * 6; g -= mid * 4; b -= mid * 2;
    // 畑の畝（薄い縞）
    const fm = ss(0.5, 0.62, fbm(x * 0.022 + 31, z * 0.022 + 3, 3));
    const stripe = Math.sin((z * 0.9 + fbm(x * 0.05, z * 0.05, 2) * 2.2) * Math.PI / 0.85);
    const st = fm * ss(0.1, 0.9, stripe) * 0.9; r -= st * 16; g -= st * 13; b -= st * 8;
    // 雪が薄く土が覗く場所
    const mud = ss(0.64, 0.72, fbm(x * 0.06 + 11, z * 0.06 + 23, 4) + 0.06 * (mid - 0.5));
    r = lerp(r, 108 + mid * 30, mud * 0.8); g = lerp(g, 98 + mid * 26, mud * 0.8); b = lerp(b, 86 + mid * 20, mud * 0.8);
    const f = 0.985 + 0.03 * fine, i = (py * S + px) * 4;
    d[i] = r * f; d[i + 1] = g * f; d[i + 2] = b * f; d[i + 3] = 255;
    const bv = 190 + (mid - 0.5) * 50 + (fine - 0.5) * 22 - st * 40 - mud * 28;
    db[i] = db[i + 1] = db[i + 2] = bv; db[i + 3] = 255;
  }
  gc.putImageData(img, 0, 0); gb.putImageData(imb, 0, 0);
  const both = (fn) => { fn(gc, true); fn(gb, false); };
  gc.lineCap = gb.lineCap = 'round'; gc.lineJoin = gb.lineJoin = 'round';

  // 道：泥の帯＋轍（2本）＋雪の盛り上がり
  const curve = (pts, n = 120) => { const out = []; for (let k = 0; k <= n; k++) { const t = (k / n) * (pts.length - 1), i = Math.min(Math.floor(t), pts.length - 2), f = t - i; const p0 = pts[Math.max(i - 1, 0)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(i + 2, pts.length - 1)]; const cr = (a, b, c, e) => 0.5 * ((2 * b) + (-a + c) * f + (2 * a - 5 * b + 4 * c - e) * f * f + (-a + 3 * b - 3 * c + e) * f * f * f); out.push([cr(p0[0], p1[0], p2[0], p3[0]), cr(p0[1], p1[1], p2[1], p3[1])]); } return out; };
  const road = (pts, width) => {
    const c = curve(pts);
    const stroke = (w, col, colB, off = 0, jitter = 0) => both((g, isC) => {
      g.strokeStyle = isC ? col : colB; g.lineWidth = R(w); g.beginPath();
      c.forEach(([x, z], i) => { const nx = c[Math.min(i + 1, c.length - 1)], pv = c[Math.max(i - 1, 0)]; let tx = nx[0] - pv[0], tz = nx[1] - pv[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; const j = (fbm(x * 0.4, z * 0.4, 2) - 0.5) * jitter; const [px, pz] = W(x - tz * (off + j), z + tx * (off + j)); i ? g.lineTo(px, pz) : g.moveTo(px, pz); });
      g.stroke();
    });
    stroke(width + 1.8, 'rgba(255,255,255,.55)', 'rgb(215,215,215)');                // 雪の縁
    stroke(width, 'rgba(112,100,88,.88)', 'rgb(140,140,140)', 0, 0.9);              // 泥の路面
    stroke(width * 0.55, 'rgba(96,84,74,.55)', 'rgb(120,120,120)', 0, 0.6);
    for (const o of [-width * 0.26, width * 0.26]) { stroke(0.45, 'rgba(58,50,44,.8)', 'rgb(60,60,60)', o, 0.15); stroke(0.2, 'rgba(235,238,242,.35)', 'rgb(235,235,235)', o + Math.sign(o) * 0.45, 0.1); }
  };
  road(ROAD, 4.4); road(ROAD2, 3.4);

  // ローターで掃かれた跡（ヘリ中心＝原点）
  { const [hx, hz] = W(0, 0);
    for (let k = 0; k < 500; k++) { const a = rnd() * 6.283, r0 = 3 + rnd() * 5.5, len = 1 + rnd() * 3.2; both((g, isC) => { g.strokeStyle = isC ? `rgba(${rnd() < 0.5 ? '120,128,140' : '255,255,255'},${0.025 + rnd() * 0.04})` : (rnd() < 0.5 ? 'rgb(150,150,150)' : 'rgb(235,235,235)'); g.lineWidth = R(0.04 + rnd() * 0.06); g.beginPath(); g.moveTo(hx + Math.cos(a) * R(r0), hz + Math.sin(a) * R(r0)); g.lineTo(hx + Math.cos(a + 0.1) * R(r0 + len), hz + Math.sin(a + 0.1) * R(r0 + len)); g.stroke(); }); }
    both((g, isC) => { g.strokeStyle = isC ? 'rgba(255,255,255,.25)' : 'rgb(215,215,215)'; g.lineWidth = R(0.6); g.beginPath(); g.arc(hx, hz, R(10.2), 0, 7); g.stroke(); });
    const gr = gc.createRadialGradient(hx, hz, R(1), hx, hz, R(9)); gr.addColorStop(0, 'rgba(120,126,136,.14)'); gr.addColorStop(1, 'rgba(120,126,136,0)'); gc.fillStyle = gr; gc.beginPath(); gc.arc(hx, hz, R(9), 0, 7); gc.fill(); }
  // 砲弾穴・焦げ跡
  for (const [x, z, r] of [[-14, -16, 1.8], [11, -21, 2.4], [20, 8, 1.5], [-26, 2, 2.0], [-9, 20, 1.3], [30, -6, 2.8]]) {
    const [px, pz] = W(x, z);
    const gr = gc.createRadialGradient(px, pz, 0, px, pz, R(r * 1.8)); gr.addColorStop(0, 'rgba(40,36,34,.95)'); gr.addColorStop(0.45, 'rgba(70,62,56,.8)'); gr.addColorStop(0.7, 'rgba(150,140,130,.45)'); gr.addColorStop(1, 'rgba(150,140,130,0)'); gc.fillStyle = gr; gc.beginPath(); gc.arc(px, pz, R(r * 1.8), 0, 7); gc.fill();
    const gb2 = gb.createRadialGradient(px, pz, 0, px, pz, R(r * 1.6)); gb2.addColorStop(0, 'rgb(40,40,40)'); gb2.addColorStop(0.55, 'rgb(90,90,90)'); gb2.addColorStop(0.75, 'rgb(235,235,235)'); gb2.addColorStop(1, 'rgb(190,190,190)'); gb.fillStyle = gb2; gb.beginPath(); gb.arc(px, pz, R(r * 1.6), 0, 7); gb.fill();
  }
  // 足跡の列（担架の運搬路・隊員）
  const prints = (pts, step = 0.75) => { const c = curve(pts, 80); let k = 0; c.forEach(([x, z], i) => { if (i % 2) return; const nx = c[Math.min(i + 1, c.length - 1)], pv = c[Math.max(i - 1, 0)]; let tx = nx[0] - pv[0], tz = nx[1] - pv[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; const o = (k++ % 2 ? 1 : -1) * 0.22; const [px, pz] = W(x - tz * o, z + tx * o); both((g, isC) => { g.fillStyle = isC ? 'rgba(120,128,140,.5)' : 'rgb(120,120,120)'; g.beginPath(); g.ellipse(px, pz, R(0.11), R(0.2), Math.atan2(tz, tx) + 1.57, 0, 7); g.fill(); }); }); };
  prints([[-8, 20], [-7, 14], [-4, 9], [-1, 5]]); prints([[18, 14], [12, 9], [7, 4]]); prints([[-16, -4], [-11, -2], [-6, 0]]);

  const tex = (c, srgb) => { const t = new THREE.CanvasTexture(c); t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
  const map = tex(cc, true), bump = tex(cb, false);
  const geo = new THREE.PlaneGeometry(G, G, 220, 220).rotateX(-Math.PI / 2);
  const p = geo.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, groundH(p.getX(i), p.getZ(i)));
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map, bumpMap: bump, bumpScale: 2.4, roughness: 0.9, metalness: 0 }));
  mesh.receiveShadow = true;
  return mesh;
}

// ローターの吹き下ろしで舞う雪
export function buildSnowSwirl(N = 1400) {
  const pos = new Float32Array(N * 3), par = [];
  for (let i = 0; i < N; i++) par.push({ a: rnd() * 6.283, r: 2.5 + Math.pow(rnd(), 0.7) * 9, y: rnd() * 2.2, w: 0.6 + rnd() * 0.7, s: rnd() });
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); const gr = x.createRadialGradient(32, 32, 0, 32, 32, 32); gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); x.fillStyle = gr; x.fillRect(0, 0, 64, 64);
  const pts = new THREE.Points(g, new THREE.PointsMaterial({ map: new THREE.CanvasTexture(c), size: 0.8, transparent: true, opacity: 0.4, depthWrite: false, sizeAttenuation: true }));
  pts.frustumCulled = false;
  pts.userData.update = (t) => { for (let i = 0; i < N; i++) { const p = par[i], a = p.a + t * p.w * (2.4 / Math.max(2, p.r * 0.35)), r = p.r + Math.sin(t * 0.8 + p.s * 9) * 0.5; pos[i * 3] = Math.cos(a) * r; pos[i * 3 + 1] = 0.15 + p.y * (0.5 + 0.5 * Math.sin(t * 1.1 + p.s * 7)); pos[i * 3 + 2] = Math.sin(a) * r; } g.attributes.position.needsUpdate = true; };
  return pts;
}
