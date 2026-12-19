import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.goto('http://127.0.0.1:8771/proto_fx/index.html?static'); await p.waitForFunction('window.__ready'); await p.waitForTimeout(800);
console.log(JSON.stringify(await p.evaluate(() => { const d = window.__dbg, T = d.THREE; const f = (o, y) => { const v = o.getWorldPosition(new T.Vector3()); v.y += y; v.project(d.cam); return [Math.round((v.x + 1) / 2 * 390), Math.round((1 - v.y) / 2 * 844)]; }; return { player: f(d.player.root, 1.4), garm: f(d.garm.group, 3) }; })));
await b.close();
