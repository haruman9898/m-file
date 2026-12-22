// 圧縮前後のGLBを three.js の GLTFLoader + MeshoptDecoder で読み、比べる(工程6の検査)
// node scripts/verify_web.mjs --before out/game --after web/game --spec rig_spec.json --shots dir [--mode noao|nonrm|geo]
// --mode は黒い面などの原因の切り分け用(AOなし・法線マップなし・形だけ)
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';

const arg = Object.fromEntries(process.argv.slice(2).join(' ').split('--').filter(Boolean).map(s => s.trim().split(' ')));
const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_DIR || '/opt/node22/lib/node_modules/playwright')); }
const root = process.cwd();
const dirs = { before: path.resolve(arg.before), after: path.resolve(arg.after) };
const page_ = `<!doctype html><meta charset=utf-8><body style="margin:0"><script type="importmap">{"imports":{"three":"/lib/build/three.module.js","three/addons/":"/lib/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
window.run=async(set,az)=>{
  const spec=await (await fetch('/spec')).json();
  const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const scene=new THREE.Scene();scene.background=new THREE.Color(0x9c9c9c);
  const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});r.setSize(800,1200);r.toneMapping=THREE.ACESFilmicToneMapping;
  document.body.replaceChildren(r.domElement);
  scene.environment=new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(),0.04).texture;
  const info={};
  for(const [name,P] of Object.entries(spec.parts)){
    const g=(await loader.loadAsync('/'+set+'/'+name+'.glb')).scene;g.updateMatrixWorld(true);
    let tris=0,orm=true;const nodes=[];
    g.traverse(o=>{if(o===g)return;nodes.push(o.name);if(o.isMesh){tris+=o.geometry.index.count/3;const m=o.material;orm=orm&&!!m.aoMap&&m.aoMap.source===m.roughnessMap.source&&m.roughnessMap===m.metalnessMap}});
    const b=new THREE.Box3().setFromObject(g,true);
    info[name]={nodes,tris,orm,min:b.min.toArray(),max:b.max.toArray()};
    g.traverse(o=>{if(!o.isMesh)return;const m=o.material;
      if(window.MODE==='noao')m.aoMap=null;
      if(window.MODE==='nonrm')m.normalMap=null;
      if(window.MODE==='geo')o.material=new THREE.MeshNormalMaterial({side:THREE.DoubleSide});});
    g.position.fromArray(spec.joints[P.bone]);scene.add(g);
  }
  const H=spec.height,h=H*1.08,cam=new THREE.OrthographicCamera(-h/3,h/3,h/2,-h/2,0.1,20);
  const t=az*Math.PI/180;cam.position.set(Math.sin(t)*5,H/2,Math.cos(t)*5);cam.lookAt(0,H/2,0);
  r.render(scene,cam);return info;
};
window.ready=true;
</script>`;
const server = http.createServer((q, s) => {
  const u = decodeURIComponent(q.url.split('?')[0]);
  let f;
  if (u === '/') { s.setHeader('content-type', 'text/html'); return s.end(page_); }
  if (u === '/spec') f = path.resolve(arg.spec);
  else if (u.startsWith('/lib/')) f = path.join(root, 'node_modules/three', u.slice(5));
  else { const [, set, file] = u.split('/'); if (dirs[set]) f = path.join(dirs[set], path.basename(file)); }
  if (!f || !fs.existsSync(f)) { s.statusCode = 404; return s.end(); }
  s.setHeader('content-type', f.endsWith('.js') ? 'text/javascript' : 'application/octet-stream');
  s.end(fs.readFileSync(f));
}).listen(0);
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 800, height: 1200 } });
page.on('pageerror', e => console.log('PAGE', e.message));
await page.goto(`http://127.0.0.1:${server.address().port}/`);
await page.waitForFunction('window.ready');
await page.evaluate(m => { window.MODE = m; }, arg.mode ?? '');
fs.mkdirSync(arg.shots, { recursive: true });
const info = {}, errors = [];
for (const set of ['before', 'after']) for (const [n, az] of [['front', 0], ['q', 40], ['back', 180]]) {
  info[set] = await page.evaluate(([s, a]) => window.run(s, a), [set, az]);
  await page.screenshot({ path: path.join(arg.shots, `${set}_${n}.png`) });
}
let gap = 0;
for (const [n, a] of Object.entries(info.before)) {
  const b = info.after[n];
  if (b.nodes.join() !== n) errors.push(`${n}: ノード名 ${b.nodes}`);
  if (a.tris !== b.tris) errors.push(`${n}: 三角形 ${a.tris} -> ${b.tris}`);
  if (!b.orm) errors.push(`${n}: ORMが1枚になっていない`);
  for (const k of ['min', 'max']) for (let i = 0; i < 3; i++) gap = Math.max(gap, Math.abs(a[k][i] - b[k][i]));
}
if (gap > 0.001) errors.push(`外接箱のずれ ${(gap * 1000).toFixed(2)}mm`);
console.log('parts', Object.keys(info.after).length, 'bbox gap mm', (gap * 1000).toFixed(4), 'errors', errors.length);
errors.forEach(e => console.log('ERROR', e));
if (errors.length) process.exitCode = 1;
await browser.close(); server.close();
