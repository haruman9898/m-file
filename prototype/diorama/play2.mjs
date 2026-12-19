import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, hasTouch: true });
p.on('console', m => { if (m.type() === 'error') console.log('[console]', m.text().slice(0, 300)); }); p.on('pageerror', e => console.log('[pageerror]', e.message));
await p.goto('http://127.0.0.1:8765/index.html?hud'); await p.waitForFunction('window.__ready'); await p.evaluate('window.__fixedDt=1/30');
const st = async n => { await p.screenshot({ path: `output/t_${n}.png` }); console.log(n, JSON.stringify(await p.evaluate(() => ({ g: window.__game.G.hp, ph: window.__game.P.hp, over: window.__game.G.over })))); };
await p.evaluate("window.__game.G.hp.legFL=4; window.__game.selectPart('legFL')"); await p.waitForTimeout(4000); await st('leg');
await p.evaluate("window.__game.setWeapon('sr'); window.__game.selectPart('turret')"); await p.waitForTimeout(5000); await st('sr');
// real swipe
await p.touchscreen.tap(200, 400);
const cdp = await p.context().newCDPSession(p);
const sw = async (x0, y0, x1, y1) => { await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y: y0 }] }); for (let i = 1; i <= 5; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + (x1 - x0) * i / 5, y: y0 + (y1 - y0) * i / 5 }] }); await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] }); };
const x0 = await p.evaluate('window.__game.P.pos.x'); await sw(150, 600, 300, 600); await p.waitForTimeout(1500); console.log('swipe x', x0, '->', await p.evaluate('window.__game.P.pos.x'));
await p.evaluate("window.__game.G.hp.core=3; window.__game.setWeapon('mg'); window.__game.selectPart('core')"); await p.waitForTimeout(4000); await st('win');
await b.close();
