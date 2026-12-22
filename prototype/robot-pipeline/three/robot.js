// 工程7: rig_spec.json の骨組みに、部位GLBを剛体で取り付ける(スキニングなし)
// 'three' と 'three/addons/' は呼び出し側の import map かバンドラで解決する。
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export async function loadSpec(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`rig_spec を読めない: ${url} (${r.status})`);
  return r.json();
}

/** IBL と ACES を設定する。戻り値の dispose() で環境テクスチャを解放する */
export function setupLighting(renderer, scene) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const pmrem = new THREE.PMREMGenerator(renderer);
  const room = new RoomEnvironment();
  const env = pmrem.fromScene(room, 0.04);
  room.dispose(); pmrem.dispose();
  scene.environment = env.texture;
  return { dispose() { if (scene.environment === env.texture) scene.environment = null; env.dispose(); } };
}

/** メッシュ以下の geometry / material / texture をすべて解放する */
export function disposeObject(root) {
  const geos = new Set(), mats = new Set(), texs = new Set();
  root.traverse(o => {
    if (!o.isMesh) return;
    geos.add(o.geometry);
    for (const m of [].concat(o.material)) {
      mats.add(m);
      for (const v of Object.values(m)) if (v && v.isTexture) texs.add(v);
    }
  });
  for (const t of texs) { t.dispose(); t.source.data?.close?.(); }   // ImageBitmap も閉じる
  for (const m of mats) m.dispose();
  for (const g of geos) g.dispose();
}

/** マスタースケルトン。bones[名前] は親からの相対位置を持つ THREE.Bone */
export class RobotSkeleton {
  constructor(spec) {
    this.spec = spec;
    this.bones = {};
    for (const name of Object.keys(spec.bones)) { const b = new THREE.Bone(); b.name = name; this.bones[name] = b; }
    for (const [name, parent] of Object.entries(spec.bones)) {
      const p = spec.joints[name], q = parent ? spec.joints[parent] : [0, 0, 0];
      this.bones[name].position.set(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
      if (parent) this.bones[parent].add(this.bones[name]);
    }
    this.root = this.bones[Object.keys(spec.bones).find(n => !spec.bones[n])];
    this.frame = this.#buildFrame();
  }

  /** 全機共通の内部関節(球と円柱)。肩・股の付け根には円柱を置かない */
  #buildFrame() {
    const F = this.spec.internal_frame, J = this.spec.joints, meshes = [];
    const mat = new THREE.MeshStandardMaterial({ color: F.color, roughness: 0.6, metalness: 0.6 });
    const add = (bone, geo) => { const m = new THREE.Mesh(geo, mat); m.name = `frame_${bone}`; this.bones[bone].add(m); meshes.push(m); return m; };
    for (const [name, parent] of Object.entries(this.spec.bones)) {
      if (/^(root|weapon|backpack)/.test(name)) continue;
      add(name, new THREE.SphereGeometry(F.joint_radii?.[name.split('_')[0]] ?? F.joint_radius, 16, 12));
      if (!parent || parent === 'root' || /^(shoulder|hip)/.test(name)) continue;
      const d = new THREE.Vector3(...J[name]).sub(new THREE.Vector3(...J[parent]));
      const c = add(parent, new THREE.CylinderGeometry(F.bone_radius, F.bone_radius, d.length(), 8));
      c.position.copy(d).multiplyScalar(0.5);
      c.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize());
    }
    return meshes;
  }

  setFrameVisible(v) { for (const m of this.frame) m.visible = v; }
  dispose() { for (const m of this.frame) { m.removeFromParent(); m.geometry.dispose(); m.material.dispose(); } this.frame = []; }
}

/** 部位の取り付けと換装。部位GLBの原点は親関節なので、ボーンの子にするだけでよい */
export class RobotAssembler {
  constructor(spec, { loader } = {}) {
    this.spec = spec;
    this.skeleton = new RobotSkeleton(spec);
    this.root = this.skeleton.root;
    this.loader = loader ?? new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    this.parts = new Map();     // 部位名(slot_torso など) → { url, object }
    this.requests = new Map();  // 部位名 → 最後の要求番号(古い読込結果を捨てる)
    this.disposed = false;
  }

  /** 標準の15部位を1つのフォルダから読む URL 表 */
  partUrls(dir) { return Object.fromEntries(Object.keys(this.spec.parts).map(n => [n, `${dir}/${n}.glb`])); }

  /**
   * { 部位名: GLBのURL または null(外す) } を並列に読み、まとめて差し替える。
   * 1つでも読込に失敗したら何も変えずに例外を投げる。
   */
  async equip(map) {
    const jobs = Object.entries(map).map(([name, url]) => {
      if (!this.spec.parts[name]) throw new Error(`未定義の部位: ${name}`);
      const id = (this.requests.get(name) ?? 0) + 1;
      this.requests.set(name, id);
      return { name, url, id };
    });
    const results = await Promise.allSettled(jobs.map(j => j.url ? this.loader.loadAsync(j.url) : null));
    const failed = results.find(r => r.status === 'rejected');
    jobs.forEach((j, i) => {
      const scene = results[i].value?.scene;
      if (failed || this.disposed || this.requests.get(j.name) !== j.id) { if (scene) disposeObject(scene); return; }
      this.unequip(j.name);
      if (!scene) return;
      const object = scene.getObjectByName(j.name) ?? scene.children[0];
      this.skeleton.bones[this.spec.parts[j.name].bone].add(object);
      this.parts.set(j.name, { url: j.url, object });
    });
    if (failed) throw failed.reason;
  }

  unequip(name) {
    const p = this.parts.get(name);
    if (!p) return;
    p.object.removeFromParent();
    disposeObject(p.object);
    this.parts.delete(name);
  }

  dispose() {
    this.disposed = true;
    for (const n of [...this.parts.keys()]) this.unequip(n);
    this.skeleton.dispose();
    this.root.removeFromParent();
  }
}
