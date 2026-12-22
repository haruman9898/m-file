// atb4(旧機体)と atb5(初期機体)の同条件撮影。usage: node atb5_shot.mjs  (環境変数 P4 P5 OUT)
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const OUT = process.env.OUT || 'output/atb5'; fs.mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const QUIET = 'seed=7&t_startWait=99999&t_stagger=0&t_turretPeriod=1e9&t_gatPeriod=1e9&t_missilePeriod=1e9&t_giantSpeed=0';
// game=通常画面 / zoom=同じカメラを高解像度で撮って機体周りを切り出す / dead=青の機体を撃破状態にする
const VIEWS = [['game', QUIET, 2], ['zoom', QUIET + '&dprcap=5', 5], ['dead', QUIET + '&dprcap=5', 5]];
const SETS = [['atb4', process.env.P4 || 8783, ''], ['atb5white', process.env.P5 || 8785, ''], ['atb5dark', process.env.P5 || 8785, '&bright=0.55']];
for (const [tag, port, extra] of SETS) for (const [v, q, dsf] of VIEWS) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: dsf });
  const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 200)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
  await p.goto(`http://127.0.0.1:${port}/index.html?${q}${extra}`); await p.waitForFunction('window.__ready', null, { timeout: 120000 });
  if (v === 'dead') await p.evaluate(() => { const u = __game.units[0]; u.hp = 0; u.dead = true; u.player.root.traverse(o => { if (o.isMesh && o.material.color && !o.material.isMeshBasicMaterial) o.material.color.multiplyScalar(0.3); }); });
  await p.waitForTimeout(5000);
  const info = await p.evaluate(() => ({ tris: __stats.tris, calls: __stats.calls }));
  console.log(tag, v, JSON.stringify(info), errs.length ? errs : '');
  await p.screenshot({ path: `${OUT}/${tag}_${v}.png`, ...(dsf > 2 ? { clip: { x: 50, y: 395, width: 230, height: 130 } } : {}), timeout: 120000 }); await p.close();
}
await b.close();
