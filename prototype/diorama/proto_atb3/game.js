// ATB3: 3機同時操作の半リアルタイム(ATB)戦闘。各機が独立ゲージ。いずれかが満タンになったら全体が完全停止(dt=0)し、その機体のメニューを出す。
// 同時に満タンなら順番(キュー)で1機ずつ停止中に処理。行動は 移動/射撃/待機 の3つだけ。メニューは該当機の足元近くに出す。
import * as THREE from 'three';
import { terrainH, mulberry } from './world.js';

const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const Q = new URLSearchParams(location.search);
const TUNE = {
  unitHp: 50, moveBase: 0.7, movePerU: 0.2, moveMax: 12, moveSpeed: 9,
  startWait: 1.5, stagger: 1.1, shutterOpenFor: 3.5, closedLeak: 0.08, regressMul: 1.0,
  waitWait: 0.8, focusK: 0.22,
  turretPeriod: 13.0, legPeriod: 40.0, corePeriod: 16.0, giantSpeed: 2.0,
  dmgShell: 32, dmgStomp: 34, dmgSweep: 36, dmgMissile: 14, partHpMul: 3.0, partArmorMul: 3.0, coreHpMul: 6.0,
};
for (const [k, v] of Q) if (k.startsWith('t_') && k.slice(2) in TUNE) TUNE[k.slice(2)] = +v;
const rnd = Q.has('seed') ? mulberry(+Q.get('seed')) : Math.random;
// 機体: gun=初期装備(撃つ前に切替可), wm=待ち倍率(大きいほど遅い), dm=1発の威力倍率
const UDEF = [
  { name: 'A', color: 0x4aa8ff, css: '#4aa8ff', gun: 'ar', wm: 1.0, dm: 1.0 },
  { name: 'B', color: 0x66e07a, css: '#66e07a', gun: 'sr', wm: 1.2, dm: 1.25 },
  { name: 'C', color: 0xff6ad0, css: '#ff6ad0', gun: 'ar', wm: 0.9, dm: 0.9 },
];
// 巨人の部位: speed=ゲージが満タンになる秒数の逆数。隣接は掃射の巻き込み先
const PARTS = [
  { id: 'turret', label: '砲塔', atk: '榴弾', hp: 130 * TUNE.partHpMul, armor: 140 * TUNE.partArmorMul, period: () => TUNE.turretPeriod, g0: 0.15, adj: ['core'] },
  { id: 'core', label: 'コア', atk: '斉射/薙払', hp: 560 * TUNE.coreHpMul, armor: 0, period: () => TUNE.corePeriod, g0: 0.3, adj: ['turret', 'legFL', 'legFR'] },
  { id: 'legFL', label: '前左脚', atk: '踏みつけ', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: () => TUNE.legPeriod, g0: 0.3, adj: ['legFR', 'legBL'] },
  { id: 'legFR', label: '前右脚', atk: '踏みつけ', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: () => TUNE.legPeriod, g0: 0.4, adj: ['legFL', 'legBR'] },
  { id: 'legBL', label: '後左脚', atk: '踏みつけ', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: () => TUNE.legPeriod, g0: 0.5, adj: ['legFL', 'legBR'] },
  { id: 'legBR', label: '後右脚', atk: '踏みつけ', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: () => TUNE.legPeriod, g0: 0.2, adj: ['legFR', 'legBL'] },
];
// 銃: wait=撃った後の次ゲージまでの秒数(速い/遅い), shots=手数, rate=連射/秒, dmg=1発, aM=装甲倍率, leak=装甲越しにHPへ, eM=露出時HP倍率
// acc=[通常,継ぎ目,掃射] の基礎命中, regress=命中1発あたり部位ゲージを戻す量
const GUNS = {
  ar: { label: 'アサルト', model: 'mg', wait: 1.7, shots: 5, rate: 7, dmg: 9, aM: 1.3, leak: 0.1, eM: 1.2, acc: [0.74, 0.36, 0.46], regress: 0.04, note: '' },
  sr: { label: 'スナイパー', model: 'sr', wait: 3.4, shots: 1, rate: 1, dmg: 70, aM: 0.5, leak: 0.1, eM: 3.0, coreEM: 2.5, acc: [0.70, 0.60, 0.40], regress: 0.30, note: '' },
};
const AIMS = { normal: { label: '通常' } };   // 狙い方の選択は廃止(常に通常)

// 巨人の攻撃(予兆つき)
const KINDS = {
  shell: { name: '榴弾', warn: 2.4 }, stomp: { name: '踏みつけ', warn: 2.4 },
  volley: { name: 'ミサイル斉射', warn: 2.0, opens: true }, sweep: { name: '薙ぎ払い', warn: 2.8, opens: true },
};

