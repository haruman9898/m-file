// ATB2: 半リアルタイム(ATB)ゲージ制 + コマンド式射撃(銃/部位/狙い方/溜め) + 部位ごとの巨人ゲージ
// 時間モデル: 自機ゲージが満タンで実行中でない間だけ「完全停止」(dt=0)。巨人ゲージは停止の引き金にならない。
import * as THREE from 'three';
import { terrainH, mulberry } from './world.js';

const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const Q = new URLSearchParams(location.search);
const TUNE = {
  unitHp: 50, moveBase: 0.7, movePerU: 0.2, moveMax: 12, moveSpeed: 9, swapWait: 3.0, autoSwapWait: 4.0, interruptWait: 0.5,
  startWait: 1.0, shutterOpenFor: 3.5, closedLeak: 0.08, regressMul: 1.0,
  turretPeriod: 18.0, legPeriod: 55.0, corePeriod: 20.0, giantSpeed: 2.0,
  dmgShell: 32, dmgStomp: 34, dmgSweep: 36, dmgMissile: 14,
};
for (const [k, v] of Q) if (k.startsWith('t_') && k.slice(2) in TUNE) TUNE[k.slice(2)] = +v;
const rnd = Q.has('seed') ? mulberry(+Q.get('seed')) : Math.random;

// 巨人の部位: speed=ゲージが満タンになる秒数の逆数。隣接は掃射の巻き込み先
const PARTS = [
  { id: 'turret', label: '砲塔', atk: '榴弾', hp: 130, armor: 140, period: () => TUNE.turretPeriod, g0: 0.15, adj: ['core'] },
  { id: 'core', label: 'コア', atk: '斉射/薙払', hp: 560, armor: 0, period: () => TUNE.corePeriod, g0: 0.3, adj: ['turret', 'legFL', 'legFR'] },
  { id: 'legFL', label: '前左脚', atk: '踏みつけ', hp: 100, armor: 110, period: () => TUNE.legPeriod, g0: 0.3, adj: ['legFR', 'legBL'] },
  { id: 'legFR', label: '前右脚', atk: '踏みつけ', hp: 100, armor: 110, period: () => TUNE.legPeriod, g0: 0.4, adj: ['legFL', 'legBR'] },
  { id: 'legBL', label: '後左脚', atk: '踏みつけ', hp: 100, armor: 110, period: () => TUNE.legPeriod, g0: 0.5, adj: ['legFL', 'legBR'] },
  { id: 'legBR', label: '後右脚', atk: '踏みつけ', hp: 100, armor: 110, period: () => TUNE.legPeriod, g0: 0.2, adj: ['legFR', 'legBL'] },
];
// 銃: wait=撃った後の次ゲージまでの秒数(速い/遅い), shots=手数, rate=連射/秒, dmg=1発, aM=装甲倍率, leak=装甲越しにHPへ, eM=露出時HP倍率
// acc=[通常,継ぎ目,掃射] の基礎命中, regress=命中1発あたり部位ゲージを戻す量
const GUNS = {
  mg: { label: '機関銃', model: 'mg', wait: 1.0, shots: 10, rate: 14, dmg: 3, aM: 2.0, leak: 0, eM: 1.0, acc: [0.62, 0.28, 0.40], regress: 0.014, note: '速い・手数多・装甲削り' },
  ar: { label: 'アサルト', model: 'mg', wait: 1.7, shots: 5, rate: 7, dmg: 9, aM: 1.3, leak: 0.1, eM: 1.2, acc: [0.74, 0.36, 0.46], regress: 0.04, note: '中間' },
  sr: { label: 'スナイパー', model: 'sr', wait: 3.4, shots: 1, rate: 1, dmg: 70, aM: 0.5, leak: 0.1, eM: 3.0, coreEM: 2.5, acc: [0.70, 0.60, 0.40], regress: 0.30, note: '遅い・1発・継ぎ目に強い' },
};
const AIMS = {
  normal: { label: '通常', note: '命中高め' },
  seam: { label: '継ぎ目狙い', note: '命中低・装甲外し大', armorMul: 2.5, hpMul: 0.5 },
  sweep: { label: '掃射', note: '命中低・複数部位', split: 0.65 },
};
const CHARGES = [0, 1.5, 3.0];
// 巨人の攻撃(予兆つき)
const KINDS = {
  shell: { name: '榴弾', warn: 2.4 }, stomp: { name: '踏みつけ', warn: 2.4 },
  volley: { name: 'ミサイル斉射', warn: 2.0, opens: true }, sweep: { name: '薙ぎ払い', warn: 2.8, opens: true },
};

