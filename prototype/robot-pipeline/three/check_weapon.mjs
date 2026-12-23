// 武器の取り付け確認:  node three/check_weapon.mjs <画像の出力先> [武器フォルダ]
// web/ の部位・握り手・銃を読み、attach.json の値だけで組み立てて撮る
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { serve } from './serve.mjs';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_DIR || '/opt/node22/lib/node_modules/playwright')); }
const out = process.argv[2] ?? 'weapon_shots', W = process.argv[3] ?? 'weapons/rifle01';
fs.mkdirSync(out, { recursive: true });
const server = await serve();
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 700, height: 1000 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`http://127.0.0.1:${server.address().port}/three/`);
await page.waitForFunction(() => window.app, null, { timeout: 90000 });
for (const v of ['game', 'high']) {
  const info = await page.evaluate(async ([v, W]) => {
    const { robot, THREE, scene, camera, controls } = app;
    const at = await (await fetch(`../${W}/attach.json`)).json();
    await robot.equip(robot.partUrls(`../web/${v}`));
    await robot.equip(Object.fromEntries(['slot_arm_L_hand', 'slot_arm_R_hand'].map(n => [n, `../${W}/web/${v}/${n}.glb`])));
    app.gun?.removeFromParent();
    const g = (await robot.loader.loadAsync(`../${W}/web/${v}/rifle.glb`)).scene.getObjectByName('rifle');
    g.position.fromArray(at.attach.position); g.quaternion.fromArray(at.attach.quaternion);
    robot.skeleton.bones[at.attach.bone].add(g); app.gun = g;
    for (const [n, q] of Object.entries(at.aim_pose.bones)) robot.skeleton.bones[n].quaternion.fromArray(q);
    scene.updateMatrixWorld(true);
    const fwd = new THREE.Vector3(0, 0, 1).applyQuaternion(g.getWorldQuaternion(new THREE.Quaternion()));
    let tris = 0; g.traverse(o => { if (o.isMesh) tris += o.geometry.index.count / 3; });
    return { fwd: fwd.toArray(), tris };
  }, [v, W]);
  if (info.fwd[2] < 0.999) errors.push(`${v}: 銃口が正面を向いていない ${info.fwd.map(x => x.toFixed(3))}`);
  console.log(v, 'rifle tris', info.tris, 'muzzle', info.fwd.map(x => x.toFixed(3)).join(' '));
  for (const [n, pos, tgt] of [['q', [2.6, 1.5, 3.4], [0, 1.0, 0.2]], ['s', [-4.3, 1.2, 0.3], [0, 1.0, 0.3]], ['h', [-1.3, 1.7, 1.2], [-0.1, 1.45, 0.25]]]) {
    await page.evaluate(([p, t]) => { app.camera.position.fromArray(p); app.controls.target.fromArray(t); app.controls.update(); }, [pos, tgt]);
    await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.locator('#view').screenshot({ path: path.join(out, `${v}_${n}.png`) });
  }
}
console.log('errors', errors.length);
errors.forEach(e => console.log('ERROR', e));
if (errors.length) process.exitCode = 1;
await browser.close(); server.close();
