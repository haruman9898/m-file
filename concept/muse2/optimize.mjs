import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, simplify, textureCompress, dedup, prune } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';
import sharp from 'sharp';
await MeshoptSimplifier.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS);
const cfg = { torso: [1, 'red'], turret: [0.25, 'red'], core: [0.35, 'orange'], 'upper-leg': [0.6, 'amber'], 'lower-leg': [0.6, 'amber'] };
for (const [n, [ratio]] of Object.entries(cfg)) {
  const doc = await io.read(`../parts/garm-${n}.glb`); const root = doc.getRoot();
  const mat = root.listMaterials()[0]; const tex = mat.getBaseColorTexture();
  // 発光マップ：橙・赤・黄の光る部分だけを抜き出す
  const { data, info } = await sharp(Buffer.from(tex.getImage())).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const out = Buffer.alloc(data.length); let cnt = 0;
  for (let i = 0; i < data.length; i += 3) { const r = data[i], g = data[i + 1], b = data[i + 2]; if (n === 'core' ? (r > 120 && r - b > 55 && g < r * 0.95) : (r > 190 && r - b > 100 && g < r * 0.92)) { out[i] = r; out[i + 1] = g; out[i + 2] = b; cnt++; } }
  const emi = await sharp(out, { raw: { width: info.width, height: info.height, channels: 3 } }).blur(1.2).png().toBuffer();
  if (cnt > 200) { const et = doc.createTexture('emissive').setImage(new Uint8Array(emi)).setMimeType('image/png'); mat.setEmissiveTexture(et).setEmissiveFactor([1, 1, 1]); }
  console.log(n, 'emissive px', cnt);
  const before = root.listMeshes()[0].listPrimitives()[0].getIndices().getCount() / 3;
  const T = [weld()]; if (ratio < 1) T.push(simplify({ simplifier: MeshoptSimplifier, ratio, error: 0.02, lockBorder: false }));
  T.push(dedup(), prune(), textureCompress({ encoder: sharp, targetFormat: 'jpeg', resize: [1024, 1024], quality: 84, slots: /^(?!emissive)/ }));
  await doc.transform(...T);
  const after = root.listMeshes()[0].listPrimitives()[0].getIndices().getCount() / 3;
  await io.write(`../opt/garm-${n}.glb`, doc);
  console.log(n, before, '->', after);
}
