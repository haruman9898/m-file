import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.goto('http://127.0.0.1:8771/proto_fx/index.html'); await p.waitForFunction('window.__ready'); await p.waitForTimeout(800);
console.log(JSON.stringify(await p.evaluate(() => { const g = window.__game, T = window.__dbg.THREE, f = g.fxb; g.G.atkT = 1e9; const out = {};
  for (const [name, kinds] of [['1x small', ['small']], ['3x small', ['small', 'small', 'small']], ['7x mix(max)', ['small', 'dirt', 'small', 'big', 'small', 'dirt', 'small']], ['1x bullet', ['bullet']], ['1x muzzle', ['muzzle']]]) {
    while (f.active) f.update(10); kinds.forEach((k, i) => f.spawn(k, new T.Vector3(i, 0, 5), { px: .08, life: 2.4 }));
    const ts = []; for (let i = 0; i < 120; i++) { const t = performance.now(); f.update(1 / 60); ts.push(performance.now() - t); }
    ts.sort((a, c) => a - c); out[name] = { mean: +(ts.reduce((a, c) => a + c, 0) / ts.length).toFixed(2), p95: +ts[Math.floor(ts.length * .95)].toFixed(2), max: +ts[ts.length - 1].toFixed(2) };
  } return out; })));
await b.close();
