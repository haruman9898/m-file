import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RobotSkeleton, loadSpec } from './robot.js';

// 初期機体(15部位 + rig_spec.json の骨組み)。モデルは robot-pipeline の出力をそのまま使う。
// ジオラマの見た目に合わせ、PBR材質は map 付き Lambert に差し替える(環境マップ/ACESは使わない)。
// 銃(machine-gun / sniper-rifle)は旧機体と同じ扱い(法線なしGLBの簡易間引き)。
// 頂点クラスタリングによる簡易間引き(この縮尺では細部が読めないため)
function decimate(geo, cells) {
  const g = geo.index ? geo.toNonIndexed() : geo; const p = g.attributes.position, uv = g.attributes.uv;
  g.computeBoundingBox(); const bb = g.boundingBox, size = Math.max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z), cs = size / cells;
  const map = new Map(), pos = [], uvs = [], cnt = []; const idx = new Array(p.count);
  for (let i = 0; i < p.count; i++) {
    const k = Math.floor((p.getX(i) - bb.min.x) / cs) + ',' + Math.floor((p.getY(i) - bb.min.y) / cs) + ',' + Math.floor((p.getZ(i) - bb.min.z) / cs);
    let j = map.get(k); if (j === undefined) { j = pos.length / 3; map.set(k, j); pos.push(0, 0, 0); uvs.push(0, 0); cnt.push(0); }
    pos[j * 3] += p.getX(i); pos[j * 3 + 1] += p.getY(i); pos[j * 3 + 2] += p.getZ(i); uvs[j * 2] += uv.getX(i); uvs[j * 2 + 1] += uv.getY(i); cnt[j]++; idx[i] = j;
  }
  for (let j = 0; j < cnt.length; j++) { pos[j * 3] /= cnt[j]; pos[j * 3 + 1] /= cnt[j]; pos[j * 3 + 2] /= cnt[j]; uvs[j * 2] /= cnt[j]; uvs[j * 2 + 1] /= cnt[j]; }
  const index = [], seen = new Set();
  for (let t = 0; t < idx.length; t += 3) { const a = idx[t], b = idx[t + 1], c = idx[t + 2]; if (a === b || b === c || a === c) continue; const key = [a, b, c].sort((x, y) => x - y).join('_'); if (seen.has(key)) continue; seen.add(key); index.push(a, b, c); }
  const out = new THREE.BufferGeometry(); out.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); out.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2)); out.setIndex(index);
  out.computeVertexNormals(); return out;
}
// GLBの読み込みは1回だけ。3機はジオメトリとテクスチャを共有し、材質は機体ごとに作る(撃破時の暗転のため)
let assets = null;
function loadAssets() {
  return assets ??= (async () => {
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const spec = await loadSpec('./models/robot/rig_spec.json');
    const parts = await Promise.all(Object.keys(spec.parts).map(async n => {
      const scene = (await loader.loadAsync(`./models/robot/${n}.glb`)).scene;
      return { bone: spec.parts[n].bone, object: scene.getObjectByName(n) ?? scene.children[0] };
    }));
    const [mg, sr] = await Promise.all(['machine-gun', 'sniper-rifle'].map(async n => (await loader.loadAsync(`./models/${n}.glb`)).scene));
    return { spec, parts, mg, sr };
  })();
}
export async function loadPlayer(heightM = 4.2, opts = {}) {
  const Q = new URLSearchParams(location.search);
  const { spec, parts, mg: mgSrc, sr: srSrc } = await loadAssets();
  const bright = +(Q.get('bright') || 1.15);
  const tint = new THREE.Color(...(opts.tint || [1, 1, 1]));

  const skel = new RobotSkeleton(spec);
  for (const p of parts) skel.bones[p.bone].add(p.object.clone());
  skel.root.traverse(o => {
    if (!o.isMesh) return;
    const src = o.material, frame = o.name.startsWith('frame_');
    o.material = new THREE.MeshLambertMaterial({ map: src.map, normalMap: src.normalMap, normalScale: src.normalScale.clone(), side: src.side });
    o.material.color.copy(src.color).multiplyScalar(frame ? 1 : bright).multiply(tint);
    o.castShadow = true; o.receiveShadow = false;
  });
  const bones = skel.bones;
  const S = heightM / spec.height;
  skel.root.scale.setScalar(S);

  const root = new THREE.Group(); root.name = 'player';
  const holder = new THREE.Group(); holder.add(skel.root); root.add(holder);

  const prepGun = (src, size) => {
    const g = src.clone();
    g.traverse(o => {
      if (!o.isMesh) return;
      if (o.geometry.attributes.position.count > 2500) o.geometry = decimate(o.geometry, 40); else { o.geometry = o.geometry.clone(); o.geometry.computeVertexNormals(); }
      const map = o.material.map; if (map) map.colorSpace = THREE.SRGBColorSpace;
      o.material = new THREE.MeshLambertMaterial({ map, flatShading: true, color: new THREE.Color(2, 2, 2) });
      o.castShadow = true;
    });
    let bx = new THREE.Box3().setFromObject(g); g.scale.multiplyScalar(size / (bx.max.z - bx.min.z));
    return g;
  };
  // 銃の握り位置: 箱の中の割合(z=銃床0→銃口1、y=下0→上1)。grip=右手、support=左手
  const GUNDEF = {
    mg: { len: heightM * 0.5 / S, src: mgSrc, grip: [0.27, 0.21], support: [0.52, 0.34], hold: [-0.12, 1.25, 0.15], kick: 0.05 },
    sr: { len: heightM * 0.72 / S, src: srSrc, grip: [0.22, 0.23], support: [0.45, 0.30], hold: [-0.12, 1.33, 0.14], kick: 0.14 },
  };
  const guns = {};
  for (const [k, d] of Object.entries(GUNDEF)) {
    const g = prepGun(d.src, d.len), bx = new THREE.Box3().setFromObject(g), c = bx.getCenter(new THREE.Vector3()), sz = bx.getSize(new THREE.Vector3());
    const at = ([zf, yf]) => new THREE.Vector3(c.x, bx.min.y + sz.y * yf, bx.min.z + sz.z * zf);
    const grip = at(d.grip);
    g.position.sub(grip);                       // 握りを原点に
    d.supportOff = at(d.support).sub(grip);
    d.muzzleOff = new THREE.Vector3(c.x, bx.min.y + sz.y * 0.62, bx.max.z).sub(grip);
    guns[k] = g;
  }
  const gunMount = new THREE.Group(); skel.root.add(gunMount); gunMount.add(guns.mg);
  let weapon = 'mg';
  if (opts.marker !== undefined) { // 機体識別: 頭上の細い色マーカー(逆円錐+細い柱)
    const H = heightM;
    const mm = new THREE.MeshBasicMaterial({ color: opts.marker }); const cone = new THREE.Mesh(new THREE.ConeGeometry(0.26, 0.55, 4).rotateX(Math.PI), mm); cone.position.set(0, H * 1.0 + 0.85, 0.02); root.add(cone);
    const pole = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.3, 0.07), mm); pole.position.set(0, H * 1.0 + 0.4, 0.02); root.add(pole);
  }
  // ---------- 動き(コードで骨を回す。モーションファイルは使わない) ----------
  const rest = {}; for (const [n, b] of Object.entries(bones)) rest[n] = b.position.clone();
  const V = () => new THREE.Vector3(), Qn = () => new THREE.Quaternion(), X = new THREE.Vector3(1, 0, 0);
  const lerp = THREE.MathUtils.lerp;
  // bone の robot.root 空間での位置・回転
  const chain = n => { const c = []; for (let b = bones[n]; b && b !== skel.root; b = b.parent) c.unshift(b); return c; };
  const frameOf = n => { const p = V(), q = Qn(); for (const b of chain(n)) { p.add(b.position.clone().applyQuaternion(q)); q.multiply(b.quaternion); } return { p, q }; };
  // 腕の2関節IK: 手のひら(weapon_*)の向き handDir を決め、手首を target へ
  function armIK(s, target, pole, handDir, w) {
    const sh = bones['shoulder_' + s], el = bones['elbow_' + s], wr = bones['wrist_' + s];
    const a = rest['elbow_' + s], b = rest['wrist_' + s], h = rest['weapon_' + s];
    const S0 = frameOf('shoulder_' + s).p, pq = frameOf('spine').q;
    const T = target.clone().sub(handDir.clone().normalize().multiplyScalar(h.length()));
    const to = T.clone().sub(S0), la = a.length(), lb = b.length(), d = THREE.MathUtils.clamp(to.length(), Math.abs(la - lb) + 0.01, (la + lb) * 0.999), u = to.normalize();
    const v = pole.clone().addScaledVector(u, -pole.dot(u)).normalize();
    const cosA = THREE.MathUtils.clamp((la * la + d * d - lb * lb) / (2 * la * d), -1, 1);
    const E = S0.clone().addScaledVector(u, la * cosA).addScaledVector(v, la * Math.sqrt(1 - cosA * cosA));
    const Tc = S0.clone().addScaledVector(u, d);
    const qs = Qn().setFromUnitVectors(a.clone().applyQuaternion(pq).normalize(), E.clone().sub(S0).normalize()).multiply(pq);
    const qe = Qn().setFromUnitVectors(b.clone().applyQuaternion(qs).normalize(), Tc.sub(E).normalize()).multiply(qs);
    const qw = Qn().setFromUnitVectors(h.clone().applyQuaternion(qe).normalize(), handDir.clone().normalize()).multiply(qe);
    sh.quaternion.slerp(pq.clone().invert().multiply(qs), w);
    el.quaternion.slerp(qs.clone().invert().multiply(qe), w);
    wr.quaternion.slerp(qe.clone().invert().multiply(qw), w);
  }
  let phase = 0, walk = 0, kneel = 0, kneelHold = 0, kick = 0, pitch = 0, dead = 0, clock = opts.marker ? (opts.marker % 7) : 0;
  const last = V(); let started = false;
  // st: { dt, moving, shooting('mg'|'sr'|null), target(Vector3|null), dead }
  function animate(st) {
    const dt = st.dt || 0; clock += dt;
    const dist = started ? Math.hypot(root.position.x - last.x, root.position.z - last.z) : 0; last.copy(root.position); started = true;
    phase += dist / 6.0 * Math.PI * 2;                       // 走り: 2歩で6ユニット(移動速度9で毎秒約3歩)
    const k = r => 1 - Math.exp(-r * dt);
    walk = lerp(walk, st.moving ? 1 : 0, k(12));
    if (st.shooting === 'sr') kneelHold = 0.7; else kneelHold = Math.max(0, kneelHold - dt);
    kneel = lerp(kneel, !st.moving && !st.dead && kneelHold > 0 ? 1 : 0, k(14));
    dead = lerp(dead, st.dead ? 1 : 0, k(6));
    kick *= Math.exp(-14 * dt);
    let wantPitch = 0;
    if (st.shooting && st.target) { const w = root.localToWorld(V().set(0, heightM * 0.6, 0)); wantPitch = THREE.MathUtils.clamp(Math.atan2(st.target.y - w.y, Math.hypot(st.target.x - w.x, st.target.z - w.z)), -0.2, 0.42); }
    pitch = lerp(pitch, wantPitch, k(12));

    // 脚: 構え(左足を前) → 歩き → 片ひざ をまぜる。x が負でももは前、ひざは正で曲がる
    for (const [s, off, stanceHip, kHip, kKnee] of [['L', 0, -0.34, -1.52, 1.52], ['R', Math.PI, 0.04, 0.05, 1.6]]) {
      const ph = phase + off;
      let hip = lerp(stanceHip, -Math.sin(ph) * 0.8 - 0.15, walk), knee = lerp(0.36, 0.22 + Math.max(0, Math.cos(ph)) * 1.1, walk);
      hip = lerp(hip, kHip, kneel); knee = lerp(knee, kKnee, kneel);
      hip = lerp(hip, s === 'L' ? -0.9 : -0.2, dead); knee = lerp(knee, 1.5, dead);
      const foot = -(hip + knee) * (s === 'R' ? 1 - kneel * 0.6 : 1);
      bones['hip_' + s].rotation.x = hip; bones['knee_' + s].rotation.x = knee; bones['ankle_' + s].rotation.x = foot;
    }
    // 胴と頭: 銃を構えるため左肩を前へ(頭は正面を向いたまま)
    const twist = -0.6 * (1 - dead);
    bones.spine.rotation.set(0.06 + 0.22 * walk + 0.12 * kneel - kick * (weapon === 'sr' ? 0.16 : 0.05) + Math.sin(clock * 1.8) * 0.012, twist + Math.sin(phase) * 0.08 * walk, 0, 'YXZ');
    bones.neck.rotation.set(-0.05 - 0.12 * walk, -twist * 0.9, 0, 'YXZ');
    // 接地: 足首(片ひざのときはひざも)がいちばん低い位置に来るよう腰の高さを決める
    bones.hips.position.copy(rest.hips);
    const low = Math.min(frameOf('ankle_L').p.y - 0.107, frameOf('ankle_R').p.y - 0.107, frameOf('knee_L').p.y - 0.09, frameOf('knee_R').p.y - 0.09);
    bones.hips.position.y -= low;
    bones.hips.position.y += Math.abs(Math.cos(phase)) * 0.035 * walk;

    // 銃: 胴の高さに追従し、狙う角度だけ上下を向く
    const d = GUNDEF[weapon], chest = frameOf('spine').p;
    const qg = Qn().setFromAxisAngle(X, -pitch + walk * 0.18);
    const hold = V().set(d.hold[0], d.hold[1] - rest.hips.y - rest.spine.y, d.hold[2] - rest.spine.z).add(chest);
    hold.y -= walk * 0.06; hold.z -= kick * d.kick;
    gunMount.position.copy(hold); gunMount.quaternion.copy(qg);
    gunMount.scale.setScalar(1);
    const aimW = 1 - dead;
    armIK('R', hold.clone(), V().set(-1, -0.6, -0.4), V().set(0.15, -0.45, 1).applyQuaternion(qg), aimW);
    armIK('L', d.supportOff.clone().applyQuaternion(qg).add(hold), V().set(1, -1, -0.1), V().set(-1, 0.25, 0.45).applyQuaternion(qg), aimW);
    gunMount.visible = dead < 0.5;
  }
  animate({ dt: 0 }); started = false;
  const muzzle = out => { root.updateMatrixWorld(true); return gunMount.localToWorld(out.copy(GUNDEF[weapon].muzzleOff)); };
  return { root, holder, robot: skel.root, bones, gunMount, guns, animate, muzzle, kick() { kick = 1; }, setWeapon(w) { weapon = w; gunMount.clear(); gunMount.add(guns[w]); } };
}
