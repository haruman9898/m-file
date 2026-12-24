// ガルムの「ズッシリ」歩き(B案、2026-12-24 ユーザー決定)。対角の2本ずつ、ゆっくり持ち上げて叩きつけ、着地で胴が沈む
import * as THREE from 'three';
import { solveLeg, LEGS } from './garm_model.js';

export const HEAVY = {
  beat: 1.6,      // 一歩の間隔(秒)
  wind: 0.25,     // ためる
  swing: 0.95,    // 足を振る
  speed: 1.2,     // 平均の速さ(世界の単位/秒)
  lift: 2.4,      // 足の上がる高さ(世界)
  sink: 0.75,     // 着地で胴が沈む深さ(世界)
  roll: 0.022,    // ためるときの胴の傾き(rad)
  slack: 0.6,     // 休止位置からこれだけずれたら踏み直す(止まって旋回するとき)
};
const PAIRS = [[0, 3], [1, 2]];                      // LEGS の番号: 前左+後右、前右+後左
const UP = new THREE.Vector3(0, 1, 0);
const ease = u => u * u * (3 - 2 * u);

/**
 * group: ガルムを置くグループ(位置・向き・拡大率はゲーム側が持つ)。g.root はその子で、沈みと傾きはこちらが g.root に入れる。
 * update(dt, {moving, dir, dead}) は「このフレームで前へ進む距離(世界)」を返すので、ゲーム側が group.position に足す。
 */
export function createHeavyWalk(g, group, { groundY = () => 0, onImpact = () => {}, ...tune } = {}) {
  const T = { ...HEAVY, ...tune };
  const restWorld = L => { const r = group.localToWorld(L.rest.clone()); r.y = groundY(r.x, r.z); return r; };
  group.updateMatrixWorld(true);
  const feet = LEGS.map(id => { const L = g.legs[id], w = restWorld(L); return { id, L, w, from: w.clone(), to: w.clone(), stepping: false, t: 0 }; });
  let clock = 0, running = false, pair = 0, began = false, sinceHit = 9, lean = 0, yaw0 = group.rotation.y, yawRate = 0;

  function update(dt, { moving = false, dir = null, dead = {} } = {}) {
    // 旋回の速さ(ゲーム側の group.rotation.y の変化)。着地点はこの先を読んで決める
    const dy = Math.atan2(Math.sin(group.rotation.y - yaw0), Math.cos(group.rotation.y - yaw0)); yaw0 = group.rotation.y;
    if (dt > 0) yawRate += (dy / dt - yawRate) * Math.min(1, dt * 8);
    group.updateMatrixWorld(true);
    // 歩き出し: 前へ進むとき、または旋回などで足が休止位置からずれたとき。始めた一歩は最後まで踏む
    if (!running && (moving || feet.some(f => !dead[f.id] && f.w.distanceTo(restWorld(f.L)) > T.slack * group.scale.x))) { running = true; clock = 0; began = false; }
    let advance = 0;
    if (running) {
      const before = clock; clock += dt;
      if (!began && clock >= T.wind) {
        began = true;
        const ahead = new THREE.Vector3(); if (moving && dir) ahead.copy(dir).setY(0).normalize().multiplyScalar(T.speed * T.beat);
        for (const i of PAIRS[pair]) {
          const f = feet[i]; if (dead[f.id]) continue;
          f.stepping = true; f.t = 0; f.from.copy(f.w); f.to.copy(restWorld(f.L)).sub(group.position).applyAxisAngle(UP, yawRate * T.beat).add(group.position).add(ahead); f.to.y = groundY(f.to.x, f.to.z);
        }
      }
      // 前へ出るのは足を振っている間だけ(平均が speed になる)
      const prog = t => (1 - Math.cos(THREE.MathUtils.clamp((t - T.wind) / T.swing, 0, 1) * Math.PI)) / 2;
      if (moving) advance = T.speed * T.beat * (prog(clock) - prog(before));
      if (clock >= T.beat) { clock -= T.beat; pair = 1 - pair; began = false; if (!moving) running = false; }
    }
    for (const f of feet) {
      if (dead[f.id]) { f.stepping = false; f.w.copy(restWorld(f.L)); continue; }   // 壊れた脚は引きずる
      if (!f.stepping) continue;
      f.t += dt / T.swing; const u = Math.min(f.t, 1);
      f.w.lerpVectors(f.from, f.to, ease(Math.min(1, u / 0.82)));
      f.w.y = THREE.MathUtils.lerp(f.from.y, f.to.y, u) + T.lift * (u < 0.72 ? Math.sin(u / 0.72 * Math.PI / 2) : 1 - ((u - 0.72) / 0.28) ** 2);
      if (u >= 1) { f.stepping = false; f.w.copy(f.to); sinceHit = 0; onImpact(f.w.clone(), f.id); }
    }
    // 胴の沈みと傾き(g.root はグループの子なので、世界の長さは拡大率で割る)
    sinceHit += dt;
    const wind = running && clock < T.wind + T.swing ? Math.sin(Math.min(1, clock / (T.wind + T.swing * 0.6)) * Math.PI) : 0;
    const sink = sinceHit < 1.2 ? -T.sink * Math.exp(-sinceHit * 4.5) * Math.sin(Math.min(sinceHit * 9, 20)) : 0;
    lean += ((pair ? 1 : -1) * wind * T.roll - lean) * Math.min(1, dt * 12);
    g.root.position.y = (sink - wind * 0.12) / group.scale.y;
    g.root.rotation.z = lean;
    // 脚を解く。group は呼び出し後に advance だけ動くので、ここでは今の位置で合わせる
    group.updateMatrixWorld(true);
    return advance;
  }
  /** group を動かしたあとに呼び、脚を接地点へ合わせる。戻り値は脚の長さを超えた量(garm ローカル、正なら届いていない) */
  function solve() {
    group.updateMatrixWorld(true);
    let over = -9;
    for (const f of feet) {
      const local = g.root.worldToLocal(f.w.clone());
      solveLeg(f.L, local);
      over = Math.max(over, local.clone().setY(local.y + f.L.ankleY).sub(f.L.hip).length() - (f.L.a + f.L.b));
    }
    return over;
  }
  return { update, solve, feet, tune: T };
}
