// ガルムの確認:  node enemies/garm01/three/check.mjs <画像の出力先> [game|high]
// 読み込み、部位の有無、脚が現行の歩幅に届くか、足裏のずれ、砲塔の当たりを測り、画像を撮る
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { serve } from '../../../three/serve.mjs';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require(process.env.PLAYWRIGHT_DIR || '/opt/node22/lib/node_modules/playwright')); }
const out = process.argv[2] ?? 'garm_shots', v = process.argv[3] ?? 'game';
fs.mkdirSync(out, { recursive: true });
const server = await serve();
const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
const page = await browser.newPage({ viewport: { width: 900, height: 700 } });
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
await page.goto(`http://127.0.0.1:${server.address().port}/enemies/garm01/three/?v=${v}`);
await page.waitForFunction(() => window.app, null, { timeout: 120000 });

const info = await page.evaluate(() => {
  const { g, THREE, spec } = app;
  const missing = Object.keys(spec.nodes).filter(n => !g.node[n]);
  let tris = 0; g.root.traverse(o => { if (o.isMesh) tris += o.geometry.index.count / 3; });
  // 現行 game.js の歩き: 休止位置から世界で最大 1.0 遅れ、進行方向へ 2.0 先に降ろす(拡大率 1.6)
  let reach = -9, slip = 0;
  for (let k = 0; k < 16; k++) for (const s of [2.0 / 1.6, -1.0 / 1.6]) for (const lift of [0, 1.2 / 1.6]) {
    const dx = Math.cos(k / 16 * 7) * s, dz = Math.sin(k / 16 * 7) * s;
    const feet = Object.fromEntries(Object.keys(g.legs).map(id => [id, [dx, lift, dz]]));
    reach = Math.max(reach, app.pose({ feet }));
    g.root.updateMatrixWorld(true);
    for (const L of Object.values(g.legs)) {
      const want = L.rest.clone().add(new THREE.Vector3(dx, lift + L.ankleY, dz));
      slip = Math.max(slip, L.foot.getWorldPosition(new THREE.Vector3()).distanceTo(want));
    }
  }
  app.pose();
  // 砲塔を一周させても、砲身がミサイルの上を通れるか(高さのすき間)
  g.root.updateMatrixWorld(true);
  const gap = new THREE.Box3().setFromObject(g.node.barrel).min.y - new THREE.Box3().setFromObject(g.node.missile).max.y;
  const size = new THREE.Box3().setFromObject(g.root).getSize(new THREE.Vector3()).toArray();
  return { missing, tris, reach, slip, size, gap };
});
console.log(v, 'tris', info.tris, 'size', info.size.map(x => x.toFixed(2)).join(' x '), 'reach_over', info.reach.toFixed(3), 'foot_error', info.slip.toFixed(3), 'barrel_over_missile', info.gap.toFixed(3));
if (info.gap < 0) errors.push('砲身がミサイルに当たる');
if (info.missing.length) errors.push('部位がない: ' + info.missing);
if (info.reach > 0.001 || info.slip > 0.01) errors.push('脚が目標に届かない');

const T = [0, 5, 0];
const shots = [
  ['q', {}, [17, 11, 26], T], ['f', {}, [0, 7, 32], T], ['s', {}, [32, 7, 0], T], ['b', {}, [-16, 11, -26], T],
  ['closed', { open: 0 }, [6, 8, 27], T], ['open', { open: 1 }, [6, 8, 27], T],
  ['yaw', { yaw: 2.3 }, [17, 14, 26], T],
  ['walk', { feet: { legFL: [0, 0.75, 1.25], legBR: [0, 0.75, 1.25], legFR: [0, 0, -0.6], legBL: [0, 0, -0.6] } }, [26, 8, 14], T],
];
for (const [n, pose, pos, tgt] of shots) {
  await page.evaluate(([p, a, t]) => { app.pose(p); app.view(a, t); }, [pose, pos, tgt]);
  await page.screenshot({ path: path.join(out, `${v}_${n}.png`) });
}
// 分解図
await page.evaluate(() => {
  app.pose();
  const { g } = app, move = { turret: [0, 3.5, 0], barrel: [0, 0.3, 2.5], core: [0, -0.2, 6], shutter_F: [0, 3, 8], shutter_B: [0, 3, -5], missile: [-4, 0, 0] };
  for (const [n, d] of Object.entries(move)) g.node[n].position.add(new app.THREE.Vector3().fromArray(d));
  for (const L of Object.values(g.legs)) { L.upper.position.addScaledVector(L.u, 2.2); L.lower.position.addScaledVector(L.u, 1.3); L.foot.position.addScaledVector(L.u, 0.9).y -= 0.4; }
  app.view([30, 24, 36], [0, 4.5, 0]);
});
await page.screenshot({ path: path.join(out, `${v}_explode.png`) });
console.log('errors', errors.length);
errors.forEach(e => console.log('ERROR', e));
if (errors.length) process.exitCode = 1;
await browser.close(); server.close();
