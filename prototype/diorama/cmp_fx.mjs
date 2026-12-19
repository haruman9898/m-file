// usage: node cmp_fx.mjs <outdir>   proto / proto_fx を同じカメラ・同じ乱数・同じゲーム時間で撮る
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const out = process.argv[2] || '/tmp/claude-0/s/581856396414/scratchpad/cmp';
import fs from 'fs'; fs.mkdirSync(out, { recursive: true });
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const frames = (p, n) => p.evaluate(n => new Promise(res => { let i = 0; const f = () => { if (++i >= n) res(); else requestAnimationFrame(f); }; requestAnimationFrame(f); }), n);
const seed = `(() => { let s = 12345; Math.random = () => { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; })()`;
const res = {};
for (const dir of ['proto', 'proto_fx']) {
  const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  p.on('pageerror', e => console.log(dir, '[pageerror]', e.message));
  await p.addInitScript(seed);
  // 静止
  await p.goto(`http://127.0.0.1:8771/${dir}/index.html?static`); await p.waitForFunction('window.__ready'); await p.waitForTimeout(1200);
  await p.screenshot({ path: `${out}/${dir}_still.png` }); res[dir] = { still: await p.evaluate('window.__stats') };
  await p.close();
  // 戦闘(予兆と爆発)
  const q = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  q.on('pageerror', e => console.log(dir, '[pageerror]', e.message)); await q.addInitScript(seed);
  await q.goto(`http://127.0.0.1:8771/${dir}/index.html`); await q.waitForFunction('window.__ready'); await q.waitForTimeout(600);
  await q.evaluate(() => { window.__fixedDt = 1 / 30; const g = window.__game; g.G.atkT = 1e9; g.G.busy = 0; g.P.pos.set(-2, 0, 8); g.P.target = 'core'; g.atk.volley(); });
  await frames(q, 24); await q.screenshot({ path: `${out}/${dir}_tele.png` }); res[dir].tele = await q.evaluate('window.__stats');
  await frames(q, 30); await q.screenshot({ path: `${out}/${dir}_boom.png` }); res[dir].boom = await q.evaluate('window.__stats');
  await frames(q, 12); await q.screenshot({ path: `${out}/${dir}_boom2.png` });
  res[dir].gt = await q.evaluate('window.__game.G.hp.core');
  await q.close();
}
console.log(JSON.stringify(res)); await b.close();