export function createGame({ scene, cam, camTarget, camYaw = 0, garm, player, stage, garmStart, playerStart }) {
  const G = { hp: {}, max: {}, armor: {}, armorMax: {}, dead: {}, pg: {}, casting: {}, pos: garmStart.clone(), yaw: 0, shutterT: 0, open: 0, over: false, win: false, coreNext: 'volley', tgtPos: V3() };
  PARTS.forEach(p => { G.hp[p.id] = p.hp; G.max[p.id] = p.hp; G.armor[p.id] = p.armor; G.armorMax[p.id] = p.armor; G.dead[p.id] = false; G.pg[p.id] = p.g0; G.casting[p.id] = 0; });
  const units = [{ name: 'A機', hp: TUNE.unitHp }, { name: 'B機', hp: TUNE.unitHp }, { name: 'C機', hp: TUNE.unitHp }];
  const P = { pos: playerStart.clone(), yaw: Math.PI, lean: 0, cur: 0, t: 0, wait: TUNE.startWait, ready: false, exec: null, sel: { gun: 'mg', part: 'legFL', aim: 'normal', charge: 0 }, mode: 'none', ghost: null, moves: 0, shots: 0, swaps: 0, ints: 0 };
  const unit = () => units[P.cur];
  const log = []; const L = (ev, o = {}) => { log.push({ t: +time.toFixed(2), ev, ...o }); };
  const groundY = (x, z) => terrainH(x, z);
  let shake = 0, time = 0, gameTime = 0, halted = false, haltedFor = 0;
  const $ = (id) => document.getElementById(id);

  // ---------- FX ----------
  const fxGeo = new THREE.IcosahedronGeometry(1, 0);
  const fx = [];
  for (let i = 0; i < 80; i++) { const m = new THREE.Mesh(fxGeo, new THREE.MeshBasicMaterial({ color: 0xffaa44, transparent: true, depthWrite: false })); m.visible = false; scene.add(m); fx.push({ m, life: 0, max: 1, v: V3(), s0: 1, s1: 1, g: 0 }); }
  function puff(pos, color, s0, s1, life, vel, g = 0, op = 1) {
    const f = fx.find(f => f.life <= 0); if (!f) return;
    f.m.position.copy(pos); f.m.material.color.setHex(color); f.m.visible = true; f.life = f.max = life; f.op = op; f.s0 = s0; f.s1 = s1; f.g = g; if (vel) f.v.copy(vel); else f.v.set(0, 0, 0);
  }
  const R = () => rnd() - 0.5;
  function explosion(pos, r = 2) {
    for (let i = 0; i < 7; i++) puff(pos.clone().add(V3(R() * r * 0.6, rnd() * 0.5, R() * r * 0.6)), i % 3 ? 0xd2621e : 0xe8a050, 0.2, r * (0.25 + rnd() * 0.25), 0.4 + rnd() * 0.25, V3(R() * 4, 2 + rnd() * 4, R() * 4), -9, 0.75);
    for (let i = 0; i < 6; i++) puff(pos.clone(), 0x4a3436, 0.3, r * 0.4, 1.2, V3(R() * 2.5, 1.5 + rnd() * 2, R() * 2.5), -0.5, 0.7);
    shake = Math.max(shake, 0.5 * Math.min(r / 2, 1.4));
  }
  const spark = (pos, c = 0xffe08a) => { for (let i = 0; i < 3; i++) puff(pos.clone(), c, 0.12, 0.02, 0.25, V3(R() * 5, rnd() * 4, R() * 5), -10); };

  // ---------- 予兆(固定範囲) ----------
  const dangerMat = (o) => new THREE.MeshBasicMaterial({ color: 0xff3418, transparent: true, opacity: o, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3, side: THREE.DoubleSide });
  const teles = [];
  function disposeTele(t) { scene.remove(t.g); t.g.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); }); if (t.m) { scene.remove(t.m); t.m.geometry.dispose(); t.m.material.dispose(); } }
  function mkTele(kind, x, z, warn, extra) {
    const g = new THREE.Group(); g.position.set(x, groundY(x, z) + 0.12, z);
    const mk = (geo, mat) => { geo.rotateX(-Math.PI / 2); const m = new THREE.Mesh(geo, mat); m.renderOrder = 5; g.add(m); return m; };
    scene.add(g); return { g, mk, kind, x, z, warn, t: 0, done: false, ...extra };
  }
  function circleTele(x, z, r, warn, owner, onHit, extra = {}) {
    const t = mkTele('circle', x, z, warn, { r, owner, onHit, ...extra });
    t.mk(new THREE.CircleGeometry(r, 40), dangerMat(0.20)); t.mk(new THREE.RingGeometry(r * 0.9, r, 40), dangerMat(0.85));
    t.fill = t.mk(new THREE.CircleGeometry(r * 0.9, 40), dangerMat(0.42)); t.mk(new THREE.RingGeometry(r * 0.08, r * 0.16, 4), dangerMat(0.9));
    teles.push(t); return t;
  }
  function sectorTele(x, z, yaw, range, half, warn, owner, onHit) {
    const t = mkTele('sector', x, z, warn, { yaw, range, half, owner, onHit });
    t.g.rotation.y = Math.atan2(-Math.cos(yaw), Math.sin(yaw));
    t.mk(new THREE.CircleGeometry(range, 32, -half, half * 2), dangerMat(0.2)); t.mk(new THREE.RingGeometry(range * 0.95, range, 32, 1, -half, half * 2), dangerMat(0.85));
    for (const sgn of [-1, 1]) { const e = new THREE.BoxGeometry(range, 0.05, 0.22); e.translate(range / 2, 0, 0); const m = new THREE.Mesh(e, dangerMat(0.85)); m.rotation.y = -sgn * half; m.renderOrder = 5; t.g.add(m); }
    t.fill = t.mk(new THREE.CircleGeometry(range * 0.95, 32, -half, half * 2), dangerMat(0.42));
    teles.push(t); return t;
  }
  const inTele = (t, p, pad = 0) => {
    if (t.kind === 'circle') return Math.hypot(p.x - t.x, p.z - t.z) < t.r + pad;
    const dx = p.x - t.x, dz = p.z - t.z, d = Math.hypot(dx, dz); if (d > t.range + pad) return false; let da = Math.atan2(dx, dz) - t.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); return Math.abs(da) < t.half + (pad ? 0.1 : 0);
  };
  function cancelCast(owner) { for (let i = teles.length - 1; i >= 0; i--) if (teles[i].owner === owner && !teles[i].done) { disposeTele(teles[i]); teles.splice(i, 1); } if (G.casting[owner]) { G.casting[owner] = 0; L('cancel', { part: owner }); } }

  // ---------- ダメージ ----------
  function hurtPlayer(n, src) {
    if (G.over) return;
    const u = unit(); u.hp = Math.max(0, u.hp - n); shake = Math.max(shake, 0.4);
    const el = $('hurt'); el.style.opacity = 0.65; setTimeout(() => el.style.opacity = 0, 160);
    L('hurt', { n, src, hp: u.hp, unit: u.name }); banner(`被弾 -${n}`, 'bad', 1.2);
    if (P.exec && P.exec.type === 'shoot' && P.exec.phase === 'charge') { // 溜め中の被弾は中断
      L('interrupt', { gun: P.exec.gun, charged: +P.exec.t.toFixed(2) }); P.ints++; P.exec = null; P.t = 0; P.wait = GUNS_WAIT_INT(); hideLaser(); banner('溜め中断!', 'bad', 1.6);
    }
    if (u.hp <= 0) destroyUnit();
  }
  const GUNS_WAIT_INT = () => Math.max(1.5, TUNE.interruptWait * (P.lastWait || 3));
  function destroyUnit() {
    const u = unit(); u.dead = true; explosion(P.pos.clone().add(V3(0, 1, 0)), 3); L('destroyed', { unit: u.name });
    const nx = units.reduce((bi, x, i) => (!x.dead && (bi < 0 || x.hp > units[bi].hp)) ? i : bi, -1);
    if (nx < 0) { finish(false); return; }
    P.cur = nx; P.exec = null; P.ready = false; P.t = 0; P.wait = TUNE.autoSwapWait; P.lastWait = P.wait; closeMenu(); hideLaser(); P.swaps++; L('autoswap', { to: units[nx].name }); banner(`${u.name} 大破! ${units[nx].name}に乗り換え`, 'bad', 2.4);
    for (let i = 0; i < 4; i++) puff(P.pos.clone().add(V3(R(), 1, R())), 0x3a3032, 0.4, 1.4, 1.3, V3(R(), 1.6, R()), 0.2, 0.7);
  }
  function finish(win) {
    if (G.over) return; G.over = true; G.win = win; L(win ? 'WIN' : 'LOSE');
    $('end').textContent = win ? 'ガルム撃破' : '全機大破'; $('endbox').style.display = 'flex'; closeMenu();
  }
  const isExposed = (id) => id === 'core' ? G.open > 0.75 : G.armor[id] <= 0;
  // 銃gunで部位idに base(=dmg*発数) 当てたときの結果。aim=継ぎ目なら装甲外し大・貫通小
  function calcHit(id, gunId, base, aim = 'normal') {
    const g = GUNS[gunId], A = AIMS[aim]; let a = G.armor[id], h = G.hp[id], tag, aDmg = 0, hDmg = 0;
    const aM = g.aM * (A.armorMul || 1), hm = A.hpMul || 1;
    if (id === 'core') {
      if (isExposed(id)) { hDmg = base * (g.coreEM || g.eM) * hm; tag = 'exposed'; } else { hDmg = base * TUNE.closedLeak; tag = 'armored'; }
    } else if (a > 0) {
      aDmg = Math.min(a, base * aM); const used = aDmg / aM; hDmg = used * g.leak * hm;
      if (aDmg >= a - 1e-6) hDmg += (base - used) * g.eM * hm;
      tag = aDmg >= a - 1e-6 ? 'break' : 'armored';
    } else { hDmg = base * g.eM * hm; tag = 'exposed'; }
    return { aDmg, hDmg, armor: Math.max(0, a - aDmg), hp: Math.max(0, h - hDmg), tag };
  }
  const popAcc = {};
  const pop = (id) => popAcc[id] || (popAcc[id] = { a: 0, h: 0, x: false, b: false, miss: 0, gr: 0, hits: 0 });
  function damagePart(id, base, gunId, aim) {
    if (G.dead[id] || G.over) return;
    const r = calcHit(id, gunId, base, aim);
    G.armor[id] = r.armor; G.hp[id] = r.hp; garm.flashPart(id, 1);
    const a = pop(id); a.a += r.aDmg; a.h += r.hDmg; a.hits++; if (r.tag === 'exposed' && r.hDmg >= 50) a.x = true; if (r.tag === 'break') { a.b = true; const w = garm.partWorld(id); for (let i = 0; i < 4; i++) spark(w, 0x9ad0ff); }
    // ゲージ戻し: 命中した部位のゲージを少し戻す(攻撃準備中=予兆中は戻らない)
    if (!G.casting[id] && !(id === 'core' && r.tag === 'armored')) { const back = GUNS[gunId].regress * TUNE.regressMul; const before = G.pg[id]; G.pg[id] = Math.max(0, before - back); a.gr += before - G.pg[id]; gaugeBack[id] = 0.5; }
    if (G.hp[id] <= 0) killPart(id);
  }
  const gaugeBack = {};
  function killPart(id) {
    G.dead[id] = true; const w = garm.partWorld(id); explosion(w, id === 'core' ? 4.5 : 2.4); L('partdead', { part: id });
    cancelCast(id);
    if (id === 'core') { finish(true); explosion(w.clone().add(V3(1, 1, 1)), 5); }
    if (id.startsWith('leg')) { const Lg = garm.legs.find(l => l.name === id); Lg.dead = true; for (const m of garm.partMats[id]) m.color.setHex(0x1e1a1a); banner('脚破壊: 巨人の移動が遅くなる', 'good', 1.8); }
    if (id === 'turret') banner('砲塔破壊: 榴弾が止まる', 'good', 1.8);
    if (G.dead[P.sel.part]) autoSel();
  }
  function autoSel() { const o = PARTS.filter(p => !G.dead[p.id]); if (o.length) P.sel.part = (o.find(p => p.id !== 'core') || o[0]).id; }

  // ---------- 弾 / ビーム ----------
  const bulletGeo = new THREE.BoxGeometry(0.07, 0.07, 1.4); bulletGeo.translate(0, 0, 0.7);
  const bullets = [];
  for (let i = 0; i < 60; i++) { const m = new THREE.Mesh(bulletGeo, new THREE.MeshBasicMaterial({ color: 0xfff0a0 })); m.visible = false; scene.add(m); bullets.push({ m, on: false, to: V3(), speed: 70, part: '', dmg: 0, hit: true }); }
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1, 5), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9 })); beam.visible = false; scene.add(beam);
  const laser = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 1, 4), new THREE.MeshBasicMaterial({ color: 0xff3030, transparent: true, opacity: 0.8 })); laser.visible = false; scene.add(laser);
  let beamT = 0;
  const hideLaser = () => { laser.visible = false; };
  const seg = (m, a, b) => { const d = b.clone().sub(a), len = d.length(); m.position.copy(a).addScaledVector(d, 0.5); m.scale.set(1, len, 1); m.quaternion.setFromUnitVectors(V3(0, 1, 0), d.normalize()); };
  const muzzleW = () => { const o = V3(0, 0, 0); player.gunMount.localToWorld(o); const f = V3(Math.sin(P.yaw), 0, Math.cos(P.yaw)); return o.addScaledVector(f, P.weapon === 'mg' ? 0.9 : 1.4).add(V3(0, 0.1, 0)); };
  function fireBullet(tp, part, gun, aim, hit) {
    const b = bullets.find(b => !b.on); if (!b) return;
    const from = muzzleW(); b.to.copy(tp).add(hit ? V3(R() * 0.8, R() * 0.8, R() * 0.8) : V3(R() * 5 + (rnd() < 0.5 ? -2 : 2), 0, R() * 3));
    b.on = true; b.part = part; b.gun = gun; b.aim = aim; b.hit = hit; b.dmg = GUNS[gun].dmg * (aim === 'sweep' ? AIMS.sweep.split : 1); b.m.visible = true; b.m.position.copy(from); b.m.lookAt(b.to); spark(from, 0xffd070);
  }
  function fireSR(tp, part, aim, hit) {
    const from = muzzleW(); const to = hit ? tp : tp.clone().add(V3(R() * 5 + 2, 0, R() * 3)); seg(beam, from, to); beam.visible = true; beamT = 0.14; spark(to, 0xffffff); spark(to, 0xffa040); shake = Math.max(shake, 0.18);
    if (hit) damagePart(part, GUNS.sr.dmg * (aim === 'sweep' ? AIMS.sweep.split : 1), 'sr', aim); else pop(part).miss++;
  }

  // ---------- ガルムの攻撃(ゲージ満タンで予兆固定→発動) ----------
  const gpos = () => garm.group.position;
  const livingLegs = () => garm.legs.filter(l => !l.dead).length;
  const aimPoint = () => (P.exec && P.exec.type === 'move') ? P.exec.to : P.pos;
  function castShell() {
    const aim = aimPoint(), tx = aim.x, tz = aim.z, r = 3.0; // 予兆開始時点の自機位置(移動中なら移動先)に固定
    const from = garm.turret.userData.muzzle.getWorldPosition(V3()); const to = V3(tx, groundY(tx, tz), tz);
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(0.5, 0), new THREE.MeshBasicMaterial({ color: 0xffa040 })); m.visible = false; scene.add(m);
    circleTele(tx, tz, r, KINDS.shell.warn, 'turret', () => { explosion(to, 2.8); if (Math.hypot(P.pos.x - tx, P.pos.z - tz) < r) hurtPlayer(TUNE.dmgShell, '榴弾'); }, { m, from, to, arc: 9, label: '榴弾' });
    return KINDS.shell.warn;
  }
  function castStomp(id) {
    const o = gpos(), ap = aimPoint(), dir = V3(ap.x - o.x, 0, ap.z - o.z); const d = dir.length(); dir.normalize();
    const reach = Math.min(d, 10), tx = o.x + dir.x * reach, tz = o.z + dir.z * reach, r = 3.8;
    garm.flashPart(id, 1);
    circleTele(tx, tz, r, KINDS.stomp.warn, id, () => { for (let i = 0; i < 12; i++) puff(V3(tx + Math.cos(i / 12 * 6.28) * r * 0.9, groundY(tx, tz) + 0.3, tz + Math.sin(i / 12 * 6.28) * r * 0.9), 0xd8b090, 0.3, 1.6, 0.6, V3(0, 1, 0)); shake = 0.6; if (Math.hypot(P.pos.x - tx, P.pos.z - tz) < r) hurtPlayer(TUNE.dmgStomp, '踏みつけ'); }, { label: '踏みつけ' });
    return KINDS.stomp.warn;
  }
  function castCore() {
    const kind = G.coreNext; G.coreNext = kind === 'volley' ? 'sweep' : 'volley'; const o = gpos();
    if (kind === 'sweep') {
      const ap = aimPoint(); const yaw = Math.atan2(ap.x - o.x, ap.z - o.z); const ox = o.x + Math.sin(yaw) * 2.2, oz = o.z + Math.cos(yaw) * 2.2;
      const t = sectorTele(ox, oz, yaw, 17, 0.42, KINDS.sweep.warn, 'core', () => { arc(t); if (inTele(t, P.pos)) hurtPlayer(TUNE.dmgSweep, '薙ぎ払い'); openShutter(); });
      t.label = '薙ぎ払い'; G.turretLock = KINDS.sweep.warn; return KINDS.sweep.warn;
    }
    for (let i = 0; i < 5; i++) {
      const a = rnd() * 6.28, d = i === 0 ? 0 : 1 + rnd() * 3.2; const ap = aimPoint(); const tx = clamp(ap.x + Math.cos(a) * d, -12, 12), tz = clamp(ap.z + Math.sin(a) * d, -16, 18);
      const warn = KINDS.volley.warn + i * 0.35; const from = V3(tx, 22, tz), to = V3(tx, groundY(tx, tz), tz);
      const m = new THREE.Mesh(new THREE.ConeGeometry(0.28, 1.5, 6).rotateX(Math.PI), new THREE.MeshBasicMaterial({ color: 0xe8e0d0 })); scene.add(m);
      circleTele(tx, tz, 2.0, warn, 'core', () => { explosion(to, 2.2); if (Math.hypot(P.pos.x - tx, P.pos.z - tz) < 2.0) hurtPlayer(TUNE.dmgMissile, 'ミサイル'); if (i === 0) openShutter(); }, { m, from, to, arc: 0, fall: true, label: 'ミサイル' });
    }
    return KINDS.volley.warn + 4 * 0.35;
  }
  function arc(t) { for (let i = 0; i < 7; i++) { const a = t.yaw + (i / 6 - 0.5) * t.half * 2, d = t.range * (0.6 + rnd() * 0.35); puff(V3(t.x + Math.sin(a) * d, groundY(t.x, t.z) + 0.5, t.z + Math.cos(a) * d), 0xffb04a, 0.4, 2.2, 0.4, V3(0, 2, 0)); } shake = Math.max(shake, 0.35); }
  function openShutter() { G.shutterT = TUNE.shutterOpenFor; L('shutter_open'); }
  function startCast(id) {
    let dur = 0, label = '';
    if (id === 'turret') { dur = castShell(); label = '榴弾'; } else if (id === 'core') { dur = castCore(); label = '斉射/薙ぎ'; } else { dur = castStomp(id); label = '踏みつけ'; }
    G.casting[id] = dur; G.pg[id] = 0; L('cast', { part: id, warn: +dur.toFixed(2) });
  }
  // 部位の次攻撃までの予測秒数(ゲージ分+予兆時間)。予兆中は残り
  const warnOf = (id) => id === 'turret' ? KINDS.shell.warn : id === 'core' ? KINDS[G.coreNext].warn : KINDS.stomp.warn;
  function etaOf(id) {
    if (G.dead[id]) return null;
    if (G.casting[id]) { const ts = teles.filter(t => t.owner === id && !t.done); return ts.length ? Math.min(...ts.map(t => t.warn - t.t)) : 0; }
    const p = PARTS.find(x => x.id === id); return (1 - G.pg[id]) * p.period() + warnOf(id);
  }
  const KIND_NAME = { turret: '榴弾', core: null, legFL: '踏みつけ', legFR: '踏みつけ', legBL: '踏みつけ', legBR: '踏みつけ' };
  const atkName = (id) => id === 'core' ? KINDS[G.coreNext].name : KIND_NAME[id];
  function timeline() { return PARTS.map(p => ({ id: p.id, eta: etaOf(p.id), cast: !!G.casting[p.id], name: G.casting[p.id] && p.id === 'core' ? KINDS[G.coreNext === 'volley' ? 'sweep' : 'volley'].name : atkName(p.id), label: p.label })).filter(x => x.eta !== null).sort((a, b) => a.eta - b.eta); }
  // 自機の現在位置に当たる(固定済み)予兆のうち最も早い着弾までの秒数
  function threatEta(pos = P.pos) { let m = null; for (const t of teles) if (!t.done && inTele(t, pos, 0)) { const r = t.warn - t.t; if (m === null || r < m) m = r; } return m; }
  function coreOpenIn() { if (G.dead.core) return null; if (G.open > 0.75) return 0; const e = etaOf('core'); return e + 0; }

  // ---------- 脚の接地 ----------
  const feet = garm.legs.map(Lg => ({ L: Lg, w: V3(), stepping: false, t: 0, from: V3(), to: V3() }));
  function initFeet() { garm.group.updateMatrixWorld(true); feet.forEach(f => { const w = garm.group.localToWorld(f.L.rest.clone()); w.y = groundY(w.x, w.z); f.w.copy(w); }); }
  initFeet();
  function updateLegs(dt, moving, dir) {
    garm.group.updateMatrixWorld(true);
    feet.forEach((f, i) => {
      const Lg = f.L; const rest = garm.group.localToWorld(Lg.rest.clone()); rest.y = groundY(rest.x, rest.z);
      if (f.stepping) {
        f.t += dt / 0.38; const u = Math.min(f.t, 1); f.w.lerpVectors(f.from, f.to, u); f.w.y = lerp(f.from.y, f.to.y, u) + Math.sin(u * Math.PI) * 0.75;
        if (u >= 1) { f.stepping = false; puff(f.w, 0xc8a080, 0.2, 0.9, 0.5, V3(0, 0.6, 0)); shake = Math.max(shake, 0.04); }
      } else if (moving && !Lg.dead) {
        const pair = feet[3 - i];
        if (f.w.distanceTo(rest) > 1.5 && !pair.stepping) { f.stepping = true; f.t = 0; f.from.copy(f.w); f.to.copy(rest).addScaledVector(dir, 1.0); f.to.y = groundY(f.to.x, f.to.z); }
      }
      Lg.foot_t.copy(garm.group.worldToLocal(f.w.clone())); garm.solveLeg(Lg);
    });
  }

  // ---------- 自機の行動 ----------
  const dist2 = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
  const moveCost = (d) => TUNE.moveBase + d * TUNE.movePerU;
  function clampTarget(p) {
    const o = P.pos; let dx = p.x - o.x, dz = p.z - o.z; const d = Math.hypot(dx, dz);
    if (d > TUNE.moveMax) { dx *= TUNE.moveMax / d; dz *= TUNE.moveMax / d; }
    const gp = gpos(); const out = V3(clamp(o.x + dx, -11, 11), 0, clamp(o.z + dz, -15, 17));
    const gd = dist2(out, gp); if (gd < 6.5) { const k = 6.5 / Math.max(gd, 1e-3); out.x = gp.x + (out.x - gp.x) * k; out.z = gp.z + (out.z - gp.z) * k; }
    out.y = groundY(out.x, out.z); return out;
  }
  function commitMove() {
    if (!P.ghost) return; const to = P.ghost.clone(); const d = dist2(to, P.pos); if (d < 0.8) { banner('移動距離が短すぎる', 'bad', 1); return; }
    const cost = moveCost(d); P.exec = { type: 'move', from: P.pos.clone(), to, t: 0, dur: d / TUNE.moveSpeed, wait: cost }; P.ready = false; P.moves++; L('move', { d: +d.toFixed(1), wait: +cost.toFixed(2), teleBefore: threatEta() });
    closeMenu(); P.ghost = null;
  }
  function commitShoot() {
    const s = P.sel; if (G.dead[s.part]) { autoSel(); return; }
    const g = GUNS[s.gun]; P.weapon = g.model; player.setWeapon(g.model);
    P.exec = { type: 'shoot', gun: s.gun, part: s.part, aim: s.aim, charge: s.charge, acc: accFor(s), phase: s.charge > 0 ? 'charge' : 'fire', t: 0, shots: 0, wait: g.wait, endT: 0 };
    P.ready = false; P.shots++; L('shoot', { gun: s.gun, part: s.part, aim: s.aim, charge: s.charge, acc: +accFor(s).toFixed(2), threat: threatEta() }); closeMenu();
  }
  function commitSwap(idx) {
    if (units[idx].dead || idx === P.cur) return; const old = unit().name; P.cur = idx; P.ready = false; P.t = 0; P.wait = TUNE.swapWait; P.lastWait = P.wait; P.swaps++;
    L('swap', { from: old, to: units[idx].name }); closeMenu(); explosion(P.pos.clone().add(V3(0, 0.5, 0)), 1.2); banner(`${units[idx].name}に乗り換え`, 'good', 1.6); P.exec = null;
  }
  function accFor(s) {
    const g = GUNS[s.gun], ai = { normal: 0, seam: 1, sweep: 2 }[s.aim]; const base = g.acc[ai];
    return clamp(base + (0.97 - base) * 0.92 * (s.charge / 3), 0.05, 0.97);
  }
  function sweepTargets(part) { return [part, ...PARTS.find(p => p.id === part).adj.filter(a => !G.dead[a])].slice(0, 3); }
  function updateExec(dt) {
    const e = P.exec; if (!e) return;
    if (e.type === 'move') {
      e.t += dt; const u = Math.min(1, e.t / e.dur); P.pos.lerpVectors(e.from, e.to, u * u * (3 - 2 * u)); P.lean = Math.min(P.lean + dt * 8, 1);
      P.yaw = lerp(P.yaw, Math.atan2(e.to.x - e.from.x, e.to.z - e.from.z), Math.min(1, dt * 10));
      if (u >= 1) { P.exec = null; P.t = 0; P.wait = e.wait; P.lastWait = e.wait; }
      return;
    }
    const g = GUNS[e.gun]; const ftp = garm.partWorld(e.part, V3());
    if (G.dead[e.part] && e.phase === 'charge') { P.exec = null; P.t = 0; P.wait = g.wait * 0.5; hideLaser(); return; }
    if (e.phase === 'charge') {
      e.t += dt; const m = muzzleW(); seg(laser, m, ftp); laser.visible = true; laser.material.opacity = 0.25 + 0.6 * Math.min(e.t / e.charge, 1);
      if (e.t >= e.charge) { e.phase = 'fire'; e.t = 0; }
      return;
    }
    // 発射フェーズ
    e.t += dt; hideLaser();
    const hitRoll = () => rnd() < e.acc;
    const pick = () => e.aim === 'sweep' ? (rnd() < 0.5 ? e.part : sweepTargets(e.part)[1 + (rnd() * (sweepTargets(e.part).length - 1) | 0)] || e.part) : e.part;
    if (e.gun === 'sr') {
      if (!e.fired && e.t >= 0.3) { e.fired = true; const pt = pick(); fireSR(garm.partWorld(pt, V3()), pt, e.aim, hitRoll()); }
      if (e.fired && e.t >= 0.6) finishShoot(e);
    } else {
      const want = Math.min(Math.floor(e.t * g.rate) + 1, g.shots);
      while (e.shots < want) { e.shots++; const pt = pick(); fireBullet(garm.partWorld(pt, V3()), pt, e.gun, e.aim, hitRoll()); }
      if (e.shots >= g.shots && !bullets.some(b => b.on)) finishShoot(e);
    }
  }
  function finishShoot(e) { P.exec = null; P.t = 0; P.wait = GUNS[e.gun].wait; P.lastWait = P.wait; }

  // ---------- 入力: ドラッグで移動先指定 ----------
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2(), plane = new THREE.Plane(V3(0, 1, 0), 0);
  function groundAt(cx, cy) { const r = stage.getBoundingClientRect(); ndc.set(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1); ray.setFromCamera(ndc, cam); const out = V3(); return ray.ray.intersectPlane(plane, out) ? out : null; }
  const tmp = V3();
  function screenOf(p) { tmp.copy(p).setY(groundY(p.x, p.z) + 1.2).project(cam); const r = stage.getBoundingClientRect(); return { x: r.left + (tmp.x * 0.5 + 0.5) * r.width, y: r.top + (-tmp.y * 0.5 + 0.5) * r.height }; }
  let drag = null;
  stage.addEventListener('pointerdown', e => { if (P.mode !== 'move' || e.target.closest('button') || G.over) return; const w = groundAt(e.clientX, e.clientY); if (!w) return; drag = { id: e.pointerId }; setGhost(w); });
  stage.addEventListener('pointermove', e => { if (!drag || e.pointerId !== drag.id) return; const w = groundAt(e.clientX, e.clientY); if (w) setGhost(w); });
  const endDrag = (e) => { if (drag && e.pointerId === drag.id) { drag = null; updateHud(); } };
  stage.addEventListener('pointerup', endDrag); stage.addEventListener('pointercancel', endDrag);
  function setGhost(w) { P.ghost = clampTarget(w); updateHud(); }

  // ---------- ゴースト/移動線の表示 ----------
  const ghostMat = new THREE.MeshBasicMaterial({ color: 0x66ccff, transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide });
  const ghostRing = new THREE.Mesh(new THREE.RingGeometry(0.9, 1.25, 28).rotateX(-Math.PI / 2), ghostMat); ghostRing.visible = false; ghostRing.renderOrder = 6; scene.add(ghostRing);
  const ghostDisc = new THREE.Mesh(new THREE.CircleGeometry(0.9, 24).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x66ccff, transparent: true, opacity: 0.25, depthWrite: false })); ghostDisc.visible = false; ghostDisc.renderOrder = 6; scene.add(ghostDisc);
  const pathLine = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.05, 1), new THREE.MeshBasicMaterial({ color: 0x9fe0ff, transparent: true, opacity: 0.8 })); pathLine.visible = false; pathLine.renderOrder = 6; scene.add(pathLine);
  const rangeRing = new THREE.Mesh(new THREE.RingGeometry(TUNE.moveMax - 0.1, TUNE.moveMax, 56).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x9fe0ff, transparent: true, opacity: 0.25, depthWrite: false })); rangeRing.visible = false; rangeRing.renderOrder = 6; scene.add(rangeRing);
  function updateGhost() {
    const on = P.mode === 'move' && P.ready && !G.over;
    rangeRing.visible = on; if (on) rangeRing.position.set(P.pos.x, groundY(P.pos.x, P.pos.z) + 0.15, P.pos.z);
    const gv = on && !!P.ghost; ghostRing.visible = ghostDisc.visible = pathLine.visible = gv;
    if (!gv) return; const g = P.ghost, y = groundY(g.x, g.z) + 0.2;
    const danger = teles.some(t => !t.done && inTele(t, g, 0)); const col = danger ? 0xff5030 : 0x66ccff;
    ghostMat.color.setHex(col); ghostDisc.material.color.setHex(col); pathLine.material.color.setHex(danger ? 0xff9070 : 0x9fe0ff);
    ghostRing.position.set(g.x, y, g.z); ghostDisc.position.set(g.x, y, g.z);
    const a = P.pos, d = dist2(a, g); pathLine.position.set((a.x + g.x) / 2, y, (a.z + g.z) / 2); pathLine.scale.set(1, 1, Math.max(d, 0.01)); pathLine.rotation.y = Math.atan2(g.x - a.x, g.z - a.z);
  }

  // ---------- HUD ----------
  const ui = document.createElement('div'); ui.id = 'ui';
  ui.innerHTML = `
  <style>
  #ui{position:absolute;inset:0;pointer-events:none;color:#fff;font-weight:700}
  #ui button{pointer-events:auto;font:inherit;color:#fff;border:1px solid rgba(255,255,255,.35);background:rgba(30,22,28,.78);border-radius:8px;touch-action:manipulation;padding:0;margin:0}
  #top{position:absolute;left:6px;right:6px;top:max(6px,env(safe-area-inset-top));font-size:11px;text-shadow:0 1px 2px #000}
  .hprow{display:flex;gap:6px;align-items:center;height:20px}
  .bar{flex:1;height:8px;border-radius:4px;background:rgba(0,0,0,.55);overflow:hidden;border:1px solid rgba(255,255,255,.25)}
  .bar i{display:block;height:100%;width:100%;background:linear-gradient(#9fe870,#4fb34a)}
  #gbar i{background:linear-gradient(#ff9a50,#e0501a)}
  .tb{display:block;height:4px;margin-top:2px;border-radius:3px;background:rgba(0,0,0,.55);overflow:hidden;border:1px solid rgba(255,255,255,.2)}.tb i{display:block;height:100%;background:#5ab0ff}.tb.hot i{background:#ff7a4a}.tb.gold i{background:#ffd24a}.tb.green i{background:#9fe870}
  .kv{display:flex;align-items:center;gap:6px;font-size:10px;font-weight:400;margin-top:3px}.kv .tb{flex:1;margin:0}.kvg{display:grid;grid-template-columns:1fr 1fr;gap:0 12px;margin:3px 0}
  #core .tb{display:inline-block;width:90px;vertical-align:middle;margin:0 0 0 6px}
  #pips{display:flex;gap:3px}#pips u{text-decoration:none;font-size:10px;padding:1px 4px;border-radius:4px;background:rgba(0,0,0,.55);border:1px solid #fff4;display:flex;align-items:center;gap:3px}#pips .tb{width:20px;margin:0}
  #pips u.cur{background:#2a7ad0;border-color:#bfe4ff}#pips u.dead{opacity:.35;text-decoration:line-through}
  #pc{display:grid;grid-template-columns:repeat(6,1fr);gap:3px;margin-top:2px}
  .pc{height:46px;border-radius:7px;background:rgba(24,16,22,.74);border:1px solid rgba(255,255,255,.28);padding:2px 3px;box-sizing:border-box;font-size:10px;line-height:1.15;position:relative;overflow:hidden;text-align:center}
  .pc .nm{white-space:nowrap}
  .pc .gb{display:block;height:7px;margin:2px 0 0;background:#241c20;border-radius:3px;overflow:hidden;border:1px solid #fff3}.pc .gb i{display:block;height:100%;width:0;background:linear-gradient(90deg,#d87a20,#ffc060)}
  .pc .ab{display:block;height:3px;margin:2px 0 0;background:#241c20;border-radius:2px;overflow:hidden}.pc .ab i{display:block;height:100%;background:#5ab0ff}
  .pc .hb{display:block;height:3px;margin:1px 0 0;background:#241c20;border-radius:2px;overflow:hidden}.pc .hb i{display:block;height:100%;background:#e8584a}
  .pc.cast{border-color:#ff4a2a;background:rgba(110,24,14,.85);animation:soon .35s infinite alternate}.pc.cast .gb i{background:#ff4a2a}
  .pc.dead{opacity:.3}.pc.sel{box-shadow:0 0 0 2px #ffd24a inset}
  .pc.back{animation:backf .5s}
  @keyframes backf{from{background:rgba(40,100,200,.85)}to{background:rgba(24,16,22,.74)}}
  .pc .st{position:absolute;right:2px;top:1px;font-size:8px;color:#9cc8ff}.pc .st.ex{color:#ffb02a}
  #nx{margin-top:3px;display:flex;gap:4px;align-items:stretch;height:38px}
  #nx .big{flex:1.7;border-radius:8px;background:rgba(40,20,20,.8);border:1px solid #ff7a4a;padding:2px 7px;display:flex;flex-direction:column;justify-content:center}
  #nx .big small{font-size:10px;opacity:.9;font-weight:400}#nx .big .tb{height:8px;margin-top:4px}
  #nx .big.soon{animation:soon .35s infinite alternate}
  #nx .chip{flex:1;min-width:0;border-radius:8px;background:rgba(24,16,22,.74);border:1px solid rgba(255,255,255,.25);padding:2px 5px;font-size:10px;display:flex;flex-direction:column;justify-content:center;white-space:nowrap;overflow:hidden}
  #nx .chip .tb{height:5px}
  @keyframes soon{to{background:rgba(160,40,20,.9)}}
  #core{margin-top:3px;text-align:center;font-size:11px;text-shadow:0 1px 3px #000}#core.open{color:#ffd24a;animation:soon2 .3s infinite alternate}
  @keyframes soon2{to{opacity:.55}}
  #banner{position:absolute;left:10px;right:10px;top:200px;text-align:center;font-size:15px;text-shadow:0 1px 4px #000,0 0 8px #000;opacity:0;transition:opacity .3s}
  #banner.on{opacity:1}#banner.bad{color:#ff8a70}#banner.good{color:#9fe870}#banner.stop{color:#9fd8ff}
  #chg{position:absolute;left:30px;right:30px;top:170px;display:none;padding:6px 10px;border-radius:8px;background:rgba(10,20,40,.85);border:1px solid #6ab0ff;font-size:12px;text-align:center}
  #chg i{display:block;height:6px;margin-top:4px;border-radius:3px;background:#243;overflow:hidden}#chg i b{display:block;height:100%;width:0;background:#7fd0ff}
  #chg.warn{border-color:#ff5030;background:rgba(60,14,10,.88)}
  /* 下部 */
  #pg{position:absolute;left:6px;right:6px;display:flex;gap:6px;height:26px;align-items:stretch;bottom:var(--sheet,70px)}
  #pgb{flex:1;position:relative;border-radius:8px;background:rgba(0,0,0,.6);border:1px solid rgba(255,255,255,.3);overflow:hidden}
  #pgb i{position:absolute;left:0;top:0;bottom:0;width:0;background:linear-gradient(90deg,#2a7ad0,#5ad0ff)}
  #pgb span{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-size:11px;text-shadow:0 1px 2px #000;letter-spacing:.06em}
  #pgb.full i{background:linear-gradient(90deg,#ffb02a,#fff08a)}
  #stopb{display:none;position:absolute;left:0;right:0;top:-18px;text-align:center;font-size:11px;color:#9fd8ff;text-shadow:0 1px 3px #000}
  #sheet{position:absolute;left:0;right:0;bottom:0;padding:6px 6px max(8px,env(safe-area-inset-bottom));background:linear-gradient(rgba(12,8,14,.0),rgba(12,8,14,.9) 18px);pointer-events:none;display:none}
  #sheet>*{pointer-events:auto}
  #ui.m-root #sheet,#ui.m-shoot #sheet,#ui.m-move #sheet,#ui.m-swap #sheet{display:block}
  .sec{display:none}#ui.m-root #s-root,#ui.m-shoot #s-shoot,#ui.m-move #s-move,#ui.m-swap #s-swap{display:block}
  .row{display:grid;gap:4px;margin-bottom:4px}
  .row button{min-height:40px;font-size:12px;line-height:1.15;padding:3px 2px}
  .row button small{display:block;font-size:9px;font-weight:400;opacity:.85}
  .row button.sel{border-color:#ffd24a;background:rgba(120,80,10,.85);box-shadow:0 0 0 1px #ffd24a inset}
  .row button.off{opacity:.3}
  #s-root .row{grid-template-columns:repeat(3,1fr)}#s-root button{min-height:68px;font-size:17px}
  #r-gun{grid-template-columns:repeat(3,1fr)}#r-part{grid-template-columns:repeat(6,1fr)}#r-part button{min-height:46px;font-size:11px}
  #r-aim{grid-template-columns:repeat(3,1fr)}#r-ch{grid-template-columns:repeat(3,1fr)}
  .lab{font-size:9px;opacity:.7;margin:1px 2px 1px;font-weight:400}
  #info{font-size:12px;line-height:1.35;margin:2px 2px 5px;text-shadow:0 1px 2px #000}#info .w{color:#ff8a70}#info .g{color:#9fe870}
  #r-go{grid-template-columns:1fr 2.2fr}#r-go button{min-height:50px;font-size:17px}
  #fire{background:rgba(200,110,10,.92) !important;border-color:#fff2a0 !important}
  #mvinfo{font-size:12px;margin:0 2px 6px;text-shadow:0 1px 2px #000;line-height:1.4}
  .pop{position:absolute;font-size:15px;font-weight:800;text-shadow:0 1px 3px #000,0 0 6px #000;animation:pop .9s forwards;white-space:nowrap;transform:translate(-50%,-50%)}
  .pop.a{color:#9ad0ff}.pop.h{color:#ffb050}.pop.x{color:#ffe040;font-size:22px}.pop.b{color:#fff;font-size:18px;background:#2a7ad0;border-radius:4px;padding:0 5px}.pop.m{color:#aaa;font-size:12px}.pop.gr{color:#8fd0ff;font-size:13px}
  @keyframes pop{from{margin-top:0;opacity:1}to{margin-top:-40px;opacity:0}}
  #ret{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border:2px dashed #ffd24a;border-radius:50%;box-shadow:0 0 6px #000;opacity:.85}
  #hurt{position:absolute;inset:0;background:radial-gradient(transparent 45%,rgba(255,40,20,.8));opacity:0;transition:opacity .25s}
  #stopfx{position:absolute;inset:0;opacity:0;transition:opacity .2s;box-shadow:inset 0 0 0 3px rgba(120,190,255,.5),inset 0 0 60px rgba(60,120,220,.35)}
  #ui.stopped #stopfx{opacity:1}
  #endbox{position:absolute;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;gap:14px;background:rgba(10,6,8,.55);pointer-events:auto}
  #end{font-size:30px;text-shadow:0 2px 6px #000}#endbox button{padding:10px 24px;font-size:16px}
  </style>
  <div id="stopfx"></div><div id="hurt"></div>
  <div id="top">
    <div class="hprow"><span>自機</span><div id="pips"></div><div class="bar" id="pbar"><i></i></div><span>ガルム</span><div class="bar" id="gbar"><i></i></div></div>
    <div id="pc"></div>
    <div id="nx"></div>
    <div id="core"></div>
  </div>
  <div id="banner"></div><div id="chg"></div><div id="ret"></div>
  <div id="pg"><div id="stopb">時間停止中 — 行動を選んでください(制限時間なし)</div><div id="pgb"><i></i><span>ゲージ</span></div></div>
  <div id="sheet">
    <div class="sec" id="s-root"><div class="row"><button data-m="move">移動<small>ドラッグで指定</small></button><button data-m="shoot">射撃<small>銃・部位・狙い・溜め</small></button><button data-m="swap">乗り換え<small>予備機へ</small></button></div></div>
    <div class="sec" id="s-shoot">
      <div class="lab">銃</div><div class="row" id="r-gun"></div>
      <div class="lab">部位(上=装甲 / 下=攻撃ゲージ)</div><div class="row" id="r-part"></div>
      <div class="lab">狙い方</div><div class="row" id="r-aim"></div>
      <div class="lab">溜め(長いほど命中が上がる・その間も時間は進む)</div><div class="row" id="r-ch"></div>
      <div id="info"></div>
      <div class="row" id="r-go"><button id="sback">戻る</button><button id="fire">発射</button></div>
    </div>
    <div class="sec" id="s-move"><div id="mvinfo"></div><div class="row" id="r-go2" style="grid-template-columns:1fr 2.2fr"><button id="mback" style="min-height:50px">戻る</button><button id="mgo" style="min-height:50px;font-size:17px;background:rgba(30,110,200,.92)">移動を決定</button></div></div>
    <div class="sec" id="s-swap"><div class="row" id="r-swap"></div><div class="row"><button id="wback" style="min-height:44px">戻る</button></div></div>
  </div>
  <div id="endbox"><div id="end"></div><button id="again">もう一度</button></div>`;
  stage.querySelector('#hud').appendChild(ui);
  const pcEl = $('pc'), nxEl = $('nx');
  PARTS.forEach(p => { const d = document.createElement('div'); d.className = 'pc'; d.dataset.id = p.id; d.innerHTML = `<div class="nm">${p.label}</div><span class="st"></span><span class="gb"><i></i></span><span class="ab"><i></i></span><span class="hb"><i></i></span>`; pcEl.appendChild(d); });
  Object.entries(GUNS).forEach(([id, g]) => { const b = document.createElement('button'); b.dataset.id = id; b.innerHTML = `${g.label}<small>${g.note}</small>`; b.onclick = () => { P.sel.gun = id; updateHud(); }; $('r-gun').appendChild(b); });
  PARTS.forEach(p => { const b = document.createElement('button'); b.dataset.id = p.id; b.innerHTML = `${p.label}<small></small>`; b.onclick = () => { if (!G.dead[p.id]) { P.sel.part = p.id; updateHud(); } }; $('r-part').appendChild(b); });
  Object.entries(AIMS).forEach(([id, a]) => { const b = document.createElement('button'); b.dataset.id = id; b.innerHTML = `${a.label}<small>${a.note}</small>`; b.onclick = () => { P.sel.aim = id; updateHud(); }; $('r-aim').appendChild(b); });
  CHARGES.forEach((c, i) => { const b = document.createElement('button'); b.dataset.c = c; b.innerHTML = `${['溜めなし', '溜め 短', '溜め 長'][i]}<small></small>`; b.onclick = () => { P.sel.charge = c; updateHud(); }; $('r-ch').appendChild(b); });
  document.querySelectorAll('#s-root button').forEach(b => b.onclick = () => openMenu(b.dataset.m));
  $('sback').onclick = () => openMenu('root'); $('mback').onclick = () => { P.ghost = null; openMenu('root'); }; $('wback').onclick = () => openMenu('root');
  $('fire').onclick = () => { if (P.ready && P.mode === 'shoot') commitShoot(); }; $('mgo').onclick = () => { if (P.ready && P.mode === 'move') commitMove(); };
  $('again').onclick = () => location.reload();
  function openMenu(m) { P.mode = m; ui.classList.remove('m-root', 'm-shoot', 'm-move', 'm-swap'); if (m !== 'none') ui.classList.add('m-' + m); if (m === 'move') P.ghost = null; if (m === 'swap') buildSwap(); document.documentElement.style.setProperty('--sheet', '0px'); layoutSheet(); updateHud(); }
  function closeMenu() { P.mode = 'none'; ui.classList.remove('m-root', 'm-shoot', 'm-move', 'm-swap'); P.ghost = null; layoutSheet(); }
  function layoutSheet() { const sh = $('sheet'); const h = P.mode === 'none' ? 0 : sh.offsetHeight; $('pg').style.bottom = (Math.max(h, 0) + 6) + 'px'; if (P.mode === 'none') $('pg').style.bottom = 'max(10px,env(safe-area-inset-bottom))'; }
  function buildSwap() {
    const el = $('r-swap'); el.innerHTML = ''; el.style.gridTemplateColumns = 'repeat(2,1fr)';
    units.forEach((u, i) => { if (i === P.cur) return; const b = document.createElement('button'); b.style.minHeight = '64px'; b.style.fontSize = '15px'; b.disabled = !!u.dead; b.dataset.i = i; b.innerHTML = u.dead ? `${u.name}<small>大破(使用不可)</small>` : `${u.name}${tb(u.hp / TUNE.unitHp, 'green')}<small>乗り換え後の待ち${tb(TUNE.swapWait / 4, 'hot')}</small>`; if (u.dead) b.className = 'off'; b.onclick = () => { if (P.ready) commitSwap(i); }; el.appendChild(b); });
  }
  const tb = (f, c = '') => `<span class="tb ${c}"><i style="width:${(100 * clamp(f, 0, 1)).toFixed(0)}%"></i></span>`;
  let bannerT = 0; function banner(txt, cls, sec) { const b = $('banner'); b.textContent = txt; b.className = 'on ' + cls; bannerT = sec; }
  const cache = {}; const setHtml = (el, h) => { const k = el.id || el.dataset.id; if (cache[k] !== h) { cache[k] = h; el.innerHTML = h; } };
  function waitFor(s) { return s.gun ? GUNS[s.gun].wait : 0; }
  function updateHud() {
    const u = unit();
    setHtml($('pips'), units.map((x, i) => `<u class="${i === P.cur ? 'cur' : ''} ${x.dead ? 'dead' : ''}">${x.name[0]}${tb(x.dead ? 0 : x.hp / TUNE.unitHp, 'green mini')}</u>`).join(''));
    $('pbar').firstChild.style.width = (100 * u.hp / TUNE.unitHp) + '%';
    const tot = PARTS.reduce((a, p) => a + G.hp[p.id], 0), mx = PARTS.reduce((a, p) => a + G.max[p.id], 0); $('gbar').firstChild.style.width = (100 * tot / mx) + '%';
    pcEl.querySelectorAll('.pc').forEach(c => {
      const id = c.dataset.id, d = G.dead[id]; c.classList.toggle('dead', d); c.classList.toggle('cast', !!G.casting[id]); c.classList.toggle('sel', P.mode === 'shoot' && P.sel.part === id);
      const gb = c.querySelector('.gb i'), ab = c.querySelector('.ab i'), hb = c.querySelector('.hb i'), st = c.querySelector('.st');
      const castFrac = G.casting[id] ? 1 - (etaOf(id) / Math.max(G.casting[id], 0.01)) : 0;
      gb.style.width = (d ? 0 : G.casting[id] ? 100 * clamp(castFrac, 0, 1) : 100 * G.pg[id]) + '%'; ab.style.width = (G.armorMax[id] ? 100 * G.armor[id] / G.armorMax[id] : 0) + '%'; hb.style.width = (100 * G.hp[id] / G.max[id]) + '%';
      const ex = !d && isExposed(id); st.className = 'st' + (ex ? ' ex' : ''); st.textContent = d ? '' : id === 'core' ? (ex ? '露出' : '閉') : (ex ? '露出' : '装甲');
      if (gaugeBack[id] > 0) { c.classList.remove('back'); void c.offsetWidth; c.classList.add('back'); gaugeBack[id] = 0; }
    });
    // 次の攻撃
    const tl = timeline(); const first = tl[0];
    const thr = threatEta();
    setHtml(nxEl, (first ? `<div class="big${first.eta < 1.2 ? ' soon' : ''}"><small style="white-space:nowrap">次の攻撃: ${first.label} ${first.name}${first.cast ? ' ●予兆' : ''}</small>${tb(1 - first.eta / 20, 'hot')}</div>` : '') +
      tl.slice(1, 3).map(q => `<div class="chip">${q.label} ${q.name}${tb(1 - q.eta / 20, 'hot')}</div>`).join(''));
    const ci = $('core'); const co = coreOpenIn();
    if (G.dead.core) ci.innerHTML = ''; else if (G.open > 0.75) { ci.className = 'open'; ci.innerHTML = `コア露出中! 弱点${tb(G.shutterT / TUNE.shutterOpenFor, 'gold')}`; } else { ci.className = ''; ci.innerHTML = `コア: シャッター閉 → 開口${tb(1 - co / 30)}` + (thr !== null ? `　着弾${tb(1 - thr / 3, 'hot')}` : ''); }
    // 自機ゲージ
    const pgb = $('pgb'); const frac = P.exec ? 0 : clamp(P.t / P.wait, 0, 1); pgb.firstChild.style.width = (100 * frac) + '%'; pgb.classList.toggle('full', P.ready);
    pgb.lastChild.textContent = P.exec ? (P.exec.type === 'move' ? '移動中…' : P.exec.phase === 'charge' ? '溜め中…' : '射撃中…') : P.ready ? '満タン!' : 'ゲージ';
    $('stopb').style.display = P.ready && !G.over ? 'block' : 'none';
    // 溜め表示
    const ch = $('chg'); if (P.exec && P.exec.type === 'shoot' && P.exec.phase === 'charge') { const e = P.exec; ch.style.display = 'block'; const risk = thr !== null && thr < e.charge - e.t + 0.05; ch.className = risk ? 'warn' : ''; ch.innerHTML = `溜め中${risk ? ' — 中断される!' : ''}<div class="kv">溜め${tb(e.t / e.charge)}</div><div class="kv">命中${tb(e.acc, 'gold')}</div>` + (thr !== null ? `<div class="kv">着弾${tb(1 - thr / 3, 'hot')}</div>` : `<div class="kv">次の攻撃${tb(first ? 1 - first.eta / 20 : 0, 'hot')}</div>`); } else ch.style.display = 'none';
    ui.classList.toggle('stopped', P.ready && !G.over);
    // 射撃パネル
    if (P.mode === 'shoot') {
      const s = P.sel;
      $('r-gun').querySelectorAll('button').forEach(b => b.classList.toggle('sel', b.dataset.id === s.gun));
      $('r-aim').querySelectorAll('button').forEach(b => b.classList.toggle('sel', b.dataset.id === s.aim));
      $('r-part').querySelectorAll('button').forEach(b => { const id = b.dataset.id; b.classList.toggle('sel', id === s.part); b.classList.toggle('off', G.dead[id]); b.disabled = G.dead[id]; b.querySelector('small').innerHTML = G.dead[id] ? '破壊' : (id === 'core' ? (G.open > 0.75 ? '露出!' : '閉') : (G.armor[id] > 0 ? '装甲' : '露出')) + tb(G.armorMax[id] ? G.armor[id] / G.armorMax[id] : 0) + tb(G.casting[id] ? 1 : G.pg[id], 'hot'); });
      $('r-ch').querySelectorAll('button').forEach(b => { const c = +b.dataset.c; b.classList.toggle('sel', c === s.charge); b.querySelector('small').innerHTML = '命中' + tb(accFor({ ...s, charge: c }), 'gold'); });
      const g = GUNS[s.gun], acc = accFor(s); const expo = isExposed(s.part);
      const w = g.wait, rel = s.charge; const dmgAvg = calcHit(s.part, s.gun, g.dmg * g.shots * (s.aim === 'sweep' ? AIMS.sweep.split : 1) * acc, s.aim);
      const tgtP = PARTS.find(p => p.id === s.part);
      let risk = ''; if (s.charge > 0) { if (thr !== null && thr < s.charge) risk = `<span class="w">危険: 溜め完了前に着弾 → 中断</span>`; else if (first && first.eta < s.charge) risk = `<span class="w">危険: 溜め中に ${first.label}の攻撃が来る</span>`; else risk = `<span class="g">溜め中は安全</span>`; }
      const coreNote = s.part === 'core' && !expo ? `<span class="w">コアは閉。ほぼ無効</span>` : '';
      setHtml($('info'), `<b>${g.label} → ${tgtP.label}</b><div class="kvg"><div class="kv">命中${tb(acc, 'gold')}</div><div class="kv">撃後の待ち${tb(w / 4, 'hot')}</div><div class="kv">装甲削り${tb(dmgAvg.aDmg / 150)}</div><div class="kv">HP削り${tb(dmgAvg.hDmg / 100, 'hot')}</div><div class="kv">ゲージ戻し${tb(Math.min(1, g.regress * g.shots))}</div></div>${risk} ${coreNote}`);
    }
    if (P.mode === 'move') {
      const th = P.ghost ? threatEta(P.ghost) : null; const d = P.ghost ? dist2(P.ghost, P.pos) : 0;
      setHtml($('mvinfo'), P.ghost ? `移動後の待ち${tb(moveCost(d) / 3.5, 'hot')}(長いほど次が遅い)<br>${th !== null ? '<span class="w">目標は予兆範囲の内側! 被弾する</span>' : '<span class="g">目標は予兆範囲の外</span>'}` : '地面をドラッグして移動先を指定。離すと位置が確定、決定で実行。<br>赤い範囲=固定済みの予兆。外へ出られるか判断する。');
      $('mgo').disabled = !P.ghost; $('mgo').style.opacity = P.ghost ? 1 : 0.4;
    }
  }
  updateHud();
  const ret = $('ret'), tmpV = V3();
  function updateReticle() {
    const show = (P.mode === 'shoot' || (P.exec && P.exec.type === 'shoot')) && !G.over; const id = P.exec && P.exec.type === 'shoot' ? P.exec.part : P.sel.part;
    ret.style.display = show && !G.dead[id] ? 'block' : 'none'; if (!show) return;
    const w = garm.partWorld(id, tmpV).clone().project(cam); const r = stage.getBoundingClientRect();
    ret.style.left = ((w.x * 0.5 + 0.5) * r.width) + 'px'; ret.style.top = ((-w.y * 0.5 + 0.5) * r.height) + 'px';
  }
  let popT = 0;
  function flushPops() {
    const r0 = stage.getBoundingClientRect();
    for (const id in popAcc) {
      const a = popAcc[id]; delete popAcc[id];
      const w = garm.partWorld(id, V3()).project(cam); const x = (w.x * 0.5 + 0.5) * r0.width, y = (-w.y * 0.5 + 0.5) * r0.height;
      const mk = (cls, txt, dy = 0, dx = 0) => { const d = document.createElement('div'); d.className = 'pop ' + cls; d.textContent = txt; d.style.left = (x + dx) + 'px'; d.style.top = (y + dy) + 'px'; ui.appendChild(d); setTimeout(() => d.remove(), 950); };
      if (a.b) mk('b', '装甲破壊!', -26);
      if (a.a >= 1) mk('a', '装甲↓', -4);
      if (a.h >= 1) mk(a.x ? 'x' : 'h', a.x ? '特効! HP↓' : 'HP↓', 16);
      if (a.gr > 0.005) mk('gr', '攻撃ゲージ↓', 36);
      if (a.miss > 0) mk('m', 'ミス', 52);
      if (a.hits === 0 && a.miss === 0) { /* none */ }
    }
  }

  // ---------- 更新 ----------
  const _d = V3();
  function update(rdt) {
    rdt = Math.min(rdt, 0.05);
    // 時間停止: 自機ゲージ満タン & 実行中でない時だけ。dt=0 で巨人・予兆・弾・シャッターまで全て止まる
    const paused = P.ready && !P.exec && !G.over;
    const dt = (paused || window.__freeze) ? 0 : rdt;
    halted = paused; if (paused) haltedFor += rdt; else haltedFor = 0;
    time += dt; G.__t = time;
    // 自機ゲージ(実行中は溜まらない)
    if (!P.exec && !P.ready && !G.over) { P.t += dt; if (P.t >= P.wait) { P.ready = true; P.t = P.wait; openMenu('root'); L('ready'); } }
    if (G.over && P.ready) { P.ready = false; closeMenu(); }
    // 予兆
    for (let i = teles.length - 1; i >= 0; i--) {
      const t = teles[i]; t.t += dt; const u = Math.min(t.t / t.warn, 1);
      t.fill.scale.set(u, 1, u);
      const pulse = 0.6 + 0.4 * Math.sin(time * 18 * (0.5 + u)); t.g.children.forEach((c, j) => { if (j === 1) c.material.opacity = 0.55 + 0.4 * pulse * u; });
      if (t.m) { t.m.visible = true; if (t.fall) { t.m.position.lerpVectors(t.from, t.to, u * u); } else { t.m.position.lerpVectors(t.from, t.to, u); t.m.position.y += Math.sin(u * Math.PI) * t.arc; if (dt > 0 && rnd() < 0.5) puff(t.m.position, 0x5a4a4a, 0.25, 0.5, 0.5, null); } }
      if (!t.done && t.t >= t.warn) { t.done = true; if (t.m) t.m.visible = false; if (!G.over) t.onHit(); t.g.children.forEach(c => { c.material.color.setHex(0xffb070); c.material.opacity = Math.min(c.material.opacity, 0.45); }); }
      if (t.t >= t.warn + 0.18) { disposeTele(t); teles.splice(i, 1); }
    }
    for (const id in G.casting) if (G.casting[id] && !teles.some(t => t.owner === id && !t.done)) { G.casting[id] = 0; L('cast_end', { part: id }); }
    // 自機
    if (P.exec) updateExec(dt);
    if (!P.exec || P.exec.type !== 'move') P.lean = Math.max(P.lean - dt * 5, 0);
    P.pos.y = groundY(P.pos.x, P.pos.z);
    const tp = garm.partWorld('core', V3());
    if (!G.over) { const want = Math.atan2(tp.x - P.pos.x, tp.z - P.pos.z); if (!(P.exec && P.exec.type === 'move')) { let da = want - P.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); P.yaw += da * Math.min(1, dt * 10); } }
    if (P.exec && P.exec.type === 'shoot' && P.exec.phase !== 'charge') hideLaser();
    if (!P.exec) hideLaser();
    bullets.forEach(b => { if (!b.on) return; const d = b.to.clone().sub(b.m.position), l = d.length(), s = b.speed * dt; if (l <= s) { b.on = false; b.m.visible = false; spark(b.to); if (b.hit) damagePart(b.part, b.dmg, b.gun, b.aim); else pop(b.part).miss++; } else b.m.position.addScaledVector(d, s / l); });
    if (beamT > 0) { beamT -= dt; beam.material.opacity = beamT / 0.14; if (beamT <= 0) beam.visible = false; }
    player.root.position.copy(P.pos); player.root.rotation.y = P.yaw;
    player.holder.rotation.x = P.lean * 0.45; player.holder.position.y = -P.lean * 0.5; player.root.scale.y = 1 - P.lean * 0.12;
    // ガルム
    G.shutterT = Math.max(0, G.shutterT - dt); G.open = lerp(G.open, G.shutterT > 0 ? 1 : 0, Math.min(1, dt * 6)); if (dt === 0) G.open = G.open;
    garm.slats.forEach(s => { s.rotation.x = -0.95 + G.open * 0.75; });
    if (!G.over) {
      const gp = gpos(); _d.set(P.pos.x - gp.x, 0, P.pos.z - gp.z); const dist = _d.length(); _d.normalize();
      const busy = Object.values(G.casting).some(v => v > 0);
      const targetYaw = Math.atan2(_d.x, _d.z); let dy = targetYaw - G.yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); G.yaw += dy * Math.min(1, dt * (busy ? 0.4 : 1.2));
      garm.group.rotation.y = G.yaw;
      const legsDead = garm.legs.filter(l => l.dead).length;
      let speed = 0; const dir = V3(_d.x, 0, _d.z);
      if (!busy) { if (dist > 11) speed = TUNE.giantSpeed; else if (dist < 7.5) speed = -TUNE.giantSpeed * 0.7; }
      speed *= Math.max(0.12, 1 - legsDead * 0.27);   // 脚を壊すほど遅くなる
      G.speed = speed;
      if (speed !== 0) { gp.x += _d.x * speed * dt; gp.z += _d.z * speed * dt; gp.x = clamp(gp.x, -12, 12); gp.z = clamp(gp.z, -26, 6); }
      gp.y = groundY(gp.x, gp.z) - legsDead * 0.22;
      updateLegs(dt, speed !== 0, dir.multiplyScalar(Math.sign(speed || 1)));
      if (!G.dead.turret) { const rel = Math.atan2(P.pos.x - gp.x, P.pos.z - gp.z) - G.yaw; let r = Math.atan2(Math.sin(rel), Math.cos(rel)); let cur = garm.turret.rotation.y; let dd = r - cur; dd = Math.atan2(Math.sin(dd), Math.cos(dd)); garm.turret.rotation.y = cur + dd * Math.min(1, dt * (busy ? 3 : 1.5)); }
      // 巨人の部位ゲージ(部位ごとに速度が違う)
      for (const p of PARTS) {
        if (G.dead[p.id] || G.casting[p.id]) continue;
        if (p.id === 'turret' && G.dead.turret) continue;
        G.pg[p.id] = Math.min(1, G.pg[p.id] + dt / p.period());
        if (G.pg[p.id] >= 1) startCast(p.id);
      }
    }
    garm.legs.forEach(Lg => { if (!Lg.dead) return; Lg.fxT = (Lg.fxT || 0) - dt; const w = garm.group.localToWorld(Lg.kneeW.clone()); const heat = 0.45 + 0.35 * Math.sin(time * 9 + Lg.hip.x);
      for (const m of garm.partMats[Lg.name]) { m.emissive = m.emissive || new THREE.Color(); m.emissive.setRGB(1, 0.2, 0.05).multiplyScalar(heat); }
      if (Lg.fxT <= 0 && dt > 0) { Lg.fxT = 0.14; puff(w.clone().add(V3(0, 0.3, 0)), 0x3a3032, 0.3, 1.1, 1.3, V3(R() * 0.6, 1.6, R() * 0.6), 0.2, 0.7); if (rnd() < 0.4) spark(w, 0xffa040); } });
    garm.update(time, dt);
    fx.forEach(f => { if (f.life <= 0) return; f.life -= dt; const u = 1 - f.life / f.max; if (f.life <= 0) { f.m.visible = false; return; } f.v.y += f.g * dt; f.m.position.addScaledVector(f.v, dt); f.m.scale.setScalar(lerp(f.s0, f.s1, Math.sqrt(u))); f.m.material.opacity = (f.op || 1) * (1 - u * u); });
    // カメラ: 停止中・移動指定中は固定(ドラッグ位置がずれないように)
    if (!paused) { const tgt = V3(lerp(P.pos.x, gpos().x, 0.3) * 0.5, 0, lerp(P.pos.z, gpos().z, 0.5) + 1.0 + (+Q.get('camz') || 2.0)); camTarget.lerp(tgt, Math.min(1, rdt * 2)); shake = Math.max(0, shake - rdt * 1.6); camTarget.x += (rnd() - 0.5) * shake * 0.6; camTarget.z += (rnd() - 0.5) * shake * 0.6; }
    popT += rdt; if (popT > 0.3) { popT = 0; flushPops(); }
    if (bannerT > 0) { bannerT -= rdt; if (bannerT <= 0) $('banner').className = ''; }
    updateReticle(); updateGhost(); updateHud(); if (P.mode !== 'none') layoutSheet();
  }
  const playerScreen = () => screenOf(P.pos);
  return { update, G, P, PARTS, GUNS, TUNE, KINDS, units, log, teles, bullets, timeline, etaOf, threatEta, accFor, calcHit, openMenu, closeMenu, commitMove, commitShoot, screenOf, playerScreen, groundAt, moveCost, get halted() { return halted; }, get haltedFor() { return haltedFor; } };
}
