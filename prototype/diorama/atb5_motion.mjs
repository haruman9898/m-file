// atb5 の動きをゲーム画面のまま連続撮影する(青=移動、緑=機関銃、桃=スナイパー)。usage: node atb5_motion.mjs <framesDir>
// 移動時間は本番と同じ d / TUNE.moveSpeed(9)。
// 検証用に各機の exec を直接書き込み、__freeze と __fixedDt で1コマずつ進める。
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const OUT = process.argv[2], PORT = process.env.PORT || 8785; fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3 });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:${PORT}/index.html?seed=7&dprcap=3&t_startWait=99999&t_stagger=0&t_turretPeriod=1e9&t_gatPeriod=1e9&t_missilePeriod=1e9&t_giantSpeed=0`);
await p.waitForFunction('window.__ready', null, { timeout: 90000 }); await p.waitForTimeout(3000);
await p.evaluate(() => { window.__fixedDt = 1 / 15; window.__freeze = true; });
const step = () => p.evaluate(() => new Promise(res => requestAnimationFrame(() => { window.__freeze = false; requestAnimationFrame(() => { window.__freeze = true; res(); }); })));
const shoot = (i, gun) => p.evaluate(([i, gun]) => { const u = __game.units[i]; u.weapon = gun === 'ar' ? 'mg' : 'sr'; u.player.setWeapon(u.weapon); u.exec = { type: 'shoot', gun, part: 'legFL', aim: 'normal', acc: 1, t: 0, shots: 0, wait: 99999 }; }, [i, gun]);
for (let f = 0; f < 28; f++) {
  if (f === 4) { await p.evaluate(() => { const u = __game.units[0]; const to = u.pos.clone(); to.x += 2.6; to.z -= 3.2; u.exec = { type: 'move', from: u.pos.clone(), to, pts: [u.pos.clone(), to], t: 0, dur: Math.hypot(2.6, 3.2) / 9, wait: 99999 }; }); await shoot(1, 'ar'); }
  if (f === 8) await shoot(2, 'sr');
  await step();
  await p.screenshot({ path: `${OUT}/f${String(f).padStart(2, '0')}.png`, clip: { x: 40, y: 385, width: 260, height: 155 } });
}
console.log('errors', JSON.stringify(errs)); await b.close();
