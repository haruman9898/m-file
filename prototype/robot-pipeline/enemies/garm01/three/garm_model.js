// garm.glb を読み込んで動かすための最小限の関数(ゲーム側へそのまま写せる)
import * as THREE from 'three';

export const LEGS = ['legFL', 'legFR', 'legBL', 'legBR'];
const UP = new THREE.Vector3(0, 1, 0);

/** 読み込んだ scene から部位を集め、脚の計算に使う寸法を作る */
export function setupGarm(scene, spec) {
  const root = scene.getObjectByName('garm');
  const node = {};
  for (const n of Object.keys(spec.nodes)) node[n] = root.getObjectByName(n);
  const legs = {};
  for (const id of LEGS) {
    const s = spec.legs[id];
    const [H, K, A] = ['hip', 'knee', 'ankle'].map(k => new THREE.Vector3().fromArray(s[k]));
    const u = A.clone().sub(H).setY(0).normalize();                  // 脚が向いている水平方向
    const plane = v => [v.dot(u), v.y];                              // 脚の縦の面の座標
    const [ur, uy] = plane(K.clone().sub(H)), [lr, ly] = plane(A.clone().sub(K));
    legs[id] = {
      hip: H, u, a: Math.hypot(ur, uy), b: Math.hypot(lr, ly), th1: Math.atan2(uy, ur), th2: Math.atan2(ly, lr),
      yaw0: Math.atan2(u.x, u.z), rest: new THREE.Vector3(A.x, 0, A.z), ankleY: A.y,
      upper: node[`${id}_upper`], lower: node[`${id}_lower`], foot: node[`${id}_foot`],
    };
  }
  return { root, node, legs, spec };
}

/** 足裏の接地点 ground(garm ローカル座標)に足を置く。脚の長さは変えず、膝は上に曲がる */
export function solveLeg(L, ground) {
  const d = new THREE.Vector3(ground.x, ground.y + L.ankleY, ground.z).sub(L.hip);
  const yaw = Math.atan2(d.x, d.z) - L.yaw0;
  const r = Math.hypot(d.x, d.z), y = d.y;
  const dist = THREE.MathUtils.clamp(Math.hypot(r, y), Math.abs(L.a - L.b) + 1e-3, L.a + L.b - 1e-3);
  const alpha = Math.acos((L.a * L.a + dist * dist - L.b * L.b) / (2 * L.a * dist));
  const t1 = Math.atan2(y, r) + alpha;
  const t2 = Math.atan2(y - L.a * Math.sin(t1), r - L.a * Math.cos(t1));
  const axis = new THREE.Vector3().crossVectors(L.u, UP).normalize(); // この軸で角度を増やすと上がる
  const d1 = t1 - L.th1, d2 = t2 - L.th2;
  L.upper.quaternion.setFromAxisAngle(UP, yaw).multiply(new THREE.Quaternion().setFromAxisAngle(axis, d1));
  L.lower.quaternion.setFromAxisAngle(axis, d2 - d1);
  L.foot.quaternion.setFromAxisAngle(axis, -d2);                      // 足裏は水平のまま
  return Math.hypot(r, y) - (L.a + L.b);                              // 正なら届いていない
}

/** 0=閉, 1=開 */
export function setShutter(g, open) {
  for (const [n, deg] of Object.entries(g.spec.shutter.open_deg))
    g.node[n].quaternion.setFromAxisAngle(new THREE.Vector3().fromArray(g.spec.shutter.axis), THREE.MathUtils.degToRad(deg) * open);
}
