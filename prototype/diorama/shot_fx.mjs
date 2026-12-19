// usage: node shot_fx.mjs <dir proto|proto_fx> "query" out.png [w h dsf wait]
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const [,, dir = 'proto_fx', q = '', out = 'output/shot.png', w = '390', h = '844', dsf = '2', wait = '2500'] = process.argv;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: +dsf });
p.on('console', m => { if (['error', 'warning'].includes(m.type())) console.log('[console]', m.text().slice(0, 300)); });
p.on('pageerror', e => console.log('[pageerror]', e.message));
await p.goto(`http://127.0.0.1:8771/${dir}/index.html?` + q); await p.waitForFunction('window.__ready', null, { timeout: 90000 }); await p.waitForTimeout(+wait);
console.log(JSON.stringify(await p.evaluate('window.__stats'))); await p.screenshot({ path: out }); await b.close();
