// usage: node fx_probe.mjs <dir> <kind...>  各エフェクトを単体で出して撮る
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const dir = process.argv[2] || 'proto_fx', tag = process.argv[3] || 'a';
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
p.on('pageerror', e => console.log('[pageerror]', e.message)); p.on('console', m => { if (m.type() === 'error') console.log('[err]', m.text().slice(0, 200)); });
await p.goto(`http://127.0.0.1:8771/${dir}/index.html`); await p.waitForFunction('window.__ready'); await p.evaluate('window.__fixedDt=1/30');
await p.evaluate(() => { const g = window.__game; g.G.atkT = 999; });
for (const k of ['small', 'dirt', 'big', 'slam', 'spark', 'bullet', 'muzzle']) {
  await p.evaluate(k => { const g = window.__game, T = window.__dbg.THREE; g.fxb.spawn(k, new T.Vector3(-1.5, 0.2, 5), { px: { small: .12, dirt: .12, big: .2, slam: .12, spark: .09, bullet: .09, muzzle: .09 }[k], life: 3 }); }, k);
  await p.waitForTimeout(1300); await p.screenshot({ path: `/tmp/claude-0/s/581856396414/scratchpad/fxp_${k}.png` }); await p.waitForTimeout(3500);
}
console.log(await p.evaluate('JSON.stringify(window.__game.fxb.stats)')); await b.close();
