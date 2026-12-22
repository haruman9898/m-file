import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RobotSkeleton, loadSpec } from './robot.js';

// 初期機体(15部位 + rig_spec.json の骨組み)。モデルは robot-pipeline の出力をそのまま使う。
// ジオラマの見た目に合わせ、PBR材質は map 付き Lambert に差し替える(環境マップ/ACESは使わない)。
// 銃(machine-gun / sniper-rifle)は旧機体と同じ扱い(法線なしGLBの簡易間引き)。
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
// GLBの読み込みは1回だけ。3機はジオメトリとテクスチャを共有し、材質は機体ごとに作る(撃破時の暗転のため)
let assets = null;
function loadAssets() {
  return assets ??= (async () => {
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const spec = await loadSpec('./models/robot/rig_spec.json');
    const parts = await Promise.all(Object.keys(spec.parts).map(async n => {
      const scene = (await loader.loadAsync(`./models/robot/${n}.glb`)).scene;
      return { bone: spec.parts[n].bone, object: scene.getObjectByName(n) ?? scene.children[0] };
    }));
    const [mg, sr] = await Promise.all(['machine-gun', 'sniper-rifle'].map(async n => (await loader.loadAsync(`./models/${n}.glb`)).scene));
    return { spec, parts, mg, sr };
  })();
}
export async function loadPlayer(heightM = 4.2, opts = {}) {
  const Q = new URLSearchParams(location.search);
  const { spec, parts, mg: mgSrc, sr: srSrc } = await loadAssets();
  const bright = +(Q.get('bright') || 1.15);
  const tint = new THREE.Color(...(opts.tint || [1, 1, 1]));

  const skel = new RobotSkeleton(spec);
  for (const p of parts) skel.bones[p.bone].add(p.object.clone());
  skel.root.traverse(o => {
    if (!o.isMesh) return;
    const src = o.material, frame = o.name.startsWith('frame_');
    o.material = new THREE.MeshLambertMaterial({ map: src.map, normalMap: src.normalMap, normalScale: src.normalScale.clone(), side: src.side });
    o.material.color.copy(src.color).multiplyScalar(frame ? 1 : bright).multiply(tint);
    o.castShadow = true; o.receiveShadow = false;
  });
  const bones = skel.bones;
  // 立ち姿(仮): 右ひじを曲げて銃の握りへ。左右の腕はわずかに開く
  bones.shoulder_R.rotation.x = -0.2; bones.elbow_R.rotation.x = -1.2;
  bones.shoulder_L.rotation.x = -0.08; bones.elbow_L.rotation.x = -0.25;
  skel.root.scale.setScalar(heightM / spec.height);

  const root = new THREE.Group(); root.name = 'player';
  const holder = new THREE.Group(); holder.add(skel.root); root.add(holder);

  const prepGun = (src, size) => {
    const g = src.clone();
    g.traverse(o => {
      if (!o.isMesh) return;
      if (o.geometry.attributes.position.count > 2500) o.geometry = decimate(o.geometry, 40); else { o.geometry = o.geometry.clone(); o.geometry.computeVertexNormals(); }
      const map = o.material.map; if (map) map.colorSpace = THREE.SRGBColorSpace;
      o.material = new THREE.MeshLambertMaterial({ map, flatShading: true, color: new THREE.Color(2, 2, 2) });
      o.castShadow = true;
    });
    const b = new THREE.Box3().setFromObject(g); g.scale.multiplyScalar(size / (b.max.z - b.min.z));
    const b2 = new THREE.Box3().setFromObject(g); const c = b2.getCenter(new THREE.Vector3()); g.position.x -= c.x; g.position.z -= c.z; g.position.y -= b2.min.y;
    return g;
  };
  const guns = { mg: prepGun(mgSrc, heightM * 0.5), sr: prepGun(srSrc, heightM * 0.72) };
  // 銃は仮置き: 右手の位置に合わせる(持ち方・向きは次の段階)
  root.updateMatrixWorld(true);
  const hand = bones.weapon_R.getWorldPosition(new THREE.Vector3());
  const gunMount = new THREE.Group(); gunMount.position.set(hand.x, hand.y - heightM * 0.04, hand.z + heightM * 0.04); root.add(gunMount);
  gunMount.add(guns.mg);
  if (opts.marker !== undefined) { // 機体識別: 頭上の細い色マーカー(逆円錐+細い柱)
    const H = heightM;
    const mm = new THREE.MeshBasicMaterial({ color: opts.marker }); const cone = new THREE.Mesh(new THREE.ConeGeometry(0.26, 0.55, 4).rotateX(Math.PI), mm); cone.position.set(0, H * 1.0 + 0.85, 0.02); root.add(cone);
    const pole = new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.3, 0.07), mm); pole.position.set(0, H * 1.0 + 0.4, 0.02); root.add(pole);
  }
  return { root, holder, robot: skel.root, bones, gunMount, guns, setWeapon(w) { gunMount.clear(); gunMount.add(guns[w]); } };
}
