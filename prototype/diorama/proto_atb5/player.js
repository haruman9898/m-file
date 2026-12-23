import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RobotSkeleton, loadSpec } from './robot.js';

// 初期機体(15部位 + rig_spec.json の骨組み)。モデルは robot-pipeline の出力をそのまま使う。
// ジオラマの見た目に合わせ、PBR材質は map 付き Lambert に差し替える(環境マップ/ACESは使わない)。
// ライフル(AR): モデリング担当の rifle01(銃・握り手・構え aim_pose・走りの動き)を使う。
// 左肩: ミサイルポッド(missile01)。撃つ処理は game.js。
// スナイパー(SR): 専用の銃と手がまだ無いので、素の手 + 腕の2関節IK のまま。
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
    const glb = async n => (await loader.loadAsync(`./models/${n}.glb`)).scene;
    const json = async n => (await fetch(`./models/rifle/${n}.json`)).json();
    const [pod, podAttach, sr, rifle, handL, handR, attach, run] = await Promise.all([glb('missile/missile'), (async () => (await fetch('./models/missile/attach.json')).json())(), glb('sniper-rifle'), glb('rifle/rifle'), glb('rifle/slot_arm_L_hand'), glb('rifle/slot_arm_R_hand'), json('attach'), json('run')]);
    const clip = THREE.AnimationClip.parse(run), tracks = {};
    for (const t of clip.tracks) tracks[t.name] = t.createInterpolant();
    const motion = { tracks, duration: clip.duration, speed: JSON.parse(run.userData).speed_mps };
    const grip = { slot_arm_L_hand: handL, slot_arm_R_hand: handR };
    return { spec, parts, sr, rifle: rifle.getObjectByName('rifle'), pod: pod.getObjectByName('missile'), podAttach, grip, attach, motion };
  })();
}
export async function loadPlayer(heightM = 4.2, opts = {}) {
  const Q = new URLSearchParams(location.search);
  const { spec, parts, sr: srSrc, rifle: rifleSrc, pod: podSrc, podAttach, grip, attach, motion } = await loadAssets();
  const bright = +(Q.get('bright') || 1.15);
  const tint = new THREE.Color(...(opts.tint || [1, 1, 1]));

  const skel = new RobotSkeleton(spec);
  const plainHands = [], gripHands = [];
  for (const p of parts) {
    const o = p.object.clone(); skel.bones[p.bone].add(o);
    const g = grip[o.name];
    if (g) { plainHands.push(o); const h = (g.getObjectByName(o.name) ?? g.children[0]).clone(); skel.bones[p.bone].add(h); gripHands.push(h); }
  }
  const rifle = rifleSrc.clone();
  rifle.position.fromArray(attach.attach.position); rifle.quaternion.fromArray(attach.attach.quaternion); skel.bones[attach.attach.bone].add(rifle);
  const pod = podSrc.clone();   // 子の mount(背中からの支え)も一緒に付く
  pod.position.fromArray(podAttach.attach.position); pod.quaternion.fromArray(podAttach.attach.quaternion); skel.bones[podAttach.attach.bone].add(pod);
  skel.root.traverse(o => {
    if (!o.isMesh) return;
    const src = o.material, frame = o.name.startsWith('frame_');
    o.material = new THREE.MeshLambertMaterial({ map: src.map, normalMap: src.normalMap, normalScale: src.normalScale.clone(), side: src.side });
    o.material.color.copy(src.color).multiplyScalar(frame ? 1 : bright).multiply(tint);
    if (src.map) src.map.colorSpace = THREE.SRGBColorSpace;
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
  const gunMount = new THREE.Group(); skel.root.add(gunMount);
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
  let runT = 0, walk = 0, kneel = 0, kneelHold = 0, kick = 0, pitch = 0, dead = 0, clock = opts.marker ? (opts.marker % 7) : 0;
  const last = V(); let started = false;
  // ライフルの構え(各骨のローカル回転。spine だけは機体基準の回転)
  const AIM = Object.fromEntries(Object.entries(attach.aim_pose.bones).map(([n, q]) => [n, Qn().fromArray(q)]));
  const UPPER = ['neck', 'head', 'shoulder_L', 'elbow_L', 'wrist_L', 'shoulder_R', 'elbow_R', 'wrist_R'];
  const IDENT = Qn(), LEGS = ['hip_L', 'knee_L', 'ankle_L', 'hip_R', 'knee_R', 'ankle_R'];
  let muzzleLocal = null;   // 銃口(rifle のローカル座標)
  // st: { dt, moving, shooting('mg'|'sr'|null), target(Vector3|null), dead }
  function animate(st) {
    const dt = st.dt || 0; clock += dt;
    const dist = started ? Math.hypot(root.position.x - last.x, root.position.z - last.z) : 0; last.copy(root.position); started = true;
    runT = (runT + dist / S / motion.speed) % motion.duration;   // 進んだ距離で再生するので足が滑らない
    const k = r => 1 - Math.exp(-r * dt);
    walk = lerp(walk, st.moving ? 1 : 0, k(12));
    if (st.shooting === 'sr') kneelHold = 0.7; else kneelHold = Math.max(0, kneelHold - dt);
    kneel = lerp(kneel, !st.moving && !st.dead && kneelHold > 0 ? 1 : 0, k(14));
    dead = lerp(dead, st.dead ? 1 : 0, k(6));
    kick *= Math.exp(-14 * dt);
    let wantPitch = 0;
    if (st.shooting && st.target) { const w = root.localToWorld(V().set(0, heightM * 0.6, 0)); wantPitch = THREE.MathUtils.clamp(Math.atan2(st.target.y - w.y, Math.hypot(st.target.x - w.x, st.target.z - w.z)), -0.2, 0.42); }
    pitch = lerp(pitch, wantPitch, k(12));

    // 脚: 構え(左足を前)と片ひざ・撃破はコード、移動中は走りの動きデータを混ぜる
    for (const [sd, stanceHip, kHip, kKnee] of [['L', -0.34, -1.52, 1.52], ['R', 0.04, 0.05, 1.6]]) {
      const hip = lerp(lerp(stanceHip, kHip, kneel), sd === 'L' ? -0.9 : -0.2, dead), knee = lerp(lerp(0.36, kKnee, kneel), 1.5, dead);
      bones['hip_' + sd].rotation.set(hip, 0, 0); bones['knee_' + sd].rotation.set(knee, 0, 0);
      bones['ankle_' + sd].rotation.set(-(hip + knee) * (sd === 'R' ? 1 - kneel * 0.6 : 1), 0, 0);
    }
    // 接地: 足首(片ひざのときはひざも)がいちばん低い位置に来るよう腰の高さを決める
    bones.hips.quaternion.identity(); bones.hips.position.copy(rest.hips);
    bones.hips.position.y -= Math.min(frameOf('ankle_L').p.y - 0.107, frameOf('ankle_R').p.y - 0.107, frameOf('knee_L').p.y - 0.09, frameOf('knee_R').p.y - 0.09);
    const run = walk * (1 - dead);
    if (run > 0.001) {
      const at = n => motion.tracks[n].evaluate(runT);
      for (const n of LEGS) bones[n].quaternion.slerp(Qn().fromArray(at(n + '.quaternion')), run);
      bones.hips.quaternion.slerp(Qn().fromArray(at('hips.quaternion')), run);
      bones.hips.position.lerp(V().fromArray(at('hips.position')), run);
    }

    const ar = weapon === 'mg';
    for (const h of gripHands) h.visible = ar;
    for (const h of plainHands) h.visible = !ar;
    rifle.visible = ar && dead < 0.5; gunMount.visible = !ar && dead < 0.5;
    if (ar) {
      // 上半身は構えに固定。spine は腰の回転を打ち消して、銃がぶれないようにする
      const want = Qn().setFromAxisAngle(X, -pitch - kick * 0.05).multiply(AIM.spine);
      bones.spine.quaternion.copy(bones.hips.quaternion.clone().invert().multiply(want)).slerp(IDENT, dead);
      for (const n of UPPER) bones[n].quaternion.copy(AIM[n]).slerp(IDENT, dead);
      return;
    }
    // スナイパー: 胴と頭(銃を構えるため左肩を前へ。頭は正面を向いたまま)
    const twist = -0.6 * (1 - dead);
    bones.spine.rotation.set(0.06 + 0.22 * walk + 0.12 * kneel - kick * 0.16, twist, 0, 'YXZ');
    bones.neck.rotation.set(-0.05 - 0.12 * walk, -twist * 0.9, 0, 'YXZ');
    bones.head.quaternion.identity();

    // 銃: 胴の高さに追従し、狙う角度だけ上下を向く
    const d = GUNDEF.sr, chest = frameOf('spine').p;
    const qg = Qn().setFromAxisAngle(X, -pitch + walk * 0.18);
    const hold = V().set(d.hold[0], d.hold[1] - rest.hips.y - rest.spine.y, d.hold[2] - rest.spine.z).add(chest);
    hold.y -= walk * 0.06; hold.z -= kick * d.kick;
    gunMount.position.copy(hold); gunMount.quaternion.copy(qg);
    const aimW = 1 - dead;
    for (const n of ['wrist_L', 'wrist_R', 'elbow_L', 'elbow_R', 'shoulder_L', 'shoulder_R']) bones[n].quaternion.identity();
    armIK('R', hold.clone(), V().set(-1, -0.6, -0.4), V().set(0.15, -0.45, 1).applyQuaternion(qg), aimW);
    armIK('L', d.supportOff.clone().applyQuaternion(qg).add(hold), V().set(1, -1, -0.1), V().set(-1, 0.25, 0.45).applyQuaternion(qg), aimW);
  }
  animate({ dt: 0 }); started = false;
  // 銃口: 構えた姿勢で、いちばん前(+Z)にある頂点の付近の中心
  { root.updateMatrixWorld(true); const pts = [], v = V();
    rifle.traverse(o => { if (!o.isMesh) return; const a = o.geometry.attributes.position; for (let i = 0; i < a.count; i++) pts.push(v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld).clone()); });
    const zMax = pts.reduce((m, p) => Math.max(m, p.z), -Infinity), tip = pts.filter(p => p.z > zMax - 0.03 * S);
    muzzleLocal = rifle.worldToLocal(tip.reduce((a, p) => a.add(p), V()).divideScalar(tip.length)); }
  const muzzle = out => { root.updateMatrixWorld(true); return weapon === 'mg' ? rifle.localToWorld(out.copy(muzzleLocal)) : gunMount.localToWorld(out.copy(GUNDEF.sr.muzzleOff)); };
  // ポッドの発射口: 正面側の頂点の中心(ポッドのローカル座標)。i=0,1 で左右に少しずらす
  let podLocal;
  { root.updateMatrixWorld(true); const pts = [], v = V(), inv = pod.matrixWorld.clone().invert();
    pod.traverse(o => { if (!o.isMesh) return; const a = o.geometry.attributes.position; for (let i = 0; i < a.count; i++) pts.push(v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld).applyMatrix4(inv).clone()); });
    const zMax = pts.reduce((m, p) => Math.max(m, p.z), -Infinity), tip = pts.filter(p => p.z > zMax - 0.05);
    podLocal = tip.reduce((a, p) => a.add(p), V()).divideScalar(tip.length); }
  const muzzlePod = (out, i = 0) => { root.updateMatrixWorld(true); out.copy(podLocal); out.x += i ? 0.07 : -0.07; return pod.localToWorld(out); };
  return { root, holder, robot: skel.root, bones, gunMount, guns, muzzlePod, animate, muzzle, kick() { kick = 1; }, rifle, setWeapon(w) { weapon = w; gunMount.clear(); if (w === 'sr') gunMount.add(guns.sr); animate({ dt: 0 }); } };
}
