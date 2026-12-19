import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
const errs=[]; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE '+e.message));
await p.goto('http://127.0.0.1:8766/index.html?speed=2'); await p.waitForFunction('window.__ready', null, {timeout:60000});
await p.waitForTimeout(6000);
await p.screenshot({ path: 'output/atb/t0.png' });
console.log(JSON.stringify(await p.evaluate(() => ({atb: __game.P.atb, q: __game.etas().map(e=>e.kind+e.eta.toFixed(1)), stats: __stats}))), errs);
await b.close();
