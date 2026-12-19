// 予兆が発動中(巨人の攻撃が飛んでいる最中)にメニューを開いたとき、予兆・弾・巨人ゲージ・移動が止まることを確認
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const OUT = 'output/atb3b'; const PORT = process.env.PORT || 8783;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:${PORT}/index.html?speed=1&seed=3&t_turretPeriod=1.5&t_startWait=3&t_stagger=1.5`); await p.waitForFunction('window.__ready', null, { timeout: 90000 });
const snap = () => p.evaluate(() => ({ t: __game.G.__t, cur: __game.P.cur, g: __game.units.map(u => +u.t.toFixed(4)), pg: JSON.stringify(__game.G.pg), teles: __game.teles.filter(t => !t.done).map(t => +(t.warn - t.t).toFixed(4)), tgt: __game.teles.filter(t => !t.done && t.target).map(t => t.target.name), bullets: __game.bullets.filter(b => b.on).length, mpos: __game.units.map(u => [+u.pos.x.toFixed(3), +u.pos.z.toFixed(3)]), gpos: __dbg.garm.group.position.x }));
// 予兆が出ている最中にメニューが開く瞬間を待つ(最大100秒)
const t0 = Date.now(); let ok = null;
while (Date.now() - t0 < 100000) { const s = await snap(); if (s.cur >= 0 && s.teles.length) { ok = s; break; } if (s.cur >= 0) { await p.evaluate(() => { const u = __game.units[__game.P.cur]; __game.P.mode; }); await p.evaluate(() => { __game.commitShoot(); }); } await p.waitForTimeout(100); }
if (!ok) { console.log('no overlap found', errs); await b.close(); process.exit(0); }
await p.screenshot({ path: `${OUT}/05b_tele_while_menu.png` });
await p.waitForTimeout(3000); const s1 = await snap();
console.log(JSON.stringify({ before: ok, after: s1, frozen: ok.t === s1.t && JSON.stringify(ok.teles) === JSON.stringify(s1.teles) && ok.pg === s1.pg && JSON.stringify(ok.g) === JSON.stringify(s1.g) && ok.gpos === s1.gpos && JSON.stringify(ok.mpos) === JSON.stringify(s1.mpos), wallMs: 3000 }));
console.log('errors', JSON.stringify(errs)); await b.close();
