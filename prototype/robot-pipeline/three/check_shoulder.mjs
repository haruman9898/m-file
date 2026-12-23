// 肩武器の確認:  node three/check_shoulder.mjs <画像の出力先> <肩武器フォルダ> [ライフルのフォルダ]
// 構えとライフルを付けた機体に attach.json の値だけで載せ、構え・歩き・走りで正面を向くかを測って撮る
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { serve } from './serve.mjs';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_DIR || '/opt/node22/lib/node_modules/playwright')); }
const out = process.argv[2] ?? 'shoulder_shots', S = process.argv[3] ?? 'weapons/missile01', R = process.argv[4] ?? 'weapons/rifle01';
fs.mkdirSync(out, { recursive: true });
const server = await serve();
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 700, height: 900 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`http://127.0.0.1:${server.address().port}/three/`);
await page.waitForFunction(() => window.app, null, { timeout: 90000 });
for (const v of ['game', 'high']) {
  const info = await page.evaluate(async ([v, S, R]) => {
    const { robot, THREE, scene } = app;
    const json = async u => (await fetch(u)).json();
    const at = await json(`../${R}/attach.json`), st = await json(`../${S}/attach.json`);
    await robot.equip(robot.partUrls(`../web/${v}`));
    await robot.equip(Object.fromEntries(['slot_arm_L_hand', 'slot_arm_R_hand'].map(n => [n, `../${R}/web/${v}/${n}.glb`])));
    for (const o of app.extra ?? []) o.removeFromParent();
    const put = async (url, name, a) => {
      const o = (await robot.loader.loadAsync(url)).scene.getObjectByName(name);
      o.position.fromArray(a.position); o.quaternion.fromArray(a.quaternion); robot.skeleton.bones[a.bone].add(o); return o;
    };
    app.mixer?.stopAllAction();
    for (const [n, q] of Object.entries(at.aim_pose.bones)) robot.skeleton.bones[n].quaternion.fromArray(q);
    const gun = await put(`../${R}/web/${v}/rifle.glb`, 'rifle', at.attach), pod = await put(`../${S}/web/${v}/missile.glb`, 'missile', st.attach);
    app.extra = [gun, pod];
    const q = new THREE.Quaternion(), f = new THREE.Vector3(), Z = new THREE.Vector3(0, 0, 1);
    const off = () => { robot.root.updateMatrixWorld(true); return f.set(0, 0, 1).applyQuaternion(pod.getWorldQuaternion(q)).angleTo(Z) * 180 / Math.PI; };
    const res = { aim: off() };
    let tris = 0; pod.traverse(o => { if (o.isMesh) tris += o.geometry.index.count / 3; });
    res.tris = tris;
    for (const name of ['walk', 'run']) {
      const clip = THREE.AnimationClip.parse(await json(`../${R}/motion/${name}.json`));
      app.mixer = new THREE.AnimationMixer(robot.root); app.mixer.clipAction(clip).play();
      res[name] = 0;
      for (let i = 0; i < 60; i++) { app.mixer.setTime(clip.duration * i / 60); res[name] = Math.max(res[name], off()); }
      app.mixer.stopAllAction();
    }
    for (const [n, q_] of Object.entries(at.aim_pose.bones)) robot.skeleton.bones[n].quaternion.fromArray(q_);
    return res;
  }, [v, S, R]);
  console.log(v, 'missile tris', info.tris, 'forward_off_deg aim', info.aim.toFixed(2), 'walk', info.walk.toFixed(2), 'run', info.run.toFixed(2));
  if (Math.max(info.aim, info.walk, info.run) > 1) errors.push(`${v}: 肩武器が正面を向いていない`);
  for (const [n, pos, tgt] of [['q', [2.6, 1.9, 3.4], [0, 1.15, 0.1]], ['f', [0, 1.6, 4.6], [0, 1.15, 0]], ['l', [4.4, 1.7, 0.1], [0, 1.2, 0.1]],
    ['b', [0.55, 2.0, -1.5], [0.08, 1.7, -0.05]], ['m', [1.5, 2.05, 1.3], [0.12, 1.72, 0.1]], ['k', [0.12, 3.1, -0.25], [0.1, 1.7, 0.0]]]) {
    await page.evaluate(([p, t]) => { app.camera.position.fromArray(p); app.controls.minDistance = 0; app.controls.target.fromArray(t); app.controls.update(); }, [pos, tgt]);
    await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
    await page.locator('#view').screenshot({ path: path.join(out, `${v}_${n}.png`) });
  }
  // 立ち姿(ライフルなし。全ての骨が無回転)
  await page.evaluate(async v => {
    const { robot } = app;
    for (const [n, b] of Object.entries(robot.skeleton.bones)) { b.quaternion.identity(); if (n === 'hips') b.position.set(0, 1.1, 0.03); }
    await robot.equip(Object.fromEntries(['slot_arm_L_hand', 'slot_arm_R_hand'].map(n => [n, `../web/${v}/${n}.glb`])));
    app.extra[0].visible = false; app.camera.position.set(0.9, 1.9, 3.6); app.controls.target.set(0, 1.25, 0); app.controls.update();
  }, v);
  await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  await page.locator('#view').screenshot({ path: path.join(out, `${v}_s.png`) });
}
console.log('errors', errors.length);
errors.forEach(e => console.log('ERROR', e));
if (errors.length) process.exitCode = 1;
await browser.close(); server.close();
