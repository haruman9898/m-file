// ATB4(ATB3の改修: 巨人の武装を 主砲/ガトリング/ミサイル に再設計): 3機同時操作の半リアルタイム(ATB)戦闘。各機が独立ゲージ。いずれかが満タンになったら全体が完全停止(dt=0)し、その機体のメニューを出す。
// 同時に満タンなら順番(キュー)で1機ずつ停止中に処理。行動は 移動/射撃/待機 の3つだけ。メニューは該当機の足元近くに出す。
import * as THREE from 'three';
import { terrainH, mulberry } from './world.js';

const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const Q = new URLSearchParams(location.search);
const TUNE = {
  unitHp: 60, moveBase: 0.7, movePerU: 0.2, moveMax: 18, giantR: 11, rearMul: 1.5, rearDot: -0.35, moveSpeed: 9,
  startWait: 1.5, stagger: 1.1, shutterOpenFor: 3.5, closedLeak: 0.5,
  waitWait: 0.8, focusK: 0.22,
  turretPeriod: 8.5, gatPeriod: 7.5, missilePeriod: 10.5, giantSpeed: 2.0,
  dmgShell: 48, dmgGatTick: 4.5, gatTicks: 8, gatDur: 1.6, dmgMissile: 21, partHpMul: 3.0, partArmorMul: 3.0, coreHpMul: 5.0,
  openAfterMissile: 4.2, openAfterGat: 3.2, fbCycle: 8, fbOpen: 4, wMul: 1.15,
  // 電磁ショック: 半径 shockR 内に shockDwell 秒とどまった機体がいて、充填済みなら発動
  stepDur: 1.0, stepLift: 1.5,   // 巨人の一歩の秒数と足の上がる高さ
  shockR: 14, shockDwell: 0.8, shockWarn: 3.5, shockCooldown: 7, dmgShock: 50,
  chaseStop: 9, gatRange: 19,
};
// 戦場: 機体が移動できる範囲と、ガルムが歩く範囲
const AREA = { x: 38, z0: -40, z1: 42 };
const GAREA = { x: 20, z0: -30, z1: 20 };
for (const [k, v] of Q) if (k.startsWith('t_') && k.slice(2) in TUNE) TUNE[k.slice(2)] = +v;
const rnd = Q.has('seed') ? mulberry(+Q.get('seed')) : Math.random;
// 機体: gun=初期装備(撃つ前に切替可), wm=待ち倍率(大きいほど遅い), dm=1発の威力倍率
const UDEF = [
  { name: 'A', color: 0x4aa8ff, css: '#4aa8ff', gun: 'ar', wm: 1.0, dm: 1.0 },
  { name: 'B', color: 0x66e07a, css: '#66e07a', gun: 'sr', wm: 1.2, dm: 1.25 },
  { name: 'C', color: 0xff6ad0, css: '#ff6ad0', gun: 'ar', wm: 0.9, dm: 0.9 },
];
// 巨人の部位。period があるものだけ攻撃ゲージを持つ(主砲/ガトリング/ミサイル)。脚とコアはゲージなし
const PARTS = [
  { id: 'turret', label: '主砲', atk: '榴弾', hp: 130 * TUNE.partHpMul * TUNE.wMul, armor: 140 * TUNE.partArmorMul * TUNE.wMul, period: () => TUNE.turretPeriod, g0: 0.2 },
  { id: 'gatling', label: 'ガトリング', atk: '連続弾幕', hp: 100 * TUNE.partHpMul * TUNE.wMul, armor: 110 * TUNE.partArmorMul * TUNE.wMul, period: () => TUNE.gatPeriod, g0: 0.4 },
  { id: 'missile', label: 'ミサイル', atk: '斉射', hp: 110 * TUNE.partHpMul * TUNE.wMul, armor: 120 * TUNE.partArmorMul * TUNE.wMul, period: () => TUNE.missilePeriod, g0: 0.25 },
  { id: 'core', label: 'コア', atk: '', hp: 560 * TUNE.coreHpMul, armor: 0, period: null, g0: 0 },
  { id: 'legFL', label: '前左脚', atk: '', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: null, g0: 0 },
  { id: 'legFR', label: '前右脚', atk: '', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: null, g0: 0 },
  { id: 'legBL', label: '後左脚', atk: '', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: null, g0: 0 },
  { id: 'legBR', label: '後右脚', atk: '', hp: 100 * TUNE.partHpMul, armor: 110 * TUNE.partArmorMul, period: null, g0: 0 },
];
const WEAPONS = PARTS.filter(p => p.period);
// 脚を壊した本数ごとの、巨人の移動速度の倍率(武器のゲージ速度は変わらない)
const LEG_MUL = [1, 0.75, 0.55, 0.38, 0.25];
// 銃: wait=撃った後の次ゲージまでの秒数(速い/遅い), shots=手数, rate=連射/秒, dmg=1発, aM=装甲倍率, leak=装甲越しにHPへ, eM=露出時HP倍率
// acc=[通常,継ぎ目,掃射] の基礎命中
const GUNS = {
  ar: { label: 'アサルト', model: 'mg', wait: 1.5, shots: 5, rate: 7, dmg: 14, aM: 1.3, leak: 0.1, eM: 1.2, acc: [0.74, 0.36, 0.46], note: '' },
  sr: { label: 'スナイパー', model: 'sr', wait: 3.0, shots: 1, rate: 1, dmg: 110, aM: 0.5, leak: 0.1, eM: 3.0, coreEM: 2.5, acc: [0.70, 0.60, 0.40], note: '' },
  // 肩のミサイル: 2発を撃つ。弾数の制限はなく、撃つと reload 秒は使えない。命中率は距離で変わらない
  msl: { label: 'ミサイル', wait: 4.0, shots: 2, dmg: 110, aM: 1.5, leak: 0.1, eM: 1.0, acc: [0.75, 0.75, 0.75], reload: 12, flight: 1.5, note: '' },
};
const AIMS = { normal: { label: '通常' } };   // 狙い方の選択は廃止(常に通常)

// 巨人の攻撃(予兆つき)
const KINDS = {
  shell: { name: '榴弾', warn: 2.4 }, volley: { name: 'ミサイル斉射', warn: 2.0 }, gat: { name: '連続弾幕', warn: 2.4 },
};

