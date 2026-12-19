// pixelfx(MIT, vendor/pixelfx) -> Three.js ビルボード橋渡し。
// 効果は2Dピクセルのフレームに描かれる。毎フレーム オフスクリーンcanvasへ composite して CanvasTexture にし、
// 地面の指定位置に立つ THREE.Sprite として貼る。ネット・DOM書き換えなし。
import * as THREE from 'three';
import { createFrame, clearFrame, createFx, composite } from './vendor/pixelfx/src/core/index.js';
import * as smallExplosion from './vendor/pixelfx/src/fx/explosions/small-explosion.js';
import * as dirtExplosion from './vendor/pixelfx/src/fx/explosions/dirt-explosion.js';
import * as bigExplosion from './vendor/pixelfx/src/fx/explosions/big-explosion.js';
import * as hitSpark from './vendor/pixelfx/src/fx/impacts/hit-spark.js';
import * as bulletImpact from './vendor/pixelfx/src/fx/impacts/bullet-impact.js';
import * as groundSlam from './vendor/pixelfx/src/fx/impacts/ground-slam.js';
import * as muzzleSmg from './vendor/pixelfx/src/fx/projectiles/muzzle-smg.js';

export const FX = { small: smallExplosion, dirt: dirtExplosion, big: bigExplosion, spark: hitSpark, bullet: bulletImpact, slam: groundSlam, muzzle: muzzleSmg };

export function createFxBridge(scene, { maxActive = 3, drawEvery = 2 } = {}) {
  const active = [], stats = { spawned: 0, dropped: 0, texBytes: 0 };
  const pool = [];
  function acquire(w, h) {
    const k = w + 'x' + h; const i = pool.findIndex(p => p.k === k); if (i >= 0) return pool.splice(i, 1)[0];
    const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext('2d'); const img = ctx.createImageData(w, h);
    const tex = new THREE.CanvasTexture(canvas); tex.magFilter = THREE.NearestFilter; tex.minFilter = THREE.NearestFilter; tex.generateMipmaps = false; tex.colorSpace = THREE.SRGBColorSpace;
    const mat = new THREE.SpriteMaterial({ map: tex, transparent: true, depthWrite: false, fog: false, toneMapped: false });
    const spr = new THREE.Sprite(mat); spr.renderOrder = 20;
    return { k, canvas, ctx, img, tex, mat, spr, frame: createFrame(w, h) };
  }
  /** kind: FX のキー。pos: ワールド座標(地面)。px: 1ピクセルのワールド寸法(m)。life: 早めに止める秒数 */
  function spawn(kind, pos, { px = 0.12, life = null, opts = {}, lift = 0 } = {}) {
    const mod = FX[kind]; const [w, h] = mod.meta.size, [ox, oy] = mod.meta.origin;
    if (active.length >= maxActive) { stats.dropped++; return null; }
    const r = acquire(w, h); r.frame.ox = -ox; r.frame.oy = -oy;
    const fx = createFx(mod, { x: 0, y: 0, seed: (Math.random() * 1e6) | 0, ...opts });
    r.spr.center.set(ox / w, 1 - oy / h); r.spr.scale.set(w * px, h * px, 1); r.spr.position.copy(pos); r.spr.position.y += lift;
    scene.add(r.spr); stats.spawned++;
    const rec = { r, fx, life, t: 0, stopped: false, n: 0 }; active.push(rec); draw(rec); return rec;
  }
  function draw(rec) {
    const { r, fx } = rec; clearFrame(r.frame); fx.draw(r.frame, 'back'); fx.draw(r.frame, 'front');
    composite(r.frame, r.img.data, null); r.ctx.putImageData(r.img, 0, 0); r.tex.needsUpdate = true;
  }
  function update(dt) {
    for (let i = active.length - 1; i >= 0; i--) {
      const rec = active[i]; rec.t += dt; rec.fx.update(dt);
      if (rec.life != null && !rec.stopped && rec.t > rec.life) { rec.fx.stop(); rec.stopped = true; }
      if (rec.fx.done()) { scene.remove(rec.r.spr); pool.push(rec.r); active.splice(i, 1); continue; }
      if ((rec.n++ % drawEvery) === 0) draw(rec);   // 30fpsで描き直す(元のfpsは30)
    }
  }
  return { spawn, update, stats, get active() { return active.length; } };
}
