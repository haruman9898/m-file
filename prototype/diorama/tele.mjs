import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
p.on('pageerror', e => console.log('[pageerror]', e.message));
await p.goto('http://127.0.0.1:8765/index.html'); await p.waitForFunction('window.__ready'); await p.evaluate('window.__fixedDt=1/30');
for (const k of ['shell', 'sweep', 'volley', 'stomp']) {
  await p.evaluate(`window.__game.G.atkT=99; window.__game.G.busy=0; window.__game.P.pos.set(${k === 'stomp' ? 1.5 : -2},0,${k === 'stomp' ? -2.5 : 8}); window.__game.atk.${k}()`);
  await p.waitForTimeout(k === 'volley' ? 2200 : 1400);
  await p.screenshot({ path: `output/tele_${k}.png` }); console.log(k, await p.evaluate('window.__game.teles.length'));
  await p.waitForTimeout(2500);
}
await b.close();
