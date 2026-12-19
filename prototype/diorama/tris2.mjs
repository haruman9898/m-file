import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.goto('http://127.0.0.1:8765/index.html?static'); await p.waitForFunction('window.__ready'); await p.waitForTimeout(800);
console.log((await p.evaluate(() => { const o = []; window.__dbg.scene.traverse(m => { if (m.isInstancedMesh) { const g = m.geometry; o.push(`${m.count} x ${(g.index ? g.index.count : g.attributes.position.count) / 3} tris = ${m.count * (g.index ? g.index.count : g.attributes.position.count) / 3}`); } }); return o; })).join('\n'));
await b.close();
