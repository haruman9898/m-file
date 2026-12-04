// 手続き生成のヘリ（画像・モデルファイルなし）。機首 +x、上 +y、右舷 +z。単位はメートル。
import * as THREE from 'three';

// ---- 3Dノイズ（継ぎ目なしの迷彩用） ----
const sm = (t) => t * t * (3 - 2 * t);
const lerp = (a, b, t) => a + (b - a) * t;
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return sm(t); };
function h3(ix, iy, iz) {
  let h = (Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(iz, 1274126177)) | 0;
  h = Math.imul(h ^ (h >>> 13), 1103515245);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}
function n3(x, y, z) {
  const ix = Math.floor(x), iy = Math.floor(y), iz = Math.floor(z);
  const fx = sm(x - ix), fy = sm(y - iy), fz = sm(z - iz);
  const c = (a, b, d) => h3(ix + a, iy + b, iz + d);
  const x00 = lerp(c(0, 0, 0), c(1, 0, 0), fx), x10 = lerp(c(0, 1, 0), c(1, 1, 0), fx);
  const x01 = lerp(c(0, 0, 1), c(1, 0, 1), fx), x11 = lerp(c(0, 1, 1), c(1, 1, 1), fx);
  return lerp(lerp(x00, x10, fy), lerp(x01, x11, fy), fz);
}
function fbm3(x, y, z, o = 4) { let v = 0, a = 0.5, f = 1; for (let i = 0; i < o; i++) { v += a * n3(x * f, y * f, z * f); f *= 2.03; a *= 0.5; } return v / 0.9375; }
const sgnpow = (a, p) => Math.sign(a) * Math.pow(Math.abs(a), p);

// ---- 胴体の断面（x ごとの幅・高さ・中心高さ・角の丸さ） ----
export const X0 = -7.7, X1 = 5.8, CABIN_A = -2.7, CABIN_B = 3.2;
export function sec(x) {
  const TOP = 3.18, BOT = 0.78;
  let w = 1.14, top = TOP, bot = BOT, n = 3.2;
  if (x > CABIN_B) {
    const t = (x - CABIN_B) / (X1 - CABIN_B);
    const sw = Math.pow(Math.max(0, 1 - Math.pow(t, 2.2)), 1 / 2.2);
    w = 1.14 * sw * (1 - 0.1 * t);
    top = TOP - (TOP - 1.55) * Math.pow(t, 1.9);          // 風防：上面が前下がりに落ちる
    bot = BOT + (1.55 - BOT) * Math.pow(t, 2.4);          // 下面はほぼ水平のまま、先端で絞る
    n = lerp(3.2, 2.4, t);
  } else if (x < CABIN_A) {
    const t = (CABIN_A - x) / (CABIN_A - X0), k = ss(0, 0.42, t);
    w = lerp(lerp(1.14, 0.3, k), 0.2, ss(0.5, 1, t));
    top = lerp(TOP, 3.0, ss(0, 0.5, t)) - 0.05 * t;
    bot = lerp(BOT, 2.58, ss(0.02, 0.5, t));              // 下面が尾部へ向けて跳ね上がる
    n = lerp(3.2, 2.2, k);
    if (x < X0 + 0.45) { const c = (X0 + 0.45 - x) / 0.45, sc = Math.sqrt(Math.max(0, 1 - c * c)), mid = (top + bot) / 2; w *= sc; top = mid + (top - mid) * sc; bot = mid + (bot - mid) * sc; }
  }
  return { w: Math.max(w, 1e-3), h: Math.max((top - bot) / 2, 1e-3), cy: (top + bot) / 2, n };
}

function fuselageGeometry(N = 120, M = 48) {
  const pos = [], uv = [], idx = [];
  for (let i = 0; i <= N; i++) {
    const x = lerp(X0, X1, i / N), s = sec(x);
    for (let j = 0; j <= M; j++) {
      const th = (j / M) * Math.PI * 2, e = 2 / s.n;
      const sn = Math.sin(th), eY = sn < 0 ? 2 / (s.n + 2.4) : e;   // 下面は平らに
      pos.push(x, s.cy + s.h * sgnpow(sn, eY), s.w * sgnpow(Math.cos(th), e));
      uv.push(i / N, j / M);
    }
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < M; j++) {
    const a = i * (M + 1) + j, b = a + M + 1;
    idx.push(a, a + 1, b, a + 1, b + 1, b);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx); g.computeVertexNormals();
  return g;
}

