// 脚1本をコードだけで組む試作（17部位）。曲がる面は X-Y（前=+X）、関節円盤の軸は Z。
import * as THREE from '../game/three.module.min.js';
import { mergeGeometries } from '../game/addons/utils/BufferGeometryUtils.js';

// ---------- 手順的テクスチャ ----------
function rng(seed) { let s = seed; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
function canvasTex(draw, size = 512, srgb = true) { const c = document.createElement('canvas'); c.width = c.height = size; draw(c.getContext('2d'), size); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; }
function grunge(base, seed, hazard = false) {
  return canvasTex((g, S) => {
    const R = rng(seed); g.fillStyle = base; g.fillRect(0, 0, S, S);
    if (hazard) { g.fillStyle = '#b9962f'; for (let i = -S; i < S * 2; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 32, 0); g.lineTo(i + 32 - S, S); g.lineTo(i - S, S); g.fill(); } g.fillStyle = '#16171a'; for (let i = -S + 32; i < S * 2; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 32, 0); g.lineTo(i + 32 - S, S); g.lineTo(i - S, S); g.fill(); } }
    for (let i = 0; i < 420; i++) { const x = R() * S, y = R() * S, r = 2 + R() * 26; const a = R() * 0.16; g.fillStyle = R() < 0.55 ? `rgba(0,0,0,${a})` : `rgba(150,140,125,${a * 0.7})`; g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); }
    for (let i = 0; i < 90; i++) { const x = R() * S, y = R() * S; g.strokeStyle = `rgba(200,195,180,${0.05 + R() * 0.18})`; g.lineWidth = 0.6 + R(); g.beginPath(); g.moveTo(x, y); g.lineTo(x + (R() - 0.5) * 70, y + (R() - 0.5) * 70); g.stroke(); }
    for (let i = 0; i < 60; i++) { const x = R() * S; const y = R() * S * 0.7; const len = 40 + R() * 180; const gr = g.createLinearGradient(0, y, 0, y + len); gr.addColorStop(0, 'rgba(60,34,18,0.0)'); gr.addColorStop(0.2, `rgba(70,38,16,${0.10 + R() * 0.12})`); gr.addColorStop(1, 'rgba(30,20,12,0)'); g.fillStyle = gr; g.fillRect(x, y, 2 + R() * 5, len); }
  }, 512);
}
const texA = grunge('#464b4f', 11), texD = grunge('#2a2d30', 23), texH = grunge('#26272a', 37, true);
const MAT = {
  armor: new THREE.MeshStandardMaterial({ map: texA, bumpMap: texA, bumpScale: 1.4, metalness: 0.5, roughness: 0.6, envMapIntensity: 1.2 }),
  dark: new THREE.MeshStandardMaterial({ map: texD, bumpMap: texD, bumpScale: 1.2, metalness: 0.75, roughness: 0.5, envMapIntensity: 1.0 }),
  hazard: new THREE.MeshStandardMaterial({ map: texH, metalness: 0.5, roughness: 0.65, envMapIntensity: 1.0 }),
  steel: new THREE.MeshStandardMaterial({ color: 0x8c9094, metalness: 0.95, roughness: 0.28, envMapIntensity: 1.3 }),
  rubber: new THREE.MeshStandardMaterial({ color: 0x141517, metalness: 0.2, roughness: 0.8 }),
  glow: new THREE.MeshStandardMaterial({ color: 0x331a08, emissive: 0xff8a2a, emissiveIntensity: 4, metalness: 0.2, roughness: 0.5 }),
};

