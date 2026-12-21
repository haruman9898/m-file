// usage: node shoot.mjs <jobs.json>   jobs: [{glb,out,yaw,pitch,zoom,bg,persp,center,h,w,hh}]
import { createRequire } from 'module'; const require = createRequire('/opt/node22/lib/node_modules/'); const { chromium } = require('playwright');
import http from 'http'; import fs from 'fs'; import path from 'path';
const ROOT = process.env.ROOT || '/home/user/m-file/prototype'; const jobs = JSON.parse(fs.readFileSync(process.argv[2]));
const srv = http.createServer((q, s) => { const p = path.join(ROOT, decodeURIComponent(q.url.split('?')[0])); fs.readFile(p, (e, d) => { if (e) { s.writeHead(404); s.end(); } else { s.writeHead(200, { 'Content-Type': p.endsWith('.js') ? 'text/javascript' : p.endsWith('.html') ? 'text/html' : p.endsWith('.glb') ? 'model/gltf-binary' : 'application/octet-stream' }); s.end(d); } }); }).listen(0);
const port = srv.address().port;
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const res = {};
for (const j of jobs) {
  const pg = await b.newPage({ viewport: { width: j.w || 900, height: j.hh || 1000 }, deviceScaleFactor: 1 });
  const qs = new URLSearchParams({ glb: '/' + j.glb, yaw: j.yaw ?? 0, pitch: j.pitch ?? 0, zoom: j.zoom ?? 1, bg: j.bg || 'gray', persp: j.persp ? 1 : 0, h: j.h ?? 1.15 }); if (j.center) qs.set('center', j.center); if (j.cf) qs.set('cf', j.cf);
  await pg.goto(`http://127.0.0.1:${port}/hybrid-torso-trial/tools/three/view.html?` + qs);
  try { await pg.waitForFunction('window.__result', null, { timeout: 60000 }); } catch (e) {}
  const r = await pg.evaluate('window.__result') || { ok: false, errs: ['timeout'] };
  await pg.screenshot({ path: j.out }); res[j.out] = r; await pg.close();
}
await b.close(); srv.close(); fs.writeFileSync(process.argv[3] || '/dev/null', JSON.stringify(res, null, 1));
for (const [k, v] of Object.entries(res)) console.log(k, 'ok=' + v.ok, 'meshes=' + v.meshes, 'tris=' + v.tris, 'errs=' + (v.errs?.length || 0), v.errs?.length ? v.errs.slice(0, 2).join('|') : '');