export function createGame({ scene, cam, camTarget, camYaw = 0, garm, players, stage, garmStart, starts }) {
  const G = { hp: {}, max: {}, armor: {}, armorMax: {}, dead: {}, pg: {}, casting: {}, pos: garmStart.clone(), yaw: 0, shutterT: 0, open: 0, over: false, win: false, tgtPos: V3(), moveMul: 1, legsDead: 0, speed: 0, shockCd: TUNE.shockCooldown };
  PARTS.forEach(p => { G.hp[p.id] = p.hp; G.max[p.id] = p.hp; G.armor[p.id] = p.armor; G.armorMax[p.id] = p.armor; G.dead[p.id] = false; G.pg[p.id] = p.g0; G.casting[p.id] = 0; });
  const units = UDEF.map((d, i) => ({ ...d, idx: i, player: players[i], pos: starts[i].clone(), yaw: Math.PI, lean: 0, hp: TUNE.unitHp, t: 0, wait: TUNE.startWait + i * TUNE.stagger, ready: false, exec: null,
    sel: { gun: d.gun, part: 'legFL', aim: 'normal' }, dead: false, fxT: 0, shots: 0, moves: 0, waits: 0, reload: 0 }));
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
  for (let i = 0; i < 100; i++) { const m = new THREE.Mesh(fxGeo, new THREE.MeshBasicMaterial({ color: 0xffaa44, transparent: true, depthWrite: false })); m.visible = false; scene.add(m); fx.push({ m, life: 0, max: 1, v: V3(), s0: 1, s1: 1, g: 0 }); }
  function puff(pos, color, s0, s1, life, vel, g = 0, op = 1) {
    const f = fx.find(f => f.life <= 0); if (!f) return null;
    f.amb = false; f.m.position.copy(pos); f.m.material.color.setHex(color); f.m.visible = true; f.life = f.max = life; f.op = op; f.s0 = s0; f.s1 = s1; f.g = g; if (vel) f.v.copy(vel); else f.v.set(0, 0, 0);
    return f;
  }
  // 損傷表現用の煙/火花: 同時数に上限(AMB_MAX)。爆発など他のFXの枠を食わない
  const AMB_MAX = 20; let ambN = 0;
  function ambPuff(pos, color, s0, s1, life, vel, g, op) { if (ambN >= AMB_MAX) return; const f = puff(pos, color, s0, s1, life, vel, g, op); if (f) { f.amb = true; ambN++; } }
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
  function cancelCast(owner) { for (let i = teles.length - 1; i >= 0; i--) if (teles[i].owner === owner && (!teles[i].done || teles[i].fire > 0)) { disposeTele(teles[i]); teles.splice(i, 1); } if (G.casting[owner]) { G.casting[owner] = 0; L('cancel', { part: owner }); } }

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
  const pop = (id) => popAcc[id] || (popAcc[id] = { a: 0, h: 0, x: false, b: false, miss: 0, hits: 0 });
  function damagePart(id, base, gunId, aim) {
    if (G.dead[id] || G.over) return;
    const r = calcHit(id, gunId, base, aim);
    G.armor[id] = r.armor; G.hp[id] = r.hp; garm.flashPart(id, 1);
    const a = pop(id); a.a += r.aDmg; a.h += r.hDmg; a.hits++; if (r.tag === 'exposed' && r.hDmg >= 50) a.x = true; if (r.tag === 'break') { a.b = true; const w = garm.partWorld(id); for (let i = 0; i < 4; i++) spark(w, 0x9ad0ff); }
    if (G.hp[id] <= 0) killPart(id); else refreshLook(id);
  }
  // 損傷表現: 耐久<70%黒ずみ / <40%火花+薄煙 / <15%黒煙+火花 / 破壊=黒焦げ。装甲が剥がれた部位は色味を変える
  const dmgStage = (id) => { if (G.dead[id]) return 4; const f = G.hp[id] / G.max[id]; return f < 0.15 ? 3 : f < 0.4 ? 2 : f < 0.7 ? 1 : 0; };
  const SOOT = [0, 0.4, 0.6, 0.78, 0.9];
  function refreshLook(id) { garm.setLook(id, { soot: SOOT[dmgStage(id)], rust: (G.armorMax[id] > 0 && G.armor[id] <= 0) ? 0.5 : 0, dead: !!G.dead[id] }); }
  function updateRate() { G.legsDead = garm.legs.filter(l => l.dead).length; G.moveMul = LEG_MUL[G.legsDead]; }
  function killPart(id) {
    G.dead[id] = true; const w = garm.partWorld(id); explosion(w, id === 'core' ? 4.5 : 2.4); L('partdead', { part: id });
    cancelCast(id); refreshLook(id);
    if (id === 'core') { finish(true); explosion(w.clone().add(V3(1, 1, 1)), 5); return; }
    if (id.startsWith('leg')) { const Lg = garm.legs.find(l => l.name === id); Lg.dead = true; updateRate(); L('legs', { dead: G.legsDead, moveMul: G.moveMul }); }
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
  const muzzleW = (u) => { u.player.kick(); return u.player.muzzle(V3()); };
  function fireBullet(u, tp, part, gun, aim, hit) {
    const b = bullets.find(b => !b.on); if (!b) return;
    const from = muzzleW(u); b.to.copy(tp).add(hit ? V3(R() * 0.8, R() * 0.8, R() * 0.8) : V3(R() * 5 + (rnd() < 0.5 ? -2 : 2), 0, R() * 3));
    b.on = true; b.owner = u; b.part = part; b.gun = gun; b.aim = aim; b.hit = hit; b.dmg = GUNS[gun].dmg * u.dm * rearBonus(u); b.m.visible = true; b.m.position.copy(from); b.m.lookAt(b.to); spark(from, 0xffd070);
  }
  function fireSR(u, tp, part, aim, hit) {
    const from = muzzleW(u); const to = hit ? tp : tp.clone().add(V3(R() * 5 + 2, 0, R() * 3)); seg(beam, from, to); beam.visible = true; beamT = 0.14; spark(to, 0xffffff); spark(to, 0xffa040); shake = Math.max(shake, 0.18);
    if (hit) damagePart(part, GUNS.sr.dmg * u.dm * rearBonus(u), 'sr', aim); else pop(part).miss++;
  }

  // ---------- 肩のミサイル(味方) ----------
  const mslGeo = new THREE.CylinderGeometry(0.11, 0.14, 0.8, 6).rotateX(Math.PI / 2);
  const shots = [];
  for (let i = 0; i < 16; i++) { const m = new THREE.Mesh(mslGeo, new THREE.MeshBasicMaterial({ color: 0xffffff })); m.visible = false; scene.add(m); shots.push({ m, on: false }); }
  function fireMissile(u, part, i, hit) {
    const o = shots.find(o => !o.on); if (!o) return;
    const from = u.player.muzzlePod(V3(), i);
    Object.assign(o, { on: true, t: 0, from, part, hit, dmg: GUNS.msl.dmg * u.dm * rearBonus(u), off: V3(R() * (hit ? 0.8 : 7), 0, R() * (hit ? 0.8 : 7)), bend: (i ? 1 : -1) * 2.5, trail: 0, prev: from.clone() });
    if (!hit) o.off.x += o.off.x < 0 ? -2 : 2;
    o.m.visible = true; o.m.position.copy(from); spark(from, 0xffd070); puff(from, 0xd8d0c8, 0.3, 1.2, 0.5, null, 0, 0.8);
  }
  function updateMissiles(dt) {
    for (const o of shots) {
      if (!o.on) continue; o.t += dt / GUNS.msl.flight; const k = Math.min(o.t, 1);
      const to = garm.partWorld(o.part, V3()).add(o.off); if (!o.hit) to.y = groundY(to.x, to.z);
      const p = o.from.clone().lerp(to, k * k * 0.6 + k * 0.4); p.y += Math.sin(k * Math.PI) * 5; p.x += Math.sin(k * Math.PI) * o.bend;
      if (dt > 0) { o.m.position.copy(p); o.m.lookAt(p.clone().add(p.clone().sub(o.prev))); o.prev.copy(p); o.trail -= dt; if (o.trail <= 0) { o.trail = 0.05; puff(p.clone(), 0xe8e0d8, 0.25, 0.9, 0.45, null, 0, 0.7); } }
      if (k >= 1) { o.on = false; o.m.visible = false; explosion(to, o.hit ? 1.3 : 1.0); if (o.hit) damagePart(o.part, o.dmg, 'msl', 'normal'); else pop(o.part).miss++; }
    }
  }

  // ---------- ガルムの攻撃(ゲージ満タンで予兆固定→発動) ----------
  const gpos = () => garm.group.position;
  const livingLegs = () => garm.legs.filter(l => !l.dead).length;
  // 狙い対象は武器ごとに違う。移動中の機体は移動先で判定
  //  主砲: いちばん多くの機体を巻き込める位置(同数なら、次に動けるのがいちばん遅い機体)
  //  ガトリング: 射程内でいちばん弱っている機体(同じなら近い方)
  //  ミサイル: いちばん遠い機体
  const distTo = (u, from) => { const ap = aimPoint(u); return Math.hypot(ap.x - from.x, ap.z - from.z); };
  const nextAct = (u) => u.ready ? 0 : u.exec ? (u.exec.type === 'move' ? u.exec.dur - u.exec.t : 0.6) + u.exec.wait : u.wait - u.t;
  const first = (list, cmp) => list.slice().sort(cmp)[0] || null;
  function pickTarget(id, from) {
    const al = alive();
    if (id === 'turret') { const n = (u) => al.filter(o => dist2(aimPoint(o), aimPoint(u)) < 3.0).length; return first(al, (a, b) => n(b) - n(a) || nextAct(b) - nextAct(a)); }
    if (id === 'gatling') { const inR = al.filter(u => distTo(u, from) <= TUNE.gatRange); return inR.length ? first(inR, (a, b) => a.hp - b.hp || distTo(a, from) - distTo(b, from)) : first(al, (a, b) => distTo(a, from) - distTo(b, from)); }
    return first(al, (a, b) => distTo(b, from) - distTo(a, from));
  }
  function hitAll(test, n, src, tag) {
    const inside = alive().filter(u => test(u.pos)); L('impact', { src, tag, inside: inside.map(u => u.name) }); inside.forEach(u => hurtUnit(u, n, src));
  }
  function castShell() {
    const from = garm.turret.userData.muzzle.getWorldPosition(V3()); const tg = pickTarget('turret', from); if (!tg) return 0.1;
    const ap = aimPoint(tg), tx = ap.x, tz = ap.z, r = 3.0; const to = V3(tx, groundY(tx, tz), tz); L('target', { part: 'turret', unit: tg.name });
    const m = new THREE.Mesh(new THREE.IcosahedronGeometry(0.5, 0), new THREE.MeshBasicMaterial({ color: 0xffa040 })); m.visible = false; scene.add(m);
    circleTele(tx, tz, r, KINDS.shell.warn, 'turret', () => { explosion(to, 2.8); hitAll(p => Math.hypot(p.x - tx, p.z - tz) < r, TUNE.dmgShell, '榴弾', 'shell'); }, { m, from, to, arc: 9, label: '榴弾', target: tg });
    return KINDS.shell.warn;
  }
  // ガトリング砲: 細い扇形の予兆 → 着弾後 gatDur 秒間 gatTicks 回、範囲内の全機へ小ダメージ(連続弾幕)
  function castGat() {
    const from = garm.gatMuzzle.getWorldPosition(V3()); const tg = pickTarget('gatling', from); if (!tg) return 0.1;
    const ap = aimPoint(tg); const yaw = Math.atan2(ap.x - from.x, ap.z - from.z); L('target', { part: 'gatling', unit: tg.name });
    const t = sectorTele(from.x, from.z, yaw, TUNE.gatRange, 0.17, KINDS.gat.warn, 'gatling', () => {});
    t.label = '連続弾幕'; t.target = tg; t.barrage = true; t.ticks = 0; t.tickT = 0; t.fire = 0; t.from = from;
    return KINDS.gat.warn;
  }
  function gatTick(t) {
    t.ticks++; shake = Math.max(shake, 0.12);
    hitAll(p => inTele(t, p), TUNE.dmgGatTick, 'ガトリング', 'gat');
    const y = groundY(t.x, t.z) + 0.5;
    for (let i = 0; i < 2; i++) { const d = 3 + rnd() * (t.range - 3), a = t.yaw + R() * t.half * 1.6; puff(V3(t.x + Math.sin(a) * d, y, t.z + Math.cos(a) * d), 0xffe08a, 0.3, 0.05, 0.22, V3(0, 1.5, 0), -4, 0.9); }
    puff(t.from, 0xfff0b0, 0.5, 0.1, 0.16, null, 0, 0.9);
  }
  // ミサイル: 発射と同時にシャッターが開く。複数の落下点(円形予兆)
  function castMissile() {
    const o = garm.partWorld('missile', V3()); const tg = pickTarget('missile', o); if (!tg) return 0.1; const ap = aimPoint(tg); L('target', { part: 'missile', unit: tg.name });
    for (let i = 0; i < 5; i++) {
      const a = rnd() * 6.28, d = i === 0 ? 0 : 1 + rnd() * 3.2; const tx = clamp(ap.x + Math.cos(a) * d, -AREA.x, AREA.x), tz = clamp(ap.z + Math.sin(a) * d, AREA.z0, AREA.z1);
      const warn = KINDS.volley.warn + i * 0.35; const from = o.clone(), to = V3(tx, groundY(tx, tz), tz);
      const m = new THREE.Mesh(new THREE.ConeGeometry(0.28, 1.5, 6).rotateX(Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xe8e0d0 })); scene.add(m);
      circleTele(tx, tz, 2.0, warn, 'missile', () => { explosion(to, 2.2); hitAll(p => Math.hypot(p.x - tx, p.z - tz) < 2.0, TUNE.dmgMissile, 'ミサイル', 'missile'); }, { m, from, to, arc: 0, fall: true, label: 'ミサイル', target: i === 0 ? tg : null });
    }
    for (let i = 0; i < 4; i++) puff(o.clone().add(V3(R(), 0.5, R())), 0xd8d0c0, 0.3, 1.2, 0.7, V3(R() * 1.5, 1.5, R() * 1.5), 0, 0.7);
    shake = Math.max(shake, 0.3); openShutter(TUNE.openAfterMissile);
    return KINDS.volley.warn + 4 * 0.35;
  }
  // 電磁ショック: 巨人の周囲全体。部位ではないので壊せない。予兆中は巨人が止まるので、範囲の外へ出れば避けられる
  const SHOCK_COL = 0x45c8ff, SHOCK_HOT = 0xd8f6ff;
  const ringGeo = new THREE.RingGeometry(TUNE.shockR - 0.22, TUNE.shockR, 72).rotateX(-Math.PI / 2);
  const shockRing = new THREE.Mesh(ringGeo, new THREE.MeshBasicMaterial({ color: SHOCK_COL, transparent: true, opacity: 0.2, depthWrite: false, depthTest: false })); shockRing.renderOrder = 4; scene.add(shockRing);
  const bolts = []; for (let i = 0; i < 48; i++) { const m = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 1, 4), new THREE.MeshBasicMaterial({ color: SHOCK_HOT, transparent: true, depthWrite: false })); m.visible = false; scene.add(m); bolts.push({ m, life: 0 }); }
  function bolt(a, b, life) { const o = bolts.find(o => o.life <= 0); if (!o) return; o.life = life; o.m.visible = true; seg(o.m, a, b); }
  function discharge(x, z) {
    for (let i = 0; i < 8; i++) {
      const a = i / 8 * 6.283 + R() * 0.5; let p = V3(x, groundY(x, z) + 3.5, z);
      for (let k = 1; k <= 5; k++) { const d = TUNE.shockR * k / 5, aa = a + R() * 0.35, q = V3(x + Math.sin(aa) * d, 0, z + Math.cos(aa) * d); q.y = groundY(q.x, q.z) + (k === 5 ? 0.3 : 1 + rnd() * 2); bolt(p, q, 0.3 + rnd() * 0.2); p = q; }
      spark(p, SHOCK_HOT); puff(p, SHOCK_COL, 0.6, 1.8, 0.35, null, 0, 0.8);
    }
    shake = Math.max(shake, 0.8);
  }
  function castShock() {
    const g = gpos(), x = g.x, z = g.z, warn = TUNE.shockWarn;
    const t = circleTele(x, z, TUNE.shockR, warn, 'shock', () => { discharge(x, z); G.shockCd = TUNE.shockCooldown; hitAll(p => Math.hypot(p.x - x, p.z - z) < TUNE.shockR, TUNE.dmgShock, '電磁ショック', 'shock'); }, { label: '電磁ショック', flash: SHOCK_HOT });
    t.g.children.forEach(c => c.material.color.setHex(SHOCK_COL)); t.g.children[0].material.opacity = 0.12; t.fill.material.opacity = 0.24;
    G.casting.shock = warn; L('shock_warn', { warn });
  }
  function updateShock(dt) {
    const g = gpos();
    for (const u of alive()) u.near = Math.hypot(u.pos.x - g.x, u.pos.z - g.z) < TUNE.shockR ? (u.near || 0) + dt : 0;
    if (!G.casting.shock) {
      G.shockCd = Math.max(0, G.shockCd - dt);
      if (G.shockCd <= 0 && alive().some(u => u.near >= TUNE.shockDwell)) castShock();
    }
    shockRing.position.set(g.x, groundY(g.x, g.z) + 0.2, g.z);
    shockRing.material.opacity = G.over ? 0 : G.casting.shock ? 0 : G.shockCd <= 0 ? 0.55 : 0.18;
    if (G.casting.shock && dt > 0 && rnd() < 0.5) { const a = rnd() * 6.283, p = V3(g.x + Math.sin(a) * 4, g.y + 2 + rnd() * 3, g.z + Math.cos(a) * 4); spark(p, SHOCK_HOT); bolt(p, p.clone().add(V3(R() * 4, R() * 3, R() * 4)), 0.1); }
    for (const o of bolts) if (o.life > 0) { o.life -= dt; o.m.material.opacity = clamp(o.life / 0.2, 0, 1); if (o.life <= 0) o.m.visible = false; }
  }
  function openShutter(dur) { G.shutterT = Math.max(G.shutterT, dur); L('shutter_open', { dur }); }
  function startCast(id) {
    let dur = 0;
    if (id === 'turret') dur = castShell(); else if (id === 'gatling') dur = castGat(); else dur = castMissile();
    G.casting[id] = dur; G.pg[id] = 0; L('cast', { part: id, warn: +dur.toFixed(2) });
  }
  // 武器の次攻撃までの予測秒数(ゲージ分+予兆時間)。予兆中は残り。ゲージのない部位(コア/脚)は null
  const warnOf = (id) => id === 'turret' ? KINDS.shell.warn : id === 'gatling' ? KINDS.gat.warn : KINDS.volley.warn;
  function etaOf(id) {
    const p = WEAPONS.find(x => x.id === id); if (!p || G.dead[id]) return null;
    if (G.casting[id]) { const ts = teles.filter(t => t.owner === id && !t.done); return ts.length ? Math.min(...ts.map(t => t.warn - t.t)) : 0; }
    return (1 - G.pg[id]) * p.period() + warnOf(id);
  }
  const KIND_NAME = { turret: '榴弾', gatling: '連続弾幕', missile: 'ミサイル' };
  function timeline() { return WEAPONS.map(p => ({ id: p.id, eta: etaOf(p.id), cast: !!G.casting[p.id], name: KIND_NAME[p.id], label: p.label })).filter(x => x.eta !== null).sort((a, b) => a.eta - b.eta); }
  // 自機の現在位置に当たる(固定済み)予兆のうち最も早い着弾までの秒数
  function threatEta(pos = P.pos) { let m = null; for (const t of teles) if (!t.done && inTele(t, pos, 0)) { const r = t.warn - t.t; if (m === null || r < m) m = r; } return m; }

  // ---------- 脚の接地 ----------
  const feet = garm.legs.map(Lg => ({ L: Lg, w: V3(), stepping: false, t: 0, from: V3(), to: V3() }));
  function initFeet() { garm.group.updateMatrixWorld(true); feet.forEach(f => { const w = garm.group.localToWorld(f.L.rest.clone()); w.y = groundY(w.x, w.z); f.w.copy(w); }); }
  initFeet();
  function updateLegs(dt, moving, dir) {
    garm.group.updateMatrixWorld(true);
    feet.forEach((f, i) => {
      const Lg = f.L; const rest = garm.group.localToWorld(Lg.rest.clone()); rest.y = groundY(rest.x, rest.z);
      if (f.stepping) {
        f.t += dt / TUNE.stepDur; const u = Math.min(f.t, 1), e = u * u * (3 - 2 * u); f.w.lerpVectors(f.from, f.to, e); f.w.y = lerp(f.from.y, f.to.y, e) + Math.sin(u * Math.PI) * TUNE.stepLift;
        if (u >= 1) { f.stepping = false; for (let k = 0; k < 3; k++) puff(f.w.clone().add(V3(R() * 1.5, 0, R() * 1.5)), 0xc8a080, 0.4, 1.8, 0.9, V3(R(), 0.7, R()), 0, 0.7); shake = Math.max(shake, 0.16); }
      } else if (moving && !Lg.dead) {
        // 反対の対角の脚が上がっている間は待つ
        const otherUp = feet.some((o, j) => j !== i && j !== 3 - i && o.stepping);
        if (f.w.distanceTo(rest) > 1.0 && !otherUp) { f.stepping = true; f.t = 0; f.from.copy(f.w); f.to.copy(rest).addScaledVector(dir, 2.0); f.to.y = groundY(f.to.x, f.to.z); }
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
    const gp = gpos(); const out = V3(clamp(o.x + dx, -AREA.x, AREA.x), 0, clamp(o.z + dz, AREA.z0, AREA.z1));
    const gd = dist2(out, gp); if (gd < TUNE.giantR) { const k = TUNE.giantR / Math.max(gd, 1e-3); out.x = gp.x + (out.x - gp.x) * k; out.z = gp.z + (out.z - gp.z) * k; }
    out.y = groundY(out.x, out.z); return out;
  }
  // 経路: 巨人の円を横切るなら外周を回る中継点を1つ挟む
  function pathOf(a, b) {
    const g = gpos(), R0 = TUNE.giantR, dx = b.x - a.x, dz = b.z - a.z, L2 = dx * dx + dz * dz || 1e-6;
    const t = clamp(((g.x - a.x) * dx + (g.z - a.z) * dz) / L2, 0, 1), cx = a.x + dx * t, cz = a.z + dz * t;
    let nx = cx - g.x, nz = cz - g.z, nd = Math.hypot(nx, nz);
    if (nd >= R0 - 0.3) return [a.clone(), b.clone()];
    if (nd < 0.3) { nx = -dz; nz = dx; nd = Math.hypot(nx, nz) || 1; }
    const w = V3(g.x + nx / nd * (R0 + 2.5), 0, g.z + nz / nd * (R0 + 2.5)); w.y = groundY(w.x, w.z);
    return [a.clone(), w, b.clone()];
  }
  const pathLen = pts => { let l = 0; for (let i = 1; i < pts.length; i++) l += dist2(pts[i - 1], pts[i]); return l; };
  function released(u) { u.ready = false; P.cur = -1; closeMenu(); advanceQueue(); }
  function commitMove() {
    const u = unit(); if (!u || !P.ghost) return; const to = P.ghost.clone(); if (dist2(to, u.pos) < 0.8) return; const pts = pathOf(u.pos, to), d = pathLen(pts);
    const cost = moveCost(u, d); u.exec = { type: 'move', from: u.pos.clone(), to, pts, t: 0, dur: d / TUNE.moveSpeed, wait: cost }; u.moves++; L('move', { unit: u.name, d: +d.toFixed(1), wait: +cost.toFixed(2), teleBefore: threatEta(u.pos) });
    released(u);
  }
  function commitShoot(part) {
    const u = unit(); if (!u) return; const s = u.sel; if (part) s.part = part; if (G.dead[s.part]) { autoSel(u); return; }
    const g = GUNS[s.gun];
    if (s.gun === 'msl') { if (u.reload > 0) return; u.reload = g.reload; }
    else { u.weapon = g.model; u.player.setWeapon(g.model); }
    u.exec = { type: 'shoot', gun: s.gun, part: s.part, aim: 'normal', acc: accFor(s, u), t: 0, shots: 0, wait: g.wait * u.wm };
    u.shots++; L('shoot', { unit: u.name, gun: s.gun, part: s.part, acc: +accFor(s, u).toFixed(2), rear: rearBonus(u) > 1, threat: threatEta(u.pos) }); released(u);
    if (s.gun === 'msl') s.gun = u.weapon === 'sr' ? 'sr' : 'ar';   // 次に開いたときは手持ちの銃を選んだ状態に戻す
  }
  function commitWait() {
    const u = unit(); if (!u) return; u.exec = null; u.t = 0; u.wait = TUNE.waitWait * u.wm; u.waits++; L('wait', { unit: u.name, wait: +u.wait.toFixed(2) }); released(u);
  }
  // 距離補正: 近いほど当たる/遠いほど外れる。スナイパーは変化量が小さい
  const ACCD = { ar: { k0: 1.5, k1: 0.03, lo: 0.5, hi: 1.25 }, sr: { k0: 1.1, k1: 0.006, lo: 0.9, hi: 1.1 }, msl: { k0: 1, k1: 0, lo: 1, hi: 1 } };
  function distMul(u, part, gun) { const c = ACCD[gun], w = garm.partWorld(part, V3()); const d = Math.hypot(w.x - u.pos.x, w.z - u.pos.z); return clamp(c.k0 - c.k1 * d, c.lo, c.hi); }
  function accFor(s, u) { return clamp(GUNS[s.gun].acc[0] * (u ? distMul(u, s.part, s.gun) : 1), 0.05, 0.97); }
  // 背面判定: 巨人の正面(+z を yaw 回転)の逆側にいるとき威力ボーナス
  function rearBonus(u) { const gp = gpos(), dx = u.pos.x - gp.x, dz = u.pos.z - gp.z, d = Math.hypot(dx, dz) || 1; return (Math.sin(G.yaw) * dx + Math.cos(G.yaw) * dz) / d < TUNE.rearDot ? TUNE.rearMul : 1; }
  function sweepTargets(part) { return [part, ...PARTS.find(p => p.id === part).adj.filter(a => !G.dead[a])].slice(0, 3); }
  function updateExec(u, dt) {
    const e = u.exec; if (!e) return;
    if (e.type === 'move') {
      e.t += dt; const k = Math.min(1, e.t / e.dur); const kk = k * k * (3 - 2 * k); u.lean = Math.min(u.lean + dt * 8, 1);
      { const pts = e.pts, tot = pathLen(pts); let s = kk * tot, i = 1; while (i < pts.length - 1 && s > dist2(pts[i - 1], pts[i])) { s -= dist2(pts[i - 1], pts[i]); i++; }
        const a = pts[i - 1], b = pts[i], sl = dist2(a, b) || 1e-6, f = clamp(s / sl, 0, 1); u.pos.set(lerp(a.x, b.x, f), lerp(a.y, b.y, f), lerp(a.z, b.z, f));
        u.yaw = lerp(u.yaw, Math.atan2(b.x - a.x, b.z - a.z), Math.min(1, dt * 10)); }
      if (k >= 1) { u.exec = null; u.t = 0; u.wait = e.wait; }
      return;
    }
    const g = GUNS[e.gun];
    e.t += dt;
    const hitRoll = () => rnd() < e.acc;
    const pick = () => e.aim === 'sweep' ? (rnd() < 0.5 ? e.part : sweepTargets(e.part)[1 + (rnd() * (sweepTargets(e.part).length - 1) | 0)] || e.part) : e.part;
    if (e.gun === 'msl') {
      while (e.shots < g.shots && e.t >= 0.25 + e.shots * 0.25) { fireMissile(u, e.part, e.shots, hitRoll()); e.shots++; }
      if (e.t >= 0.9) finishShoot(u, e);
    } else if (e.gun === 'sr') {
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

  // 操作する機体が画面の端や外にいるときは、映る位置までカメラの注視点を寄せる(画面の右方向と下方向で判定)
  function keepOnScreen(tgt, p) {
    const c = Math.cos(camYaw), n = Math.sin(camYaw), dx = p.x - tgt.x, dz = p.z - tgt.z;
    const a = dx * c - dz * n, b = dx * n + dz * c, ea = a - clamp(a, -8, 8), eb = b - clamp(b, -10, 13);
    tgt.x += ea * c + eb * n; tgt.z += -ea * n + eb * c;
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
  const pathLine2 = new THREE.Mesh(pathLine.geometry, pathLine.material.clone()); pathLine2.visible = false; pathLine2.renderOrder = 6; scene.add(pathLine2);
  const rangeRing = new THREE.Mesh(new THREE.RingGeometry(TUNE.moveMax - 0.1, TUNE.moveMax, 56).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0x9fe0ff, transparent: true, opacity: 0.25, depthWrite: false })); rangeRing.visible = false; rangeRing.renderOrder = 6; scene.add(rangeRing);
  const curRing = new THREE.Mesh(new THREE.RingGeometry(2.3, 2.5, 40).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.95, depthWrite: false })); curRing.visible = false; curRing.renderOrder = 7; scene.add(curRing);
  units.forEach(u => { u.markRing = new THREE.Mesh(new THREE.RingGeometry(1.9, 2.05, 36).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({ color: 0xff3418, transparent: true, opacity: 0.95, depthWrite: false })); u.markRing.visible = false; u.markRing.renderOrder = 7; scene.add(u.markRing); });
  const isMarked = (u) => !u.dead && teles.some(t => (!t.done || t.fire > 0) && t.target === u);
  function updateGhost() {
    const u = P.cur >= 0 ? unit() : null;
    if (u) { curRing.visible = true; curRing.position.set(u.pos.x, groundY(u.pos.x, u.pos.z) + 0.2, u.pos.z); curRing.material.color.setHex(u.color); } else curRing.visible = false;
    const on = P.mode === 'move' && !!u && !G.over;
    rangeRing.visible = on; if (on) rangeRing.position.set(u.pos.x, groundY(u.pos.x, u.pos.z) + 0.15, u.pos.z);
    const gv = on && !!P.ghost; ghostRing.visible = ghostDisc.visible = pathLine.visible = gv; if (!gv) pathLine2.visible = false;
    units.forEach(x => { const m = isMarked(x); x.markRing.visible = m; if (m) { x.markRing.position.set(x.pos.x, groundY(x.pos.x, x.pos.z) + 0.25, x.pos.z); x.markRing.material.opacity = 0.55 + 0.4 * Math.sin(time * 14); } });
    if (!gv) return; const g = P.ghost, y = groundY(g.x, g.z) + 0.2;
    const danger = teles.some(t => !t.done && inTele(t, g, 0)); const col = danger ? 0xff5030 : 0x66ccff;
    ghostMat.color.setHex(col); ghostDisc.material.color.setHex(col); pathLine.material.color.setHex(danger ? 0xff9070 : 0x9fe0ff);
    ghostRing.position.set(g.x, y, g.z); ghostDisc.position.set(g.x, y, g.z);
    const pts = pathOf(u.pos, g); const seg2 = (m, a, b) => { m.position.set((a.x + b.x) / 2, y, (a.z + b.z) / 2); m.scale.set(1, 1, Math.max(dist2(a, b), 0.01)); m.rotation.y = Math.atan2(b.x - a.x, b.z - a.z); };
    seg2(pathLine, pts[0], pts[1]); pathLine2.visible = pts.length > 2; pathLine2.material.color.copy(pathLine.material.color); if (pts.length > 2) seg2(pathLine2, pts[1], pts[2]);
  }

  // ---------- HUD ----------
  const ui = document.createElement('div'); ui.id = 'ui';
  ui.innerHTML = `
  <style>
  #ui{position:absolute;inset:0;pointer-events:none;color:#fff;font-weight:700;text-shadow:0 0 3px #000,0 1px 2px #000,0 0 8px rgba(0,0,0,.7)}
  #ui button{pointer-events:auto;font:inherit;color:#fff;border:1px solid rgba(255,255,255,.55);background:rgba(8,6,12,.10);border-radius:6px;touch-action:manipulation;padding:0;margin:0;text-shadow:0 0 3px #000,0 1px 2px #000,0 0 8px #000}
  .tb{display:block;height:3px;border-radius:2px;background:rgba(0,0,0,.5);overflow:hidden;box-shadow:0 0 2px #000}.tb i{display:block;height:100%;background:#5ab0ff}.tb.hot i{background:#ff7a4a}.tb.green i{background:#9fe870}
  /* 右上: 自機3体と巨人の攻撃部位のゲージ列(細いバー・数字なし) */
  #gc{position:absolute;right:6px;top:max(6px,env(safe-area-inset-top));width:128px;display:flex;flex-direction:column;gap:5px}
  .gr{display:flex;align-items:center;gap:5px;height:16px;font-size:9px;font-weight:600}
  .gr .ic{flex:none;width:14px;height:17px}.gr .ic svg{width:14px;height:17px;display:block;filter:drop-shadow(0 0 2px #000)}
  .gr .nm{flex:none;width:44px;text-align:right;white-space:nowrap}
  .gr .tb{flex:1;height:4px}
  .un .tb i{background:var(--c)}.un.full .tb i{background:#fff0a0;box-shadow:0 0 4px #ffe070}
  .un.cur .ic{transform:scale(1.25)}.un.cur{filter:drop-shadow(0 0 3px #fff)}
  .un.hurt svg{fill:#ffa060 !important}.un.dead{opacity:.2}
  .un.mark svg{fill:#ff3418 !important;animation:soon2 .25s infinite alternate}
  .pt .tb i{background:linear-gradient(90deg,#d87a20,#ffc060)}
  .pt.cast{color:#ff8a6a;animation:soon2 .3s infinite alternate}.pt.cast .tb i{background:#ff4a2a}
  .pt.dead{display:none}
  .sep{height:1px;background:rgba(255,255,255,.25);margin:1px 0}
  @keyframes soon2{to{opacity:.5}}
  /* 該当機の足元近くに出すメニュー(透明・細線) */
  #ring{position:absolute;inset:0;display:none;pointer-events:none}#ring button{position:absolute;transform:translate(-50%,-50%);width:82px;height:42px;line-height:1.25;min-height:0;font-size:12px;border-radius:15px;pointer-events:auto;background:rgba(8,6,12,.25) !important}#ring button.ex{color:#ffc060;border-color:#ffb02a !important}#ring button.off{opacity:.25}
  #ring .pb{position:absolute;left:5px;right:5px;top:calc(100% + 3px);height:3px;display:flex;background:rgba(0,0,0,.55);border-radius:2px;overflow:hidden;box-shadow:0 0 2px #000;pointer-events:none}.pb i{display:block;height:100%}.pb .a{background:#5ab0ff}.pb .h{background:#ff4a3a}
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
  #r-gun{grid-template-columns:repeat(3,1fr)}#r-gun button small{display:block;font-size:10px;opacity:.9}#r-gun button:disabled{opacity:.4}#r-gun button{min-height:44px;font-size:14px;white-space:nowrap}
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
  const WICON = {
    turret: `<svg viewBox="0 0 20 24" fill="#ffc080"><rect x="2" y="13" width="16" height="8" rx="1.5"/><rect x="7" y="8" width="7" height="6" rx="1"/><rect x="9" y="0" width="3" height="10"/></svg>`,
    gatling: `<svg viewBox="0 0 20 24" fill="#ffc080"><rect x="3" y="14" width="14" height="8" rx="1.5"/><rect x="4" y="1" width="2.4" height="14"/><rect x="8.8" y="1" width="2.4" height="14"/><rect x="13.6" y="1" width="2.4" height="14"/></svg>`,
    missile: `<svg viewBox="0 0 20 24" fill="#ffc080"><rect x="2" y="9" width="16" height="13" rx="1.5"/><path d="M5 8 L7 1 L9 8Z M11 8 L13 1 L15 8Z"/></svg>` };
  WEAPONS.forEach(p => { const d = document.createElement('div'); d.className = 'gr pt'; d.dataset.id = p.id; d.innerHTML = `<span class="ic">${WICON[p.id]}</span><span class="nm">${p.label}</span><span class="tb"><i style="width:0"></i></span>`; gcEl.appendChild(d); p.el = d; p.elBar = d.querySelector('.tb i'); });
  const shockRow = document.createElement('div'); shockRow.className = 'gr pt'; shockRow.dataset.id = 'shock';
  shockRow.innerHTML = `<span class="ic"><svg viewBox="0 0 20 24" fill="#7fd8ff"><path d="M12 0 L3 14 H9 L7 24 L17 9 H11 Z"/></svg></span><span class="nm">電磁</span><span class="tb"><i style="width:0"></i></span>`; gcEl.appendChild(shockRow);
  const shockBar = shockRow.querySelector('.tb i'); shockBar.style.background = '#45c8ff';
  Object.entries(GUNS).forEach(([id, g]) => { const b = document.createElement('button'); b.dataset.id = id; b.innerHTML = `${g.label}`; b.onclick = () => { if (P.cur >= 0) { unit().sel.gun = id; openMenu('part'); } }; $('r-gun').appendChild(b); });
  PARTS.forEach(p => { const b = document.createElement('button'); b.dataset.id = p.id; b.innerHTML = `${p.label}<small class="hit" style="display:block;font-size:12px;color:#9fe8ff"></small><span class="pb"><i class="a"></i><i class="h"></i></span>`; p.hitEl = b.querySelector('.hit'); p.pbA = b.querySelector('.a'); p.pbH = b.querySelector('.h'); b.onclick = () => { if (!G.dead[p.id] && P.cur >= 0 && P.mode === 'part') { garm.setBlink(null); commitShoot(p.id); } }; const on = () => { if (!G.dead[p.id]) garm.setBlink(p.id); }; b.addEventListener('pointerdown', on); b.addEventListener('pointerenter', on); b.addEventListener('pointerleave', () => garm.setBlink(null)); ringEl.appendChild(b); });
  document.querySelectorAll('#s-root button').forEach(b => b.onclick = () => { if (P.cur < 0) return; if (b.dataset.m === 'wait') commitWait(); else if (b.dataset.m === 'shoot') openMenu('gun'); else openMenu('move'); });
  $('gback').onclick = () => openMenu('root'); $('pback').onclick = () => openMenu('gun'); $('mback').onclick = () => { P.ghost = null; openMenu('root'); };
  $('mgo').onclick = () => { if (P.cur >= 0 && P.mode === 'move') commitMove(); };
  $('again').onclick = () => location.reload();
  const MODES = ['m-root', 'm-gun', 'm-part', 'm-move'];
  function openMenu(m) { P.mode = m; ui.classList.remove(...MODES); if (m !== 'none') ui.classList.add('m-' + m); if (m === 'move') P.ghost = null; updateHud(); }
  function closeMenu() { P.mode = 'none'; ui.classList.remove(...MODES); P.ghost = null; ringEl.style.display = 'none'; garm.setBlink(null); }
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
    // 各部位の実位置の角度順に、45度(=360/8)間隔の8スロットへ割り当てる(最小間隔を保証)。はみ出す場合は円ごと平行移動
    const ids = PARTS.map(p => p.id), n = ids.length; const ang = ids.map(id => { const q = toS(garm.partWorld(id, V3())); return Math.atan2(q.y - ctr.y, q.x - ctr.x); });
    const order = ids.map((_, i) => i).sort((a, b) => ang[a] - ang[b]);
    let sx = 0, sy = 0; order.forEach((pi, k) => { const d = ang[pi] - k * 2 * Math.PI / n; sx += Math.cos(d); sy += Math.sin(d); }); const phi = Math.atan2(sy, sx);
    const R0 = 118, RY = 0.9, hw = 40, hh = 34;
    let cx = ctr.x, cy = ctr.y; cx = clamp(cx, hw + R0, r.width - hw - R0); cy = clamp(cy, hh + R0 * RY, r.height - hh - R0 * RY);
    const slot = new Array(n); order.forEach((pi, k) => { slot[pi] = phi + k * 2 * Math.PI / n; });
    ringEl.querySelectorAll('button').forEach(b => { const i = ids.indexOf(b.dataset.id); b.style.left = (cx + Math.cos(slot[i]) * R0).toFixed(1) + 'px'; b.style.top = (cy + Math.sin(slot[i]) * R0 * RY).toFixed(1) + 'px'; });
  }
  function updateHud() {
    const cu = P.cur >= 0 ? unit() : null;
    units.forEach(u => {
      const el = u.el; el.classList.toggle('dead', u.dead); el.classList.toggle('cur', cu === u); el.classList.toggle('hurt', !u.dead && u.hp < TUNE.unitHp * 0.5); el.classList.toggle('mark', isMarked(u)); el.classList.toggle('full', u.ready);
      u.elBar.style.width = (u.dead ? 0 : 100 * (u.exec ? 0 : clamp(u.t / u.wait, 0, 1))) + '%';
    });
    WEAPONS.forEach(p => {
      const id = p.id, d = G.dead[id], c = p.el; c.classList.toggle('dead', d); c.classList.toggle('cast', !!G.casting[id]);
      const castFrac = G.casting[id] ? (() => { const e = etaOf(id); return 1 - e / Math.max(G.casting[id], 0.01); })() : 0;
      p.elBar.style.width = (d ? 0 : G.casting[id] ? 100 * clamp(castFrac, 0, 1) : 100 * G.pg[id]) + '%';
    });
    { const c = G.casting.shock > 0; shockRow.classList.toggle('cast', c);
      const t = c ? teles.find(t => t.owner === 'shock') : null;
      shockBar.style.width = (100 * clamp(c ? (t ? t.t / t.warn : 1) : 1 - G.shockCd / TUNE.shockCooldown, 0, 1)) + '%'; }
    ui.classList.toggle('stopped', P.cur >= 0 && !G.over);
    if (cu && P.mode === 'gun') $('r-gun').querySelectorAll('button').forEach(b => { const id = b.dataset.id, g = GUNS[id]; b.classList.toggle('sel', id === cu.sel.gun);
      if (id === 'msl') { b.disabled = cu.reload > 0; const h = `${g.label}<small>${cu.reload > 0 ? `装填中 ${Math.ceil(cu.reload)}秒` : `${g.shots}発`}</small>`; if (b.innerHTML !== h) b.innerHTML = h; } });
    if (cu && P.mode === 'part') ringEl.querySelectorAll('button').forEach(b => { const id = b.dataset.id; b.classList.toggle('sel', id === cu.sel.part); b.classList.toggle('off', G.dead[id]); b.disabled = G.dead[id]; b.classList.toggle('ex', !G.dead[id] && isExposed(id));
      const p = PARTS.find(q => q.id === id), tot = p.hp + p.armor; p.pbA.style.width = '0%';
      const hl = G.dead[id] ? '' : `命中${Math.round(100 * accFor({ gun: cu.sel.gun, part: id }, cu))}%`; if (p.hitEl.textContent !== hl) p.hitEl.textContent = hl; p.pbH.style.width = (100 * (G.armor[id] + G.hp[id]) / tot).toFixed(1) + '%';
      if (id === 'core') { const lb = isExposed(id) ? 'コア 開' : 'コア 閉'; if (b.firstChild.nodeValue !== lb) b.firstChild.nodeValue = lb; } });
    if (cu && P.mode === 'move') {
      const th = P.ghost ? threatEta(P.ghost) : null; const d = P.ghost ? dist2(P.ghost, cu.pos) : 0;
      setHtml($('mvinfo'), P.ghost ? `<div class="kv">${tb(moveCost(cu, d) / 3.5, th !== null ? 'hot' : 'green')}</div>` : '');
      const can = !!P.ghost && d >= 0.8; $('mgo').disabled = !can; $('mgo').style.opacity = can ? 1 : 0.4;
    }
  }
  // 検証用デバッグ: ?dmg=turret:0.5,legFL:0.2 (耐久割合を強制) / ?strip=turret,legFL (装甲を剥がす) / ?kill=legFL,legBR (破壊済みにする)
  { const parse = (k) => (Q.get(k) || '').split(',').filter(Boolean);
    for (const e of parse('dmg')) { const [id, f] = e.split(':'); const ids = id === 'all' ? PARTS.filter(p => p.id !== 'core').map(p => p.id) : [id]; ids.forEach(i => { if (G.hp[i] !== undefined) G.hp[i] = G.max[i] * (+f); }); }
    for (const id of parse('strip')) if (G.armor[id] !== undefined) G.armor[id] = 0;
    for (const id of parse('kill')) if (id !== 'core' && G.hp[id] !== undefined) { G.hp[id] = 0; killPart(id); }
    PARTS.forEach(p => refreshLook(p.id)); updateRate(); }
  updateHud();
  const ret = $('ret'), tmpV = V3();
  function updateReticle() {
    const cu = P.cur >= 0 ? unit() : null; const show = !!cu && P.mode === 'part' && !G.over; const id = cu ? cu.sel.part : '';
    ret.style.display = show && !G.dead[id] ? 'block' : 'none'; if (!show) return;
    const w = garm.partWorld(id, tmpV).clone().project(cam); const r = stage.getBoundingClientRect();
    ret.style.left = ((w.x * 0.5 + 0.5) * r.width) + 'px'; ret.style.top = ((-w.y * 0.5 + 0.5) * r.height) + 'px';
  }

  // 損傷の煙/火花(段階2以上)。同時数は AMB_MAX で制限
  const dfx = {};
  function damageFx(dt) {
    if (dt <= 0 || G.over) return;
    for (const p of PARTS) {
      const id = p.id, st = dmgStage(id); if (st < 2) continue;
      dfx[id] = (dfx[id] === undefined ? rnd() * 1.0 : dfx[id]) - dt; if (dfx[id] > 0) continue;
      const w = garm.partWorld(id, V3());
      if (st === 2) { dfx[id] = 1.4 + rnd() * 1.4; ambPuff(w, 0x6a6060, 0.3, 1.0, 1.3, V3(R() * 0.4, 1.0, R() * 0.4), 0.1, 0.5); if (rnd() < 0.6) ambPuff(w.clone().add(V3(R(), R(), R())), 0xffd070, 0.12, 0.02, 0.22, V3(R() * 3, 1 + rnd() * 2, R() * 3), -9, 1); }
      else { dfx[id] = st === 3 ? 0.4 : 0.55; ambPuff(w, 0x1c1717, 0.3, 1.2, 1.5, V3(R() * 0.5, 1.8, R() * 0.5), 0.2, 0.75); if (rnd() < 0.5) ambPuff(w.clone().add(V3(R(), R(), R())), 0xffb050, 0.14, 0.02, 0.25, V3(R() * 3, 1 + rnd() * 2, R() * 3), -9, 1); }
    }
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
      if (t.m) { t.m.visible = true; if (t.fall) { t.m.position.lerpVectors(t.from, t.to, k * k); t.m.lookAt(t.to); } else { t.m.position.lerpVectors(t.from, t.to, k); t.m.position.y += Math.sin(k * Math.PI) * t.arc; if (dt > 0 && rnd() < 0.5) puff(t.m.position, 0x5a4a4a, 0.25, 0.5, 0.5, null); } }
      if (!t.done && t.t >= t.warn) { t.done = true; if (t.m) t.m.visible = false; if (!G.over) { t.onHit(); if (t.barrage) { t.fire = TUNE.gatDur; t.tickT = 0; L('barrage_start', { ticks: TUNE.gatTicks }); } }
        if (!t.barrage) t.g.children.forEach(c => { c.material.color.setHex(t.flash || 0xffb070); c.material.opacity = Math.min(c.material.opacity, 0.45); }); }
      if (t.fire > 0 && dt > 0) {   // ガトリング: 連続弾幕(ゲーム時間で等間隔に判定)
        t.fire -= dt; t.tickT -= dt;
        while (t.tickT <= 0 && t.ticks < TUNE.gatTicks) { t.tickT += TUNE.gatDur / TUNE.gatTicks; gatTick(t); }
        t.g.children.forEach((c, j) => { if (j === 1 || j === 2 || j === 3) c.material.opacity = 0.7 + 0.25 * Math.sin(time * 40); });
        if (t.fire <= 0) { t.fire = 0; openShutter(TUNE.openAfterGat); L('barrage_end', { ticks: t.ticks }); }
      }
      if (t.done && !(t.fire > 0) && t.t >= t.warn + 0.18) { disposeTele(t); teles.splice(i, 1); }
    }
    for (const id in G.casting) if (G.casting[id] && !teles.some(t => t.owner === id && (!t.done || t.fire > 0))) { G.casting[id] = 0; L('cast_end', { part: id }); }
    // 各機
    const tp = garm.partWorld('core', V3());
    for (const u of units) {
      if (u.dead) { u.lean = lerp(u.lean, 0, 0.1); u.fall = Math.min(1, (u.fall || 0) + dt * 2.5); u.player.root.position.copy(u.pos); u.player.root.rotation.z = u.fall * 1.45; u.player.root.rotation.y = u.yaw; u.player.animate({ dt, dead: true }); u.fxT -= dt; if (u.fxT <= 0 && dt > 0) { u.fxT = 0.3; puff(u.pos.clone().add(V3(0, 0.8, 0)), 0x3a3032, 0.3, 1.0, 1.2, V3(R() * 0.5, 1.5, R() * 0.5), 0.2, 0.7); } continue; }
      u.reload = Math.max(0, u.reload - dt);
      if (u.exec) updateExec(u, dt);
      if (!u.exec || u.exec.type !== 'move') u.lean = Math.max(u.lean - dt * 5, 0);
      u.pos.y = groundY(u.pos.x, u.pos.z);
      if (!G.over) { const want = Math.atan2(tp.x - u.pos.x, tp.z - u.pos.z); if (!(u.exec && u.exec.type === 'move')) { let da = want - u.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); u.yaw += da * Math.min(1, dt * 10); } }
      const pl = u.player; pl.root.position.copy(u.pos); pl.root.rotation.y = u.yaw;
      const ex = u.exec; pl.animate({ dt, moving: ex && ex.type === 'move', shooting: ex && ex.type === 'shoot' ? ex.gun : null, target: ex && ex.type === 'shoot' ? garm.partWorld(ex.part, V3()) : null });
    }
    bullets.forEach(b => { if (!b.on) return; const d = b.to.clone().sub(b.m.position), l = d.length(), s = b.speed * dt; if (l <= s) { b.on = false; b.m.visible = false; spark(b.to); if (b.hit) damagePart(b.part, b.dmg, b.gun, b.aim); else pop(b.part).miss++; } else b.m.position.addScaledVector(d, s / l); });
    updateMissiles(dt);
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
      const legsDead = G.legsDead;
      // 向きは生存機の中心(背面判定のため)、歩く先はいちばん近い機体
      const near = first(al, (p, q) => dist2(p.pos, gp) - dist2(q.pos, gp));
      const nd = dist2(near.pos, gp), mv = V3((near.pos.x - gp.x) / (nd || 1), 0, (near.pos.z - gp.z) / (nd || 1));
      const rooted = G.casting.gatling > 0 || G.casting.shock > 0;
      const speed = (!rooted && nd > TUNE.chaseStop) ? TUNE.giantSpeed * G.moveMul : 0; const dir = mv;
      G.speed = speed;
      if (speed !== 0) { gp.x += mv.x * speed * dt; gp.z += mv.z * speed * dt; gp.x = clamp(gp.x, -GAREA.x, GAREA.x); gp.z = clamp(gp.z, GAREA.z0, GAREA.z1); }
      gp.y = groundY(gp.x, gp.z) - legsDead * 0.22;
      updateLegs(dt, speed !== 0, dir);
      if (!G.dead.turret) { const rel = Math.atan2(c.x - gp.x, c.z - gp.z) - G.yaw; let r = Math.atan2(Math.sin(rel), Math.cos(rel)); let cur = garm.turret.rotation.y; let dd = r - cur; dd = Math.atan2(Math.sin(dd), Math.cos(dd)); garm.turret.rotation.y = cur + dd * Math.min(1, dt * (busy ? 3 : 1.5)); }
      for (const p of WEAPONS) {
        if (G.dead[p.id] || G.casting[p.id]) continue;
        G.pg[p.id] = Math.min(1, G.pg[p.id] + dt / p.period());
        if (G.pg[p.id] >= 1) startCast(p.id);
      }
    }
    if (!G.over) updateShock(dt); else shockRing.visible = false;
    // 全武器が破壊されたら、シャッターは武器に関係なく一定周期で自動開閉(コアだけ狙えば勝てる)
    if (!G.over && WEAPONS.every(p => G.dead[p.id])) { G.fbT = (G.fbT || 0) + dt; const ph = G.fbT % TUNE.fbCycle; if (ph < TUNE.fbOpen) G.shutterT = Math.max(G.shutterT, TUNE.fbOpen - ph); }
    // ガトリングの追従(銃身の回転と向き)
    { const gt = teles.find(t => t.owner === 'gatling'); const want = gt ? clamp(Math.atan2(Math.sin(gt.yaw - G.yaw), Math.cos(gt.yaw - G.yaw)), -1.1, 1.1) : 0;
      garm.gatMount.rotation.y = lerp(garm.gatMount.rotation.y, want, Math.min(1, dt * 6)); garm.gatSpin = gt ? (gt.fire > 0 ? 30 : 6) : 0; }
    damageFx(dt);
    garm.update(time, dt);
    fx.forEach(f => { if (f.life <= 0) return; f.life -= dt; const k = 1 - f.life / f.max; if (f.life <= 0) { f.m.visible = false; if (f.amb) { f.amb = false; ambN--; } return; } f.v.y += f.g * dt; f.m.position.addScaledVector(f.v, dt); f.m.scale.setScalar(lerp(f.s0, f.s1, Math.sqrt(k))); f.m.material.opacity = (f.op || 1) * (1 - k * k); });
    // カメラ: 通常は生存機の重心と巨人の間。メニュー中は該当機へ軽く寄る(移動指定中は固定)
    if (Q.has('camlock')) { /* 検証用: カメラ固定 */ }
    else if (!paused) { const c = al.length ? al.reduce((a, u) => a.add(u.pos), V3()).multiplyScalar(1 / al.length) : G.pos; const tgt = V3(lerp(c.x, gpos().x, 0.3) * 0.5, 0, lerp(c.z, gpos().z, 0.5) + 1.0 + (+Q.get('camz') || 2.0)); camBase.copy(tgt); camTarget.lerp(tgt, Math.min(1, rdt * 2)); shake = Math.max(0, shake - rdt * 1.6); camTarget.x += (rnd() - 0.5) * shake * 0.6; camTarget.z += (rnd() - 0.5) * shake * 0.6; }
    else if (P.cur >= 0 && P.mode !== 'move') { const u = unit(); const f = V3(lerp(camBase.x, u.pos.x, TUNE.focusK), 0, lerp(camBase.z, u.pos.z, TUNE.focusK)); if (P.mode !== 'part') keepOnScreen(f, u.pos); camTarget.lerp(f, Math.min(1, rdt * 4)); }
    for (const k in popAcc) delete popAcc[k];
    updateReticle(); updateGhost(); updateHud(); placeMenu();
  }
  const unitScreen = (i) => screenOf(units[i].pos);
  return { update, G, P, PARTS, WEAPONS, GUNS, killPart, refreshLook, dmgStage, ambCount: () => ambN, TUNE, KINDS, units, log, teles, bullets, timeline, etaOf, threatEta, accFor, rearBonus, pathOf, calcHit, openMenu, closeMenu, commitMove, commitShoot, commitWait, screenOf, unitScreen, groundAt, moveCost, get halted() { return halted; }, get haltedFor() { return haltedFor; } };
}
