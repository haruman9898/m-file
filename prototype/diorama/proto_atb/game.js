// ゲームロジック: ガルムの挙動/攻撃(予兆つき)、スワイプ回避、部位選択+自動照準、HUD
import * as THREE from 'three';
import { terrainH } from './world.js';

const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const TUNE = {
  atbTime: 4.0, focusTime: 3.0, focusScale: 0.15, dodgeCd: 0.45, dodgeChainCd: 1.8, dodgeChainMax: 3,
  playerHp: 100, shutterClosedLeak: 0.08, gapMin: 0.4, gapRand: 0.9,
};
// ?t_atbTime=3 のように URL で数値を上書き可能(調整用)
for (const [k, v] of new URLSearchParams(location.search)) if (k.startsWith('t_') && k.slice(2) in TUNE) TUNE[k.slice(2)] = +v;
const PARTS = [
  { id: 'turret', label: '砲塔', hp: 100, armor: 110 }, { id: 'core', label: 'コア', hp: 450, armor: 0 },
  { id: 'legFL', label: '前左脚', hp: 80, armor: 70 }, { id: 'legFR', label: '前右脚', hp: 80, armor: 70 },
  { id: 'legBL', label: '後左脚', hp: 80, armor: 70 }, { id: 'legBR', label: '後右脚', hp: 80, armor: 70 },
];
// 銃: dmg=1発, rate=連射/秒, dur=連射秒数(sniperは溜め秒数), aM=装甲への倍率, leak=装甲越しにHPへ通る割合, eM=装甲なし(露出)時のHP倍率
const GUNS = {
  mg: { label: '機関銃', model: 'mg', dmg: 3, rate: 11, dur: 2.4, aM: 2.0, leak: 0, eM: 1.0, note: '装甲に強い・貫通なし' },
  ar: { label: 'アサルト', model: 'mg', dmg: 8, rate: 5, dur: 2.4, aM: 1.3, leak: 0.1, eM: 1.2, note: '万能' },
  sr: { label: 'スナイパー', model: 'sr', dmg: 60, rate: 0, dur: 0.7, aM: 0.5, leak: 0.1, eM: 3.0, coreEM: 4.0, note: '露出部位に特効' },
};
const KINDS = {
  shell: { name: '榴弾', icon: '●', busy: 1.9, opens: false },
  sweep: { name: '薙ぎ払い', icon: '◖', busy: 2.3, opens: true, openAt: 1.5, openFor: 1.7 },
  volley: { name: 'ミサイル', icon: '▲', busy: 3.4, opens: true, openAt: 0.9, openFor: 2.4 },
  stomp: { name: '踏みつけ', icon: '◎', busy: 1.8, opens: false },
};

