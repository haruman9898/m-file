// 単独実行で 三角形数(影・ポスト込み renderer.info) / ドローコール / ヘッドレスFPS を計測。tiltあり、speed=1
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const PORT = process.env.PORT || 8783;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:${PORT}/index.html?speed=1&seed=1`); await p.waitForFunction('window.__ready', null, { timeout: 90000 });
const out = [];
// メニュー停止中(静止)と、実行中(時間が流れる)の両方
for (let i = 0; i < 6; i++) { await p.waitForTimeout(2500); out.push(await p.evaluate(() => ({ ...window.__stats, cur: __game.P.cur, t: +__game.G.__t.toFixed(1) }))); }
const sum = (k) => out.map(o => o[k]);
console.log(JSON.stringify(out)); console.log('errors', JSON.stringify(errs));
await b.close();
