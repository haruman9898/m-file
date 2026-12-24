// ガルム: モデリング担当の garm01(主砲・ミサイル・前後シャッター・コア・4脚。ガトリングは無し)。
// 歩きは garm_walk.js(「ズッシリ」)、脚の計算は garm_model.js。どちらも robot-pipeline の出力をそのまま使う。
// ジオラマの見た目に合わせ、PBR材質は map 付き Lambert に差し替える(環境マップは使わない)。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { setupGarm, solveLeg, setShutter, LEGS } from './garm_model.js';
import { createHeavyWalk } from './garm_walk.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const partOf = (o) => {
  for (; o; o = o.parent) {
    const n = o.name;
    if (n.startsWith('leg')) return n.slice(0, 5);
    if (n === 'turret' || n === 'barrel') return 'turret';
    if (n === 'missile' || n === 'core') return n;
    if (n.startsWith('shutter')) return 'core';
    if (n === 'body') break;
  }
  return 'hull';
};

export async function createGarm() {
  const Q = new URLSearchParams(location.search), bright = +(Q.get('gbright') || 1.0);
  const spec = await (await fetch('./models/garm/garm_spec.json')).json();
  const gltf = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('./models/garm/garm.glb');
  const g = setupGarm(gltf.scene, spec);
  const root = new THREE.Group(); root.name = 'garm'; root.add(g.root);
  const partMats = { turret: [], missile: [], core: [], legFL: [], legFR: [], legBL: [], legBR: [], hull: [] };
  const made = new Map();   // 部位ごとに材質を分ける(点滅や黒焦げを部位単位でかけるため)
  g.root.traverse(o => {
    if (!o.isMesh) return;
    const part = partOf(o), src = o.material, key = part + '|' + src.uuid;
    let m = made.get(key);
    if (!m) {
      const isCore = src.name === 'garm_core';
      m = new THREE.MeshLambertMaterial({ map: src.map, normalMap: src.normalMap, side: src.side });
      if (src.normalScale) m.normalScale.copy(src.normalScale);
      m.color.copy(src.color).multiplyScalar(bright);
      if (src.map) src.map.colorSpace = THREE.SRGBColorSpace;
      if (isCore) { m.emissiveMap = src.map; m.emissive.setRGB(0.55, 0.55, 0.55); }
      m.userData = { base: m.color.clone(), emi: m.emissive.clone() };
      made.set(key, m); partMats[part].push(m);
    }
    o.material = m; o.castShadow = true;
  });
  const node = g.node, turret = node.turret;
  const at = (parent, abs, name) => { const o = new THREE.Object3D(); o.name = name; o.position.fromArray(abs).sub(V(...spec.nodes[parent.name].position)); parent.add(o); return o; };
  turret.userData.muzzle = at(node.barrel, spec.muzzle.barrel, 'muzzle_turret');
  const missileMuzzle = at(node.missile, spec.muzzle.missile, 'muzzle_missile');
  const coreLight = new THREE.PointLight(0xff7a2a, 3.5, 7, 2); coreLight.position.set(0, 3.6, 3.2); g.root.add(coreLight);
  setShutter(g, 0);

  const legs = LEGS.map(name => ({ name, dead: false }));
  const flash = {}; let blink = null;
  const look = {};   // 部位ごとの見た目: soot=黒ずみ(0..1), rust=装甲剥がれの色味(0..1), dead=黒焦げ
  const RUST = new THREE.Color(0xb86a38);
  function applyLook(id) {
    const l = look[id]; if (!l) return;
    for (const m of partMats[id]) { m.color.copy(m.userData.base); if (l.rust) m.color.lerp(RUST, l.rust); m.color.multiplyScalar(l.dead ? 0.35 : 1 - 0.55 * l.soot); }
  }
  let walk = null;
  const garm = {
    group: root, turret, missileMuzzle, legs, partMats,
    setOpen(k) { setShutter(g, k); },
    createWalk(opts) { walk = createHeavyWalk(g, root, opts); return walk; },
    flashPart(name, k = 1) { flash[name] = k; },
    setBlink(name) { blink = name || null; },
    setLook(id, o) { look[id] = Object.assign(look[id] || { soot: 0, rust: 0, dead: false }, o); applyLook(id); },
    update(t) {
      const rt = performance.now() / 1000;   // 点滅は実時間(停止中も点滅する)
      coreLight.intensity = 3.5 * (1 + Math.sin(t * 2.2) * 0.06);
      for (const id in partMats) {
        const l = look[id], f = flash[id] || 0;
        if (f) flash[id] = Math.max(0, f - 1 / 12);
        let r = 0, gg = 0, b = 0, keep = 1;
        if (l) keep = l.dead ? 0.15 : 1 - 0.6 * l.soot;   // コアの発光は損傷で弱まる
        if (f) { r += f * 0.9; gg += f * 0.5; b += f * 0.22; }
        if (l && l.dead && id !== 'core') { const heat = 0.012 + 0.01 * Math.sin(rt * 5 + id.length * 2); r += heat; gg += heat * 0.2; b += heat * 0.05; }
        if (blink === id) { const v = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(rt * 16)); r = gg = b = v; }
        for (const m of partMats[id]) m.emissive.copy(m.userData.emi).multiplyScalar(keep).add(new THREE.Color(r, gg, b));
      }
    },
    partWorld(name, out = new THREE.Vector3()) {
      root.updateMatrixWorld(true);
      if (name === 'core') return node.core.localToWorld(out.set(0, 0, 1.4));
      if (name === 'turret') return turret.localToWorld(out.set(0, 0.7, 0.2));
      if (name === 'missile') return node.missile.localToWorld(out.set(0, 0.2, 0));
      return g.legs[name].lower.getWorldPosition(out);   // 脚は膝
    },
  };
  return garm;
}
