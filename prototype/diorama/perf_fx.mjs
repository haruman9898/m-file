import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const cfg = [['proto', ''], ['proto_fx', ''], ['proto_fx', 'fx=0'], ['proto_fx', 'voxel=0&pvox=0']];
for (const [dir, q] of cfg) for (const dsf of [1, 2]) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: dsf });
  await p.goto(`http://127.0.0.1:8771/${dir}/index.html?${q}`); await p.waitForFunction('window.__ready'); await p.waitForTimeout(1200);
  await p.evaluate(() => { const g = window.__game; g.G.atkT = 1e9; g.G.busy = 0; g.atk.volley(); const u = g.update; window.__ut = []; g.update = (...a) => { const t = performance.now(); const r = u(...a); window.__ut.push(performance.now() - t); return r; }; });
  await p.waitForTimeout(1800);   // 爆発発生中
  const r = await p.evaluate(() => new Promise(res => { window.__ut.length = 0; let n = 0, t0 = performance.now(); const f = () => { if (++n < 30) requestAnimationFrame(f); else { const u = window.__ut.slice(); res({ fps: +(n * 1000 / (performance.now() - t0)).toFixed(2), updMs: +(u.reduce((a, c) => a + c, 0) / u.length).toFixed(2), ...window.__stats, fx: window.__game.fxb ? window.__game.fxb.active : null }); } }; requestAnimationFrame(f); }));
  console.log(dir, q || '-', 'dsf', dsf, JSON.stringify(r)); await p.close();
}
await b.close();
