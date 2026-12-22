// 工程7の検査:  node three/check.mjs <画像の出力先> [機体フォルダ(robot-pipeline からの相対。省略は unit01)]
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { serve } from './serve.mjs';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_DIR || '/opt/node22/lib/node_modules/playwright')); }
const out = process.argv[2] ?? 'three_shots';
fs.mkdirSync(out, { recursive: true });
const unit = process.argv[3] ? process.argv[3].replace(/\/$/, '') + '/' : '';
const server = await serve();
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 540, height: 960 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`http://127.0.0.1:${server.address().port}/three/?unit=${unit}`);
await page.waitForFunction('window.app', null, { timeout: 60000 });
const frame = () => page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
const shot = async n => { await frame(); await page.screenshot({ path: path.join(out, n + '.png') }); };
const mem = async () => { await frame(); return page.evaluate(() => ({ ...app.renderer.info.memory })); };
const check = (ok, msg) => { if (!ok) errors.push(msg); };

await shot('1_game');
const r = await page.evaluate(() => {
  const { THREE, robot, spec } = app;
  app.scene.updateMatrixWorld(true);
  let gap = 0;
  for (const [n, b] of Object.entries(robot.skeleton.bones)) gap = Math.max(gap, b.getWorldPosition(new THREE.Vector3()).distanceTo(new THREE.Vector3(...spec.joints[n])));
  const bad = [...robot.parts].filter(([n, p]) => p.object.parent.name !== spec.parts[n].bone || p.object.position.length() > 1e-9).map(([n]) => n);
  return { parts: robot.parts.size, gap, bad };
});
check(r.parts === 15, `部位数 ${r.parts}`);
check(r.gap < 1e-6, `関節位置のずれ ${r.gap}`);
check(!r.bad.length, `取り付け先が違う: ${r.bad}`);

const base = await mem();
for (let i = 0; i < 3; i++) for (const v of ['high', 'game']) await page.evaluate(v => app.robot.equip(app.robot.partUrls(`${app.base}web/${v}`)), v);
const after = await mem();
check(after.geometries === base.geometries && after.textures === base.textures, `換装でメモリが増えた ${JSON.stringify(base)} -> ${JSON.stringify(after)}`);

// 続けて要求したときは最後の要求が残る。読めないURLがあれば何も変えない
const s = await page.evaluate(async () => {
  const { robot } = app;
  await Promise.all([robot.equip(robot.partUrls(`${app.base}web/high`)), robot.equip(robot.partUrls(`${app.base}web/game`))]);
  const last = [...robot.parts.values()].every(p => p.url.includes('/game/'));
  let threw = false;
  const before = robot.parts.get('slot_head').object;
  try { await robot.equip({ slot_head: `${app.base}web/high/slot_head.glb`, slot_torso: `${app.base}web/none.glb` }); } catch { threw = true; }
  return { last, threw, kept: robot.parts.get('slot_head').object === before, n: robot.parts.size };
});
check(s.last, '古い要求が後から上書きした');
check(s.threw && s.kept && s.n === 15, `読込失敗時の扱い ${JSON.stringify(s)}`);
const again = await mem();
check(again.geometries === base.geometries && again.textures === base.textures, `競合・失敗の後にメモリが増えた ${JSON.stringify(again)}`);
for (let i = errors.length - 1; i >= 0; i--) if (errors[i].includes('404') ) errors.splice(i, 1);   // わざと読ませた存在しないURL

await page.evaluate(() => { const v = [20, 10, 25, 60, 20, 70, 40, 60, 0, 75, 0]; app.sliders.forEach((s, i) => { s.value = v[i]; s.oninput(); }); });
await shot('2_pose');
await page.click('#reset');
await page.click('#variant'); await page.waitForFunction(() => document.getElementById('info').textContent.startsWith('高精細'));
await shot('3_high');
await page.click('#armor'); await shot('4_frame');
const empty = await mem();
check(empty.geometries < base.geometries && empty.textures < base.textures, `外してもメモリが減らない ${JSON.stringify(empty)}`);
const end = await page.evaluate(async () => { app.robot.dispose(); await new Promise(requestAnimationFrame); app.renderer.render(app.scene, app.camera); return { ...app.renderer.info.memory }; });
console.log('memory', JSON.stringify({ equipped: base, afterSwaps: again, unequipped: empty, disposed: end }));
console.log('errors', errors.length);
errors.forEach(e => console.log('ERROR', e));
if (errors.length) process.exitCode = 1;
await browser.close(); server.close();
