// usage: node atb2_bot.mjs <mode:good|passive|swapper> <speed> <seed> <tag> [extra query]
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const [,, MODE='good', SPEED='3', SEED='1', TAG='run', QX=''] = process.argv;
const OUT = process.env.OUT || 'output/atb2';
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:8782/index.html?speed=${SPEED}&seed=${SEED}&${QX}`); await p.waitForFunction('window.__ready', null, { timeout: 60000 });
const cdp = await p.context().newCDPSession(p);
const touch = async (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
const tap = async (x, y) => { await touch('touchStart', x, y); await touch('touchEnd'); };
const tapSel = async (sel) => { const r = await p.evaluate(s => { const e = document.querySelector(s); if (!e) return null; const q = e.getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; }, sel); if (!r) throw new Error('no ' + sel); await tap(r[0], r[1]); await p.waitForTimeout(60); };
const shot = async (n) => { await p.evaluate('window.__freeze=true'); await p.waitForTimeout(250); await p.screenshot({ path: `${OUT}/${n}.png` }); await p.evaluate('window.__freeze=false'); console.log('shot', n); };
const state = () => p.evaluate(() => { const g = __game, G = g.G, P = g.P; return {
  t: G.__t, ready: P.ready, exec: P.exec ? { type: P.exec.type, phase: P.exec.phase, charge: P.exec.charge, t: P.exec.t } : null, over: G.over, win: G.win, cur: P.cur, units: g.units.map(u => ({ hp: u.hp, dead: !!u.dead })),
  pos: [P.pos.x, P.pos.z], gp: [__dbg.garm.group.position.x, __dbg.garm.group.position.z],
  hp: { ...G.hp }, armor: { ...G.armor }, dead: { ...G.dead }, pg: { ...G.pg }, casting: { ...G.casting }, open: G.open, shutterT: G.shutterT,
  teles: g.teles.map(t => ({ k: t.kind, x: t.x, z: t.z, r: t.r, range: t.range, half: t.half, yaw: t.yaw, rem: t.warn - t.t, done: t.done })),
  tl: g.timeline().map(e => ({ id: e.id, eta: e.eta, cast: e.cast })), pops: document.querySelectorAll('.pop.gr').length, nlog: g.log.length, halted: g.halted }; });
const inT = (x, z, teles, pad) => teles.some(t => !t.done && (t.k === 'circle' ? Math.hypot(x - t.x, z - t.z) < t.r + pad : (() => { const dx = x - t.x, dz = z - t.z, d = Math.hypot(dx, dz); if (d > t.range + pad) return false; let da = Math.atan2(dx, dz) - t.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); return Math.abs(da) < t.half + 0.12; })()));
const clamp = (v, a, c) => Math.max(a, Math.min(c, v));
const shots = {}; const t0 = Date.now(); const stats = { moves: 0, shoots: 0, swaps: 0, menuStop: null };
const PARTS = ['turret', 'core', 'legFL', 'legFR', 'legBL', 'legBR'];
async function doShoot(gun, part, aim, charge) {
  await tapSel('#s-root button[data-m=shoot]');
  await tapSel(`#r-gun button[data-id=${gun}]`); await tapSel(`#r-part button[data-id=${part}]`); await tapSel(`#r-aim button[data-id=${aim}]`); await tapSel(`#r-ch button[data-c="${charge.toFixed(1) === '0.0' ? 0 : charge}"]`);
  if (!shots.menu) { shots.menu = 1; await shot('02_command_menu'); }
  await tapSel('#fire'); stats.shoots++;
}
async function doMove(tx, tz, snap) {
  await tapSel('#s-root button[data-m=move]');
  const sc = await p.evaluate(([x, z]) => { const T = __dbg.THREE; const a = __game.playerScreen(), b = __game.screenOf(new T.Vector3(x, 0, z)); return [a, b]; }, [tx, tz]);
  await touch('touchStart', sc[0].x, sc[0].y);
  for (let i = 1; i <= 6; i++) { await touch('touchMove', sc[0].x + (sc[1].x - sc[0].x) * i / 6, sc[0].y + (sc[1].y - sc[0].y) * i / 6); await p.waitForTimeout(30); }
  await touch('touchEnd'); await p.waitForTimeout(150);
  if (snap && !shots.move) { shots.move = 1; await shot('03_move_ghost'); }
  if (process.env.V) console.log('move target', tx.toFixed(1), tz.toFixed(1), JSON.stringify(await p.evaluate(() => ({ g: __game.P.ghost && [__game.P.ghost.x, __game.P.ghost.z], mode: __game.P.mode, pos: [__game.P.pos.x, __game.P.pos.z], ready: __game.P.ready }))));
  await tapSel('#mgo'); stats.moves++;
}
async function doSwap(i) { await tapSel('#s-root button[data-m=swap]'); if (!shots.swapmenu) { shots.swapmenu = 1; await shot('07a_swap_menu'); } await tapSel(`#r-swap button[data-i="${i}"]`); stats.swaps++; shots.swapDone = 'pending'; }
function safeSpot(st, pref) {
  let best = null;
  for (let d = 3; d <= 11.5; d += 1.5) for (let a = 0; a < 20; a++) { const ang = a / 20 * 6.283; const x = clamp(st.pos[0] + Math.sin(ang) * d, -11, 11), z = clamp(st.pos[1] + Math.cos(ang) * d, -15, 17);
    const gd = Math.hypot(x - st.gp[0], z - st.gp[1]); if (gd < 7) continue; if (Math.hypot(x - st.pos[0], z - st.pos[1]) < 2.5) continue; if (inT(x, z, st.teles, 1.2)) continue;
    const sc = d + (gd < 11 ? (11 - gd) * 1.2 : 0) + Math.abs(z - 10) * 0.05; if (!best || sc < best.sc) best = { x, z, sc }; }
  return best;
}
let lastLogN = 0, wasHalted = false, lastPartDead = 0, prevPops = 0;
let cur = await state(); let guard = 0;
while (!cur.over && Date.now() - t0 < (+process.env.LIMIT || 840) * 1000) {
  cur = await state();
  if (cur.over) break;
  // 自動スクショ(実行中の場面)
  if (!cur.ready) {
    if (!shots.normal && cur.t > 3.5 && cur.exec == null) { shots.normal = 1; await shot('01_normal'); }
    if (!shots.charge && cur.exec && cur.exec.phase === 'charge' && cur.exec.t > 0.5) { shots.charge = 1; await shot('04_charging'); }
    if (!shots.gr && cur.pops > 0 && prevPops === 0) { shots.gr = 1; await p.waitForTimeout(100); await shot('05_gauge_back'); }
    prevPops = cur.pops;
    const dead = Object.values(cur.dead).filter(Boolean).length;
    if (!shots.dead && dead > 0) { shots.dead = 1; await shot('06_part_destroyed'); }
    if (shots.swapDone === 'pending') { shots.swapDone = 1; await shot('07_swapped'); }
    await p.waitForTimeout(40); continue;
  }
  // 停止の証拠
  if (!stats.menuStop) { const a = await state(); await p.waitForTimeout(2500); const c = await state(); stats.menuStop = { t0: a.t, t1: c.t, pg0: a.pg, pg1: c.pg, teleRem0: a.teles.map(t => +t.rem.toFixed(3)), teleRem1: c.teles.map(t => +t.rem.toFixed(3)), wallMs: 2500, same: a.t === c.t && JSON.stringify(a.pg) === JSON.stringify(c.pg) }; cur = c; }
  if (process.env.V) console.log('decide t=', cur.t.toFixed(1), 'hp', cur.units.map(x=>x.hp).join('/'), 'tl', cur.tl.slice(0,2).map(e=>e.id+e.eta.toFixed(1)).join(','));
  const u = cur.units[cur.cur]; const myThreat = inT(cur.pos[0], cur.pos[1], cur.teles, 0);
  const first = cur.tl[0]; const coreE = cur.tl.find(x => x.id === 'core'); const open = cur.open > 0.75 && cur.shutterT > 1.0;
  let reserve = -1; cur.units.forEach((x, i) => { if (i !== cur.cur && !x.dead && x.hp >= cur.units[cur.cur].hp + 20 && (reserve < 0 || x.hp > cur.units[reserve].hp)) reserve = i; });
  if (MODE === 'passive') { await doShoot('mg', cur.dead.legFL ? (PARTS.find(id => !cur.dead[id])) : 'legFL', 'normal', 3.0); continue; }
  if (MODE === 'swapper' && !stats.swaps && cur.t > 8 && reserve >= 0) { await doSwap(reserve); continue; }
  // 1) 低耐久なら乗り換え
  if (u.hp <= 20 && reserve >= 0 && (myThreat || u.hp <= 14)) { await doSwap(reserve); continue; }
  // 2) 予兆範囲内なら範囲外へ移動
  if (myThreat) { const s = safeSpot(cur); if (s) { await doMove(s.x, s.z, true); continue; } }
  // 3) 近すぎる(踏みつけ圏)なら離れる
  const gd = Math.hypot(cur.pos[0] - cur.gp[0], cur.pos[1] - cur.gp[1]);
  if (gd < 7.8) { const s = safeSpot(cur); if (s) { await doMove(s.x, s.z, true); continue; } }
  // 4) 射撃: 候補を優先順に並べ、「撃った後に次の手番が来るまで動けない時間」に巨人の予兆が重ならないものを選ぶ
  const WAIT = { mg: 1.0, ar: 1.7, sr: 3.4 }; const WARN = { turret: 2.4, core: 2.8, legFL: 2.4, legFR: 2.4, legBL: 2.4, legBR: 2.4 };
  const cycleOf = (pl) => pl[0] === 'pass' ? 2 :  pl[3] + 0.9 + WAIT[pl[0]];
  const risky = (pl) => { if (pl[0] === 'pass') return false; const cyc = cycleOf(pl); if (cur.teles.some(t => !t.done && inT(cur.pos[0], cur.pos[1], [t], 0.3) && t.rem < cyc - 0.7)) return true;
    return cur.tl.some(e => !e.cast && e.id !== 'core' && (e.eta - WARN[e.id]) < cyc - 1.9 && (e.eta - WARN[e.id]) > -0.1) || cur.tl.some(e => e.id === 'core' && !e.cast && (e.eta - 2.8) < cyc - 1.9); };
  const alive = PARTS.filter(id => !cur.dead[id]);
  const cands = [];
  const coreEta = coreE ? coreE.eta : 99;
  if (!cur.dead.core && open) cands.push(['sr', 'core', 'normal', 0]);
  if (!cur.dead.core && coreEta > 1.0 && coreEta < 3.2) cands.push(['sr', 'core', 'normal', coreEta > 2.4 ? 3.0 : 1.5]);
  const tgt = (!cur.dead.turret ? 'turret' : null) || ['legFL', 'legFR', 'legBL', 'legBR'].find(id => !cur.dead[id]);
  if (tgt) { const w = cur.armor[tgt] > 0 ? 'mg' : 'sr'; for (const ch of [1.5, 0]) cands.push([w, tgt, 'normal', ch]); if (w === 'sr') cands.push(['mg', tgt, 'normal', 0]); }
  if (cur.dead.turret && ['legFL','legFR','legBL','legBR'].every(id => cur.dead[id]) && !open && coreEta > 3.2) cands.push(['pass']); else cands.push(['mg', cur.dead.core ? alive[0] : 'core', 'normal', 0]);
  const nearest = cur.tl.length ? cur.tl[0].eta : 99;
  const plan = MODE === 'mid' ? (cands.find(c => cycleOf(c) < nearest + 1.2) || cands.find(c => c[0] === 'mg' && c[3] === 0) || cands[cands.length - 1]) : MODE === 'careless' ? (cands.find(c => c[3] > 0) || cands[0]) : (cands.find(c => !risky(c)) || cands.find(c => c[0] === 'mg' && c[3] === 0) || cands[cands.length - 1]);
  if (plan[0] === 'pass') { const s = safeSpot(cur); if (s) { await doMove(s.x, s.z, false); continue; } plan.splice(0, 1, 'mg', 'core', 'normal', 0); }
  await doShoot(...plan);
}
cur = await state();
await p.waitForTimeout(800); await shot(cur.win ? '08_win' : '08_lose');
const log = await p.evaluate(() => __game.log);
const fin = { mode: MODE, speed: SPEED, seed: SEED, win: cur.win, gameTime: cur.t, wallSec: +((Date.now() - t0) / 1000).toFixed(1), stats, units: cur.units, stats3d: await p.evaluate('window.__stats'), errors: errs };
fs.writeFileSync(`${OUT}/${TAG}.json`, JSON.stringify({ fin, log }, null, 1));
const cnt = {}; log.forEach(l => cnt[l.ev] = (cnt[l.ev] || 0) + 1);
console.log(JSON.stringify(fin), JSON.stringify(cnt));
await b.close();
