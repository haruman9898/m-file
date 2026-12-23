// 電磁ショックの予兆と放電を通常画面で撮る。usage: node atb5_shock_shot.mjs
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
await p.goto(`http://127.0.0.1:${process.env.PORT || 8785}/index.html?seed=7&t_startWait=99999&t_stagger=0&t_turretPeriod=1e9&t_gatPeriod=1e9&t_missilePeriod=1e9&t_giantSpeed=0&t_shockCooldown=3`);
await p.waitForFunction('window.__ready', null, { timeout: 90000 });
await p.evaluate(() => { const g = __dbg.garm.group.position, u = __game.units; u[0].pos.set(g.x, 0, g.z + 11.5); u[1].pos.set(g.x - 6, 0, g.z + 17); u[2].pos.set(g.x + 6, 0, g.z + 16); });
const shot = async n => { await p.evaluate('window.__freeze=true'); await p.waitForTimeout(400); await p.screenshot({ path: `output/atb5/${n}.png`, timeout: 90000 }); await p.evaluate('window.__freeze=false'); };
await p.waitForTimeout(2500); await shot('shock_ready');
await p.waitForFunction(() => __game.teles.some(t => t.owner === 'shock' && t.t > t.warn * 0.6), null, { timeout: 90000 }); await shot('shock_warn');
await p.waitForFunction(() => __game.teles.some(t => t.owner === 'shock' && t.done), null, { timeout: 90000 }); await shot('shock_hit');
await b.close();
