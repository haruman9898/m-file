import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
p.on('pageerror', e => console.log('[pageerror]', e.message));
await p.goto('http://127.0.0.1:8765/index.html'); await p.waitForFunction('window.__ready'); await p.evaluate('window.__fixedDt=1/30');
console.log(await p.evaluate('(window.__game.dodge(1,0), JSON.stringify([window.__game.P.dodgeT, window.__game.P.cd, window.__game.P.dodgeTo]))'));
await p.waitForTimeout(1500); console.log(await p.evaluate('window.__game.P.pos.x'));
await b.close();
