import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const out = [];
for (const [q, dsf] of [['', 1], ['notilt', 1], ['', 2], ['notilt', 2], ['dprcap=2', 2]]) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: dsf });
  await p.goto('http://127.0.0.1:8765/index.html?' + q); await p.waitForFunction('window.__ready'); await p.waitForTimeout(1500);
  await p.evaluate('window.__game.atk.volley()'); await p.waitForTimeout(500);
  const r = await p.evaluate(() => new Promise(res => { let n = 0, t0 = performance.now(), mx = 0, last = t0; const f = t => { mx = Math.max(mx, t - last); last = t; if (++n < 40) requestAnimationFrame(f); else res({ fps: n * 1000 / (performance.now() - t0), maxMs: mx, ...window.__stats }); }; requestAnimationFrame(f); }));
  console.log(q || 'tilt', 'dsf', dsf, JSON.stringify(r)); await p.close();
}
await b.close();
