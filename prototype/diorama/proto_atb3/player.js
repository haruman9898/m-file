import * as THREE from 'three';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';

// player-robot.glb / machine-gun.glb / sniper-rifle.glb を読むだけ(コードは実行しない)。
// 法線なしGLBなので再計算し、フラットシェーディングのトゥーン寄りLambertに差し替える。
// 頂点クラスタリングによる簡易間引き(この縮尺では細部が読めないため)
function decimate(geo, cells) {
  const g = geo.index ? geo.toNonIndexed() : geo; const p = g.attributes.position, uv = g.attributes.uv;
  g.computeBoundingBox(); const bb = g.boundingBox, size = Math.max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z), cs = size / cells;
  const map = new Map(), pos = [], uvs = [], cnt = []; const idx = new Array(p.count);
  for (let i = 0; i < p.count; i++) {
    const k = Math.floor((p.getX(i) - bb.min.x) / cs) + ',' + Math.floor((p.getY(i) - bb.min.y) / cs) + ',' + Math.floor((p.getZ(i) - bb.min.z) / cs);
    let j = map.get(k); if (j === undefined) { j = pos.length / 3; map.set(k, j); pos.push(0, 0, 0); uvs.push(0, 0); cnt.push(0); }
    pos[j * 3] += p.getX(i); pos[j * 3 + 1] += p.getY(i); pos[j * 3 + 2] += p.getZ(i); uvs[j * 2] += uv.getX(i); uvs[j * 2 + 1] += uv.getY(i); cnt[j]++; idx[i] = j;
  }
  for (let j = 0; j < cnt.length; j++) { pos[j * 3] /= cnt[j]; pos[j * 3 + 1] /= cnt[j]; pos[j * 3 + 2] /= cnt[j]; uvs[j * 2] /= cnt[j]; uvs[j * 2 + 1] /= cnt[j]; }
  const index = [], seen = new Set();
  for (let t = 0; t < idx.length; t += 3) { const a = idx[t], b = idx[t + 1], c = idx[t + 2]; if (a === b || b === c || a === c) continue; const key = [a, b, c].sort((x, y) => x - y).join('_'); if (seen.has(key)) continue; seen.add(key); index.push(a, b, c); }
  const out = new THREE.BufferGeometry(); out.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); out.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2)); out.setIndex(index);
  out.computeVertexNormals(); return out;
}
export async function loadPlayer(heightM = 1.75, opts = {}) {
  const loader = new GLTFLoader();
  const load = u => new Promise((res, rej) => loader.load(u, g => res(g.scene), undefined, rej));
  const dec = (o) => DEC[o.parent && o.parent.userData.k || 'robot'];
  const DEC = { robot: +(new URLSearchParams(location.search).get('dec') || 70), mg: 40, sr: 40 };
  const prep = (scene, bright = 1, k = 'robot') => {
    scene.userData.k = k; scene.traverse(o => { if (o.isMesh) o.parent.userData.k = k; });
    scene.traverse(o => {
      if (!o.isMesh) return;
      if (o.geometry.attributes.position.count > 2500) o.geometry = decimate(o.geometry, dec(o)); else o.geometry.computeVertexNormals();
      const map = o.material.map;
      if (map) { map.colorSpace = THREE.SRGBColorSpace; }
      o.material = new THREE.MeshLambertMaterial({ map, flatShading: true, color: new THREE.Color(bright, bright, bright) });
      o.castShadow = true; o.receiveShadow = false;
    });
  };
  const [robot, mg, sr] = await Promise.all([load('./models/player-robot.glb'), load('./models/machine-gun.glb'), load('./models/sniper-rifle.glb')]);
  prep(robot, 2.3, 'robot');
  if (opts.tint) robot.traverse(o => { if (o.isMesh) o.material.color.multiply(new THREE.Color(...opts.tint)); }); prep(mg, 2.0, 'mg'); prep(sr, 2.0, 'sr');
  const fit = (obj, axis, size) => {
    const b = new THREE.Box3().setFromObject(obj); const s = size / (b.max[axis] - b.min[axis]); obj.scale.multiplyScalar(s);
    const b2 = new THREE.Box3().setFromObject(obj); const c = b2.getCenter(new THREE.Vector3());
    obj.position.x -= c.x; obj.position.z -= c.z; obj.position.y -= b2.min.y;
  };
  fit(robot, 'y', heightM);
  const root = new THREE.Group(); root.name = 'player';
  const holder = new THREE.Group(); holder.add(robot); root.add(holder);
  fit(mg, 'z', heightM * 0.5); fit(sr, 'z', heightM * 0.72);
  const gunMount = new THREE.Group(); gunMount.position.set(-heightM * 0.19, heightM * 0.56, heightM * 0.25); root.add(gunMount);
  const guns = { mg, sr }; gunMount.add(mg); mg.position.y -= 0.0;
  // 黄色の差し色(小縮尺でもシルエットで読めるよう、バックパック上端・肩・頭頂)
  const yel = new THREE.MeshLambertMaterial({ color: 0xf2c21a, emissive: 0x4a3600, flatShading: true });
  const H = heightM;
  const yb = (w, h, d, x, y, z) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), yel); m.position.set(x, y * H, z); m.castShadow = true; holder.add(m); return m; };
  yb(0.4, 0.1, 0.22, 0, 0.745, -0.36); yb(0.18, 0.09, 0.2, 0.46, 0.745, 0); yb(0.18, 0.09, 0.2, -0.46, 0.745, 0); yb(0.14, 0.07, 0.14, 0, 0.935, 0.02);
  if (opts.marker !== undefined) { // 機体識別: 頭上の細い色マーカー(逆円錐+細い柱)
    const mm = new THREE.MeshBasicMaterial({ color: opts.marker }); const cone = new THREE.Mesh(new THREE.ConeGeometry(0.26, 0.55, 4).rotateX(Math.PI), mm); cone.position.set(0, H * 1.0 + 0.55, 0.02); root.add(cone);
    const pole = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.3, 0.07), mm); pole.position.set(0, H * 1.0 + 0.1, 0.02); root.add(pole);
  }
  return { root, holder, robot, gunMount, guns, setWeapon(w) { gunMount.clear(); gunMount.add(guns[w]); } };
}
