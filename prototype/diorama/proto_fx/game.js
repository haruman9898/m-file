// ゲームロジック: ガルムの挙動/攻撃(予兆つき)、スワイプ回避、部位選択+自動照準、HUD
import { createFxBridge } from './fxbridge.js';
import * as THREE from 'three';
import { terrainH } from './world.js';

const V3 = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const PARTS = [
  { id: 'turret', label: '砲塔', hp: 120 }, { id: 'core', label: 'コア', hp: 220 },
  { id: 'legFL', label: '前左脚', hp: 90 }, { id: 'legFR', label: '前右脚', hp: 90 },
  { id: 'legBL', label: '後左脚', hp: 90 }, { id: 'legBR', label: '後右脚', hp: 90 },
];

export function createGame({ scene, cam, camTarget, camYaw = 0, garm, player, stage, garmStart, playerStart }) {
  const G = { hp: {}, max: {}, dead: {}, pos: garmStart.clone(), yaw: 0, atkT: 3.0, busy: 0, speed: 0, open: 0, over: false, win: false };
  PARTS.forEach(p => { G.hp[p.id] = p.hp; G.max[p.id] = p.hp; G.dead[p.id] = false; });
  const P = { pos: playerStart.clone(), hp: 100, dodgeT: 0, dodgeFrom: V3(), dodgeTo: V3(), cd: 0, weapon: 'mg', target: 'core', fireCd: 0, charge: 0, iframes: 0, yaw: Math.PI, lean: 0 };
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
  const PFX = new URLSearchParams(location.search).get('fx') !== '0';
  const fxb = PFX ? createFxBridge(scene) : null; let lastMuz = -1, lastImp = -1;
  function explosion(pos, r = 2, kind = null) {
    if (fxb) {   // pixelfx: 小=small, 地面着弾=dirt, コア破壊=big。1pxあたりの大きさは半径rから決める
      const k = kind || (r >= 4 ? 'big' : r >= 2.6 ? 'dirt' : 'small');
      const rad = { big: 18 * 1.0, dirt: 18, small: 18 }[k];
      fxb.spawn(k, pos, { px: Math.max(0.04, r / 18 * 0.6), life: k === 'big' ? 3.2 : 2.4, lift: 0.1 });
      shake = Math.max(shake, 0.5 * Math.min(r / 2, 1.4)); return;
    }
    for (let i = 0; i < 7; i++) puff(pos.clone().add(V3((Math.random() - 0.5) * r * 0.6, Math.random() * 0.5, (Math.random() - 0.5) * r * 0.6)), i % 3 ? 0xd2621e : 0xe8a050, 0.2, r * (0.25 + Math.random() * 0.25), 0.4 + Math.random() * 0.25, V3((Math.random() - 0.5) * 4, 2 + Math.random() * 4, (Math.random() - 0.5) * 4), -9, 0.75);
    for (let i = 0; i < 6; i++) puff(pos.clone(), 0x4a3436, 0.3, r * 0.4, 1.2, V3((Math.random() - 0.5) * 2.5, 1.5 + Math.random() * 2, (Math.random() - 0.5) * 2.5), -0.5, 0.7);
    shake = Math.max(shake, 0.5 * Math.min(r / 2, 1.4));
  }
  const spark = (pos, c = 0xffe08a) => {
    if (fxb) { if (time - lastImp > 0.12) { lastImp = time; fxb.spawn('bullet', pos, { px: 0.06, life: 0.7 }); } return; }
 for (let i = 0; i < 3; i++) puff(pos.clone(), c, 0.12, 0.02, 0.25, V3((Math.random() - 0.5) * 5, Math.random() * 4, (Math.random() - 0.5) * 5), -10); };

  const muzzleFlash = (pos) => { if (!fxb) return spark(pos, 0xffd070); if (time - lastMuz > 0.18) { lastMuz = time; fxb.spawn('muzzle', pos, { px: 0.045, life: 0.22, lift: 0.0 }); } };
  const sniperHit = (pos) => { if (!fxb) { spark(pos, 0xffffff); spark(pos, 0xffa040); return; } fxb.spawn('spark', pos, { px: 0.07, life: 0.5 }); };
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
  function damagePart(id, n) {
    if (G.dead[id] || G.over) return;
    if (id === 'core') n *= (0.4 + 1.1 * G.open);
    G.hp[id] = Math.max(0, G.hp[id] - n); garm.flashPart(id, 1);
    if (G.hp[id] <= 0) {
      G.dead[id] = true; const w = garm.partWorld(id); explosion(w, id === 'core' ? 4.5 : 2.4);
      if (id === 'core') { finish(true); explosion(w.clone().add(V3(1, 1, 1)), 5); }
      if (id === 'turret') garm.turret.children.forEach(c => c.visible = c.visible);   // 砲塔は残骸のまま(攻撃停止)
      if (id.startsWith('leg')) { const L = garm.legs.find(l => l.name === id); L.dead = true; for (const m of garm.partMats[id]) m.color.setHex(0x1e1a1a); }
      if (!G.dead[P.target]) {} else autoTarget();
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
  function fireMG(tp) {
    const b = bullets.find(b => !b.on); if (!b) return;
    const from = muzzleW(); b.to.copy(tp).add(V3((Math.random() - 0.5) * 0.8, (Math.random() - 0.5) * 0.8, (Math.random() - 0.5) * 0.8));
    b.on = true; b.part = P.target; b.dmg = 3; b.m.visible = true; b.m.position.copy(from); b.m.lookAt(b.to); muzzleFlash(from);
  }
  function fireSR(tp) {
    const from = muzzleW(); seg(beam, from, tp); beam.visible = true; beamT = 0.14; sniperHit(tp);
    damagePart(P.target, 42); shake = Math.max(shake, 0.18);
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
  function explosionArc(t) { if (fxb) { for (let i = 0; i < 4; i++) { const a = t.yaw + (i / 3 - 0.5) * t.half * 2, d = t.range * (0.55 + Math.random() * 0.35); fxb.spawn('dirt', V3(t.x + Math.sin(a) * d, groundY(t.x, t.z), t.z + Math.cos(a) * d), { px: 0.09, life: 1.6, lift: 0.1 }); } shake = Math.max(shake, 0.35); return; } for (let i = 0; i < 7; i++) { const a = t.yaw + (i / 6 - 0.5) * t.half * 2, d = t.range * (0.6 + Math.random() * 0.35); puff(V3(t.x + Math.sin(a) * d, groundY(t.x, t.z) + 0.5, t.z + Math.cos(a) * d), 0xffb04a, 0.4, 2.2, 0.4, V3(0, 2, 0)); } shake = Math.max(shake, 0.35); }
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
    G.busy = 1.8; const o = gpos(), r = 6.2; const t = circleTele(o.x, o.z, r, 1.3, () => { if (fxb) fxb.spawn('slam', V3(o.x, groundY(o.x, o.z), o.z), { px: 0.075 * r / 3.1 * 1.6, life: 2.0, lift: 0.1 }); else for (let i = 0; i < 12; i++) puff(V3(o.x + Math.cos(i / 12 * 6.28) * r * 0.9, groundY(o.x, o.z) + 0.3, o.z + Math.sin(i / 12 * 6.28) * r * 0.9), 0xd8b090, 0.3, 1.6, 0.6, V3(0, 1, 0)); shake = 0.6; if (Math.hypot(P.pos.x - o.x, P.pos.z - o.z) < r) hurtPlayer(25); });
    return true;
  }
  function pickAttack() {
    const d = Math.hypot(P.pos.x - gpos().x, P.pos.z - gpos().z);
    const opts = [];
    if (d < 8.5) opts.push(atkStomp, atkStomp);
    if (!G.dead.turret) opts.push(atkShell, atkShell);
    opts.push(atkSweep, atkVolley);
    return opts[Math.random() * opts.length | 0];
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

  // ---------- 入力 ----------
  let swipe = null;
  function dodge(sx, sy, world) {
    let dx = sx, dz = sy;
    if (!world) { const c = Math.cos(camYaw), sn = Math.sin(camYaw); dx = sx * c + sy * sn; dz = -sx * sn + sy * c; }
    if (G.over || P.cd > 0 || P.dodgeT > 0) return;
    const l = Math.hypot(dx, dz); if (l < 1e-3) return; dx /= l; dz /= l;
    P.dodgeFrom.copy(P.pos); P.dodgeTo.set(clamp(P.pos.x + dx * 5.2, -11, 11), 0, clamp(P.pos.z + dz * 5.2, -15, 17));
    P.dodgeT = 0.3; P.cd = 0.75; P.iframes = 0.36; P.dodgeDir = V3(dx, 0, dz);
    for (let i = 0; i < 5; i++) puff(P.pos.clone().add(V3(0, 0.2, 0)), 0xc8a888, 0.2, 0.8, 0.5, V3(-dx * 1.5 + (Math.random() - 0.5), 0.8, -dz * 1.5 + (Math.random() - 0.5)));
  }
  stage.addEventListener('pointerdown', e => { if (e.target.closest('button')) return; swipe = { x: e.clientX, y: e.clientY, t: performance.now(), id: e.pointerId }; });
  stage.addEventListener('pointermove', e => { if (!swipe || e.pointerId !== swipe.id) return; const dx = e.clientX - swipe.x, dy = e.clientY - swipe.y; if (Math.hypot(dx, dy) > 38 && performance.now() - swipe.t < 900) { dodge(dx, dy * 1.25); swipe = null; } });
  stage.addEventListener('pointerup', () => swipe = null); stage.addEventListener('pointercancel', () => swipe = null);
  addEventListener('keydown', e => {
    const k = e.key.toLowerCase();
    if (k === 'arrowleft' || k === 'a') dodge(-1, 0); else if (k === 'arrowright' || k === 'd') dodge(1, 0); else if (k === 'arrowup' || k === 'w') dodge(0, -1); else if (k === 'arrowdown' || k === 's') dodge(0, 1);
    else if (k >= '1' && k <= '6') selectPart(PARTS[+k - 1].id); else if (k === 'q') setWeapon(P.weapon === 'mg' ? 'sr' : 'mg');
  });

  // ---------- HUD ----------
  const ui = document.createElement('div'); ui.id = 'ui';
  ui.innerHTML = `
  <style>
  #ui{position:absolute;inset:0;pointer-events:none;color:#fff;font-weight:700}
  #ui button{pointer-events:auto;font:inherit;color:#fff;border:1px solid rgba(255,255,255,.35);background:rgba(30,22,28,.62);border-radius:8px;backdrop-filter:blur(2px)}
  #ptop{position:absolute;left:10px;right:10px;top:max(10px,env(safe-area-inset-top));display:flex;gap:8px;align-items:center;font-size:11px;text-shadow:0 1px 2px #000}
  .bar{flex:1;height:8px;border-radius:4px;background:rgba(0,0,0,.5);overflow:hidden;border:1px solid rgba(255,255,255,.25)}
  .bar i{display:block;height:100%;width:100%;background:linear-gradient(#9fe870,#4fb34a)}
  #gbar i{background:linear-gradient(#ff9a50,#e0501a)}
  #parts{position:absolute;left:6px;right:6px;bottom:max(14px,env(safe-area-inset-bottom));display:grid;grid-template-columns:repeat(6,1fr);gap:4px}
  #parts button{padding:6px 0 4px;font-size:11px;line-height:1.1;position:relative;overflow:hidden;min-height:44px}
  #parts button.sel{border-color:#ffd24a;background:rgba(120,80,10,.75);box-shadow:0 0 0 1px #ffd24a inset}
  #parts button.dead{opacity:.35;text-decoration:line-through}
  #parts button b{display:block;height:4px;margin:4px 6px 0;background:#2a2024;border-radius:2px;overflow:hidden}
  #parts button b i{display:block;height:100%;background:#ff7a2a}
  #wpn{position:absolute;right:8px;bottom:calc(max(14px,env(safe-area-inset-bottom)) + 62px);display:flex;gap:4px}
  #wpn button{padding:8px 10px;font-size:12px}
  #wpn button.sel{border-color:#ffd24a;background:rgba(120,80,10,.75)}
  #ret{position:absolute;width:44px;height:44px;margin:-22px 0 0 -22px;border:2px solid #ffd24a;border-radius:50%;box-shadow:0 0 6px #000;transition:none}
  #ret{border-width:2px;opacity:.85;border-style:dashed}
  #hurt{position:absolute;inset:0;background:radial-gradient(transparent 45%,rgba(255,40,20,.8));opacity:0;transition:opacity .25s}
  #endbox{position:absolute;inset:0;display:none;align-items:center;justify-content:center;flex-direction:column;gap:14px;background:rgba(10,6,8,.55);pointer-events:auto}
  #end{font-size:30px;text-shadow:0 2px 6px #000}
  #endbox button{padding:10px 24px;font-size:16px}
  #hint{position:absolute;left:0;right:0;top:calc(max(10px,env(safe-area-inset-top)) + 22px);text-align:center;font-size:11px;opacity:.85;text-shadow:0 1px 3px #000;transition:opacity 1s}
  </style>
  <div id="hurt"></div>
  <div id="ptop"><span>自機</span><div class="bar" id="pbar"><i></i></div><span>ガルム</span><div class="bar" id="gbar"><i></i></div></div>
  <div id="ret"></div>
  <div id="hint">スワイプで回避 / 下のボタンで狙う部位を選択(自動照準)</div>
  <div id="wpn"><button id="wmg" class="sel">機関銃</button><button id="wsr">狙撃銃</button></div>
  <div id="parts"></div>
  <div id="endbox"><div id="end"></div><button id="again">もう一度</button></div>`;
  stage.querySelector('#hud').appendChild(ui);
  const partsEl = $('parts');
  PARTS.forEach(p => { const b = document.createElement('button'); b.dataset.id = p.id; b.innerHTML = `${p.label}<b><i></i></b>`; b.addEventListener('click', () => selectPart(p.id)); partsEl.appendChild(b); });
  $('wmg').onclick = () => setWeapon('mg'); $('wsr').onclick = () => setWeapon('sr'); $('again').onclick = () => location.reload();
  function selectPart(id) { if (G.dead[id]) return; P.target = id; updateHud(); }
  function setWeapon(w) { P.weapon = w; P.charge = 0; player.setWeapon(w); $('wmg').classList.toggle('sel', w === 'mg'); $('wsr').classList.toggle('sel', w === 'sr'); }
  function updateHud() {
    partsEl.querySelectorAll('button').forEach(b => { const id = b.dataset.id; b.classList.toggle('sel', id === P.target); b.classList.toggle('dead', G.dead[id]); b.querySelector('i').style.width = (100 * G.hp[id] / G.max[id]) + '%'; });
    $('pbar').firstChild.style.width = P.hp + '%';
    const tot = PARTS.reduce((a, p) => a + G.hp[p.id], 0), mx = PARTS.reduce((a, p) => a + G.max[p.id], 0); $('gbar').firstChild.style.width = (100 * tot / mx) + '%';
  }
  updateHud();
  const ret = $('ret'), tmpV = V3();
  function updateReticle() {
    const w = garm.partWorld(P.target, tmpV).clone().project(cam); const r = stage.getBoundingClientRect();
    ret.style.left = ((w.x * 0.5 + 0.5) * r.width) + 'px'; ret.style.top = ((-w.y * 0.5 + 0.5) * r.height) + 'px'; ret.style.display = G.dead[P.target] ? 'none' : 'block';
  }
  setWeapon('mg');
  setTimeout(() => { const h = $('hint'); if (h) h.style.opacity = 0; }, 6000);

  // ---------- 更新 ----------
  const _d = V3();
  function update(dt) {
    if (fxb) fxb.update(dt);
    time += dt;
    dt = Math.min(dt, 0.05);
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
    if (P.dodgeT > 0) { P.dodgeT -= dt; const u = 1 - Math.max(P.dodgeT, 0) / 0.3; P.pos.lerpVectors(P.dodgeFrom, P.dodgeTo, 1 - (1 - u) * (1 - u)); P.lean = Math.min(P.lean + dt * 8, 1); } else P.lean = Math.max(P.lean - dt * 5, 0);
    P.pos.y = groundY(P.pos.x, P.pos.z);
    // 照準・射撃
    const tp = garm.partWorld(P.target, V3());
    if (!G.over) {
      const want = Math.atan2(tp.x - P.pos.x, tp.z - P.pos.z); let da = want - P.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); P.yaw += da * Math.min(1, dt * 10);
      if (P.dodgeT <= 0) {
        if (P.weapon === 'mg') { P.fireCd -= dt; if (P.fireCd <= 0 && !G.dead[P.target]) { P.fireCd = 1 / 11; fireMG(tp); } laser.visible = false; }
        else {
          P.charge += dt; const m = muzzleW(); if (P.charge < 1.1) { seg(laser, m, tp); laser.visible = true; laser.material.opacity = 0.3 + 0.6 * (P.charge / 1.1); } else { laser.visible = false; P.charge = 0; fireSR(tp); }
        }
      } else laser.visible = false;
    }
    bullets.forEach(b => { if (!b.on) return; const d = b.to.clone().sub(b.m.position), l = d.length(), s = b.speed * dt; if (l <= s) { b.on = false; b.m.visible = false; spark(b.to); damagePart(b.part, b.dmg); } else b.m.position.addScaledVector(d, s / l); });
    if (beamT > 0) { beamT -= dt; beam.material.opacity = beamT / 0.14; if (beamT <= 0) beam.visible = false; }
    // プレイヤーモデル
    player.root.position.copy(P.pos); player.root.rotation.y = P.yaw;
    player.holder.rotation.x = P.lean * 0.45; player.holder.position.y = -P.lean * 0.5; player.root.scale.y = 1 - P.lean * 0.12;
    // ガルム
    G.open = lerp(G.open, G.busy > 0 ? 1 : 0, Math.min(1, dt * 4));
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
      G.busy = Math.max(0, G.busy - dt); G.atkT -= dt;
      if (G.atkT <= 0 && G.busy <= 0) { pickAttack()(); G.atkT = 2.2 + Math.random() * 1.2; }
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
    camTarget.lerp(tgt, Math.min(1, dt * 2)); shake = Math.max(0, shake - dt * 1.6);
    camTarget.x += (Math.random() - 0.5) * shake * 0.6; camTarget.z += (Math.random() - 0.5) * shake * 0.6;
    updateReticle(); updateHud();
  }
  return { fxb, update, G, P, PARTS, dodge, selectPart, setWeapon, teles, atk: { shell: atkShell, sweep: atkSweep, volley: atkVolley, stomp: atkStomp } };
}
