// 歩き・走りの再生確認:  node three/check_motion.mjs <連番画像の出力先> [武器フォルダ]
// motion/*.json を AnimationMixer で再生し、キーの間も含めて銃口が正面を向くかを測り、横と斜めから撮る
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { serve } from './serve.mjs';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_DIR || '/opt/node22/lib/node_modules/playwright')); }
const out = process.argv[2] ?? 'motion_shots', W = process.argv[3] ?? 'weapons/rifle01';
fs.mkdirSync(out, { recursive: true });
const server = await serve();
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 700, height: 900 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`http://127.0.0.1:${server.address().port}/three/`);
await page.waitForFunction(() => window.app, null, { timeout: 90000 });
await page.evaluate(async W => {
  const { robot, THREE, scene } = app;
  const at = await (await fetch(`../${W}/attach.json`)).json();
  await robot.equip(robot.partUrls('../web/game'));
  await robot.equip(Object.fromEntries(['slot_arm_L_hand', 'slot_arm_R_hand'].map(n => [n, `../${W}/web/game/${n}.glb`])));
  const g = (await robot.loader.loadAsync(`../${W}/web/game/rifle.glb`)).scene.getObjectByName('rifle');
  g.position.fromArray(at.attach.position); g.quaternion.fromArray(at.attach.quaternion);
  robot.skeleton.bones[at.attach.bone].add(g); app.gun = g;
  for (const [n, q] of Object.entries(at.aim_pose.bones)) robot.skeleton.bones[n].quaternion.fromArray(q);
  app.grid = new THREE.GridHelper(12, 24, 0x333333, 0x555555); scene.add(app.grid);
}, W);
for (const name of ['walk', 'run']) {
  const info = await page.evaluate(async ([W, name]) => {
    const { robot, THREE } = app;
    const json = await (await fetch(`../${W}/motion/${name}.json`)).json();
    const clip = THREE.AnimationClip.parse(json);
    app.mixer?.stopAllAction(); app.mixer = new THREE.AnimationMixer(robot.root); app.mixer.clipAction(clip).play();
    let worst = 0;
    const q = new THREE.Quaternion(), f = new THREE.Vector3();
    for (let i = 0; i < 200; i++) {
      app.mixer.setTime(clip.duration * i / 200); robot.root.updateMatrixWorld(true);
      f.set(0, 0, 1).applyQuaternion(app.gun.getWorldQuaternion(q));
      worst = Math.max(worst, f.angleTo(new THREE.Vector3(0, 0, 1)) * 180 / Math.PI);
    }
    return { duration: clip.duration, speed: JSON.parse(json.userData).speed_mps, worst, tracks: clip.tracks.length };
  }, [W, name]);
  console.log('PLAY', name, 'tracks', info.tracks, 'duration', info.duration, 'speed_mps', info.speed, 'muzzle_max_deg', info.worst.toFixed(2));
  if (info.worst > 2) errors.push(`${name}: 銃口がぶれる ${info.worst.toFixed(1)}度`);
  const fps = 20, n = Math.round(info.duration * fps);
  for (let i = 0; i < n; i++) {
    for (const [v, pos] of [['s', [-5.2, 1.3, 0.2]], ['q', [-2.6, 1.7, 4.2]]]) {
      await page.evaluate(([t, speed, p]) => {
        app.mixer.setTime(t);
        app.grid.position.z = -((speed * t) % 0.5);        // 床を後ろへ流す(足が滑れば見える)
        app.camera.position.fromArray(p); app.controls.target.set(0, 0.95, 0.2); app.controls.update();
      }, [info.duration * i / n, info.speed, pos]);
      await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
      await page.locator('#view').screenshot({ path: path.join(out, `${name}_${v}_${String(i).padStart(2, '0')}.png`) });
    }
  }
}
console.log('errors', errors.length);
errors.forEach(e => console.log('ERROR', e));
if (errors.length) process.exitCode = 1;
await browser.close(); server.close();