// ---- 外板テクスチャ（色・粗さ・凹凸）を一括生成 ----
function fuselageTextures() {
  const W = 2048, Hh = 1024, TAU = Math.PI * 2;
  const mk = () => { const c = document.createElement('canvas'); c.width = W; c.height = Hh; return c; };
  const cc = mk(), cr = mk(), cb = mk();
  const g = cc.getContext('2d'), gr = cr.getContext('2d'), gb = cb.getContext('2d');
  const img = g.createImageData(W, Hh), d = img.data;
  const COL = [[122, 129, 133], [110, 117, 121], [133, 139, 141], [98, 104, 108]];
  for (let py = 0; py < Hh; py++) {
    const th = (py / Hh) * TAU, ct = Math.cos(th) * 1.3, st = Math.sin(th) * 1.3;
    for (let px = 0; px < W; px++) {
      const x = X0 + (px / W) * (X1 - X0);
      const a = fbm3(x * 0.55 + 3, ct, st, 4), b = fbm3(x * 0.9 + 17, ct * 1.7 + 5, st * 1.7, 3);
      let c = COL[0];
      if (a > 0.6) c = COL[1]; else if (a < 0.34 && b > 0.5) c = COL[2]; else if (b < 0.16) c = COL[3];
      const f = 0.93 + 0.14 * h3(px, py, 9);
      const i = (py * W + px) * 4;
      d[i] = c[0] * f; d[i + 1] = c[1] * f; d[i + 2] = c[2] * f; d[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  gr.fillStyle = 'rgb(160,160,160)'; gr.fillRect(0, 0, W, Hh);
  gb.fillStyle = '#fff'; gb.fillRect(0, 0, W, Hh);
  const PX = (x) => ((x - X0) / (X1 - X0)) * W, PY = (th) => ((((th % TAU) + TAU) % TAU) / TAU) * Hh;
  const both = (fn) => { fn(g, 'c'); fn(gr, 'r'); fn(gb, 'b'); };
  const rectX = (x0, x1, t0, t1, fill, fr, fb, round = 14) => {
    for (const side of [1, -1]) {
      const a = side > 0 ? t0 : Math.PI - t1, b = side > 0 ? t1 : Math.PI - t0;
      const rr = (ctx, f) => { ctx.fillStyle = f; ctx.beginPath(); ctx.roundRect(PX(x0), PY(a), PX(x1) - PX(x0), PY(b) - PY(a), round); ctx.fill(); };
      if (fill) rr(g, fill); if (fr) rr(gr, fr); if (fb) rr(gb, fb);
    }
  };
  // 窓：暗く、つるつる
  rectX(2.35, 4.35, 0.08, 0.88, 'rgb(14,20,24)', 'rgb(18,18,18)', 'rgb(255,255,255)');   // 操縦席側面
  rectX(-0.6, 1.3, 0.34, 0.92, 'rgb(14,20,24)', 'rgb(18,18,18)', 'rgb(255,255,255)');  // ドア窓
  // 風防（天面の前方）
  for (const [a, b] of [[0.95, 1.33], [1.41, 1.73], [1.81, 2.19]]) {
    const gl = g.createLinearGradient(0, PY(a), 0, PY(b)); gl.addColorStop(0, 'rgb(34,46,54)'); gl.addColorStop(1, 'rgb(10,14,18)');
    g.fillStyle = gl; gr.fillStyle = 'rgb(18,18,18)';
    for (const ctx of [g, gr]) { ctx.beginPath(); ctx.roundRect(PX(3.55), PY(a), PX(5.3) - PX(3.55), PY(b) - PY(a), 14); ctx.fill(); }
  }
  g.strokeStyle = 'rgba(30,34,36,.9)'; g.lineWidth = 6; for (const side of [1, -1]) { const t0 = side > 0 ? 0.08 : Math.PI - 0.88, t1 = side > 0 ? 0.88 : Math.PI - 0.08; g.strokeRect(PX(2.35), PY(t0), PX(4.35) - PX(2.35), PY(t1) - PY(t0)); g.beginPath(); g.moveTo(PX(3.3), PY(t0)); g.lineTo(PX(3.3), PY(t1)); g.stroke(); }
  // 機首の鮫の口（両側）。テクスチャの端をまたぐので、上下にずらした複製も描く
  for (const side of [1, -1]) {
    const base = side > 0 ? -0.5 : Math.PI + 0.5, dir = side > 0 ? 1 : -1, PYu = (th) => (th / TAU) * Hh;
    for (const k of [-1, 0, 1]) {
      g.save(); g.translate(0, k * Hh);
      g.fillStyle = '#e9ecee'; g.strokeStyle = 'rgba(20,22,24,.9)'; g.lineWidth = 3; g.beginPath(); g.moveTo(PX(3.1), PYu(base));
      const K = 9; for (let q = 0; q <= K; q++) { const x = lerp(3.1, 5.4, q / K); g.lineTo(PX(x), PYu(base + dir * (q % 2 ? 0.36 : 0.05))); }
      g.lineTo(PX(5.4), PYu(base)); g.closePath(); g.fill(); g.stroke(); g.restore();
    }
  }
  // パネル線（凹凸と暗線）
  const line = (x0, th0, x1, th1, w = 2.2) => {
    g.strokeStyle = 'rgba(12,14,10,.7)'; gb.strokeStyle = '#000'; g.lineWidth = w; gb.lineWidth = w + 0.6;
    for (const ctx of [g, gb]) { ctx.beginPath(); ctx.moveTo(PX(x0), PY(th0)); ctx.lineTo(PX(x1), PY(th1)); ctx.stroke(); }
  };
  for (let x = -6.6; x < 5.8; x += 0.95 + 0.25 * h3(Math.round(x * 10), 1, 1)) {
    for (const th of [1.05, 2.1, 4.2, 5.25]) line(x, th, x + 0.001, th + 0.5);
    line(x, 0.05, x + 0.001, 0.95, 1.6); line(x, Math.PI - 0.95, x + 0.001, Math.PI - 0.05, 1.6);
  }
  for (const th of [0.97, 2.2, 3.95, 5.3, 1.57, 4.71]) line(-7.3, th, 5.2, th, 1.8);
  // ドア（外形線）
  for (const side of [1, -1]) {
    const a = side > 0 ? -0.65 : Math.PI - 0.95, b = side > 0 ? 0.95 : Math.PI + 0.65;
    for (const ctx of [g, gb]) { ctx.strokeStyle = ctx === g ? 'rgba(10,12,8,.85)' : '#000'; ctx.lineWidth = 3; ctx.beginPath(); ctx.roundRect(PX(-1.2), PY(a), PX(1.9) - PX(-1.2), PY(b) - PY(a), 18); ctx.stroke(); }
    // 取っ手
    g.fillStyle = 'rgb(20,22,18)'; g.fillRect(PX(1.6), PY(side > 0 ? 0.2 : Math.PI - 0.28), 26, 24);
  }
  // リベット列
  g.fillStyle = 'rgba(20,22,16,.55)'; gb.fillStyle = '#444';
  for (let x = -7; x < 6; x += 0.12) for (const th of [1.0, 2.15, 0.08, Math.PI - 0.08]) { const px = PX(x), py = PY(th); for (const ctx of [g, gb]) { ctx.beginPath(); ctx.arc(px, py, 1.6, 0, TAU); ctx.fill(); } }
  // 汚れの縦筋・煤
  for (let i = 0; i < 380; i++) {
    const x = X0 + rnd() * (X1 - X0), th = rnd() * TAU, len = 20 + rnd() * 90;
    const grd = g.createLinearGradient(0, PY(th), 0, PY(th) + len); grd.addColorStop(0, `rgba(10,10,8,${0.1 + rnd() * 0.18})`); grd.addColorStop(1, 'rgba(10,10,8,0)');
    g.fillStyle = grd; g.fillRect(PX(x), PY(th), 2 + rnd() * 4, len);
    gr.fillStyle = 'rgba(210,210,210,.35)'; gr.fillRect(PX(x), PY(th), 3, len);
  }
  // 医療ヘリの白地＋赤十字（ドア後方・機首）
  const cross = (x, th, s) => {
    for (const side of [1, -1]) {
      const t = side > 0 ? th : Math.PI - th, cx = PX(x), cy = PY(t);
      g.fillStyle = '#e6e6de'; g.beginPath(); g.roundRect(cx - s, cy - s, s * 2, s * 2, 10); g.fill();
      g.fillStyle = '#b9302a'; g.fillRect(cx - s * 0.2, cy - s * 0.72, s * 0.4, s * 1.44); g.fillRect(cx - s * 0.72, cy - s * 0.2, s * 1.44, s * 0.4);
      gr.fillStyle = 'rgb(150,150,150)'; gr.fillRect(cx - s, cy - s, s * 2, s * 2);
    }
  };
  cross(-1.75, 0.5, 58);
  // 機番
  g.fillStyle = 'rgba(225,225,215,.8)'; g.font = 'bold 54px sans-serif';
  for (const side of [1, -1]) { g.save(); g.translate(PX(-5.2), PY(side > 0 ? 0.42 : Math.PI - 0.42)); g.fillText('6465', 0, 0); g.restore(); }
  const tex = (c, srgb) => { const t = new THREE.CanvasTexture(c); t.flipY = false; t.anisotropy = 8; t.wrapS = THREE.RepeatWrapping; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
  return { map: tex(cc, true), rough: tex(cr, false), bump: tex(cb, false) };
}
let seed = 11;
const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };

export function buildHeli() {
  const heli = new THREE.Group();
  const T = fuselageTextures();
  const fus = new THREE.Mesh(fuselageGeometry(), new THREE.MeshStandardMaterial({ map: T.map, roughnessMap: T.rough, roughness: 1, bumpMap: T.bump, bumpScale: 1.6, metalness: 0.18 }));
  fus.castShadow = fus.receiveShadow = true; heli.add(fus);
  const paint = new THREE.MeshStandardMaterial({ color: 0x777f84, roughness: 0.6, metalness: 0.2 });
  const dark = new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.7, metalness: 0.3 });
  const metal = new THREE.MeshStandardMaterial({ color: 0x6a6e72, roughness: 0.45, metalness: 0.7 });
  const add = (geo, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; heli.add(o); return o; };
  const top = (x) => { const s = sec(x); return s.cy + s.h; };

  // エンジンコウル（天面のこぶ）。胴体に半分埋めて、境目をなじませる
  {
    const hump = add(new THREE.CapsuleGeometry(0.62, 2.7, 10, 24).rotateZ(Math.PI / 2), paint, -0.1, top(-0.1) - 0.02, 0);
    hump.scale.set(1, 0.62, 1.08);
    for (const z of [-0.5, 0.5]) {
      add(new THREE.CylinderGeometry(0.27, 0.3, 0.3, 20).rotateZ(Math.PI / 2), dark, 1.5, top(1.5) + 0.12, z);   // 吸気口
      add(new THREE.ConeGeometry(0.2, 0.75, 16).rotateZ(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x242220, roughness: 0.9, metalness: 0.5 }), -1.95, top(-1.95) + 0.2, z * 1.1); // 排気
    }
    add(new THREE.BoxGeometry(1.3, 0.3, 0.9), paint, 0.4, top(0.4) + 0.2, 0);
  }
  // マスト・ローターハブ
  const mastY = top(0.4) + 0.95;
  add(new THREE.CylinderGeometry(0.16, 0.22, 1.2, 18), dark, 0.4, mastY - 0.3, 0);
  add(new THREE.CylinderGeometry(0.42, 0.42, 0.22, 24), dark, 0.4, mastY + 0.3, 0);
  const rotor = new THREE.Group(); rotor.position.set(0.4, mastY + 0.46, 0); heli.add(rotor);
  const bladeMat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.45, metalness: 0.4 });
  for (let k = 0; k < 4; k++) {
    const geo = new THREE.BoxGeometry(7.7, 0.032, 0.54, 40, 1, 1).translate(0.5 + 3.85, 0, 0);
    const p = geo.attributes.position, col = [];
    for (let i = 0; i < p.count; i++) {
      const r = p.getX(i), t = (r - 0.5) / 7.7;
      p.setZ(i, p.getZ(i) * (1 - 0.32 * t)); p.setY(i, p.getY(i) + (-0.12 * t * t)); // 先端へ細く・たわみ
      const stripe = (r > 2.2 && r < 2.6) || (r > 4.4 && r < 4.8) || (r > 6.6 && r < 7.0); col.push(...(r > 7.7 ? [0.9, 0.9, 0.9] : stripe ? [0.85, 0.87, 0.88] : [0.17, 0.18, 0.19]));
    }
    geo.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    const arm = new THREE.Group(); arm.rotation.y = (k * Math.PI) / 2 + 0.5;
    const b = new THREE.Mesh(geo, bladeMat); b.castShadow = true; arm.add(b); rotor.add(arm);
    const grip = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.12, 0.2).translate(0.75, 0, 0), dark); arm.add(grip);
  }
  const disc = new THREE.Mesh(new THREE.CircleGeometry(8.2, 64).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x101214, transparent: true, opacity: 0.02, depthWrite: false, side: THREE.DoubleSide }));
  disc.position.y = -0.1; rotor.add(disc);

  // テール：垂直尾翼・水平尾翼・テールローター
  const fin = new THREE.Shape();
  [[-4.6, 2.92], [-5.7, 3.05], [-7.2, 4.75], [-7.95, 4.72], [-8.0, 3.0], [-7.4, 2.62], [-6.0, 2.58]].forEach(([x, y], i) => (i ? fin.lineTo(x, y) : fin.moveTo(x, y)));
  const finGeo = new THREE.ExtrudeGeometry(fin, { depth: 0.2, bevelEnabled: true, bevelSize: 0.05, bevelThickness: 0.05, bevelSegments: 2 }).translate(0, 0, -0.1);
  add(finGeo, paint);
  add(new THREE.BoxGeometry(1.15, 0.1, 4.4, 1, 1, 1), paint, -7.1, 2.55, 0);
  const tail = new THREE.Group(); tail.position.set(-7.9, 4.0, -0.3); heli.add(tail);
  for (let k = 0; k < 4; k++) { const b = new THREE.Mesh(new THREE.BoxGeometry(0.2, 1.5, 0.02).translate(0, 0.78, 0), bladeMat); b.rotation.z = (k * Math.PI) / 2 + 0.3; tail.add(b); }
  add(new THREE.CylinderGeometry(0.16, 0.16, 0.34, 14).rotateX(Math.PI / 2), dark, -7.9, 4.0, -0.2);
  const tdisc = new THREE.Mesh(new THREE.CircleGeometry(1.55, 32), new THREE.MeshBasicMaterial({ color: 0x101214, transparent: true, opacity: 0.05, depthWrite: false, side: THREE.DoubleSide })); tail.add(tdisc);

  // 降着装置
  const wheel = (x, z, r, wdt) => {
    const w = add(new THREE.CylinderGeometry(r, r, wdt, 24).rotateX(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x111214, roughness: 0.95 }), x, r, z);
    add(new THREE.CylinderGeometry(r * 0.5, r * 0.5, wdt + 0.02, 16).rotateX(Math.PI / 2), metal, x, r, z);
    return w;
  };
  for (const z of [-1.2, 1.2]) {
    wheel(-0.7, z, 0.4, 0.26);
    const s = sec(-0.7), bottom = s.cy - s.h;
    const strut = add(new THREE.CylinderGeometry(0.06, 0.07, bottom - 0.4, 10), metal, -0.7, (bottom + 0.4) / 2, z * 0.93);
    strut.rotation.x = z > 0 ? -0.18 : 0.18; strut.rotation.z = 0.05;
    add(new THREE.BoxGeometry(0.34, 0.1, 0.9), paint, -0.7, bottom - 0.04, z * 0.88);
  }
  { const x = -4.6, s = sec(x), bottom = s.cy - s.h; wheel(x, 0, 0.28, 0.2); add(new THREE.CylinderGeometry(0.05, 0.05, bottom - 0.28, 10), metal, x, (bottom + 0.28) / 2, 0); }
  // 細部：ピトー管、アンテナ、探照灯、位置灯
  { const pitot = add(new THREE.CylinderGeometry(0.015, 0.02, 0.9, 6).rotateZ(Math.PI / 2), metal, 4.6, sec(4.4).cy + 0.1, 0.55); pitot.rotation.y = 0.15; pitot.position.x = 4.9; }
  add(new THREE.SphereGeometry(0.2, 16, 12), new THREE.MeshStandardMaterial({ color: 0xcfd6d8, roughness: 0.2, metalness: 0.1, emissive: 0x222a30 }), 3.6, sec(3.6).cy - sec(3.6).h * 0.95, 0.15);
  for (const [x, z, tilt] of [[-3.2, 0, 0.5], [-1.0, 0.3, -0.4], [2.2, -0.2, 0.3]]) {
    const a = add(new THREE.CylinderGeometry(0.008, 0.014, 0.9, 6), dark, x, sec(x).cy - sec(x).h * 0.95 - 0.3, z); a.rotation.z = tilt;
  }
  add(new THREE.SphereGeometry(0.07, 8, 6), new THREE.MeshBasicMaterial({ color: 0xff2a1a }), -7.95, 4.8, 0);
  add(new THREE.SphereGeometry(0.06, 8, 6), new THREE.MeshBasicMaterial({ color: 0x40ff60 }), 1.0, sec(1.0).cy, 1.14);
  // 機首下の赤外線センサー（白い筒＋暗い球）
  { const y0 = sec(4.9).cy - sec(4.9).h;
    add(new THREE.CylinderGeometry(0.2, 0.22, 0.38, 20), new THREE.MeshStandardMaterial({ color: 0xe4e7ea, roughness: 0.35, metalness: 0.2 }), 4.9, y0 - 0.18, 0);
    add(new THREE.CylinderGeometry(0.1, 0.1, 0.03, 16).rotateX(Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0xff9a30, emissive: 0x803000, roughness: 0.3 }), 5.1, y0 - 0.2, 0);
    add(new THREE.SphereGeometry(0.3, 20, 16), new THREE.MeshStandardMaterial({ color: 0x15171a, roughness: 0.4, metalness: 0.4 }), 4.45, y0 - 0.15, 0.55);
    add(new THREE.CylinderGeometry(0.07, 0.07, 0.16, 12), new THREE.MeshStandardMaterial({ color: 0xffffff, emissive: 0xffffee, emissiveIntensity: 0.6 }), 4.2, y0 - 0.05, -0.4); }
  // 空中給油の棒：屋根の付け根から機首の上を回って前方へ（2点間に円柱を渡す）
  { const seg = (p, q, r) => { const A = new THREE.Vector3(...p), B = new THREE.Vector3(...q), len = A.distanceTo(B);
      const o = add(new THREE.CylinderGeometry(r, r, len, 10), metal, (A.x + B.x) / 2, (A.y + B.y) / 2, (A.z + B.z) / 2);
      o.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize()); };
    seg([2.7, 3.22, 0.78], [4.4, 3.05, 0.82], 0.05); seg([4.4, 3.05, 0.82], [5.9, 2.55, 0.8], 0.045);
    add(new THREE.BoxGeometry(0.5, 0.16, 0.2), paint, 2.8, 3.24, 0.8); }
  // ローターハブの細部：スワッシュプレート・ダンパー
  { add(new THREE.CylinderGeometry(0.36, 0.36, 0.08, 24), metal, 0.4, mastY + 0.02, 0); add(new THREE.CylinderGeometry(0.3, 0.3, 0.06, 24), metal, 0.4, mastY - 0.18, 0);
    for (let k = 0; k < 4; k++) { const ang = (k * Math.PI) / 2 + 0.5; const cuff = add(new THREE.CylinderGeometry(0.1, 0.12, 0.8, 12).rotateZ(Math.PI / 2), dark, 0.4 + Math.cos(ang) * 0.6, mastY + 0.46, -Math.sin(ang) * 0.6); cuff.rotation.y = ang; }
    for (const [dx, dz] of [[0.2, 0.2], [-0.2, 0.2], [0.2, -0.2], [-0.2, -0.2]]) add(new THREE.CylinderGeometry(0.014, 0.014, 0.32, 6), metal, 0.4 + dx, mastY - 0.05, dz); }
  // 胴体側面のドアの出っ張り（ガンナー窓）
  for (const z of [-1.2, 1.2]) add(new THREE.BoxGeometry(0.9, 0.7, 0.16), paint, 0.8, 2.55, z * 0.97);
  heli.userData = { rotor, tail };
  return heli;
}