// ---------- 形の部品 ----------
function cbox(w, h, d, b = 0.6) { const s = new THREE.Shape(); const x = (w - 2 * b) / 2, y = (h - 2 * b) / 2; s.moveTo(-x, -y); s.lineTo(x, -y); s.lineTo(x, y); s.lineTo(-x, y); s.closePath(); const g = new THREE.ExtrudeGeometry(s, { depth: d - 2 * b, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 1, curveSegments: 1 }); g.translate(0, 0, -(d - 2 * b) / 2); return g; }
const cylZ = (r, len, seg = 28) => new THREE.CylinderGeometry(r, r, len, seg).rotateX(Math.PI / 2);   // 軸=Z
const cylY = (r, len, seg = 16) => new THREE.CylinderGeometry(r, r, len, seg);                      // 軸=Y
const T = (x, y, z, rz = 0, ry = 0, rx = 0, s = 1) => new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), new THREE.Vector3(s, s, s));

const L1 = 26, L2 = 34, PHI1 = 0.38, PHI2 = 0.2;
const bufs = {}; const partTris = {};
function P(part, key, geo, M) { const g = geo.index ? geo.toNonIndexed() : geo.clone(); for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(k)) g.deleteAttribute(k); g.applyMatrix4(M); (bufs[key] = bufs[key] || []).push(g); partTris[part] = (partTris[part] || 0) + g.attributes.position.count / 3; }

