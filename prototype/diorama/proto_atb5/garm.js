// ガルム: 丸いアーチ(亀甲)胴体 + 腹部オレンジコア + 大きなシャッター + 大型砲塔 + 胴の下に4脚
import * as THREE from 'three';
import { mergeGeometries } from './addons/utils/BufferGeometryUtils.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const GM = (hex, o = {}) => new THREE.MeshLambertMaterial(Object.assign({ color: hex, flatShading: true }, o));

function archShape(rx, ry, cy, wall, z0) {
  const sh = new THREE.Shape(), n = 14;
  sh.moveTo(-rx, z0); sh.lineTo(-rx, cy);
  for (let i = 0; i <= n; i++) { const a = Math.PI - i / n * Math.PI; sh.lineTo(Math.cos(a) * rx, cy + Math.sin(a) * ry); }
  sh.lineTo(rx, z0); sh.lineTo(rx - wall, z0); sh.lineTo(rx - wall, cy);
  for (let i = 0; i <= n; i++) { const a = i / n * Math.PI; sh.lineTo(Math.cos(a) * (rx - wall), cy + Math.sin(a) * (ry - wall)); }
  sh.lineTo(-rx + wall, z0); sh.lineTo(-rx, z0);
  return sh;
}

export function createGarm() {
  const root = new THREE.Group(); root.name = 'garm';
  const body = new THREE.Group(); root.add(body);
  const matSet = [];       // 部位ごとにフラッシュできるよう、部位別にマテリアルを複製
  const partMats = { turret: [], gatling: [], missile: [], core: [], legFL: [], legFR: [], legBL: [], legBR: [], hull: [] };
  const M = (hex, part) => { const m = GM(hex); m.userData.base = m.color.clone(); partMats[part].push(m); return m; };
  const BASE = 2.3;
  const mk = (geo, mat, x, y, z, parent = body) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.castShadow = true; parent.add(m); return m; };

  // ---- 外殻(厚みのあるタイヤ状アーチ) ----
  const RX = 3.5, RY = 3.7, CY = 2.0, WALL = 1.15, DEPTH = 4.0;
  const hullA = M(0x586166, 'hull'), hullB = M(0x707a7f, 'hull'), hullC = M(0x3e444a, 'hull');
  const eg = new THREE.ExtrudeGeometry(archShape(RX, RY, CY, WALL, 0), { depth: DEPTH, bevelEnabled: true, bevelSize: 0.28, bevelThickness: 0.28, bevelSegments: 2, curveSegments: 6 });
  eg.translate(0, 0, -DEPTH / 2); mk(eg, hullA, 0, BASE, 0);
  // 後部の丸い殻(亀甲状): 上半球を後ろへ膨らませる
  { const cg = new THREE.SphereGeometry(1, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2); cg.rotateX(-Math.PI / 2);
    const cap = mk(cg, hullA, 0, BASE + CY, -DEPTH / 2 - 0.1); cap.scale.set(RX + 0.28, RY + 0.28, 2.4); }
  // 背面の甲羅リブ(丸みを強調)
  for (let i = 0; i < 5; i++) { const a = (i + 0.5) / 5 * Math.PI, r = 1.0; const m = mk(new THREE.BoxGeometry(0.34, 0.5, 1.2), hullC, Math.cos(a) * (RX + 0.1), BASE + CY + Math.sin(a) * (RY + 0.1), -DEPTH / 2 - 0.9 - Math.sin(a) * 0.6); m.rotation.z = a - Math.PI / 2; }
  // 前後の補強リング(段差で輪郭を強調)
  const eg2 = new THREE.ExtrudeGeometry(archShape(RX + 0.25, RY + 0.25, CY, 0.6, 0.3), { depth: 0.4, bevelEnabled: false, curveSegments: 6 });
  mk(eg2, hullB, 0, BASE, DEPTH / 2 + 0.08); mk(eg2, hullB, 0, BASE, -DEPTH / 2 - 0.48);
  // 外殻の横リブ
  for (let i = 0; i < 11; i++) {
    const a = (i + 0.5) / 11 * Math.PI, x = Math.cos(a) * (RX + 0.2), y = CY + Math.sin(a) * (RY + 0.2);
    const m = mk(new THREE.BoxGeometry(0.42, 0.7, DEPTH * 0.7), i % 2 ? hullC : hullB, x, BASE + y, 0); m.rotation.z = a - Math.PI / 2;
  }
  // 警告色の小板
  const warn = GM(0xd2a52c);
  for (const [x, y] of [[-3.15, 0.8], [3.15, 0.8], [-2.6, 4.4], [2.6, 4.4], [0, 5.9]]) mk(new THREE.BoxGeometry(0.4, 0.4, 0.1), warn, x, BASE + y, DEPTH / 2 + 0.55);

  // ---- 開口部: 奥壁 / オレンジの背面光 / コア / 大型シャッター ----
  const innerW = (RX - WALL) * 2;
  mk(new THREE.BoxGeometry(innerW + 0.2, 4.6, 0.2), GM(0x1c1514), 0, BASE + 2.3, -DEPTH / 2 + 0.55).castShadow = false;
  const glowBack = mk(new THREE.PlaneGeometry(innerW - 0.2, 3.4), new THREE.MeshBasicMaterial({ color: 0xd8480a }), 0, BASE + 3.1, -0.2); glowBack.castShadow = false;
  const coreMat = new THREE.ShaderMaterial({ uniforms: { uT: { value: 0 }, uHit: { value: 0 }, uDark: { value: 1 } },
    vertexShader: 'varying vec3 n; varying vec3 v; void main(){ n=normalize(normalMatrix*normal); vec4 mv=modelViewMatrix*vec4(position,1.); v=normalize(-mv.xyz); gl_Position=projectionMatrix*mv; }',
    fragmentShader: 'varying vec3 n; varying vec3 v; uniform float uT; uniform float uHit; uniform float uDark; void main(){ float f=clamp(dot(normalize(n),normalize(v)),0.,1.); vec3 c=mix(vec3(0.55,0.06,0.01),vec3(0.80,0.25,0.03),pow(f,1.6)); c=mix(c,vec3(0.95,0.45,0.12),pow(f,8.0)*0.35); c*=1.0+0.10*sin(uT*2.2); c=mix(c,vec3(1.0,0.75,0.45),uHit*0.5); c*=uDark; gl_FragColor=vec4(c,1.); }' });
  const core = mk(new THREE.IcosahedronGeometry(1.95, 2), coreMat, 0, BASE + 1.6, 0.9); core.castShadow = false; core.name = 'core';
  const halo = mk(new THREE.IcosahedronGeometry(2.25, 1), new THREE.MeshBasicMaterial({ color: 0xff6a1a, transparent: true, opacity: 0.07, depthWrite: false }), 0, BASE + 1.6, 0.9); halo.castShadow = false;
  const slatMat = M(0x3b3f41, 'core'), slatEdge = new THREE.MeshBasicMaterial({ color: 0xff7a22 });
  const slats = [];
  for (let i = 0; i < 5; i++) {
    const y = BASE + 2.55 + i * 0.4, zc = 1.7 - i * 0.12, w = Math.min(innerW - 0.1, innerW + 0.1 - Math.max(0, i - 3) * 0.7);
    const s = mk(new THREE.BoxGeometry(w, 0.7, 0.2), slatMat, 0, y, zc); s.rotation.x = -0.95;
    const e = mk(new THREE.BoxGeometry(w - 0.15, 0.08, 0.06), slatEdge, 0, y - 0.28, zc + 0.35); e.rotation.x = -0.95; e.castShadow = false;
    slats.push(s);
  }
  const coreLight = new THREE.PointLight(0xff7a2a, 3.5, 6, 2); coreLight.position.set(0, BASE + 1.2, DEPTH / 2 + 1.2); body.add(coreLight);

  // ---- 大型砲塔 ----
  const TOP = BASE + CY + RY;
  const tA = M(0x3c4346, 'turret'), tB = M(0x525a5d, 'turret'), tC = M(0x292e31, 'turret');
  const turret = new THREE.Group(); turret.position.set(0, TOP - 0.2, -0.1); body.add(turret);
  mk(new THREE.CylinderGeometry(1.75, 1.95, 0.55, 8), tB, 0, 0.25, 0, turret);
  mk(new THREE.BoxGeometry(3.3, 1.15, 3.0), tA, 0, 1.0, 0, turret);
  mk(new THREE.CylinderGeometry(1.1, 1.6, 0.6, 6), tC, 0, 1.85, -0.2, turret);
  mk(new THREE.BoxGeometry(1.5, 0.7, 1.2), tB, 0.5, 2.3, -0.3, turret);
  mk(new THREE.BoxGeometry(1.8, 1.0, 0.9), tB, 0, 1.0, 1.55, turret);                 // 防盾
  const barrel = new THREE.Group(); barrel.position.set(0, 1.05, 1.9); turret.add(barrel);
  const bg = new THREE.CylinderGeometry(0.46, 0.55, 3.4, 8); bg.rotateX(Math.PI / 2); bg.translate(0, 0, 1.7);
  mk(bg, tC, 0, 0, 0, barrel);
  mk(new THREE.BoxGeometry(0.95, 0.95, 0.8), tB, 0, 0, 3.5, barrel);               // 砲口制退機
  mk(new THREE.CylinderGeometry(0.04, 0.04, 2.0, 3), tC, -1.3, 2.6, -1.0, turret);
  mk(new THREE.CylinderGeometry(0.04, 0.04, 1.3, 3), tC, 1.3, 2.2, -1.1, turret);
  turret.userData.muzzle = new THREE.Object3D(); turret.userData.muzzle.position.set(0, 0, 4.0); barrel.add(turret.userData.muzzle);


  // ---- ガトリング砲(右側面): 箱の本体 + 3本束ねの銃身(1メッシュに統合) ----
  const gA = M(0x4a5256, 'gatling'), gB = M(0x2b3033, 'gatling'), gC = M(0x62696c, 'gatling');
  const gatMount = new THREE.Group(); gatMount.position.set(RX + 0.75, BASE + 3.0, 0.5); body.add(gatMount);
  mk(new THREE.BoxGeometry(1.3, 1.5, 2.2), gA, 0, 0, 0, gatMount);
  mk(new THREE.BoxGeometry(0.5, 1.9, 1.4), gC, -0.35, 0.1, -0.3, gatMount);       // 支持板
  const gatBarrels = new THREE.Group(); gatBarrels.position.set(0, 0.1, 1.1); gatMount.add(gatBarrels);
  { const parts = []; for (let i = 0; i < 3; i++) { const a = i / 3 * Math.PI * 2; const c = new THREE.CylinderGeometry(0.14, 0.14, 2.6, 6); c.rotateX(Math.PI / 2); c.translate(Math.cos(a) * 0.3, Math.sin(a) * 0.3, 1.3); parts.push(c); }
    const c2 = new THREE.CylinderGeometry(0.46, 0.46, 0.22, 8); c2.rotateX(Math.PI / 2); c2.translate(0, 0, 0.9); parts.push(c2);
    mk(mergeGeometries(parts), gB, 0, 0, 0, gatBarrels); }
  const gatMuzzle = new THREE.Object3D(); gatMuzzle.position.set(0, 0, 2.7); gatBarrels.add(gatMuzzle);

  // ---- ミサイルポッド(左側面): 箱 + 発射口(2x3) を1メッシュに統合、斜め上向き ----
  const mA = M(0x59524a, 'missile'), mB = M(0x2a2523, 'missile'), mC = M(0xa8402a, 'missile');
  const mslMount = new THREE.Group(); mslMount.position.set(-RX - 0.8, BASE + 3.1, -0.2); body.add(mslMount);
  mk(new THREE.BoxGeometry(1.5, 1.2, 2.6), mA, 0, 0, 0, mslMount);
  const mslPod = new THREE.Group(); mslPod.position.set(0, 0.7, 0); mslPod.rotation.x = -0.5; mslMount.add(mslPod);
  mk(new THREE.BoxGeometry(1.7, 1.0, 2.4), mB, 0, 0, 0.1, mslPod);
  { const parts = []; for (let r = 0; r < 2; r++) for (let c = 0; c < 3; c++) { const g = new THREE.CylinderGeometry(0.2, 0.2, 0.18, 8); g.rotateX(Math.PI / 2); g.translate(-0.55 + c * 0.55, -0.22 + r * 0.45, 1.3); parts.push(g); }
    mk(mergeGeometries(parts), mC, 0, 0, 0, mslPod); }
  mk(new THREE.BoxGeometry(0.5, 0.18, 0.9), mC, 0, 0.58, -0.4, mslPod);

  // ---- 4脚 (胴の下、2ボーンIK) ----
  const L1 = 2.5, L2 = 2.5;
  const legs = [];
  const hipPos = [V(-3.7, BASE + 1.0, 1.4), V(3.7, BASE + 1.0, 1.4), V(-3.7, BASE + 1.0, -1.4), V(3.7, BASE + 1.0, -1.4)];
  const names = ['legFL', 'legFR', 'legBL', 'legBR'];
  hipPos.forEach((h, i) => {
    const side = h.x < 0 ? -1 : 1, nm = names[i];
    const a = M(0x434a4e, nm), b = M(0x555d60, nm), c = M(0x2d3236, nm);
    const g = new THREE.Group(); body.add(g);
    mk(new THREE.CylinderGeometry(1.1, 1.1, 1.3, 6), b, h.x, h.y, h.z).rotation.z = Math.PI / 2;
    const upper = new THREE.Mesh(new THREE.BoxGeometry(2.0, 1, 2.0), a); upper.castShadow = true; g.add(upper);
    const lower = new THREE.Mesh(new THREE.BoxGeometry(1.55, 1, 1.6), b); lower.castShadow = true; g.add(lower);
    const knee = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 1.7, 6), c); knee.rotation.z = Math.PI / 2; knee.castShadow = true; g.add(knee);
    const foot = new THREE.Mesh(new THREE.BoxGeometry(2.2, 0.6, 2.7), c); foot.castShadow = true; g.add(foot);
    legs.push({ name: nm, hip: h, side, g, upper, lower, knee, foot, rest: V(h.x + side * 3.0, 0, h.z + (h.z > 0 ? 1.6 : -1.4)), foot_t: V(0, 0, 0), kneeW: V(), hp: 100, dead: false });
    legs[i].foot_t.copy(legs[i].rest);
  });
  const _y = V(0, 1, 0);
  function solveLeg(L) {
    const hip = L.hip, ft = L.foot_t;
    const d = ft.clone().sub(hip); const dist = Math.min(d.length(), L1 + L2 - 0.02);
    const dir = d.clone().normalize();
    const pole = V(L.side * 1.0, 0.3, 0.3);
    const side = pole.clone().sub(dir.clone().multiplyScalar(pole.dot(dir))).normalize();
    const a = (L1 * L1 - L2 * L2 + dist * dist) / (2 * dist);
    const h = Math.sqrt(Math.max(L1 * L1 - a * a, 0));
    const knee = hip.clone().addScaledVector(dir, a).addScaledVector(side, h);
    const place = (mesh, p, q) => { const len = p.distanceTo(q); mesh.position.copy(p.clone().add(q).multiplyScalar(0.5)); mesh.scale.set(1, len, 1); mesh.quaternion.setFromUnitVectors(_y, q.clone().sub(p).normalize()); };
    place(L.upper, hip, knee); place(L.lower, knee, ft.clone().add(V(0, 0.3, 0)));
    L.knee.position.copy(knee); L.foot.position.set(ft.x, ft.y + 0.25, ft.z + 0.2);
    L.kneeW.copy(knee);
  }
  legs.forEach(solveLeg);

  const flash = {}; let blink = null, lastBlink = null;
  const look = {};   // 部位ごとの見た目: soot=黒ずみ(0..1), rust=装甲剥がれの色味(0..1), dead=黒焦げ
  const RUST = new THREE.Color(0xb86a38), SOOT = new THREE.Color(0x0a0707), CHAR = new THREE.Color(0x141010);
  function applyLook(id) {
    const l = look[id]; if (!l) return;
    for (const m of partMats[id]) { m.color.copy(m.userData.base); if (l.rust) m.color.lerp(RUST, l.rust); m.color.lerp(SOOT, l.soot); if (l.dead) m.color.lerp(CHAR, 0.8); }
    if (id === 'core') coreMat.uniforms.uDark.value = l.dead ? 0.15 : 1 - 0.6 * l.soot;
  }
  const garm = {
    group: root, body, turret, core, coreMat, coreLight, slats, legs, halo, BASE, TOP, solveLeg, partMats, gatMount, gatBarrels, gatMuzzle, mslPod, gatSpin: 0,
    flashPart(name, k = 1) { flash[name] = k; },
    setBlink(name) { blink = name || null; },
    setLook(id, o) { look[id] = Object.assign(look[id] || { soot: 0, rust: 0, dead: false }, o); applyLook(id); },
    update(t, dt) {
      const rt = performance.now() / 1000;   // 点滅は実時間(停止中も点滅する)
      coreMat.uniforms.uT.value = t;
      coreLight.intensity = 3.5 * (1 + Math.sin(t * 2.2) * 0.06); halo.scale.setScalar(1 + Math.sin(t * 2.2) * 0.04);
      gatBarrels.rotation.z += garm.gatSpin * dt;
      for (const k in flash) {
        flash[k] = Math.max(0, flash[k] - dt * 5);
        if (k === 'core') coreMat.uniforms.uHit.value = flash[k] * 0.8;
        for (const m of partMats[k] || []) { m.emissive = m.emissive || new THREE.Color(); m.emissive.setRGB(1, 0.55, 0.25).multiplyScalar(flash[k] * 0.9); }
      }
      // 破壊済み部位: 黒焦げ + 弱い赤熱
      for (const id in look) if (look[id].dead && id !== 'core') { const heat = 0.18 + 0.12 * Math.sin(rt * 5 + id.length * 2); for (const m of partMats[id]) { m.emissive = m.emissive || new THREE.Color(); m.emissive.setRGB(1, 0.2, 0.05).multiplyScalar(heat); } }
      // 部位選択プレビュー: 該当箇所を白く点滅
      if (lastBlink && lastBlink !== blink) { for (const m of partMats[lastBlink] || []) if (m.emissive) m.emissive.setRGB(0, 0, 0); if (lastBlink === 'core') coreMat.uniforms.uHit.value = 0; }
      if (blink) { const v = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(rt * 16)); for (const m of partMats[blink] || []) { m.emissive = m.emissive || new THREE.Color(); m.emissive.setRGB(1, 1, 1).multiplyScalar(v); } if (blink === 'core') coreMat.uniforms.uHit.value = v * 1.2; }
      lastBlink = blink;
    },
    partWorld(name, out = new THREE.Vector3()) {
      if (name === 'core') { out.set(0, BASE + 1.6, 0.9); return body.localToWorld(out); }
      if (name === 'turret') { out.set(0, 1.4, 0.2); return turret.localToWorld(out); }
      if (name === 'gatling') { out.set(0, 0.2, 0.9); return gatMount.localToWorld(out); }
      if (name === 'missile') { out.set(0, 0.5, 0.2); return mslPod.localToWorld(out); }
      const L = legs.find(l => l.name === name); out.copy(L.kneeW); return body.localToWorld(out);
    },
  };
  return garm;
}
