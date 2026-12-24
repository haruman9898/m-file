// 歩きの確認(ブラウザ不要):  node enemies/garm01/three/check_walk.mjs
// 直進・停止・旋回・脚の破壊で、脚が届くか、足が地面に残るかを測る
import fs from 'node:fs';
import * as THREE from 'three';
import { setupGarm } from './garm_model.js';
import { createHeavyWalk } from './garm_walk.js';

const spec = JSON.parse(fs.readFileSync(new URL('../garm_spec.json', import.meta.url)));
function make() {
  const scene = new THREE.Group(), root = new THREE.Group(); root.name = 'garm'; scene.add(root);
  const objs = { garm: root };
  for (const [n, s] of Object.entries(spec.nodes)) { objs[n] = new THREE.Group(); objs[n].name = n; }
  for (const [n, s] of Object.entries(spec.nodes)) {
    objs[s.parent].add(objs[n]);
    const p = new THREE.Vector3().fromArray(s.position); if (s.parent !== 'garm') p.sub(new THREE.Vector3().fromArray(spec.nodes[s.parent].position));
    objs[n].position.copy(p);
  }
  const g = setupGarm(scene, spec), group = new THREE.Group(); group.scale.setScalar(1.6); group.add(g.root);
  return { g, group };
}
function run(name, { secs = 20, yawRate = 0, move = () => true, dead = {}, speed }) {
  const { g, group } = make();
  let hits = 0;
  const walk = createHeavyWalk(g, group, { onImpact: () => hits++, ...(speed ? { speed } : {}) });
  let over = -9, dist = 0;
  const dt = 1 / 60;
  for (let t = 0; t < secs; t += dt) {
    group.rotation.y += yawRate * dt;
    const dir = new THREE.Vector3(Math.sin(group.rotation.y), 0, Math.cos(group.rotation.y));
    const adv = walk.update(dt, { moving: move(t), dir, dead });
    group.position.addScaledVector(dir, adv); dist += adv;
    over = Math.max(over, walk.solve());
  }
  console.log(name.padEnd(22), 'speed', (dist / secs).toFixed(2), 'impacts', hits, 'reach_over', over.toFixed(3));
  return over;
}
const r = [
  run('straight', {}),
  run('stop and go', { move: t => t % 6 < 3 }),
  run('turn 0.10 rad/s', { yawRate: 0.10 }),
  run('turn 0.20 rad/s', { yawRate: 0.20 }),
  run('turn 0.40 rad/s', { yawRate: 0.40 }),
  run('turn in place 0.20', { yawRate: 0.20, move: () => false }),
  run('one leg dead', { dead: { legFL: true } }),
  run('two legs dead', { dead: { legFL: true, legBR: true } }),
];
process.exitCode = 0;
