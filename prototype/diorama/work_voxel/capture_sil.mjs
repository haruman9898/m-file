// proto/ の手続き生成ガルムの外殻(hull材質メッシュ)を、白背景+黒の正投影で3面図PNGにする。入力は自作コードのみ。
import { createRequire } from 'module'; const require = createRequire(import.meta.url); const { chromium } = require('playwright');
import fs from 'fs';
const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const p = await b.newPage({ viewport: { width: 390, height: 844 } });
await p.goto('http://127.0.0.1:8771/proto/index.html?static'); await p.waitForFunction('window.__ready');
const r = await p.evaluate(() => {
  const { THREE, garm } = window.__dbg; garm.group.updateMatrixWorld(true);
  const hullMats = new Set(garm.partMats.hull); const meshes = []; 
  garm.body.traverse(o => { if (o.isMesh && hullMats.has(o.material)) meshes.push(o); });
  const inv = garm.body.matrixWorld.clone().invert(); const sc = new THREE.Scene(); sc.background = new THREE.Color(0xffffff);
  const bm = new THREE.MeshBasicMaterial({ color: 0x000000, side: THREE.DoubleSide }); let tris = 0;
  for (const m of meshes) { const c = new THREE.Mesh(m.geometry, bm); c.matrixAutoUpdate = false; c.matrix.copy(inv).multiply(m.matrixWorld); sc.add(c); const g = m.geometry; tris += (g.index ? g.index.count : g.attributes.position.count) / 3; }
  const bb = new THREE.Box3(); sc.updateMatrixWorld(true); sc.traverse(o => { if (o.isMesh) { const g = new THREE.Box3().setFromObject(o); bb.union(g); } });
  const W = 1024, rd = new THREE.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true }); rd.setSize(W, W); rd.setPixelRatio(1);
  const cx = (bb.min.x + bb.max.x) / 2, cy = (bb.min.y + bb.max.y) / 2, cz = (bb.min.z + bb.max.z) / 2, ext = Math.max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z) * 0.55;
  const out = {};
  const shot = (name, pos, up) => { const cam = new THREE.OrthographicCamera(-ext, ext, ext, -ext, 0.1, 100); cam.position.set(cx + pos[0], cy + pos[1], cz + pos[2]); cam.up.set(...up); cam.lookAt(cx, cy, cz); rd.render(sc, cam); out[name] = rd.domElement.toDataURL('image/png'); };
  // three: Y上, ガルムは+Z向き。kit(Z上,+Y前): top=上から(前が上) / side=+X側から(前が右) / front=前(+Z)から
  shot('top', [0, 50, 0], [0, 0, 1]);
  shot('side', [-50, 0, 0], [0, 1, 0]);
  shot('front', [0, 0, 50], [0, 1, 0]);
  return { out, bb: [bb.min.toArray(), bb.max.toArray()], tris, n: meshes.length };
});
for (const k of ['top','side','front']) fs.writeFileSync(`work_voxel/garm_${k}.png`, Buffer.from(r.out[k].split(',')[1], 'base64'));
fs.writeFileSync('work_voxel/_dbg.json', JSON.stringify({ bb: r.bb, tris: r.tris, n: r.n }));
console.log(JSON.stringify({ bb: r.bb, tris: r.tris, n: r.n }));
await b.close();
