// usage: node play.mjs "query" prefix [steps...]  -- スクリプト操作でゲームを進めて撮影
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const [,, q = '', prefix = 'output/play', w = '390', h = '844', dsf = '1'] = process.argv;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: +dsf, hasTouch: true });
p.on('console', m => { if (m.type() === 'error') console.log('[console]', m.text().slice(0, 300)); });
p.on('pageerror', e => console.log('[pageerror]', e.message));
await p.goto('http://127.0.0.1:8765/index.html?' + q); await p.waitForFunction('window.__ready', null, { timeout: 60000 });
await p.evaluate('window.__fixedDt=1/30');
const snap = async (n, frames = 30) => { await p.waitForTimeout(frames * 120); await p.screenshot({ path: `${prefix}_${n}.png` }); console.log(n, JSON.stringify(await p.evaluate(() => ({ s: window.__stats, php: window.__game.P.hp, g: window.__game.G.hp, tele: window.__game.teles.length })))); };
await snap('a', 25);
await snap('b', 25);
await p.evaluate("window.__game.dodge(1,0)"); await snap('c', 6);
await snap('d', 25);
await b.close();
