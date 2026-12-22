// atb5 の姿勢見本(構え・歩き・片ひざ・撃破)。usage: PORT=8785 node atb5_pose.mjs <out.png>
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const OUT = process.argv[2] || 'output/atb5/poses.png', PORT = process.env.PORT || 8785;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 800, height: 600 } });
const errs = []; p.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 300)); }); p.on('pageerror', e => errs.push('PE ' + e.message));
await p.goto(`http://127.0.0.1:${PORT}/index.html?static=1`); await p.waitForFunction('window.__ready', null, { timeout: 90000 });
const url = await p.evaluate(async () => {
  const T = await import('three'); const pl = __dbg.players[0];
  const W = 300, H = 380, cols = 6;
  const r = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }); r.setSize(W, H);
  const sc = new T.Scene(); sc.background = new T.Color(0x8d8880); sc.add(new T.HemisphereLight(0xffffff, 0x554a40, 2.2)); const dl = new T.DirectionalLight(0xffffff, 1.6); dl.position.set(3, 6, 4); sc.add(dl);
  const floor = new T.Mesh(new T.PlaneGeometry(40, 40).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ color: 0x6e675e })); sc.add(floor);
  sc.add(pl.root); pl.root.position.set(0, 0, 0); pl.root.rotation.set(0, 0, 0);
  pl.root.children.forEach(c => { if (c.isMesh) c.visible = false; });   // 頭上マーカーは隠す
  const cam = new T.OrthographicCamera(-2.4, 2.4, 3.04, -3.04, 0.1, 80);
  const sheet = document.createElement('canvas'); sheet.width = W * cols; sheet.height = H * 2; const g = sheet.getContext('2d');
  const settle = (st, n = 40, step = 0) => { for (let i = 0; i < n; i++) { pl.root.position.z += step; pl.animate({ dt: 0.033, ...st }); } };
  const walkTo = ph => { settle({ moving: true }, 30, 0.1); settle({ moving: true }, ph, 0.1); };
  const STATES = [['MG ready', () => { pl.setWeapon('mg'); settle({}); }], ['SR ready', () => { pl.setWeapon('sr'); settle({}); }],
    ['walk 1', () => { pl.setWeapon('mg'); walkTo(0); }], ['walk 2', () => { walkTo(16); }],
    ['SR kneel fire', () => { pl.setWeapon('sr'); settle({ shooting: 'sr', target: new T.Vector3(0, 5, 14) }); }], ['destroyed', () => { pl.setWeapon('mg'); settle({ dead: true }); pl.root.rotation.z = 1.45; }]];
  STATES.forEach(([name, fn], i) => {
    pl.root.rotation.z = 0; fn();
    const at = pl.root.position.clone(); const x = at.x, z = at.z;
    [[0.62, 0.22], [-Math.PI / 2, 0.05]].forEach(([yaw, pitch], v) => {
      cam.position.set(x + Math.sin(yaw) * 20 * Math.cos(pitch), 2.3 + 20 * Math.sin(pitch), z + Math.cos(yaw) * 20 * Math.cos(pitch)); cam.lookAt(x, 2.3, z + 0.3);
      floor.position.set(x, 0, z); r.render(sc, cam); g.drawImage(r.domElement, i * W, v * H);
    });
    g.fillStyle = '#000'; g.fillRect(i * W, 0, 150, 24); g.fillStyle = '#fff'; g.font = '16px sans-serif'; g.fillText(name, i * W + 8, 17);
  });
  return sheet.toDataURL();
});
fs.writeFileSync(OUT, Buffer.from(url.split(',')[1], 'base64')); console.log('errors', JSON.stringify(errs)); await b.close();
