import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const q = process.argv[2] || '';
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.goto('http://127.0.0.1:8765/index.html?' + q); await p.waitForFunction('window.__ready'); await p.waitForTimeout(1500);
console.log(JSON.stringify(await p.evaluate(() => {
  const { scene } = window.__dbg; const out = {};
  const tri = o => { const g = o.geometry; const n = g.index ? g.index.count / 3 : g.attributes.position.count / 3; return o.isInstancedMesh ? n * o.count : n; };
  scene.traverse(o => { if (!o.isMesh) return; let k = o.name || (o.isInstancedMesh ? 'inst' : 'mesh'); let r = o; while (r.parent && r.parent !== scene) r = r.parent; k = r.name || k; out[k] = (out[k] || 0) + tri(o); });
  return out; })));
await b.close();
