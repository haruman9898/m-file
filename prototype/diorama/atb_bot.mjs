// usage: node atb_bot.mjs [speed] [mode: good|nododge] [tag] [query]
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const [,, SPEED='1.5', MODE='good', TAG='run', QX=''] = process.argv;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:8766/index.html?speed=${SPEED}&${QX}`); await p.waitForFunction('window.__ready', null, { timeout: 60000 });
const cdp = await p.context().newCDPSession(p);
const sw = async (x0, y0, x1, y1) => { await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y: y0 }] }); for (let i = 1; i <= 4; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + (x1 - x0) * i / 4, y: y0 + (y1 - y0) * i / 4 }] }); await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); };
const tapSel = async (sel) => { const r = await p.evaluate(s => { const e = document.querySelector(s).getBoundingClientRect(); return [e.x + e.width / 2, e.y + e.height / 2]; }, sel); await p.touchscreen.tap(r[0], r[1]); };
const shot = async (n) => { await p.screenshot({ path: `output/atb/${n}.png` }); console.log('shot', n); };
const state = () => p.evaluate(() => { const g = __game, G = g.G, P = g.P; return {
  gt: G.__t || 0, ts: G.ts, over: G.over, win: G.win, ph: P.hp, atb: P.atb, focus: !!P.focus, fire: P.fire ? P.fire.gun : null, cd: P.cd, open: G.open, shutterT: G.shutterT,
  hp: { ...G.hp }, armor: { ...G.armor }, dead: { ...G.dead }, pos: [P.pos.x, P.pos.z], gp: [__dbg.garm.group.position.x, __dbg.garm.group.position.z],
  teles: g.teles.map(t => ({ k: t.kind, x: t.x, z: t.z, r: t.r, range: t.range, half: t.half, yaw: t.yaw, rem: t.warn - t.t, done: t.done })), q: g.etas().map(e => [e.kind, +e.eta.toFixed(1)]), stats: window.__stats }; });
const inDanger = (x, z, teles, maxRem) => teles.some(t => !t.done && t.rem < maxRem && (t.k === 'circle' ? Math.hypot(x - t.x, z - t.z) < t.r + 0.9 : (() => { const dx = x - t.x, dz = z - t.z, d = Math.hypot(dx, dz); if (d > t.range + 0.9) return false; let da = Math.atan2(dx, dz) - t.yaw; da = Math.atan2(Math.sin(da), Math.cos(da)); return Math.abs(da) < t.half + 0.12; })()));
const camYaw = 18 * Math.PI / 180; const clamp = (v, a, c) => Math.max(a, Math.min(c, v));
const log = { events: [], minTs: 1, focusCount: 0, fires: [], dodges: 0, hits: 0 };
const shots = {}; const t0 = Date.now(); let lastPh = 100, hasTs = 0, wasFocus = false, lastDodge = 0;
let cur = await state();
while (!cur.over && Date.now() - t0 < 12 * 60 * 1000) {
  cur = await state();
  log.minTs = Math.min(log.minTs, cur.ts); if (cur.ph < lastPh) { log.hits++; lastPh = cur.ph; }
  const wall = (Date.now() - t0) / 1000;
  if (!shots.normal && wall > 2) { shots.normal = 1; await shot('01_normal'); }
  if (!shots.full && cur.atb >= 1 && !cur.focus) { shots.full = 1; await shot('02_atb_full'); }
  // 回避
  if (MODE !== 'nododge' && !cur.focus || (MODE !== 'nododge' && cur.focus)) {
    if (cur.cd <= 0 && inDanger(cur.pos[0], cur.pos[1], cur.teles, 0.75 / 1)) {
      let best = null;
      for (let a = 0; a < 16; a++) { const ang = a / 16 * 6.283, dx = Math.sin(ang), dz = Math.cos(ang); const nx = clamp(cur.pos[0] + dx * 5.2, -11, 11), nz = clamp(cur.pos[1] + dz * 5.2, -15, 17); if (!inDanger(nx, nz, cur.teles, 9)) { const sc = -Math.hypot(nx - cur.gp[0], nz - cur.gp[1]) * 0.0 + Math.abs(nz - 9) * -0.1; if (!best || sc > best.sc) best = { sc, dx, dz }; } }
      if (best) { const c = Math.cos(camYaw), s = Math.sin(camYaw); const sx = best.dx * c - best.dz * s, sy = (best.dx * s + best.dz * c) / 1.25; const L = Math.hypot(sx, sy) || 1; await sw(195, 450, 195 + sx / L * 90, 450 + sy / L * 90); log.dodges++; }
    }
  }
  // 行動
  if (cur.atb >= 1 && !cur.focus && !cur.fire && !cur.over) {
    const coreOpen = cur.open > 0.75 && cur.shutterT > 0.9;
    const nxt = cur.q.find(e => e[0] === 'sweep' || e[0] === 'volley'); const openIn = nxt ? nxt[1] + (nxt[0] === 'sweep' ? 1.5 : 0.9) : 99;
    const anyArmored = ['turret', 'legFL', 'legFR', 'legBL', 'legBR'].filter(id => !cur.dead[id] && cur.armor[id] > 0);
    const exposedLeg = ['turret', 'legFL', 'legFR', 'legBL', 'legBR'].filter(id => !cur.dead[id] && cur.armor[id] <= 0);
    let plan = null;
    if (coreOpen) plan = ['sr', 'core'];
    else if (openIn < 2.2 && !cur.dead.core) plan = null;                // 開口待ち
    else if (exposedLeg.length && Math.random() < 0.7) plan = ['sr', exposedLeg[0]];
    else if (anyArmored.length) plan = ['mg', anyArmored[0]];
    else plan = ['ar', 'core'];
    if (plan) {
      const gunSel = { mg: '#guns button:nth-child(1)', ar: '#guns button:nth-child(2)', sr: '#guns button:nth-child(3)' }[plan[0]];
      const ids = ['turret', 'core', 'legFL', 'legFR', 'legBL', 'legBR']; const partSel = `#parts button:nth-child(${ids.indexOf(plan[1]) + 1})`;
      await tapSel('#abtn'); log.focusCount++;
      await tapSel(gunSel); await tapSel(partSel);
      if (plan[0] === 'sr' && plan[1] === 'core' && !shots.focus) { shots.focus = 1; await shot('03_focus_select'); }
      if (plan[1] === 'core' && plan[0] === 'sr' && !shots.core) { shots.core = 1; }
      log.events.push({ wall: +wall.toFixed(1), plan, hp: cur.hp, armor: cur.armor, open: +cur.open.toFixed(2) });
      await tapSel('#abtn');
      if (plan[0] === 'mg' && !shots.armor) { shots.armor = 1; setTimeout(() => {}, 0); await p.waitForTimeout(1100); await shot('04_armor_strip'); }
      if (plan[0] === 'sr' && plan[1] === 'core' && !shots.coreshot) { shots.coreshot = 1; await p.waitForTimeout(350); await shot('05_core_exposed_sniper'); }
    }
  }
  await p.waitForTimeout(40);
}
cur = await state();
await p.waitForTimeout(1500); await shot(cur.win ? '06_win' : '06_lose');
log.final = { win: cur.win, ph: cur.ph, hp: cur.hp, armor: cur.armor, dead: cur.dead, wall: +((Date.now() - t0) / 1000).toFixed(1), stats: cur.stats, gameTime: await p.evaluate('window.__game.G.__t') };
console.log(JSON.stringify(log, null, 1)); console.log('errors', errs);
await b.close();