function disc(part, M, r, len) {   // 関節円盤：外周リング＋凹んだ面＋ハブ＋ボルト＋放射リブ
  P(part, 'dark', cylZ(r, len, 32), M);
  P(part, 'armor', cylZ(r * 0.94, len + 0.8, 32), M);
  P(part, 'dark', cylZ(r * 0.74, len + 1.3, 32), M);
  P(part, 'steel', cylZ(r * 0.3, len + 2.2, 20), M);
  for (const sz of [1, -1]) for (let i = 0; i < 10; i++) { const a = i / 10 * Math.PI * 2; P(part, 'steel', cylZ(r * 0.045 + 0.15, 0.7, 6), M.clone().multiply(T(Math.cos(a) * r * 0.84, Math.sin(a) * r * 0.84, sz * (len / 2 + 0.55)))); }
  for (const sz of [1, -1]) for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2; P(part, 'armor', cbox(r * 0.42, 0.55, 0.5, 0.12), M.clone().multiply(T(Math.cos(a) * r * 0.54, Math.sin(a) * r * 0.54, sz * (len / 2 + 0.55), a))); }
}
function bolts(part, M, w, h, zf, n) {  // 板の四隅と縁に沿ったボルト（⑰）
  for (let i = 0; i < n; i++) { const t = n === 1 ? 0 : i / (n - 1) - 0.5; for (const sy of [1, -1]) P(part, 'steel', cylZ(0.3, 0.5, 6), M.clone().multiply(T(t * (w - 1.6), sy * (h / 2 - 0.7), zf))); }
}
function limb(prefix, M, L, wTop, wBot, depth, hazardIdx, parts) {   // 上脚／下脚の装甲群（3,4,5,6 / 9,10,11,12）
  const [pArmor, pSide, pFrame, pHyd] = parts; const n = 3, gap = 0.7;
  const segH = (L - gap * (n - 1)) / n;
  for (let i = 0; i < n; i++) {
    const y0 = -(i * (segH + gap)) - segH / 2; const t = (i + 0.5) / n; const w = wTop + (wBot - wTop) * t;
    const m = M.clone().multiply(T(0.3 * (i % 2) - 0.15, y0, 0));
    P(pArmor, 'armor', cbox(w, segH, depth, 0.8), m);
    for (const sz of [1, -1]) { P(pArmor, i === hazardIdx ? 'hazard' : 'armor', cbox(w * 0.55, segH * 0.72, 0.5, 0.15), m.clone().multiply(T(0, 0, sz * (depth / 2 + 0.2)))); }
    bolts(pArmor, m, w, segH, depth / 2 + 0.3, 2); bolts(pArmor, m, w, segH, -depth / 2 - 0.3, 2);
    const R = rng(97 + i * 13 + Math.floor(L)); for (const sz of [1, -1]) {   // 小ブロック・通気スリット・点検ハッチ
      for (let k = 0; k < 3; k++) P(pArmor, 'dark', cbox(0.8 + R() * 1.8, 0.8 + R() * 2.2, 0.5, 0.12), m.clone().multiply(T((R() - 0.5) * w * 0.7, (R() - 0.5) * segH * 0.6, sz * (depth / 2 + 0.55))));
      if (i !== hazardIdx) for (let k = 0; k < 4; k++) P(pArmor, 'rubber', cbox(w * 0.34, 0.28, 0.5, 0.05), m.clone().multiply(T(w * 0.12, -segH * 0.28 + k * 0.7, sz * (depth / 2 + 0.3))));
      P(pArmor, 'dark', cbox(2.6, 2.2, 0.6, 0.15), m.clone().multiply(T(-w * 0.22, segH * 0.18, sz * (depth / 2 + 0.7))));
    }
  }
  for (const sz of [1, -1]) {   // 側板（④/⑩）
    P(pSide, 'armor', cbox(wTop * 0.78, L * 0.78, 1.2, 0.35), M.clone().multiply(T(0, -L * 0.5, sz * (depth / 2 + 0.7))));
    P(pSide, 'dark', cbox(wTop * 0.5, L * 0.5, 0.7, 0.2), M.clone().multiply(T(0, -L * 0.5, sz * (depth / 2 + 1.55))));
  }
  P(pFrame, 'dark', cbox(wTop * 0.5, L, depth * 0.6, 0.5), M.clone().multiply(T(-wTop * 0.5, -L / 2, 0)));   // 内フレーム（⑤/⑪）
  for (let i = 0; i < 5; i++) P(pFrame, 'armor', cbox(wTop * 0.55, 0.8, depth * 0.7, 0.2), M.clone().multiply(T(-wTop * 0.62, -L * (0.12 + i * 0.19), 0)));
  const hx = -wTop * 0.5, hz = depth / 2 + 2.4;   // 油圧シリンダー（⑥/⑫）
  P(pHyd, 'dark', cylY(1.25, L * 0.46), M.clone().multiply(T(hx, -L * 0.32, hz)));
  P(pHyd, 'steel', cylY(0.6, L * 0.46), M.clone().multiply(T(hx, -L * 0.68, hz)));
  P(pHyd, 'dark', cbox(2.2, 1.8, 2.6, 0.3), M.clone().multiply(T(hx, -L * 0.06, hz)));
  P(pHyd, 'dark', cbox(2.2, 1.8, 2.6, 0.3), M.clone().multiply(T(hx, -L * 0.93, hz)));
  P(pHyd, 'glow', cbox(0.5, 3.2, 0.5, 0.1), M.clone().multiply(T(hx + 1.4, -L * 0.4, hz)));
}
function build() {
  for (const k of Object.keys(bufs)) delete bufs[k]; for (const k of Object.keys(partTris)) delete partTris[k];
  const d1 = new THREE.Vector3(Math.sin(PHI1), -Math.cos(PHI1), 0), d2 = new THREE.Vector3(-Math.sin(PHI2), -Math.cos(PHI2), 0);
  const K = d1.clone().multiplyScalar(L1), A = K.clone().add(d2.clone().multiplyScalar(L2));
  const M1 = T(0, 0, 0, PHI1), M2 = T(K.x, K.y, 0, -PHI2);
  // ① 股関節ハウジング ② 関節ディスク
  P('①股関節ハウジング', 'armor', cbox(14, 7.5, 14.5, 1.4), T(-1.0, 4.2, 0));
  P('①股関節ハウジング', 'dark', cbox(10, 3.6, 12.5, 0.8), T(-1.0, 8.6, 0));
  P('①股関節ハウジング', 'dark', cbox(10, 2.4, 11, 0.6), T(-1.0, -1.0, 0));
  bolts('①股関節ハウジング', T(-1.0, 4.2, 0), 14, 7.5, 7.5, 4); bolts('①股関節ハウジング', T(-1.0, 4.2, 0), 14, 7.5, -7.5, 4);
  disc('②股関節ディスク', T(0, 0, 0), 7.6, 12.5);
  limb('thigh', M1, L1, 11, 9.5, 11, 1, ['③上脚 外装甲板', '④上脚 側面板', '⑤上脚 内フレーム', '⑥上脚 油圧シリンダー']);
  // ⑦ 膝ディスク ⑧ 膝カバー
  disc('⑦膝ディスク', T(K.x, K.y, 0), 6.0, 12);
  P('⑧膝カバー', 'armor', new THREE.CylinderGeometry(7.2, 7.2, 10.5, 24, 1, true, -0.2, 2.5).rotateX(Math.PI / 2).rotateZ(0), T(K.x, K.y, 0, 0.0, 0, 0));
  P('⑧膝カバー', 'dark', cbox(2.4, 7, 9.6, 0.5), T(K.x + 6.8, K.y - 2.5, 0, -0.3));
  limb('shin', M2, L2, 9.6, 7.6, 10, 0, ['⑨下脚 外装甲板', '⑩下脚 側面板', '⑪下脚 内フレーム', '⑫下脚 油圧シリンダー']);
  // ⑬ 足首ディスク ⑭ 足 ⑮ 爪
  disc('⑬足首ディスク', T(A.x, A.y, 0), 3.1, 8.5);
  P('⑭足本体', 'dark', cbox(10, 4.5, 9.5, 0.9), T(A.x + 0.8, A.y - 4.2, 0));
  P('⑭足本体', 'armor', cbox(8, 2, 7.5, 0.5), T(A.x + 0.4, A.y - 2.1, 0));
  for (const z of [-3.4, 0, 3.4]) P('⑮爪・スパイク', 'steel', new THREE.ConeGeometry(1.5, 8, 4).rotateZ(-Math.PI / 2), T(A.x + 9.5, A.y - 6.2, z, -0.35));
  P('⑮爪・スパイク', 'steel', new THREE.ConeGeometry(1.6, 6, 4).rotateZ(Math.PI / 2), T(A.x - 7.2, A.y - 6.0, 0, 0.4));
  // ⑯ 配管・ケーブル（関節をまたぐ）
  for (const [z, kz] of [[5.6, 1], [-5.6, -1], [6.3, 1]]) {
    const pts = [new THREE.Vector3(-4, 3, z), new THREE.Vector3(-1, -6, z * 1.12), new THREE.Vector3(K.x - 5.5, K.y + 6, z * 1.18), new THREE.Vector3(K.x - 7.5, K.y - 1, z * 1.15), new THREE.Vector3(K.x - 7.2, K.y - 9, z * 1.1), new THREE.Vector3(A.x - 5, A.y + 6, z * 1.05)];
    P('⑯配管・ケーブル', 'rubber', new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 32, kz === 1 && z === 6.3 ? 0.35 : 0.5, 6), new THREE.Matrix4());
  }
  // ⑰ ボルト・リブ（ブラケット帯）
  for (const y of [-L1 * 0.5]) P('⑰ボルト・リブ', 'dark', cbox(10.5, 1.2, 11.2, 0.3), M1.clone().multiply(T(0, y, 0)));
  P('⑰ボルト・リブ', 'dark', cbox(9.6, 1.2, 10.4, 0.3), M2.clone().multiply(T(0, -L2 * 0.5, 0)));
  const g = new THREE.Group(); let tris = 0, meshes = 0;
  for (const [k, arr] of Object.entries(bufs)) { const m = new THREE.Mesh(mergeGeometries(arr, false), MAT[k]); m.castShadow = m.receiveShadow = true; g.add(m); tris += m.geometry.attributes.position.count / 3; meshes++; }
  g.userData = { tris, calls: meshes, partTris, ankle: A, knee: K };
  return g;
}
export { build, MAT };