export function createGame({ scene, cam, camTarget, camYaw = 0, garm, player, stage, garmStart, playerStart }) {
  const G = { hp: {}, max: {}, armor: {}, armorMax: {}, dead: {}, pos: garmStart.clone(), yaw: 0, atkT: 3.0, busy: 0, speed: 0, open: 0, shutterT: 0, over: false, win: false, queue: [] };
  PARTS.forEach(p => { G.hp[p.id] = p.hp; G.max[p.id] = p.hp; G.armor[p.id] = p.armor; G.armorMax[p.id] = p.armor; G.dead[p.id] = false; });
  const P = { pos: playerStart.clone(), hp: TUNE.playerHp, atb: 0, focus: null, fire: null, gun: 'mg', chain: 0, chainT: 0, dodgeT: 0, dodgeFrom: V3(), dodgeTo: V3(), cd: 0, weapon: 'mg', target: 'legFL', fireCd: 0, charge: 0, iframes: 0, yaw: Math.PI, lean: 0 };
  const tasks = [];             // {t, fn}
  const after = (t, fn) => tasks.push({ t, fn });
  const groundY = (x, z) => terrainH(x, z);
  let shake = 0, time = 0;

  // ---------- FX プール ----------
  const fxGeo = new THREE.IcosahedronGeometry(1, 0);
  const fx = [];
  for (let i = 0; i < 80; i++) { const m = new THREE.Mesh(fxGeo, new THREE.MeshBasicMaterial({ color: 0xffaa44, transparent: true, depthWrite: false })); m.visible = false; scene.add(m); fx.push({ m, life: 0, max: 1, v: V3(), s0: 1, s1: 1, g: 0 }); }
  function puff(pos, color, s0, s1, life, vel, g = 0, op = 1) {
    const f = fx.find(f => f.life <= 0); if (!f) return;
    f.m.position.copy(pos); f.m.material.color.setHex(color); f.m.visible = true; f.life = f.max = life; f.op = op; f.s0 = s0; f.s1 = s1; f.g = g; if (vel) f.v.copy(vel); else f.v.set(0, 0, 0);
  }
  function explosion(pos, r = 2) {
    for (let i = 0; i < 7; i++) puff(pos.clone().add(V3((Math.random() - 0.5) * r * 0.6, Math.random() * 0.5, (Math.random() - 0.5) * r * 0.6)), i % 3 ? 0xd2621e : 0xe8a050, 0.2, r * (0.25 + Math.random() * 0.25), 0.4 + Math.random() * 0.25, V3((Math.random() - 0.5) * 4, 2 + Math.random() * 4, (Math.random() - 0.5) * 4), -9, 0.75);
    for (let i = 0; i < 6; i++) puff(pos.clone(), 0x4a3436, 0.3, r * 0.4, 1.2, V3((Math.random() - 0.5) * 2.5, 1.5 + Math.random() * 2, (Math.random() - 0.5) * 2.5), -0.5, 0.7);
    shake = Math.max(shake, 0.5 * Math.min(r / 2, 1.4));
  }
  const spark = (pos, c = 0xffe08a) => { for (let i = 0; i < 3; i++) puff(pos.clone(), c, 0.12, 0.02, 0.25, V3((Math.random() - 0.5) * 5, Math.random() * 4, (Math.random() - 0.5) * 5), -10); };

  // ---------- 予兆デカール ----------
  const dangerMat = (o) => new THREE.MeshBasicMaterial({ color: 0xff3418, transparent: true, opacity: o, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, side: THREE.DoubleSide });
  const teles = [];
  function disposeTele(t) { scene.remove(t.g); t.g.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); }
  function circleTele(x, z, r, warn, onHit) {
    const g = new THREE.Group(); g.position.set(x, groundY(x, z) + 0.12, z);
    const mk = (geo, mat) => { geo.rotateX(-Math.PI / 2); const m = new THREE.Mesh(geo, mat); m.renderOrder = 5; g.add(m); return m; };
    mk(new THREE.CircleGeometry(r, 40), dangerMat(0.20));
    mk(new THREE.RingGeometry(r * 0.9, r, 40), dangerMat(0.85));
    const fill = mk(new THREE.CircleGeometry(r * 0.9, 40), dangerMat(0.42));
    const cross = mk(new THREE.RingGeometry(r * 0.08, r * 0.16, 4), dangerMat(0.9));
    scene.add(g); const t = { g, fill, t: 0, warn, kind: 'circle', x, z, r, onHit, done: false }; teles.push(t); return t;
  }
  function sectorTele(x, z, yaw, range, half, warn, onHit) {
    const g = new THREE.Group(); g.position.set(x, groundY(x, z) + 0.12, z);
    const phi = Math.atan2(-Math.cos(yaw), Math.sin(yaw)); g.rotation.y = phi;
    const mk = (geo, mat) => { geo.rotateX(-Math.PI / 2); const m = new THREE.Mesh(geo, mat); m.renderOrder = 5; g.add(m); return m; };
    mk(new THREE.CircleGeometry(range, 32, -half, half * 2), dangerMat(0.2));
    mk(new THREE.RingGeometry(range * 0.95, range, 32, 1, -half, half * 2), dangerMat(0.85));
    for (const sgn of [-1, 1]) { const e = new THREE.BoxGeometry(range, 0.05, 0.22); e.translate(range / 2, 0, 0); const m = new THREE.Mesh(e, dangerMat(0.85)); m.rotation.y = -sgn * half; m.renderOrder = 5; g.add(m); }
    const fill = mk(new THREE.CircleGeometry(range * 0.95, 32, -half, half * 2), dangerMat(0.42));
    scene.add(g); const t = { g, fill, t: 0, warn, kind: 'sector', x, z, yaw, range, half, onHit, done: false }; teles.push(t); return t;
  }
  const inSector = (t, p) => { const dx = p.x - t.x, dz = p.z - t.z, d = Math.hypot(dx, dz); if (d > t.range) return false; let da = Math.atan2(dx, dz) - t.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); return Math.abs(da) < t.half; };

  // ---------- ダメージ ----------
  const $ = (id) => document.getElementById(id);
  function hurtPlayer(n, from) {
    if (P.iframes > 0 || G.over) return;
    P.hp = Math.max(0, P.hp - n); P.iframes = 0.5; shake = Math.max(shake, 0.4);
    const el = $('hurt'); el.style.opacity = 0.65; setTimeout(() => el.style.opacity = 0, 140);
    if (P.hp <= 0) finish(false);
  }
  function finish(win) {
    if (G.over) return; G.over = true; G.win = win;
    $('end').textContent = win ? 'ガルム撃破' : '機体大破'; $('endbox').style.display = 'flex';
  }
  // 露出判定: コアはシャッターが開いている間だけ。他の部位は装甲が剥がれたら
  const isExposed = (id) => id === 'core' ? G.open > 0.75 : G.armor[id] <= 0;
  // 銃gunで部位idにn発分(base=dmg*発数)当てたときの {armor,hp,tag} 予測/適用の共通計算
  function calcHit(id, gunId, base) {
    const g = GUNS[gunId]; let a = G.armor[id], h = G.hp[id], tag, aDmg = 0, hDmg = 0;
    if (id === 'core') {
      if (isExposed(id)) { hDmg = base * (g.coreEM || g.eM); tag = 'exposed'; }
      else { hDmg = base * TUNE.shutterClosedLeak; tag = 'armored'; }
    } else if (a > 0) {
      aDmg = Math.min(a, base * g.aM); const used = aDmg / g.aM;   // 装甲を剥がすのに使った分
      hDmg = used * g.leak;
      if (aDmg >= a - 1e-6) hDmg += (base - used) * g.eM;            // 余りは露出扱いでHPへ
      tag = aDmg >= a - 1e-6 ? 'break' : 'armored';
    } else { hDmg = base * g.eM; tag = 'exposed'; }
    return { aDmg, hDmg, armor: Math.max(0, a - aDmg), hp: Math.max(0, h - hDmg), tag };
  }
  function damagePart(id, n, gunId = 'mg') {
    if (G.dead[id] || G.over) return;
    const r = calcHit(id, gunId, n);
    G.armor[id] = r.armor; G.hp[id] = r.hp; garm.flashPart(id, 1);
    if (r.tag === 'break' && !G.dead[id]) { const w = garm.partWorld(id); for (let i = 0; i < 4; i++) spark(w, 0x9ad0ff); }
    popup(id, r);
    if (G.hp[id] <= 0) {
      G.dead[id] = true; const w = garm.partWorld(id); explosion(w, id === 'core' ? 4.5 : 2.4);
      if (id === 'core') { finish(true); explosion(w.clone().add(V3(1, 1, 1)), 5); }
      if (id === 'turret') dropShells();   // 砲塔破壊: 榴弾を予定から外す
      if (id.startsWith('leg')) { const L = garm.legs.find(l => l.name === id); L.dead = true; for (const m of garm.partMats[id]) m.color.setHex(0x1e1a1a); }
      if (G.dead[P.target]) autoTarget();
    }
  }
  function autoTarget() { const alive = PARTS.find(p => !G.dead[p.id] && p.id !== 'core'); P.target = G.dead[P.target] ? (!G.dead.core ? 'core' : (alive ? alive.id : 'core')) : P.target; updateHud(); }

  // ---------- 弾 / ビーム ----------
  const bulletGeo = new THREE.BoxGeometry(0.07, 0.07, 1.4); bulletGeo.translate(0, 0, 0.7);
  const bullets = [];
  for (let i = 0; i < 50; i++) { const m = new THREE.Mesh(bulletGeo, new THREE.MeshBasicMaterial({ color: 0xfff0a0 })); m.visible = false; scene.add(m); bullets.push({ m, on: false, to: V3(), speed: 70, part: '', dmg: 0 }); }
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1, 5), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9 })); beam.visible = false; scene.add(beam);
  const laser = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1, 4), new THREE.MeshBasicMaterial({ color: 0xff3030, transparent: true, opacity: 0.8 })); laser.visible = false; scene.add(laser);
  let beamT = 0;
  const seg = (m, a, b) => { const d = b.clone().sub(a), len = d.length(); m.position.copy(a).addScaledVector(d, 0.5); m.scale.set(1, len, 1); m.quaternion.setFromUnitVectors(V3(0, 1, 0), d.normalize()); };
  const muzzleW = () => { const o = V3(0, 0, 0); player.gunMount.localToWorld(o); const f = V3(Math.sin(P.yaw), 0, Math.cos(P.yaw)); return o.addScaledVector(f, P.weapon === 'mg' ? 0.9 : 1.4).add(V3(0, 0.1, 0)); };
  function fireMG(tp, part, gun) {
    const b = bullets.find(b => !b.on); if (!b) return;
    const from = muzzleW(); b.to.copy(tp).add(V3((Math.random() - 0.5) * 0.8, (Math.random() - 0.5) * 0.8, (Math.random() - 0.5) * 0.8));
    b.on = true; b.part = part; b.gun = gun; b.dmg = GUNS[gun].dmg; b.m.visible = true; b.m.position.copy(from); b.m.lookAt(b.to); spark(from, 0xffd070);
  }
  function fireSR(tp, part) {
    const from = muzzleW(); seg(beam, from, tp); beam.visible = true; beamT = 0.14; spark(tp, 0xffffff); spark(tp, 0xffa040);
    damagePart(part, GUNS.sr.dmg, 'sr'); shake = Math.max(shake, 0.18);
  }

  // ---------- ガルムの攻撃 ----------
  const gpos = () => garm.group.position;
  function atkShell() {
    if (G.dead.turret) return false;
    G.busy = 1.9; const tx = P.pos.x, tz = P.pos.z;
    const t = circleTele(tx, tz, 3.0, 1.5, () => { if (Math.hypot(P.pos.x - tx, P.pos.z - tz) < 3.0) hurtPlayer(30); });
    const from = garm.turret.userData.muzzle.getWorldPosition(V3()); const to = V3(tx, groundY(tx, tz), tz);
    projectile(from, to, 1.5, 0.5, 0xffa040, () => { explosion(to, 2.8); });
    return true;
  }
  function projectile(from, to, T, scale, color, onLand) {
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(scale, 0), new THREE.MeshBasicMaterial({ color })); scene.add(m);
    tasks.push({ t: T, fn: () => { scene.remove(m); onLand(); }, tick: (u) => { const k = 1 - u / T; m.position.lerpVectors(from, to, k); m.position.y += Math.sin(k * Math.PI) * 9; if (Math.random() < 0.5) puff(m.position, 0x5a4a4a, 0.25, 0.5, 0.5, null); } });
  }
  function atkSweep() {
    G.busy = 2.3; const o = gpos(); const yaw = Math.atan2(P.pos.x - o.x, P.pos.z - o.z);
    const ox = o.x + Math.sin(yaw) * 2.2, oz = o.z + Math.cos(yaw) * 2.2;
    const t = sectorTele(ox, oz, yaw, 17, 0.42, 1.5, () => { explosionArc(t); if (inSector(t, P.pos)) hurtPlayer(28); });
    G.turretYawLock = 1.5; return true;
  }
  function explosionArc(t) { for (let i = 0; i < 7; i++) { const a = t.yaw + (i / 6 - 0.5) * t.half * 2, d = t.range * (0.6 + Math.random() * 0.35); puff(V3(t.x + Math.sin(a) * d, groundY(t.x, t.z) + 0.5, t.z + Math.cos(a) * d), 0xffb04a, 0.4, 2.2, 0.4, V3(0, 2, 0)); } shake = Math.max(shake, 0.35); }
  function atkVolley() {
    G.busy = 3.4;
    for (let i = 0; i < 5; i++) after(i * 0.4, () => {
      if (G.over) return; const a = Math.random() * 6.28, d = i === 0 ? 0 : 1 + Math.random() * 3.2; const tx = clamp(P.pos.x + Math.cos(a) * d, -12, 12), tz = clamp(P.pos.z + Math.sin(a) * d, -16, 18);
      circleTele(tx, tz, 2.0, 1.3, () => { if (Math.hypot(P.pos.x - tx, P.pos.z - tz) < 2.0) hurtPlayer(16); });
      const from = V3(tx, 22, tz), to = V3(tx, groundY(tx, tz), tz);
      const m = new THREE.Mesh(new THREE.ConeGeometry(0.28, 1.5, 6).rotateX(Math.PI), new THREE.MeshBasicMaterial({ color: 0xe8e0d0 })); scene.add(m);
      tasks.push({ t: 1.3, fn: () => { scene.remove(m); explosion(to, 2.2); }, tick: (u) => { const k = 1 - u / 1.3; m.position.lerpVectors(from, to, k * k); } });
    });
    return true;
  }
  function atkStomp() {
    G.busy = 1.8; const o = gpos(), r = 6.2; const t = circleTele(o.x, o.z, r, 1.3, () => { for (let i = 0; i < 12; i++) puff(V3(o.x + Math.cos(i / 12 * 6.28) * r * 0.9, groundY(o.x, o.z) + 0.3, o.z + Math.sin(i / 12 * 6.28) * r * 0.9), 0xd8b090, 0.3, 1.6, 0.6, V3(0, 1, 0)); shake = 0.6; if (Math.hypot(P.pos.x - o.x, P.pos.z - o.z) < r) hurtPlayer(25); });
    return true;
  }
  // ---------- 脚の接地 ----------
  const feet = garm.legs.map(L => ({ L, w: V3(), stepping: false, t: 0, from: V3(), to: V3() }));
  function initFeet() { garm.group.updateMatrixWorld(true); feet.forEach(f => { const w = garm.group.localToWorld(f.L.rest.clone()); w.y = groundY(w.x, w.z); f.w.copy(w); }); }
  initFeet();
  function updateLegs(dt, moving, dir) {
    garm.group.updateMatrixWorld(true);
    feet.forEach((f, i) => {
      const L = f.L; const rest = garm.group.localToWorld(L.rest.clone()); rest.y = groundY(rest.x, rest.z);
      if (f.stepping) {
        f.t += dt / 0.38; const u = Math.min(f.t, 1); f.w.lerpVectors(f.from, f.to, u); f.w.y = lerp(f.from.y, f.to.y, u) + Math.sin(u * Math.PI) * 0.75;
        if (u >= 1) { f.stepping = false; puff(f.w, 0xc8a080, 0.2, 0.9, 0.5, V3(0, 0.6, 0)); shake = Math.max(shake, 0.04); }
      } else if (moving && !L.dead) {
        const pair = feet[3 - i]; // 対角 (FL<->BR, FR<->BL)
        if (f.w.distanceTo(rest) > 1.5 && !pair.stepping) { f.stepping = true; f.t = 0; f.from.copy(f.w); f.to.copy(rest).addScaledVector(dir, 1.0); f.to.y = groundY(f.to.x, f.to.z); }
      }
      L.foot_t.copy(garm.group.worldToLocal(f.w.clone())); garm.solveLeg(L);
    });
  }

  // ---------- 攻撃の予定(先読みタイムライン) ----------
  const ATK = { shell: atkShell, sweep: atkSweep, volley: atkVolley, stomp: atkStomp };
  function randKind(prev) {
    const bag = ['sweep', 'volley', 'stomp', 'stomp'];
    if (!G.dead.turret) bag.push('shell', 'shell', 'shell');
    const b = bag.filter(k => k !== prev); return b[Math.random() * b.length | 0];
  }
  const gapFor = (kind) => KINDS[kind].busy + TUNE.gapMin + Math.random() * TUNE.gapRand;   // 前の攻撃開始から、この攻撃開始までの時間は「前の種類」で決まる
  function pushQueue() { const prev = G.queue.length ? G.queue[G.queue.length - 1].kind : G.lastKind; const k = randKind(prev); G.queue.push({ kind: k, gap: prev ? gapFor(prev) : 0 }); }
  G.lastKind = null; G.nextIn = 2.6;
  for (let i = 0; i < 4; i++) pushQueue();
  // 砲塔破壊: 予定の榴弾を別の攻撃に差し替え
  function dropShells() { G.queue.forEach((q, i) => { if (q.kind === 'shell') { q.kind = randKind(i ? G.queue[i - 1].kind : G.lastKind); if (G.queue[i + 1]) G.queue[i + 1].gap = gapFor(q.kind); } }); }
  function startKind(k) {
    ATK[k](); G.lastKind = k; const K = KINDS[k];
    if (K.opens) after(K.openAt, () => { G.shutterT = K.openFor; });
  }
  // 各予定の「開始まで」秒数
  function etas() { let t = G.nextIn; return G.queue.map((q, i) => { if (i) t += q.gap; return { ...q, eta: t }; }); }

  // ---------- 入力 ----------
  let swipe = null;
  function dodge(sx, sy, world) {
    let dx = sx, dz = sy;
    if (!world) { const c = Math.cos(camYaw), sn = Math.sin(camYaw); dx = sx * c + sy * sn; dz = -sx * sn + sy * c; }
    if (G.over || P.cd > 0 || P.dodgeT > 0) return;
    const l = Math.hypot(dx, dz); if (l < 1e-3) return; dx /= l; dz /= l;
    P.dodgeFrom.copy(P.pos); P.dodgeTo.set(clamp(P.pos.x + dx * 5.2, -11, 11), 0, clamp(P.pos.z + dz * 5.2, -15, 17));
    P.dodgeT = 0.3; P.iframes = 0.36; P.dodgeDir = V3(dx, 0, dz);
    // 連続回避 → クールダウン。ゲージは消費しない
    P.chain++; P.chainT = 1.5;
    if (P.chain >= TUNE.dodgeChainMax) { P.cd = P.cdMax = TUNE.dodgeChainCd; P.chain = 0; P.cdLong = true; } else { P.cd = P.cdMax = TUNE.dodgeCd; P.cdLong = false; }
    for (let i = 0; i < 5; i++) puff(P.pos.clone().add(V3(0, 0.2, 0)), 0xc8a888, 0.2, 0.8, 0.5, V3(-dx * 1.5 + (Math.random() - 0.5), 0.8, -dz * 1.5 + (Math.random() - 0.5)));
  }
  stage.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; swipe = { x: e.clientX, y: e.clientY, t: performance.now(), id: e.pointerId }; });
  stage.addEventListener('pointermove', e => { if (!swipe || e.pointerId !== swipe.id) return; const dx = e.clientX - swipe.x, dy = e.clientY - swipe.y; if (Math.hypot(dx, dy) > 38 && performance.now() - swipe.t < 900) { dodge(dx, dy * 1.25); swipe = null; } });
  stage.addEventListener('pointerup', () => swipe = null); stage.addEventListener('pointercancel', () => swipe = null);
  addEventListener('keydown', e => {
    const k = e.key.toLowerCase();
    if (k === 'arrowleft' || k === 'a') dodge(-1, 0); else if (k === 'arrowright' || k === 'd') dodge(1, 0); else if (k === 'arrowup' || k === 'w') dodge(0, -1); else if (k === 'arrowdown' || k === 's') dodge(0, 1);
    else if (k >= '1' && k <= '6') selectPart(PARTS[+k - 1].id); else if (k === 'z') setGun('mg'); else if (k === 'x') setGun('ar'); else if (k === 'c') setGun('sr'); else if (k === ' ') actionBtn();
  });

  // ---------- 集中(フォーカス) / 射撃 ----------
  let ts = 1;   // 時間スケール(集中中 ~0.15)
  function actionBtn() { if (G.over) return; if (P.focus) confirmFocus(); else if (P.atb >= 1 && !P.fire) openFocus(); }
  function openFocus() { P.focus = { t: 0 }; ui.classList.add('focus'); }
  function confirmFocus() {
    if (!P.focus) return; P.focus = null; ui.classList.remove('focus');
    if (G.dead[P.target]) autoTarget();
    P.atb = 0; P.fire = { gun: P.gun, part: P.target, t: 0, shots: 0 };
    player.setWeapon(GUNS[P.gun].model); P.weapon = GUNS[P.gun].model; P.charge = 0;
  }
  function endFire() { P.fire = null; laser.visible = false; }
  function updateFire(dt, tp) {
    const f = P.fire, g = GUNS[f.gun]; if (!f) return;
    if (G.dead[f.part]) { endFire(); return; }
    if (P.dodgeT > 0) { laser.visible = false; return; }   // 回避中は射撃が止まる
    f.t += dt;
    const ftp = garm.partWorld(f.part, V3());
    if (f.gun === 'sr') {
      const m = muzzleW(); seg(laser, m, ftp); laser.visible = true; laser.material.opacity = 0.3 + 0.6 * Math.min(f.t / g.dur, 1);
      if (f.t >= g.dur) { fireSR(ftp, f.part); endFire(); }
    } else {
      const want = Math.min(Math.floor(f.t * g.rate) + 1, Math.floor(g.dur * g.rate));
      while (f.shots < want) { f.shots++; fireMG(ftp, f.part, f.gun); }
      if (f.t >= g.dur) endFire();
    }
  }

  // ---------- 予想ダメージ ----------
  function predict(gunId, partId) {
    const g = GUNS[gunId]; const p = PARTS.find(x => x.id === partId);
    const base = gunId === 'sr' ? g.dmg : Math.floor(g.dur * g.rate) * g.dmg;
    const r = calcHit(partId, gunId, base);
    return { g, p, r, base, exposed: isExposed(partId) };
  }
  function predictText() {
    if (G.dead[P.target]) return '';
    const { g, p, r } = predict(P.gun, P.target);
    const tagTxt = r.tag === 'exposed' ? '<em class="ex">露出 特効</em>' : r.tag === 'break' ? '<em class="br">装甲を剥がす</em>' : (P.target === 'core' ? '<em class="ar">シャッター閉 (ほぼ無効)</em>' : '<em class="ar">装甲あり</em>');
    const arm = G.armorMax[P.target] > 0 ? `装甲 ${Math.round(G.armor[P.target])}→${Math.round(r.armor)}　` : '';
    return `<b>${g.label} → ${p.label}</b> ${tagTxt}<br>${arm}HP ${Math.round(G.hp[P.target])}→${Math.round(r.hp)}<span class="nt">${g.note}</span>`;
  }

  // ---------- HUD ----------
  const ui = document.createElement('div'); ui.id = 'ui';
  ui.innerHTML = `
  <style>
  #ui{position:absolute;inset:0;pointer-events:none;color:#fff;font-weight:700}
  #ui button{pointer-events:auto;font:inherit;color:#fff;border:1px solid rgba(255,255,255,.35);background:rgba(30,22,28,.66);border-radius:8px;backdrop-filter:blur(2px);touch-action:manipulation}
  #ptop{position:absolute;left:10px;right:10px;top:max(10px,env(safe-area-inset-top));display:flex;gap:8px;align-items:center;font-size:11px;text-shadow:0 1px 2px #000}
  .bar{flex:1;height:8px;border-radius:4px;background:rgba(0,0,0,.5);overflow:hidden;border:1px solid rgba(255,255,255,.25)}
  .bar i{display:block;height:100%;width:100%;background:linear-gradient(#9fe870,#4fb34a)}
  #gbar i{background:linear-gradient(#ff9a50,#e0501a)}
  /* タイムライン */
  #tl{position:absolute;left:8px;right:8px;top:calc(max(10px,env(safe-area-inset-top)) + 20px);display:flex;gap:5px}
  .ck{flex:1;min-width:0;height:44px;border-radius:8px;background:rgba(24,16,22,.72);border:1px solid rgba(255,255,255,.28);padding:3px 6px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:center;position:relative;overflow:hidden;font-size:11px;line-height:1.15}
  .ck:first-child{flex:1.5;border-color:#ff7a4a;background:rgba(70,22,16,.78)}
  .ck .n{white-space:nowrap}.ck .n u{display:inline-block;text-decoration:none;width:15px;height:15px;line-height:15px;text-align:center;border-radius:4px;background:#e0501a;margin-right:3px;font-size:10px}
  .ck .t{font-size:15px;font-variant-numeric:tabular-nums}
  .ck:first-child .t{font-size:17px}
  .ck .o{position:absolute;right:3px;top:3px;font-size:9px;background:#ffb02a;color:#2a1400;border-radius:3px;padding:0 3px}
  .ck.soon{animation:soon .35s infinite alternate}
  @keyframes soon{to{background:rgba(160,40,20,.9)}}
  #coreinfo{position:absolute;left:8px;right:8px;top:calc(max(10px,env(safe-area-inset-top)) + 68px);text-align:center;font-size:11px;text-shadow:0 1px 3px #000}
  #coreinfo.open{color:#ffd24a;animation:soon2 .3s infinite alternate}
  @keyframes soon2{to{opacity:.55}}
  /* 部位ボタン */
  #parts{position:absolute;left:6px;right:6px;bottom:max(10px,env(safe-area-inset-bottom));display:grid;grid-template-columns:repeat(6,1fr);gap:4px}
  #parts button{padding:4px 0 3px;font-size:11px;line-height:1.1;position:relative;overflow:hidden;min-height:54px}
  #parts button.sel{border-color:#ffd24a;background:rgba(120,80,10,.78);box-shadow:0 0 0 1px #ffd24a inset}
  #parts button.dead{opacity:.35;text-decoration:line-through}
  #parts button b{display:block;height:4px;margin:3px 5px 0;background:#2a2024;border-radius:2px;overflow:hidden}
  #parts button b i{display:block;height:100%;background:#ff7a2a}
  #parts button b.a i{background:#5ab0ff}
  #parts button s{display:block;text-decoration:none;font-size:9px;height:11px;margin-top:2px;color:#9cc8ff}
  #parts button s.ex{color:#ffb02a}
  #parts button.exp{animation:soon2 .3s infinite alternate;border-color:#ffb02a}
  #guns{position:absolute;left:6px;right:6px;bottom:calc(max(10px,env(safe-area-inset-bottom)) + 60px);display:grid;grid-template-columns:repeat(3,1fr);gap:4px}
  #guns button{padding:5px 0;font-size:12px;min-height:40px}
  #guns button small{display:block;font-size:9px;font-weight:400;opacity:.8}
  #guns button.sel{border-color:#ffd24a;background:rgba(120,80,10,.78)}
  /* ATB */
  #act{position:absolute;left:6px;right:6px;bottom:calc(max(10px,env(safe-area-inset-bottom)) + 106px);display:flex;gap:6px;align-items:stretch;height:48px}
  #dg{width:44px;display:flex;flex-direction:column;justify-content:center;align-items:center;font-size:9px;gap:3px;text-shadow:0 1px 2px #000}
  #dg div{display:flex;gap:3px}#dg i{width:9px;height:9px;border-radius:50%;background:#7ad0ff;border:1px solid #fff4}
  #dg i.off{background:#2a2a30}#dg.cdl i{background:#ff5030}
  #atb{flex:1;position:relative;border-radius:8px;background:rgba(0,0,0,.55);border:1px solid rgba(255,255,255,.3);overflow:hidden}
  #atb i{position:absolute;left:0;top:0;bottom:0;width:0;background:linear-gradient(90deg,#2a7ad0,#5ad0ff)}
  #atb span{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:12px;text-shadow:0 1px 2px #000;letter-spacing:.1em}
  #atb.full i{background:linear-gradient(90deg,#ffb02a,#fff08a)}
  #abtn{width:112px;font-size:17px !important;letter-spacing:.1em;border-radius:10px !important;opacity:.45}
  #abtn.ready{opacity:1;background:rgba(200,120,10,.9) !important;border-color:#fff2a0 !important;animation:glow .6s infinite alternate}
  @keyframes glow{from{box-shadow:0 0 4px #ffb02a}to{box-shadow:0 0 16px 4px #ffd24a}}
  #abtn.conf{opacity:1;background:rgba(30,110,200,.92) !important;border-color:#bfe4ff !important;animation:none;position:relative;overflow:hidden}
  #abtn i{position:absolute;left:0;bottom:0;height:4px;background:#fff;width:0}
  /* 予想ダメージ */
  #pred{position:absolute;left:6px;right:6px;bottom:calc(max(10px,env(safe-area-inset-bottom)) + 160px);display:none;padding:6px 10px;border-radius:8px;background:rgba(10,20,40,.85);border:1px solid #6ab0ff;font-size:12px;line-height:1.35}
  #pred em{font-style:normal;padding:0 5px;border-radius:3px;margin-left:4px;font-size:11px}
  #pred em.ex{background:#ffb02a;color:#2a1400}#pred em.br{background:#5ab0ff;color:#001428}#pred em.ar{background:#6a6a78}
  #pred .nt{float:right;font-weight:400;font-size:10px;opacity:.8}
  #ui.focus #pred{display:block}
  #fov{position:absolute;inset:0;opacity:0;transition:opacity .2s;background:radial-gradient(transparent 40%,rgba(30,90,200,.45));box-shadow:inset 0 0 0 3px rgba(120,190,255,.5)}
  #ui.focus #fov{opacity:1}
  #ui.focus #parts button,#ui.focus #guns button{box-shadow:0 0 0 1px #6ab0ff inset}
  #ui.focus #parts button.sel,#ui.focus #guns button.sel{box-shadow:0 0 0 2px #ffd24a inset}
  .pop{position:absolute;font-size:15px;font-weight:800;text-shadow:0 1px 3px #000,0 0 6px #000;animation:pop .9s forwards;white-space:nowrap;transform:translate(-50%,-50%)}
  .pop.a{color:#9ad0ff}.pop.h{color:#ffb050}.pop.x{color:#ffe040;font-size:22px}.pop.b{color:#fff;font-size:18px;background:#2a7ad0;border-radius:4px;padding:0 5px}
  @keyframes pop{from{margin-top:0;opacity:1}to{margin-top:-40px;opacity:0}}
  #ret{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border:2px solid #ffd24a;border-radius:50%;box-shadow:0 0 6px #000;transition:none}
  #ret{border-width:2px;opacity:.85;border-style:dashed}
  #hurt{position:absolute;inset:0;background:radial-gradient(transparent 45%,rgba(255,40,20,.8));opacity:0;transition:opacity .25s}
  #endbox{position:absolute;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;gap:14px;background:rgba(10,6,8,.55);pointer-events:auto}
  #end{font-size:30px;text-shadow:0 2px 6px #000}
  #endbox button{padding:10px 24px;font-size:16px}
  #hint{position:absolute;left:14px;right:14px;top:calc(max(10px,env(safe-area-inset-top)) + 88px);text-align:center;font-size:11px;opacity:.9;text-shadow:0 1px 3px #000;transition:opacity 1s}
  </style>
  <div id="fov"></div><div id="hurt"></div>
  <div id="ptop"><span>自機</span><div class="bar" id="pbar"><i></i></div><span>ガルム</span><div class="bar" id="gbar"><i></i></div></div>
  <div id="tl"></div><div id="coreinfo"></div>
  <div id="ret"></div>
  <div id="hint">スワイプで回避 / ゲージが満タンで「行動」→集中(時間減速)→銃と部位を選ぶ</div>
  <div id="pred"></div>
  <div id="act"><div id="dg"><span>回避</span><div><i></i><i></i><i></i></div></div><div id="atb"><i></i><span>ATB</span></div><button id="abtn">行動<i></i></button></div>
  <div id="guns"></div>
  <div id="parts"></div>
  <div id="endbox"><div id="end"></div><button id="again">もう一度</button></div>`;
  stage.querySelector('#hud').appendChild(ui);
  const partsEl = $('parts'), gunsEl = $('guns'), tlEl = $('tl');
  PARTS.forEach(p => { const b = document.createElement('button'); b.dataset.id = p.id; b.innerHTML = `${p.label}<b class="a"><i></i></b><b><i></i></b><s></s>`; b.addEventListener('click', () => selectPart(p.id)); partsEl.appendChild(b); });
  Object.entries(GUNS).forEach(([id, g]) => { const b = document.createElement('button'); b.dataset.id = id; b.innerHTML = `${g.label}<small>${g.note}</small>`; b.addEventListener('click', () => setGun(id)); gunsEl.appendChild(b); });
  $('abtn').addEventListener('click', actionBtn); $('again').onclick = () => location.reload();
  function selectPart(id) { if (G.dead[id]) return; P.target = id; updateHud(); }
  function setGun(id) { P.gun = id; updateHud(); }
  const cache = {};
  const setHtml = (el, h) => { if (cache[el.id || el.dataset.k] !== h) { cache[el.id || el.dataset.k] = h; el.innerHTML = h; } };
  function updateHud() {
    partsEl.querySelectorAll('button').forEach(b => {
      const id = b.dataset.id, bs = b.querySelectorAll('b i'), tag = b.querySelector('s');
      b.classList.toggle('sel', id === P.target); b.classList.toggle('dead', G.dead[id]);
      bs[0].style.width = (G.armorMax[id] ? 100 * G.armor[id] / G.armorMax[id] : 0) + '%'; bs[1].style.width = (100 * G.hp[id] / G.max[id]) + '%';
      const ex = !G.dead[id] && isExposed(id); b.classList.toggle('exp', ex && id === 'core');
      tag.className = ex ? 'ex' : ''; tag.textContent = G.dead[id] ? '' : id === 'core' ? (ex ? '露出!' : 'シャッター') : (ex ? '露出' : '装甲');
    });
    gunsEl.querySelectorAll('button').forEach(b => b.classList.toggle('sel', b.dataset.id === P.gun));
    $('pbar').firstChild.style.width = (100 * P.hp / TUNE.playerHp) + '%';
    const tot = PARTS.reduce((a, p) => a + G.hp[p.id], 0), mx = PARTS.reduce((a, p) => a + G.max[p.id], 0); $('gbar').firstChild.style.width = (100 * tot / mx) + '%';
    // タイムライン
    const E = etas().slice(0, 3);
    tlEl.innerHTML = E.map((q, i) => { const K = KINDS[q.kind]; return `<div class="ck${i === 0 && q.eta < 1.2 ? ' soon' : ''}"><div class="n"><u>${K.name[0]}</u>${K.name}</div><div class="t">${Math.max(0, q.eta).toFixed(1)}s</div>${K.opens ? '<span class="o">コア開</span>' : ''}</div>`; }).join('');
    // コア情報
    const ci = $('coreinfo');
    if (G.open > 0.75) { ci.className = 'open'; ci.textContent = `コア露出中! スナイパーで撃て (残り${Math.max(0, G.shutterT).toFixed(1)}s)`; }
    else { ci.className = ''; const nx = etas().find(q => KINDS[q.kind].opens); ci.textContent = nx ? `コア: シャッター閉 / 次の開口まで 約${Math.max(0, nx.eta + KINDS[nx.kind].openAt).toFixed(1)}s` : 'コア: シャッター閉'; }
    // ATB
    const atb = $('atb'), ab = $('abtn'); atb.firstChild.style.width = (100 * P.atb) + '%'; atb.classList.toggle('full', P.atb >= 1);
    atb.lastChild.textContent = P.fire ? (P.fire.gun === 'sr' ? '照準中…' : '射撃中…') : P.atb >= 1 ? '満タン' : 'ATB 充填中';
    if (P.focus) { ab.className = 'conf'; ab.firstChild.textContent = '確定'; ab.lastChild.style.width = (100 * (1 - P.focus.t / TUNE.focusTime)) + '%'; }
    else { ab.className = P.atb >= 1 && !P.fire ? 'ready' : ''; ab.firstChild.textContent = '行動'; ab.lastChild.style.width = '0'; }
    const dg = $('dg'); dg.classList.toggle('cdl', !!P.cdLong && P.cd > 0);
    const pips = dg.querySelectorAll('i'); const left = P.cd > 0 ? 0 : TUNE.dodgeChainMax - P.chain;
    pips.forEach((p, i) => p.classList.toggle('off', P.cd > 0 ? true : i >= left));
    if (P.focus) $('pred').innerHTML = predictText();
  }
  updateHud();
  const ret = $('ret'), tmpV = V3();
  function updateReticle() {
    const w = garm.partWorld(P.target, tmpV).clone().project(cam); const r = stage.getBoundingClientRect();
    ret.style.left = ((w.x * 0.5 + 0.5) * r.width) + 'px'; ret.style.top = ((-w.y * 0.5 + 0.5) * r.height) + 'px'; ret.style.display = G.dead[P.target] ? 'none' : 'block';
  }
  // ダメージ表示(連射は集約)
  const popAcc = {}; let popT = 0;
  function popup(id, r) {
    const a = popAcc[id] || (popAcc[id] = { a: 0, h: 0, x: false, b: false }); a.a += r.aDmg; a.h += r.hDmg; if (r.tag === 'exposed' && r.hDmg >= 50) a.x = true; if (r.tag === 'break') a.b = true;
  }
  function flushPops() {
    const r0 = stage.getBoundingClientRect();
    for (const id in popAcc) {
      const a = popAcc[id]; delete popAcc[id];
      const w = garm.partWorld(id, V3()).project(cam); const x = (w.x * 0.5 + 0.5) * r0.width, y = (-w.y * 0.5 + 0.5) * r0.height;
      const mk = (cls, txt, dy = 0) => { const d = document.createElement('div'); d.className = 'pop ' + cls; d.textContent = txt; d.style.left = x + 'px'; d.style.top = (y + dy) + 'px'; ui.appendChild(d); setTimeout(() => d.remove(), 950); };
      if (a.b) mk('b', '装甲破壊!', -22);
      if (a.a >= 1) mk('a', `装甲 -${Math.round(a.a)}`, 0);
      if (a.h >= 1) mk(a.x ? 'x' : 'h', (a.x ? '特効 ' : '') + `-${Math.round(a.h)}`, 20);
    }
  }
  setGun('mg');
  setTimeout(() => { const h = $('hint'); if (h) h.style.opacity = 0; }, 9000);

  // ---------- 更新 ----------
  const _d = V3();
  function update(rdt) {
    rdt = Math.min(rdt, 0.05);
    // 集中: 時間を ~15% に減速。実時間で focusTime 経つと自動確定
    if (P.focus && !G.over) { P.focus.t += rdt; if (P.focus.t >= TUNE.focusTime) confirmFocus(); }
    if (G.over && P.focus) { P.focus = null; ui.classList.remove('focus'); }
    const tgtTs = P.focus ? TUNE.focusScale : 1; ts += (tgtTs - ts) * Math.min(1, rdt * (P.focus ? 14 : 5)); if (Math.abs(ts - tgtTs) < 0.005) ts = tgtTs;
    const dt = rdt * ts;   // 以降の dt は「ゲーム内時間」
    time += dt; G.ts = ts; G.__t = time;
    // タスク
    for (let i = tasks.length - 1; i >= 0; i--) { const k = tasks[i]; k.t -= dt; if (k.tick) k.tick(Math.max(k.t, 0)); if (k.t <= 0) { tasks.splice(i, 1); if (!G.over || !k.noOver) k.fn(); } }
    // 予兆
    for (let i = teles.length - 1; i >= 0; i--) {
      const t = teles[i]; t.t += dt; const u = Math.min(t.t / t.warn, 1);
      if (t.kind === 'circle') t.fill.scale.set(u, 1, u); else t.fill.scale.set(u, 1, u);
      const pulse = 0.6 + 0.4 * Math.sin(time * 18 * (0.5 + u)); t.g.children.forEach((c, j) => { if (j === 1) c.material.opacity = 0.55 + 0.4 * pulse * u; });
      if (!t.done && t.t >= t.warn) { t.done = true; t.onHit(); t.g.children.forEach(c => { c.material.color.setHex(0xffb070); c.material.opacity = Math.min(c.material.opacity, 0.45); }); }
      if (t.t >= t.warn + 0.18) { disposeTele(t); teles.splice(i, 1); }
    }
    // プレイヤー
    P.cd = Math.max(0, P.cd - dt); P.iframes = Math.max(0, P.iframes - dt);
    if (P.chainT > 0) { P.chainT -= dt; if (P.chainT <= 0) P.chain = 0; }
    if (!P.fire && !P.focus && !G.over) P.atb = Math.min(1, P.atb + dt / TUNE.atbTime);
    if (P.dodgeT > 0) { P.dodgeT -= dt; const u = 1 - Math.max(P.dodgeT, 0) / 0.3; P.pos.lerpVectors(P.dodgeFrom, P.dodgeTo, 1 - (1 - u) * (1 - u)); P.lean = Math.min(P.lean + dt * 8, 1); } else P.lean = Math.max(P.lean - dt * 5, 0);
    P.pos.y = groundY(P.pos.x, P.pos.z);
    // 照準・射撃
    const tp = garm.partWorld(P.target, V3());
    if (!G.over) {
      const want = Math.atan2(tp.x - P.pos.x, tp.z - P.pos.z); let da = want - P.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); P.yaw += da * Math.min(1, dt * 10 + rdt * 6);
      if (P.fire) updateFire(dt, tp); else laser.visible = false;
    } else laser.visible = false;
    bullets.forEach(b => { if (!b.on) return; const d = b.to.clone().sub(b.m.position), l = d.length(), s = b.speed * dt; if (l <= s) { b.on = false; b.m.visible = false; spark(b.to); damagePart(b.part, b.dmg, b.gun); } else b.m.position.addScaledVector(d, s / l); });
    if (beamT > 0) { beamT -= dt; beam.material.opacity = beamT / 0.14; if (beamT <= 0) beam.visible = false; }
    // プレイヤーモデル
    player.root.position.copy(P.pos); player.root.rotation.y = P.yaw;
    player.holder.rotation.x = P.lean * 0.45; player.holder.position.y = -P.lean * 0.5; player.root.scale.y = 1 - P.lean * 0.12;
    // ガルム
    G.shutterT = Math.max(0, G.shutterT - dt);
    G.open = lerp(G.open, G.shutterT > 0 ? 1 : 0, Math.min(1, dt * 6));
    garm.slats.forEach((s, i) => { s.rotation.x = -0.95 + G.open * 0.75; });
    if (!G.over) {
      const gp = gpos(); _d.set(P.pos.x - gp.x, 0, P.pos.z - gp.z); const dist = _d.length(); _d.normalize();
      const targetYaw = Math.atan2(_d.x, _d.z); let dy = targetYaw - G.yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); G.yaw += dy * Math.min(1, dt * (G.busy > 0 ? 0.4 : 1.2));
      garm.group.rotation.y = G.yaw;
      const legsDead = garm.legs.filter(l => l.dead).length;
      let speed = 0; const dir = V3(_d.x, 0, _d.z);
      if (G.busy <= 0) { if (dist > 12.5) speed = 1.7; else if (dist < 7.5) { speed = -1.4; } }
      speed *= Math.max(0.25, 1 - legsDead * 0.3);
      if (speed !== 0) { gp.x += _d.x * speed * dt; gp.z += _d.z * speed * dt; gp.x = clamp(gp.x, -12, 12); gp.z = clamp(gp.z, -26, 6); }
      gp.y = groundY(gp.x, gp.z) - legsDead * 0.22;
      updateLegs(dt, speed !== 0, dir.multiplyScalar(Math.sign(speed || 1)));
      // 砲塔の向き(ガルム前方基準の相対ヨー)
      if (!G.dead.turret) { const rel = Math.atan2(P.pos.x - gp.x, P.pos.z - gp.z) - G.yaw; let r = Math.atan2(Math.sin(rel), Math.cos(rel)); let cur = garm.turret.rotation.y; let dd = r - cur; dd = Math.atan2(Math.sin(dd), Math.cos(dd)); garm.turret.rotation.y = cur + dd * Math.min(1, dt * (G.busy > 0 ? 3 : 1.5)); }
      // 攻撃スケジューラ
      G.busy = Math.max(0, G.busy - dt); G.nextIn -= dt;
      if (G.nextIn <= 0) { const q = G.queue.shift(); pushQueue(); startKind(q.kind); G.nextIn = G.queue[0].gap; }
    }
    // 脚破壊: 煙・火花・赤熱
    garm.legs.forEach(L => { if (!L.dead) return; L.fxT = (L.fxT || 0) - dt; const w = garm.group.localToWorld(L.kneeW.clone()); const heat = 0.45 + 0.35 * Math.sin(time * 9 + L.hip.x);
      for (const m of garm.partMats[L.name]) { m.emissive = m.emissive || new THREE.Color(); m.emissive.setRGB(1, 0.2, 0.05).multiplyScalar(heat); }
      if (L.fxT <= 0) { L.fxT = 0.14; puff(w.clone().add(V3(0, 0.3, 0)), 0x3a3032, 0.3, 1.1, 1.3, V3((Math.random() - 0.5) * 0.6, 1.6, (Math.random() - 0.5) * 0.6), 0.2, 0.7); if (Math.random() < 0.4) spark(w, 0xffa040); } });
    garm.update(time, dt);
    // FX
    fx.forEach(f => { if (f.life <= 0) return; f.life -= dt; const u = 1 - f.life / f.max; if (f.life <= 0) { f.m.visible = false; return; } f.v.y += f.g * dt; f.m.position.addScaledVector(f.v, dt); f.m.scale.setScalar(lerp(f.s0, f.s1, Math.sqrt(u))); f.m.material.opacity = (f.op || 1) * (1 - u * u); });
    // カメラ(自機とガルムの間に追従 + 揺れ)
    const tgt = V3(lerp(P.pos.x, gpos().x, 0.3) * 0.5, 0, lerp(P.pos.z, gpos().z, 0.5) + 1.0);
    camTarget.lerp(tgt, Math.min(1, rdt * 2)); shake = Math.max(0, shake - rdt * 1.6);
    popT += rdt; if (popT > 0.3) { popT = 0; flushPops(); }
    camTarget.x += (Math.random() - 0.5) * shake * 0.6; camTarget.z += (Math.random() - 0.5) * shake * 0.6;
    updateReticle(); updateHud();
  }
  return { update, G, P, PARTS, GUNS, TUNE, KINDS, dodge, selectPart, setGun, actionBtn, etas, predict, calcHit, teles, atk: { shell: atkShell, sweep: atkSweep, volley: atkVolley, stomp: atkStomp } };
}
