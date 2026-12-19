// 同時満タン(stagger=0)の順番処理と、停止中に時間が一切進まないことを実タッチで確認
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const OUT = 'output/atb3b'; const PORT = process.env.PORT || 8783;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:${PORT}/index.html?speed=2&seed=3&t_stagger=0&t_startWait=2&notilt=1`); await p.waitForFunction('window.__ready', null, { timeout: 90000 });
const cdp = await p.context().newCDPSession(p);
const touch = async (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
const tapSel = async (sel) => { const r = await p.evaluate(s => { const q = document.querySelector(s).getBoundingClientRect(); return [q.x + q.width / 2, q.y + q.height / 2]; }, sel); await touch('touchStart', r[0], r[1]); await touch('touchEnd'); await p.waitForTimeout(80); };
const snap = () => p.evaluate(() => ({ t: __game.G.__t, cur: __game.P.cur, q: [...__game.P.queue], g: __game.units.map(u => +u.t.toFixed(4)), ready: __game.units.map(u => u.ready), exec: __game.units.map(u => u.exec && u.exec.type), pg: JSON.stringify(__game.G.pg), teles: __game.teles.map(t => +(t.warn - t.t).toFixed(4)), gpos: __dbg.garm.group.position.x }));
const shot = async (n) => { await p.screenshot({ path: `${OUT}/${n}.png` }); };
await p.waitForFunction('__game.P.cur>=0', null, { timeout: 90000 });
const res = []; res.push({ at: 'first menu', ...(await snap()) });
await shot('02d_simultaneous_menu');
for (let k = 0; k < 3; k++) {
  const s0 = await snap(); await p.waitForTimeout(1200); const s1 = await snap();
  const cur = s0.cur; res.push({ at: `menu${k}`, cur, q: s0.q, tFrozen: s0.t === s1.t, gaugesFrozen: JSON.stringify(s0.g) === JSON.stringify(s1.g), pgFrozen: s0.pg === s1.pg, gpos: s0.gpos === s1.gpos });
  // 各機は射撃(ctrl: 部位=前左脚)
  await p.waitForTimeout(400); await tapSel('#s-root button[data-m=shoot]'); await tapSel('#r-gun button[data-id=ar]'); await tapSel('#r-part button[data-id=legFL]');
  const s2 = await snap(); res.push({ at: `after commit ${k}`, cur: s2.cur, q: s2.q, t: s2.t, exec: s2.exec, ready: s2.ready });
}
await p.waitForTimeout(600); const s3 = await snap(); res.push({ at: 'resumed', t: s3.t, cur: s3.cur, exec: s3.exec });
const logs = await p.evaluate(() => __game.log.filter(l => l.ev === 'ready' || l.ev === 'menu' || l.ev === 'shoot').slice(0, 12));
console.log(JSON.stringify(res, null, 1)); console.log(JSON.stringify(logs)); console.log('errors', JSON.stringify(errs));
await b.close();