export function createGame({ scene, cam, camTarget, camYaw = 0, garm, players, stage, garmStart, starts }) {
  const G = { hp: {}, max: {}, armor: {}, armorMax: {}, dead: {}, pg: {}, casting: {}, pos: garmStart.clone(), yaw: 0, shutterT: 0, open: 0, over: false, win: false, coreNext: 'volley', tgtPos: V3() };
  PARTS.forEach(p => { G.hp[p.id] = p.hp; G.max[p.id] = p.hp; G.armor[p.id] = p.armor; G.armorMax[p.id] = p.armor; G.dead[p.id] = false; G.pg[p.id] = p.g0; G.casting[p.id] = 0; });
  const units = UDEF.map((d, i) => ({ ...d, idx: i, player: players[i], pos: starts[i].clone(), yaw: Math.PI, lean: 0, hp: TUNE.unitHp, t: 0, wait: TUNE.startWait + i * TUNE.stagger, ready: false, exec: null,
    sel: { gun: d.gun, part: 'legFL', aim: 'normal' }, dead: false, fxT: 0, shots: 0, moves: 0, waits: 0 }));
  // P: 現在メニューを出している機体(cur=-1ならなし) と 待機キュー(同時に満タンになった順)
  const P = { cur: -1, queue: [], mode: 'none', ghost: null, maxQueue: 0 };
  const unit = () => units[P.cur];
  const log = []; const L = (ev, o = {}) => { log.push({ t: +time.toFixed(2), ev, ...o }); };
  const groundY = (x, z) => terrainH(x, z);
  let shake = 0, time = 0, halted = false, haltedFor = 0;
  const $ = (id) => document.getElementById(id);
  const alive = () => units.filter(u => !u.dead);
  const aimPoint = (u) => (u.exec && u.exec.type === 'move') ? u.exec.to : u.pos;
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
  function hurtUnit(u, n, src) {
    if (G.over || u.dead) return;
    u.hp = Math.max(0, u.hp - n); shake = Math.max(shake, 0.4);
    const el = $('hurt'); el.style.opacity = 0.5; setTimeout(() => el.style.opacity = 0, 160);
    L('hurt', { n, src, hp: u.hp, unit: u.name });
    if (u.hp <= 0) destroyUnit(u);
  }
  function destroyUnit(u) {
    u.dead = true; u.exec = null; u.ready = false; u.t = 0; P.queue = P.queue.filter(i => i !== u.idx);
    explosion(u.pos.clone().add(V3(0, 1, 0)), 3); L('destroyed', { unit: u.name });
    u.player.root.traverse(o => { if (o.isMesh && o.material && o.material.color && !o.material.isMeshBasicMaterial) o.material.color.multiplyScalar(0.3); });
    for (let i = 0; i < 4; i++) puff(u.pos.clone().add(V3(R(), 1, R())), 0x3a3032, 0.4, 1.4, 1.3, V3(R(), 1.6, R()), 0.2, 0.7);
    if (units.every(x => x.dead)) finish(false);
  }
  function finish(win) {
    if (G.over) return; G.over = true; G.win = win;
    L(win ? 'WIN' : 'LOSE', { alive: alive().length });
    const eb = $('endbox'); eb.className = win ? 'win' : 'lose'; eb.style.display = 'flex';
    P.queue = []; P.cur = -1; closeMenu();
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
    if (id === 'core') { finish(true); explosion(w.clone().add(V3(1, 1, 1)), 5); return; }
    if (id.startsWith('leg')) { const Lg = garm.legs.find(l => l.name === id); Lg.dead = true; for (const m of garm.partMats[id]) m.color.setHex(0x1e1a1a); }
    units.forEach(autoSel);
  }
  function autoSel(u) { if (!G.dead[u.sel.part]) return; const o = PARTS.filter(p => !G.dead[p.id]); if (o.length) u.sel.part = (o.find(p => p.id !== 'core') || o[0]).id; }

  // ---------- 弾 / ビーム ----------
  const bulletGeo = new THREE.BoxGeometry(0.07, 0.07, 1.4); bulletGeo.translate(0, 0, 0.7);
  const bullets = [];
  for (let i = 0; i < 80; i++) { const m = new THREE.Mesh(bulletGeo, new THREE.MeshBasicMaterial({ color: 0xfff0a0 })); m.visible = false; scene.add(m); bullets.push({ m, on: false, to: V3(), speed: 70, part: '', dmg: 0, hit: true }); }
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.06, 1, 5), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.9 })); beam.visible = false; scene.add(beam);
  let beamT = 0;
  const seg = (m, a, b) => { const d = b.clone().sub(a), len = d.length(); m.position.copy(a).addScaledVector(d, 0.5); m.scale.set(1, len, 1); m.quaternion.setFromUnitVectors(V3(0, 1, 0), d.normalize()); };
  const muzzleW = (u) => { const o = V3(0, 0, 0); u.player.gunMount.localToWorld(o); const f = V3(Math.sin(u.yaw), 0, Math.cos(u.yaw)); return o.addScaledVector(f, u.weapon === 'mg' ? 0.9 : 1.4).add(V3(0, 0.1, 0)); };
  function fireBullet(u, tp, part, gun, aim, hit) {
    const b = bullets.find(b => !b.on); if (!b) return;
    const from = muzzleW(u); b.to.copy(tp).add(hit ? V3(R() * 0.8, R() * 0.8, R() * 0.8) : V3(R() * 5 + (rnd() < 0.5 ? -2 : 2), 0, R() * 3));
    b.on = true; b.owner = u; b.part = part; b.gun = gun; b.aim = aim; b.hit = hit; b.dmg = GUNS[gun].dmg * u.dm * 1; b.m.visible = true; b.m.position.copy(from); b.m.lookAt(b.to); spark(from, 0xffd070);
  }
  function fireSR(u, tp, part, aim, hit) {
    const from = muzzleW(u); const to = hit ? tp : tp.clone().add(V3(R() * 5 + 2, 0, R() * 3)); seg(beam, from, to); beam.visible = true; beamT = 0.14; spark(to, 0xffffff); spark(to, 0xffa040); shake = Math.max(shake, 0.18);
    if (hit) damagePart(part, GUNS.sr.dmg * u.dm * 1, 'sr', aim); else pop(part).miss++;
  }

  // ---------- ガルムの攻撃(ゲージ満タンで予兆固定→発動) ----------
  const gpos = () => garm.group.position;
  const livingLegs = () => garm.legs.filter(l => !l.dead).length;
  // 狙い対象: 生存機の中で、攻撃元(部位)に最も近い機体。移動中の機体は移動先で判定
  function pickTarget(from) {
    let best = null, bd = 1e9; for (const u of alive()) { const ap = aimPoint(u); const d = Math.hypot(ap.x - from.x, ap.z - from.z); if (d < bd) { bd = d; best = u; } } return best;
  }
  function hitAll(test, n, src, tag) {
    const inside = alive().filter(u => test(u.pos)); L('impact', { src, tag, inside: inside.map(u => u.name) }); inside.forEach(u => hurtUnit(u, n, src));
  }
  function castShell() {
    const from = garm.turret.userData.muzzle.getWorldPosition(V3()); const tg = pickTarget(from); if (!tg) return 0.1;
    const ap = aimPoint(tg), tx = ap.x, tz = ap.z, r = 3.0; const to = V3(tx, groundY(tx, tz), tz); L('target', { part: 'turret', unit: tg.name });
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(0.5, 0), new THREE.MeshBasicMaterial({ color: 0xffa040 })); m.visible = false; scene.add(m);
    circleTele(tx, tz, r, KINDS.shell.warn, 'turret', () => { explosion(to, 2.8); hitAll(p => Math.hypot(p.x - tx, p.z - tz) < r, TUNE.dmgShell, '榴弾', 'shell'); }, { m, from, to, arc: 9, label: '榴弾', target: tg });
    return KINDS.shell.warn;
  }
  function castStomp(id) {
    const o = gpos(); const tg = pickTarget(garm.partWorld(id, V3())); if (!tg) return 0.1; const ap = aimPoint(tg), dir = V3(ap.x - o.x, 0, ap.z - o.z); const d = dir.length(); dir.normalize();
    const reach = Math.min(d, 10), tx = o.x + dir.x * reach, tz = o.z + dir.z * reach, r = 3.8; L('target', { part: id, unit: tg.name });
    garm.flashPart(id, 1);
    circleTele(tx, tz, r, KINDS.stomp.warn, id, () => { for (let i = 0; i < 12; i++) puff(V3(tx + Math.cos(i / 12 * 6.28) * r * 0.9, groundY(tx, tz) + 0.3, tz + Math.sin(i / 12 * 6.28) * r * 0.9), 0xd8b090, 0.3, 1.6, 0.6, V3(0, 1, 0)); shake = 0.6; hitAll(p => Math.hypot(p.x - tx, p.z - tz) < r, TUNE.dmgStomp, '踏みつけ', 'stomp'); }, { label: '踏みつけ', target: tg });
    return KINDS.stomp.warn;
  }
  function castCore() {
    const kind = G.coreNext; G.coreNext = kind === 'volley' ? 'sweep' : 'volley'; const o = gpos(); const tg = pickTarget(o); if (!tg) return 0.1; const ap = aimPoint(tg); L('target', { part: 'core', unit: tg.name, kind });
    if (kind === 'sweep') {
      const yaw = Math.atan2(ap.x - o.x, ap.z - o.z); const ox = o.x + Math.sin(yaw) * 2.2, oz = o.z + Math.cos(yaw) * 2.2;
      const t = sectorTele(ox, oz, yaw, 17, 0.42, KINDS.sweep.warn, 'core', () => { arc(t); hitAll(p => inTele(t, p), TUNE.dmgSweep, '薙ぎ払い', 'sweep'); openShutter(); });
      t.label = '薙ぎ払い'; t.target = tg; G.turretLock = KINDS.sweep.warn; return KINDS.sweep.warn;
    }
    for (let i = 0; i < 5; i++) {
      const a = rnd() * 6.28, d = i === 0 ? 0 : 1 + rnd() * 3.2; const tx = clamp(ap.x + Math.cos(a) * d, -12, 12), tz = clamp(ap.z + Math.sin(a) * d, -16, 18);
      const warn = KINDS.volley.warn + i * 0.35; const from = V3(tx, 22, tz), to = V3(tx, groundY(tx, tz), tz);
      const m = new THREE.Mesh(new THREE.ConeGeometry(0.28, 1.5, 6).rotateX(Math.PI), new THREE.MeshBasicMaterial({ color: 0xe8e0d0 })); scene.add(m);
      circleTele(tx, tz, 2.0, warn, 'core', () => { explosion(to, 2.2); hitAll(p => Math.hypot(p.x - tx, p.z - tz) < 2.0, TUNE.dmgMissile, 'ミサイル', 'missile'); if (i === 0) openShutter(); }, { m, from, to, arc: 0, fall: true, label: 'ミサイル', target: i === 0 ? tg : null });
    }
    return KINDS.volley.warn + 4 * 0.35;
  }
  function arc(t) { for (let i = 0; i < 7; i++) { const a = t.yaw + (i / 6 - 0.5) * t.half * 2, d = t.range * (0.6 + rnd() * 0.35); puff(V3(t.x + Math.sin(a) * d, groundY(t.x, t.z) + 0.5, t.z + Math.cos(a) * d), 0xffb04a, 0.4, 2.2, 0.4, V3(0, 2, 0)); } shake = Math.max(shake, 0.35); }
  function openShutter() { G.shutterT = TUNE.shutterOpenFor; L('shutter_open'); }
  function startCast(id) {
    let dur = 0;
    if (id === 'turret') dur = castShell(); else if (id === 'core') dur = castCore(); else dur = castStomp(id);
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

  // ---------- 機体の行動 ----------
  const dist2 = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
  const moveCost = (u, d) => (TUNE.moveBase + d * TUNE.movePerU) * u.wm;
  function clampTarget(u, p) {
    const o = u.pos; let dx = p.x - o.x, dz = p.z - o.z; const d = Math.hypot(dx, dz);
    if (d > TUNE.moveMax) { dx *= TUNE.moveMax / d; dz *= TUNE.moveMax / d; }
    const gp = gpos(); const out = V3(clamp(o.x + dx, -11, 11), 0, clamp(o.z + dz, -15, 17));
    const gd = dist2(out, gp); if (gd < 6.5) { const k = 6.5 / Math.max(gd, 1e-3); out.x = gp.x + (out.x - gp.x) * k; out.z = gp.z + (out.z - gp.z) * k; }
    out.y = groundY(out.x, out.z); return out;
  }
  function released(u) { u.ready = false; P.cur = -1; closeMenu(); advanceQueue(); }
  function commitMove() {
    const u = unit(); if (!u || !P.ghost) return; const to = P.ghost.clone(); const d = dist2(to, u.pos); if (d < 0.8) return;
    const cost = moveCost(u, d); u.exec = { type: 'move', from: u.pos.clone(), to, t: 0, dur: d / TUNE.moveSpeed, wait: cost }; u.moves++; L('move', { unit: u.name, d: +d.toFixed(1), wait: +cost.toFixed(2), teleBefore: threatEta(u.pos) });
    released(u);
  }
  function commitShoot(part) {
    const u = unit(); if (!u) return; const s = u.sel; if (part) s.part = part; if (G.dead[s.part]) { autoSel(u); return; }
    const g = GUNS[s.gun]; u.weapon = g.model; u.player.setWeapon(g.model);
    u.exec = { type: 'shoot', gun: s.gun, part: s.part, aim: 'normal', acc: accFor(s), t: 0, shots: 0, wait: g.wait * u.wm };
    u.shots++; L('shoot', { unit: u.name, gun: s.gun, part: s.part, acc: +accFor(s).toFixed(2), threat: threatEta(u.pos) }); released(u);
  }
  function commitWait() {
    const u = unit(); if (!u) return; u.exec = null; u.t = 0; u.wait = TUNE.waitWait * u.wm; u.waits++; L('wait', { unit: u.name, wait: +u.wait.toFixed(2) }); released(u);
  }
  function accFor(s) { return clamp(GUNS[s.gun].acc[0], 0.05, 0.97); }
  function sweepTargets(part) { return [part, ...PARTS.find(p => p.id === part).adj.filter(a => !G.dead[a])].slice(0, 3); }
  function updateExec(u, dt) {
    const e = u.exec; if (!e) return;
    if (e.type === 'move') {
      e.t += dt; const k = Math.min(1, e.t / e.dur); u.pos.lerpVectors(e.from, e.to, k * k * (3 - 2 * k)); u.lean = Math.min(u.lean + dt * 8, 1);
      u.yaw = lerp(u.yaw, Math.atan2(e.to.x - e.from.x, e.to.z - e.from.z), Math.min(1, dt * 10));
      if (k >= 1) { u.exec = null; u.t = 0; u.wait = e.wait; }
      return;
    }
    const g = GUNS[e.gun];
    e.t += dt;
    const hitRoll = () => rnd() < e.acc;
    const pick = () => e.aim === 'sweep' ? (rnd() < 0.5 ? e.part : sweepTargets(e.part)[1 + (rnd() * (sweepTargets(e.part).length - 1) | 0)] || e.part) : e.part;
    if (e.gun === 'sr') {
      if (!e.fired && e.t >= 0.3) { e.fired = true; const pt = pick(); fireSR(u, garm.partWorld(pt, V3()), pt, e.aim, hitRoll()); }
      if (e.fired && e.t >= 0.6) finishShoot(u, e);
    } else {
      const want = Math.min(Math.floor(e.t * g.rate) + 1, g.shots);
      while (e.shots < want) { e.shots++; const pt = pick(); fireBullet(u, garm.partWorld(pt, V3()), pt, e.gun, e.aim, hitRoll()); }
      if (e.shots >= g.shots && !bullets.some(b => b.on && b.owner === u)) finishShoot(u, e);
    }
  }
  function finishShoot(u, e) { u.exec = null; u.t = 0; u.wait = e.wait; }
  // 停止中のキュー: 同時に満タンの機体を1機ずつ
  function advanceQueue() {
    if (P.cur >= 0 || G.over) return;
    while (P.queue.length) { const i = P.queue.shift(); const u = units[i]; if (u.dead || !u.ready) continue; P.cur = i; openMenu('root'); L('menu', { unit: u.name, queued: P.queue.length }); return; }
  }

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
  function setGhost(w) { P.ghost = clampTarget(unit(), w); updateHud(); }

  // ---------- ゴースト/移動線/操作中リング/狙われリング ----------
  const ghostMat = new THREE.MeshBasicMaterial({ color: 0x66ccff, transparent: true, opacity: 0.55, depthWrite: false, side: THREE.DoubleSide });
  const ghostRing = new THREE.Mesh(new THREE.RingGeometry(0.9, 1.25, 28).rotateX(-Math.PI / 2), ghostMat); ghostRing.visible = false; ghostRing.renderOrder = 6; scene.add(ghostRing);
  const ghostDisc = new THREE.Mesh(new THREE.CircleGeometry(0.9, 24).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x66ccff, transparent: true, opacity: 0.25, depthWrite: false })); ghostDisc.visible = false; ghostDisc.renderOrder = 6; scene.add(ghostDisc);
  const pathLine = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.05, 1), new THREE.MeshBasicMaterial({ color: 0x9fe0ff, transparent: true, opacity: 0.8 })); pathLine.visible = false; pathLine.renderOrder = 6; scene.add(pathLine);
  const rangeRing = new THREE.Mesh(new THREE.RingGeometry(TUNE.moveMax - 0.1, TUNE.moveMax, 56).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x9fe0ff, transparent: true, opacity: 0.25, depthWrite: false })); rangeRing.visible = false; rangeRing.renderOrder = 6; scene.add(rangeRing);
  const curRing = new THREE.Mesh(new THREE.RingGeometry(1.55, 1.68, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95, depthWrite: false })); curRing.visible = false; curRing.renderOrder = 7; scene.add(curRing);
  units.forEach(u => { u.markRing = new THREE.Mesh(new THREE.RingGeometry(1.9, 2.05, 36).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xff3418, transparent: true, opacity: 0.95, depthWrite: false })); u.markRing.visible = false; u.markRing.renderOrder = 7; scene.add(u.markRing); });
  const isMarked = (u) => !u.dead && teles.some(t => !t.done && t.target === u);
  function updateGhost() {
    const u = P.cur >= 0 ? unit() : null;
    if (u) { curRing.visible = true; curRing.position.set(u.pos.x, groundY(u.pos.x, u.pos.z) + 0.2, u.pos.z); curRing.material.color.setHex(u.color); } else curRing.visible = false;
    const on = P.mode === 'move' && !!u && !G.over;
    rangeRing.visible = on; if (on) rangeRing.position.set(u.pos.x, groundY(u.pos.x, u.pos.z) + 0.15, u.pos.z);
    const gv = on && !!P.ghost; ghostRing.visible = ghostDisc.visible = pathLine.visible = gv;
    units.forEach(x => { const m = isMarked(x); x.markRing.visible = m; if (m) { x.markRing.position.set(x.pos.x, groundY(x.pos.x, x.pos.z) + 0.25, x.pos.z); x.markRing.material.opacity = 0.55 + 0.4 * Math.sin(time * 14); } });
    if (!gv) return; const g = P.ghost, y = groundY(g.x, g.z) + 0.2;
    const danger = teles.some(t => !t.done && inTele(t, g, 0)); const col = danger ? 0xff5030 : 0x66ccff;
    ghostMat.color.setHex(col); ghostDisc.material.color.setHex(col); pathLine.material.color.setHex(danger ? 0xff9070 : 0x9fe0ff);
    ghostRing.position.set(g.x, y, g.z); ghostDisc.position.set(g.x, y, g.z);
    const a = u.pos, d = dist2(a, g); pathLine.position.set((a.x + g.x) / 2, y, (a.z + g.z) / 2); pathLine.scale.set(1, 1, Math.max(d, 0.01)); pathLine.rotation.y = Math.atan2(g.x - a.x, g.z - a.z);
  }

  // ---------- HUD ----------
  const ui = document.createElement('div'); ui.id = 'ui';
  ui.innerHTML = `
  <style>
  #ui{position:absolute;inset:0;pointer-events:none;color:#fff;font-weight:700;text-shadow:0 0 3px #000,0 1px 2px #000,0 0 8px rgba(0,0,0,.7)}
  #ui button{pointer-events:auto;font:inherit;color:#fff;border:1px solid rgba(255,255,255,.55);background:rgba(8,6,12,.10);border-radius:6px;touch-action:manipulation;padding:0;margin:0;text-shadow:0 0 3px #000,0 1px 2px #000,0 0 8px #000}
  .tb{display:block;height:3px;border-radius:2px;background:rgba(0,0,0,.5);overflow:hidden;box-shadow:0 0 2px #000}.tb i{display:block;height:100%;background:#5ab0ff}.tb.hot i{background:#ff7a4a}.tb.green i{background:#9fe870}
  /* 右上: 自機3体と巨人の攻撃部位のゲージ列(細いバー・数字なし) */
  #gc{position:absolute;right:6px;top:max(6px,env(safe-area-inset-top));width:118px;display:flex;flex-direction:column;gap:5px}
  .gr{display:flex;align-items:center;gap:5px;height:16px;font-size:9px;font-weight:600}
  .gr .ic{flex:none;width:14px;height:17px}.gr .ic svg{width:14px;height:17px;display:block;filter:drop-shadow(0 0 2px #000)}
  .gr .nm{flex:none;width:34px;text-align:right}
  .gr .tb{flex:1;height:4px}
  .un .tb i{background:var(--c)}.un.full .tb i{background:#fff0a0;box-shadow:0 0 4px #ffe070}
  .un.cur .ic{transform:scale(1.25)}.un.cur{filter:drop-shadow(0 0 3px #fff)}
  .un.hurt svg{fill:#ffa060 !important}.un.dead{opacity:.2}
  .un.mark svg{fill:#ff3418 !important;animation:soon2 .25s infinite alternate}
  .pt .tb i{background:linear-gradient(90deg,#d87a20,#ffc060)}
  .pt.cast{color:#ff8a6a;animation:soon2 .3s infinite alternate}.pt.cast .tb i{background:#ff4a2a}
  .pt.dead{opacity:.25}.pt.ex .nm{color:#ffd24a}.pt.sel .nm{text-decoration:underline}
  .sep{height:1px;background:rgba(255,255,255,.25);margin:1px 0}
  @keyframes soon2{to{opacity:.5}}
  /* 該当機の足元近くに出すメニュー(透明・細線) */
  #ring{position:absolute;inset:0;display:none;pointer-events:none}#ring button{position:absolute;transform:translate(-50%,-50%);width:66px;height:30px;min-height:0;font-size:12px;border-radius:15px;pointer-events:auto;background:rgba(8,6,12,.25) !important}#ring button.ex{color:#ffc060;border-color:#ffb02a !important}#ring button.off{opacity:.25}
  #menu{position:absolute;display:none;width:250px;pointer-events:none}
  #menu>*{pointer-events:auto}
  #ui.m-root #menu,#ui.m-gun #menu,#ui.m-part #menu,#ui.m-move #menu{display:block}
  .sec{display:none}#ui.m-root #s-root,#ui.m-gun #s-gun,#ui.m-part #s-part,#ui.m-move #s-move{display:block}
  .row{display:grid;gap:4px;margin-bottom:4px}
  .row button{min-height:40px;font-size:14px;line-height:1.15;padding:3px 2px}
  .row button small{display:block;margin:2px 6px 0}
  .row button.sel{background:rgba(255,210,74,.16);border-color:#ffd24a}
  .row button.off{opacity:.3}
  #s-root .row{grid-template-columns:repeat(3,1fr)}#s-root button{min-height:44px;font-size:15px}
  #r-gun{grid-template-columns:repeat(2,1fr)}#r-gun button{min-height:44px}
  #r-part{grid-template-columns:repeat(3,1fr)}#r-part button{min-height:44px;font-size:12px}
  #r-part small .tb+.tb{margin-top:2px}
  #mvinfo{margin:0 2px 6px;min-height:6px}.kv .tb{height:4px}
  #ret{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border:1px dashed #ffd24a;border-radius:50%;box-shadow:0 0 6px #000;opacity:.85}
  #hurt{position:absolute;inset:0;background:radial-gradient(transparent 45%,rgba(255,40,20,.8));opacity:0;transition:opacity .25s}
  #stopfx{position:absolute;inset:0;opacity:0;transition:opacity .2s;box-shadow:inset 0 0 0 2px rgba(120,190,255,.45),inset 0 0 50px rgba(60,120,220,.3)}
  #ui.stopped #stopfx{opacity:1}
  #endbox{position:absolute;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;gap:18px;pointer-events:auto}
  #endbox.win{background:rgba(60,44,6,.35)}#endbox.lose{background:rgba(20,4,4,.55)}
  #end{display:flex;gap:10px;min-height:4px}
  #endbox button{padding:8px 22px;font-size:22px}
  </style>
  <div id="stopfx"></div><div id="hurt"></div>
  <div id="gc"></div>
  <div id="ret"></div>
  <div id="menu">
    <div class="sec" id="s-root"><div class="row"><button data-m="move">移動</button><button data-m="shoot">射撃</button><button data-m="wait">待機</button></div></div>
    <div class="sec" id="s-gun"><div class="row" id="r-gun"></div><div class="row"><button id="gback">戻る</button></div></div>
    <div class="sec" id="s-part"><div class="row"><button id="pback">戻る</button></div></div>
    <div class="sec" id="s-move"><div id="mvinfo"></div><div class="row" style="grid-template-columns:1fr 2.2fr"><button id="mback">戻る</button><button id="mgo">決定</button></div></div>
  </div>
  <div id="endbox"><div id="end"></div><button id="again">↻</button></div>`;
  stage.querySelector('#hud').appendChild(ui);
  const gcEl = $('gc'), menuEl = $('menu'); const ringEl = document.createElement('div'); ringEl.id = 'ring'; ui.appendChild(ringEl);
  const ROBO = (c) => `<svg viewBox="0 0 20 24" fill="${c}"><rect x="6" y="1" width="8" height="6" rx="1.5"/><rect x="3" y="8" width="14" height="8" rx="1.5"/><rect x="0" y="8" width="3" height="8" rx="1"/><rect x="17" y="8" width="3" height="8" rx="1"/><rect x="5" y="17" width="4" height="6" rx="1"/><rect x="11" y="17" width="4" height="6" rx="1"/></svg>`;
  units.forEach(u => { const d = document.createElement('div'); d.className = 'gr un'; d.style.setProperty('--c', u.css); d.innerHTML = `<span class="ic">${ROBO(u.css)}</span><span class="tb"><i style="width:0"></i></span>`; gcEl.appendChild(d); u.el = d; u.elBar = d.querySelector('.tb i'); });
  gcEl.appendChild(Object.assign(document.createElement('div'), { className: 'sep' }));
  PARTS.forEach(p => { const d = document.createElement('div'); d.className = 'gr pt'; d.dataset.id = p.id; d.innerHTML = `<span class="nm">${p.label}</span><span class="tb"><i style="width:0"></i></span>`; gcEl.appendChild(d); p.el = d; p.elBar = d.querySelector('.tb i'); });
  Object.entries(GUNS).forEach(([id, g]) => { const b = document.createElement('button'); b.dataset.id = id; b.innerHTML = `${g.label}`; b.onclick = () => { if (P.cur >= 0) { unit().sel.gun = id; openMenu('part'); } }; $('r-gun').appendChild(b); });
  PARTS.forEach(p => { const b = document.createElement('button'); b.dataset.id = p.id; b.innerHTML = `${p.label}`; b.onclick = () => { if (!G.dead[p.id] && P.cur >= 0 && P.mode === 'part') { garm.setBlink(null); commitShoot(p.id); } }; const on = () => { if (!G.dead[p.id]) garm.setBlink(p.id); }; b.addEventListener('pointerdown', on); b.addEventListener('pointerenter', on); b.addEventListener('pointerleave', () => garm.setBlink(null)); ringEl.appendChild(b); });
  document.querySelectorAll('#s-root button').forEach(b => b.onclick = () => { if (P.cur < 0) return; if (b.dataset.m === 'wait') commitWait(); else if (b.dataset.m === 'shoot') openMenu('gun'); else openMenu('move'); });
  $('gback').onclick = () => openMenu('root'); $('pback').onclick = () => openMenu('gun'); $('mback').onclick = () => { P.ghost = null; openMenu('root'); };
  $('mgo').onclick = () => { if (P.cur >= 0 && P.mode === 'move') commitMove(); };
  $('again').onclick = () => location.reload();
  const MODES = ['m-root', 'm-gun', 'm-part', 'm-move'];
  function openMenu(m) { P.mode = m; ui.classList.remove(...MODES); if (m !== 'none') ui.classList.add('m-' + m); if (m === 'move') P.ghost = null; updateHud(); }
  function closeMenu() { P.mode = 'none'; ui.classList.remove(...MODES); P.ghost = null; }
  const tb = (f, c = '') => `<span class="tb ${c}"><i style="width:${(100 * clamp(f, 0, 1)).toFixed(0)}%"></i></span>`;
  const cache = {}; const setHtml = (el, h) => { const k = el.id || el.dataset.id; if (cache[k] !== h) { cache[k] = h; el.innerHTML = h; } };
  function placeMenu() {
    if (P.cur < 0) return; const u = unit(); const sp = screenOf(u.pos); const r = stage.getBoundingClientRect(); const w = 250;
    const h = menuEl.offsetHeight || 60; let x = clamp(sp.x - r.left - w / 2, 6, r.width - w - 6), y = sp.y - r.top + 26; if (y + h > r.height - 6) y = r.height - h - 6;
    menuEl.style.left = x + 'px'; menuEl.style.top = y + 'px';
    placeRing();
  }
  const ringAng = {};
  function placeRing() {
    const on = P.mode === 'part' && P.cur >= 0 && !G.over; ringEl.style.display = on ? 'block' : 'none'; if (!on) { garm.setBlink(null); return; }
    const r = stage.getBoundingClientRect(); const toS = (v) => { const p = v.clone().project(cam); return { x: (p.x * 0.5 + 0.5) * r.width, y: (-p.y * 0.5 + 0.5) * r.height }; };
    const ctr = toS(garm.partWorld('core', V3()).add(V3(0, 0.6, 0)));
    // 各部位の実位置の方向を基に、最小角度間隔を確保して円周上に並べる
    const ids = PARTS.map(p => p.id); const ang = ids.map(id => { const q = toS(garm.partWorld(id, V3())); return Math.atan2(q.y - ctr.y, q.x - ctr.x); });
    ang[ids.indexOf('core')] = Math.PI / 2; // コアは真下
    const order = ids.map((_, i) => i).sort((a, b) => ang[a] - ang[b]); const sep = 2 * Math.PI / ids.length * 0.9;
    for (let it = 0; it < 30; it++) for (let k = 0; k < order.length; k++) { const a = order[k], b = order[(k + 1) % order.length]; let d = ang[b] - ang[a]; if (k === order.length - 1) d += 2 * Math.PI; if (d < sep) { const m = (sep - d) / 2; ang[a] -= m * 0.5; ang[b] += m * 0.5; } }
    const R0 = 128; ringEl.querySelectorAll('button').forEach(b => { const i = ids.indexOf(b.dataset.id); let x = ctr.x + Math.cos(ang[i]) * R0, y = ctr.y + Math.sin(ang[i]) * R0 * 0.85; x = clamp(x, 36, r.width - 36); y = clamp(y, 40, r.height - 40); b.style.left = x + 'px'; b.style.top = y + 'px'; });
  }
  function updateHud() {
    const cu = P.cur >= 0 ? unit() : null;
    units.forEach(u => {
      const el = u.el; el.classList.toggle('dead', u.dead); el.classList.toggle('cur', cu === u); el.classList.toggle('hurt', !u.dead && u.hp < TUNE.unitHp * 0.5); el.classList.toggle('mark', isMarked(u)); el.classList.toggle('full', u.ready);
      u.elBar.style.width = (u.dead ? 0 : 100 * (u.exec ? 0 : clamp(u.t / u.wait, 0, 1))) + '%';
    });
    PARTS.forEach(p => {
      const id = p.id, d = G.dead[id], c = p.el; c.classList.toggle('dead', d); c.classList.toggle('cast', !!G.casting[id]); c.classList.toggle('sel', P.mode === 'part' && !!cu && cu.sel.part === id); c.classList.toggle('ex', !d && isExposed(id));
      const castFrac = G.casting[id] ? 1 - (etaOf(id) / Math.max(G.casting[id], 0.01)) : 0;
      p.elBar.style.width = (d ? 0 : G.casting[id] ? 100 * clamp(castFrac, 0, 1) : 100 * G.pg[id]) + '%';
    });
    ui.classList.toggle('stopped', P.cur >= 0 && !G.over);
    if (cu && P.mode === 'gun') $('r-gun').querySelectorAll('button').forEach(b => b.classList.toggle('sel', b.dataset.id === cu.sel.gun));
    if (cu && P.mode === 'part') ringEl.querySelectorAll('button').forEach(b => { const id = b.dataset.id; b.classList.toggle('sel', id === cu.sel.part); b.classList.toggle('off', G.dead[id]); b.disabled = G.dead[id]; b.classList.toggle('ex', !G.dead[id] && isExposed(id)); });
    if (cu && P.mode === 'move') {
      const th = P.ghost ? threatEta(P.ghost) : null; const d = P.ghost ? dist2(P.ghost, cu.pos) : 0;
      setHtml($('mvinfo'), P.ghost ? `<div class="kv">${tb(moveCost(cu, d) / 3.5, th !== null ? 'hot' : 'green')}</div>` : '');
      $('mgo').disabled = !P.ghost; $('mgo').style.opacity = P.ghost ? 1 : 0.4;
    }
  }
  updateHud();
  const ret = $('ret'), tmpV = V3();
  function updateReticle() {
    const cu = P.cur >= 0 ? unit() : null; const show = !!cu && P.mode === 'part' && !G.over; const id = cu ? cu.sel.part : '';
    ret.style.display = show && !G.dead[id] ? 'block' : 'none'; if (!show) return;
    const w = garm.partWorld(id, tmpV).clone().project(cam); const r = stage.getBoundingClientRect();
    ret.style.left = ((w.x * 0.5 + 0.5) * r.width) + 'px'; ret.style.top = ((-w.y * 0.5 + 0.5) * r.height) + 'px';
  }

  // ---------- 更新 ----------
  const _d = V3(); const camBase = V3();
  function update(rdt) {
    rdt = Math.min(rdt, 0.05);
    // 時間停止: メニュー表示中(または待機キューあり)は dt=0 で巨人・予兆・弾・各機ゲージ・シャッターまで全て止まる
    const paused = (P.cur >= 0 || P.queue.length > 0) && !G.over;
    const dt = (paused || window.__freeze) ? 0 : rdt;
    halted = paused; if (paused) haltedFor += rdt; else haltedFor = 0;
    time += dt; G.__t = time;
    // 各機ゲージ(実行中は溜まらない)。満タンになった順にキューへ
    if (!G.over) for (const u of units) if (!u.dead && !u.exec && !u.ready) { u.t += dt; if (u.t >= u.wait) { u.ready = true; u.t = u.wait; P.queue.push(u.idx); P.maxQueue = Math.max(P.maxQueue, P.queue.length); L('ready', { unit: u.name, q: P.queue.length }); } }
    advanceQueue();
    // 予兆
    for (let i = teles.length - 1; i >= 0; i--) {
      const t = teles[i]; t.t += dt; const k = Math.min(t.t / t.warn, 1);
      t.fill.scale.set(k, 1, k);
      const pulse = 0.6 + 0.4 * Math.sin(time * 18 * (0.5 + k)); t.g.children.forEach((c, j) => { if (j === 1) c.material.opacity = 0.55 + 0.4 * pulse * k; });
      if (t.m) { t.m.visible = true; if (t.fall) { t.m.position.lerpVectors(t.from, t.to, k * k); } else { t.m.position.lerpVectors(t.from, t.to, k); t.m.position.y += Math.sin(k * Math.PI) * t.arc; if (dt > 0 && rnd() < 0.5) puff(t.m.position, 0x5a4a4a, 0.25, 0.5, 0.5, null); } }
      if (!t.done && t.t >= t.warn) { t.done = true; if (t.m) t.m.visible = false; if (!G.over) t.onHit(); t.g.children.forEach(c => { c.material.color.setHex(0xffb070); c.material.opacity = Math.min(c.material.opacity, 0.45); }); }
      if (t.t >= t.warn + 0.18) { disposeTele(t); teles.splice(i, 1); }
    }
    for (const id in G.casting) if (G.casting[id] && !teles.some(t => t.owner === id && !t.done)) { G.casting[id] = 0; L('cast_end', { part: id }); }
    // 各機
    const tp = garm.partWorld('core', V3());
    for (const u of units) {
      if (u.dead) { u.lean = lerp(u.lean, 0, 0.1); u.fall = Math.min(1, (u.fall || 0) + dt * 2.5); u.player.root.position.copy(u.pos); u.player.root.rotation.z = u.fall * 1.45; u.player.root.rotation.y = u.yaw; u.fxT -= dt; if (u.fxT <= 0 && dt > 0) { u.fxT = 0.3; puff(u.pos.clone().add(V3(0, 0.8, 0)), 0x3a3032, 0.3, 1.0, 1.2, V3(R() * 0.5, 1.5, R() * 0.5), 0.2, 0.7); } continue; }
      if (u.exec) updateExec(u, dt);
      if (!u.exec || u.exec.type !== 'move') u.lean = Math.max(u.lean - dt * 5, 0);
      u.pos.y = groundY(u.pos.x, u.pos.z);
      if (!G.over) { const want = Math.atan2(tp.x - u.pos.x, tp.z - u.pos.z); if (!(u.exec && u.exec.type === 'move')) { let da = want - u.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); u.yaw += da * Math.min(1, dt * 10); } }
      const pl = u.player; pl.root.position.copy(u.pos); pl.root.rotation.y = u.yaw;
      pl.holder.rotation.x = u.lean * 0.45; pl.holder.position.y = -u.lean * 0.5; pl.root.scale.y = 1 - u.lean * 0.12;
    }
    bullets.forEach(b => { if (!b.on) return; const d = b.to.clone().sub(b.m.position), l = d.length(), s = b.speed * dt; if (l <= s) { b.on = false; b.m.visible = false; spark(b.to); if (b.hit) damagePart(b.part, b.dmg, b.gun, b.aim); else pop(b.part).miss++; } else b.m.position.addScaledVector(d, s / l); });
    if (beamT > 0) { beamT -= dt; beam.material.opacity = beamT / 0.14; if (beamT <= 0) beam.visible = false; }
    // ガルム
    G.shutterT = Math.max(0, G.shutterT - dt); G.open = lerp(G.open, G.shutterT > 0 ? 1 : 0, Math.min(1, dt * 6));
    garm.slats.forEach(s => { s.rotation.x = -0.95 + G.open * 0.75; });
    const al = alive();
    if (!G.over && al.length) {
      const c = al.reduce((a, u) => a.add(u.pos), V3()).multiplyScalar(1 / al.length);
      const gp = gpos(); _d.set(c.x - gp.x, 0, c.z - gp.z); const dist = _d.length(); _d.normalize();
      const busy = Object.values(G.casting).some(v => v > 0);
      const targetYaw = Math.atan2(_d.x, _d.z); let dy = targetYaw - G.yaw; dy = Math.atan2(Math.sin(dy), Math.cos(dy)); G.yaw += dy * Math.min(1, dt * (busy ? 0.4 : 1.2));
      garm.group.rotation.y = G.yaw;
      const legsDead = garm.legs.filter(l => l.dead).length;
      let speed = 0; const dir = V3(_d.x, 0, _d.z);
      if (!busy) { if (dist > 11) speed = TUNE.giantSpeed; else if (dist < 7.5) speed = -TUNE.giantSpeed * 0.7; }
      speed *= Math.max(0.12, 1 - legsDead * 0.27);
      G.speed = speed;
      if (speed !== 0) { gp.x += _d.x * speed * dt; gp.z += _d.z * speed * dt; gp.x = clamp(gp.x, -12, 12); gp.z = clamp(gp.z, -26, 6); }
      gp.y = groundY(gp.x, gp.z) - legsDead * 0.22;
      updateLegs(dt, speed !== 0, dir.multiplyScalar(Math.sign(speed || 1)));
      if (!G.dead.turret) { const rel = Math.atan2(c.x - gp.x, c.z - gp.z) - G.yaw; let r = Math.atan2(Math.sin(rel), Math.cos(rel)); let cur = garm.turret.rotation.y; let dd = r - cur; dd = Math.atan2(Math.sin(dd), Math.cos(dd)); garm.turret.rotation.y = cur + dd * Math.min(1, dt * (busy ? 3 : 1.5)); }
      for (const p of PARTS) {
        if (G.dead[p.id] || G.casting[p.id]) continue;
        G.pg[p.id] = Math.min(1, G.pg[p.id] + dt / p.period());
        if (G.pg[p.id] >= 1) startCast(p.id);
      }
    }
    garm.legs.forEach(Lg => { if (!Lg.dead) return; Lg.fxT = (Lg.fxT || 0) - dt; const w = garm.group.localToWorld(Lg.kneeW.clone()); const heat = 0.45 + 0.35 * Math.sin(time * 9 + Lg.hip.x);
      for (const m of garm.partMats[Lg.name]) { m.emissive = m.emissive || new THREE.Color(); m.emissive.setRGB(1, 0.2, 0.05).multiplyScalar(heat); }
      if (Lg.fxT <= 0 && dt > 0) { Lg.fxT = 0.14; puff(w.clone().add(V3(0, 0.3, 0)), 0x3a3032, 0.3, 1.1, 1.3, V3(R() * 0.6, 1.6, R() * 0.6), 0.2, 0.7); if (rnd() < 0.4) spark(w, 0xffa040); } });
    garm.update(time, dt);
    fx.forEach(f => { if (f.life <= 0) return; f.life -= dt; const k = 1 - f.life / f.max; if (f.life <= 0) { f.m.visible = false; return; } f.v.y += f.g * dt; f.m.position.addScaledVector(f.v, dt); f.m.scale.setScalar(lerp(f.s0, f.s1, Math.sqrt(k))); f.m.material.opacity = (f.op || 1) * (1 - k * k); });
    // カメラ: 通常は生存機の重心と巨人の間。メニュー中は該当機へ軽く寄る(移動指定中は固定)
    if (!paused) { const c = al.length ? al.reduce((a, u) => a.add(u.pos), V3()).multiplyScalar(1 / al.length) : G.pos; const tgt = V3(lerp(c.x, gpos().x, 0.3) * 0.5, 0, lerp(c.z, gpos().z, 0.5) + 1.0 + (+Q.get('camz') || 2.0)); camBase.copy(tgt); camTarget.lerp(tgt, Math.min(1, rdt * 2)); shake = Math.max(0, shake - rdt * 1.6); camTarget.x += (rnd() - 0.5) * shake * 0.6; camTarget.z += (rnd() - 0.5) * shake * 0.6; }
    else if (P.cur >= 0 && P.mode !== 'move') { const u = unit(); const f = V3(lerp(camBase.x, u.pos.x, TUNE.focusK), 0, lerp(camBase.z, u.pos.z, TUNE.focusK)); camTarget.lerp(f, Math.min(1, rdt * 4)); }
    for (const k in popAcc) delete popAcc[k];
    updateReticle(); updateGhost(); updateHud(); placeMenu();
  }
  const unitScreen = (i) => screenOf(units[i].pos);
  return { update, G, P, PARTS, GUNS, TUNE, KINDS, units, log, teles, bullets, timeline, etaOf, threatEta, accFor, calcHit, openMenu, closeMenu, commitMove, commitShoot, commitWait, screenOf, unitScreen, groundAt, moveCost, get halted() { return halted; }, get haltedFor() { return haltedFor; } };
}
