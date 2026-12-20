// ATB4用。usage: node atb4_bot.mjs <mode:legs|weap|core|lose> <speed> <seed> <tag> [extra query]
// legs=脚→武器→コア / weap=武器→脚→コア / core=窓のときだけコア・それ以外は脚 / lose=動かず撃つだけ
// (旧: atb3_bot.mjs <mode:good|lose|mid> <speed> <seed> <tag> [extra query]
// 実タッチ(CDP Input.dispatchTouchEvent)だけで3機を操作するボット。
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const [,, MODE='legs', SPEED='4', SEED='1', TAG='run', QX=''] = process.argv;
const OUT = process.env.OUT || 'output/atb4'; const PORT = process.env.PORT || 8784;
fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: +(process.env.VW||390), height: +(process.env.VH||844) }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:${PORT}/index.html?speed=${SPEED}&seed=${SEED}&${QX}`); await p.waitForFunction('window.__ready', null, { timeout: 90000 });
const cdp = await p.context().newCDPSession(p);
const touch = async (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
const tap = async (x, y) => { await touch('touchStart', x, y); await touch('touchEnd'); };
const tapSel = async (sel) => { const r = await p.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const q = e.getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; }, sel); if (!r) throw new Error('no ' + sel); await tap(r[0], r[1]); await p.waitForTimeout(60); };
const shot = async (n) => { await p.evaluate('window.__freeze=true'); await p.waitForTimeout(250); await p.screenshot({ path: `${OUT}/${n}.png` }); await p.evaluate('window.__freeze=false'); console.log('shot', n); };
const state = () => p.evaluate(() => { const g = __game, G = g.G, P = g.P; return {
  t: G.__t, cur: P.cur, queue: [...P.queue], mode: P.mode, over: G.over, win: G.win, 
  units: g.units.map(u => ({ n: u.name, hp: u.hp, dead: u.dead, pos: [u.pos.x, u.pos.z], ready: u.ready, exec: u.exec ? u.exec.type : null, t: u.t, wait: u.wait, gun: u.sel.gun })),
  gp: [__dbg.garm.group.position.x, __dbg.garm.group.position.z], hp: { ...G.hp }, armor: { ...G.armor }, dead: { ...G.dead }, pg: { ...G.pg }, open: G.open, shutterT: G.shutterT, rateMul: G.rateMul, legsDead: G.legsDead, casting: { ...G.casting },
  teles: g.teles.map(t => ({ k: t.kind, x: t.x, z: t.z, r: t.r, range: t.range, half: t.half, yaw: t.yaw, rem: t.warn - t.t, done: t.done, fire: t.fire || 0, own: t.owner, tg: t.target ? t.target.name : null })),
  tl: g.timeline().map(e => ({ id: e.id, eta: e.eta, cast: e.cast })) }; });
const inT = (x, z, teles, pad) => teles.some(t => (!t.done || t.fire > 0) && (t.k === 'circle' ? Math.hypot(x - t.x, z - t.z) < t.r + pad : (() => { const dx = x - t.x, dz = z - t.z, d = Math.hypot(dx, dz); if (d > t.range + pad) return false; let da = Math.atan2(dx, dz) - t.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); return Math.abs(da) < t.half + 0.12; })()));
const clamp = (v, a, c) => Math.max(a, Math.min(c, v));
const shots = {}; const t0 = Date.now(); const stats = { moves: 0, shoots: 0, waits: 0, menuStop: null, decisions: 0, byUnit: [0, 0, 0] };
const LEGS = ['legFL', 'legFR', 'legBL', 'legBR'], WEAPS = ['turret', 'missile', 'gatling'];
async function doShoot(gun, part, aim, cur) {
  await tapSel('#s-root button[data-m=shoot]');
  if (!shots.gunsel) { shots.gunsel = 1; await shot('04a_gun_select'); }
  await tapSel(`#r-gun button[data-id=${gun}]`);
  if (!shots.partsel) {
    shots.partsel = 1; await p.waitForTimeout(300);
    const rc = await p.evaluate(() => [...document.querySelectorAll('#ring button')].map(b => { const q = b.getBoundingClientRect(), pb = b.querySelector('.pb').getBoundingClientRect(); return { id: b.dataset.id, x0: q.x, y0: q.y, x1: q.right, y1: pb.bottom }; }));
    let ov = 0; for (let i = 0; i < rc.length; i++) for (let j = i + 1; j < rc.length; j++) { const a = rc[i], c = rc[j]; if (a.x0 < c.x1 && c.x0 < a.x1 && a.y0 < c.y1 && c.y0 < a.y1) ov++; }
    stats.ring = { n: rc.length, overlaps: ov, offscreen: rc.filter(r => r.x0 < 0 || r.x1 > 390 || r.y0 < 0 || r.y1 > 844).length, rects: rc.map(r => [r.id, Math.round(r.x0), Math.round(r.y0), Math.round(r.x1), Math.round(r.y1)]) };
    await shot('04_shoot_part_select');
  }
  await tapSel(`#ring button[data-id=${part}]`); stats.shoots++;   // 部位をタップ(離した)時点で発射
}
async function doWait() { await tapSel('#s-root button[data-m=wait]'); stats.waits++; }
async function doMove(i, tx, tz, snap) {
  await tapSel('#s-root button[data-m=move]');
  const sc = await p.evaluate(([i, x, z]) => { const T = __dbg.THREE; return [__game.unitScreen(i), __game.screenOf(new T.Vector3(x, 0, z))]; }, [i, tx, tz]);
  await touch('touchStart', sc[0].x, sc[0].y);
  for (let k = 1; k <= 6; k++) { await touch('touchMove', sc[0].x + (sc[1].x - sc[0].x) * k / 6, sc[0].y + (sc[1].y - sc[0].y) * k / 6); await p.waitForTimeout(30); }
  await touch('touchEnd'); await p.waitForTimeout(150);
  if (snap && !shots.move) { shots.move = 1; await shot('03_move_ghost'); }
  await tapSel('#mgo'); stats.moves++;
}
function safeSpot(st, u) {
  let best = null;
  for (let d = 3; d <= 11.5; d += 1.5) for (let a = 0; a < 20; a++) { const ang = a / 20 * 6.283; const x = clamp(u.pos[0] + Math.sin(ang) * d, -11, 11), z = clamp(u.pos[1] + Math.cos(ang) * d, -15, 17);
    const gd = Math.hypot(x - st.gp[0], z - st.gp[1]); if (gd < 7) continue; if (inT(x, z, st.teles, 1.2)) continue;
    const sc = d + (gd < 11 ? (11 - gd) * 1.2 : 0) + Math.abs(z - 10) * 0.05; if (!best || sc < best.sc) best = { x, z, sc }; }
  return best;
}
let cur = await state(); const seenMenu = {};
while (!cur.over && Date.now() - t0 < (+process.env.LIMIT || 840) * 1000) {
  cur = await state(); if (cur.over) break;
  if (cur.cur < 0) {
    const mk = cur.teles.find(t => !t.done && t.tg && t.rem < 1.6);
    if (!shots.normal && cur.t > 3.5) { shots.normal = 1; await shot('01_normal'); }
    if (!shots.tele && mk) { shots.tele = 1; await shot('05_tele_target'); }
    for (const [own, nm] of [['turret', '06a_tele_turret'], ['gatling', '06b_tele_gatling'], ['missile', '06c_tele_missile']]) if (!shots[nm] && cur.teles.some(t => t.own === own && !t.done && t.rem < 1.3 && t.rem > 0.3)) { shots[nm] = 1; await shot(nm); }
    if (!shots.fire && cur.teles.some(t => t.fire > 0)) { shots.fire = 1; await shot('06d_gatling_firing'); }
    if (!shots.legdead && cur.legsDead >= 1) { await p.waitForTimeout(400); shots.legdead = 1; await shot('07a_leg_destroyed'); }
    if (!shots.legs4 && cur.legsDead >= 4) { await p.waitForTimeout(400); shots.legs4 = 1; await shot('07b_legs_all_destroyed'); }
    if (!shots.wdead && WEAPS.some(id => cur.dead[id])) { await p.waitForTimeout(400); shots.wdead = 1; await shot('07c_weapon_destroyed'); }
    if (!shots.open && cur.open > 0.9) { shots.open = 1; await shot('07d_shutter_open'); }
    if (!shots.dead && cur.units.some(u => u.dead)) { await p.waitForTimeout(300); shots.dead = 1; await shot('08_destroyed'); }
    await p.waitForTimeout(40); continue;
  }
  // ---- メニュー(完全停止)中 ----
  const iu = cur.cur, u = cur.units[iu]; stats.decisions++; stats.byUnit[iu]++;
  await p.waitForTimeout(500);   // カメラの軽いフォーカス移動が落ち着くのを待つ
  if (!seenMenu[iu]) { seenMenu[iu] = 1; await shot(`02_cmd_${'ABC'[iu]}`); }
  if (!stats.menuStop) { const a = await state(); await p.waitForTimeout(2500); const c = await state(); stats.menuStop = { t0: a.t, t1: c.t, gauges0: a.units.map(x => +x.t.toFixed(4)), gauges1: c.units.map(x => +x.t.toFixed(4)), teleRem0: a.teles.map(t => +t.rem.toFixed(4)), teleRem1: c.teles.map(t => +t.rem.toFixed(4)), pg0: JSON.stringify(a.pg), pg1: JSON.stringify(c.pg), wallMs: 2500, same: a.t === c.t && JSON.stringify(a.units.map(x => x.t)) === JSON.stringify(c.units.map(x => x.t)) && JSON.stringify(a.teles.map(t => t.rem)) === JSON.stringify(c.teles.map(t => t.rem)) && JSON.stringify(a.pg) === JSON.stringify(c.pg) }; cur = c; }
  if (process.env.V) console.log('t=', cur.t.toFixed(1), 'unit', u.n, 'q', cur.queue.join(''), 'hp', cur.units.map(x => x.hp).join('/'));
  const myThreat = inT(u.pos[0], u.pos[1], cur.teles, 0);
  const open = cur.open > 0.75 && cur.shutterT > 1.0;
  const liveLegs = LEGS.filter(id => !cur.dead[id]), liveW = WEAPS.filter(id => !cur.dead[id]);
  const order = MODE === 'weap' ? [...liveW, ...liveLegs] : [...liveLegs, ...liveW];
  const tgtPart = order[0] || 'core';
  if (MODE === 'lose') { await doShoot('ar', liveLegs[0] || 'core', 'normal', cur); continue; }
  // 1) 予兆内なら退避
  if (myThreat) { const s = safeSpot(cur, u); if (s) { await doMove(iu, s.x, s.z, true); continue; } }
  // 2) 近すぎるなら離れる
  const gd = Math.hypot(u.pos[0] - cur.gp[0], u.pos[1] - cur.gp[1]);
  if (gd < 7.8) { const s = safeSpot(cur, u); if (s) { await doMove(iu, s.x, s.z, true); continue; } }
  // 3) 射撃: 窓が開いていればコア(狙撃)。MODE=coreは常にコア優先、それ以外は窓が開いていて武器/脚が残っていても撃つ
  let gun, part = open ? 'core' : tgtPart;
  if (part === 'core') gun = open ? 'sr' : 'ar'; else gun = cur.armor[part] > 0 ? 'ar' : 'sr';
  if (iu === 1 && part !== 'core' && cur.armor[part] > 0) gun = 'ar';
  if (part === 'core' && !open) { await doWait(); continue; }
  await doShoot(gun, part, 'normal', cur);
}
cur = await state();
await p.waitForTimeout(800); await shot(cur.win ? '09_win' : '10_lose');
const log = await p.evaluate(() => __game.log);
const fin = { legsDead: cur.legsDead, dead: cur.dead, mode: MODE, speed: SPEED, seed: SEED, win: cur.win, gameTime: cur.t, wallSec: +((Date.now() - t0) / 1000).toFixed(1), stats, units: cur.units.map(u => [u.n, u.hp, u.dead]), stats3d: await p.evaluate('window.__stats'), maxQueue: await p.evaluate('__game.P.maxQueue'), errors: errs };
fs.writeFileSync(`${OUT}/${TAG}.json`, JSON.stringify({ fin, log }, null, 1));
const cnt = {}; log.forEach(l => cnt[l.ev] = (cnt[l.ev] || 0) + 1);
console.log(JSON.stringify(fin), JSON.stringify(cnt));
await b.close();
