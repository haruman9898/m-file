// 工程6: 部位GLBをWeb向けに圧縮する(meshopt + テクスチャ縮小)
// node scripts/compress.mjs --input out/game --outdir web/game --spec rig_spec.json --variant game
// 部位の名前・原点を守るため、join / flatten / simplify と位置の量子化は使わない。
import fs from 'node:fs';
import path from 'node:path';
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, EXTMeshoptCompression } from '@gltf-transform/extensions';
import { quantize, reorder } from '@gltf-transform/functions';
import { MeshoptDecoder, MeshoptEncoder } from 'meshoptimizer';
import sharp from 'sharp';

const arg = Object.fromEntries(process.argv.slice(2).join(' ').split('--').filter(Boolean).map(s => s.trim().split(' ')));
const spec = JSON.parse(fs.readFileSync(arg.spec, 'utf8'));
const W = spec.web, V = W[arg.variant];
await MeshoptEncoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ 'meshopt.decoder': MeshoptDecoder, 'meshopt.encoder': MeshoptEncoder });
fs.mkdirSync(arg.outdir, { recursive: true });
let before = 0, after = 0;
const rows = {};
for (const name of Object.keys(spec.parts)) {
  const src = path.join(arg.input, name + '.glb'), dst = path.join(arg.outdir, name + '.glb');
  const doc = await io.read(src);
  const size = V.small_parts.some(k => name.endsWith('_' + k)) ? V.small_texture : V.texture;
  for (const tex of doc.getRoot().listTextures()) {
    const [w] = tex.getSize();
    if (w <= size) continue;                       // 縮小しないものは再圧縮しない
    const color = doc.getRoot().listMaterials().some(m => m.getBaseColorTexture() === tex);
    const img = await sharp(tex.getImage()).resize(size, size)
      .webp({ quality: color ? W.color_quality : W.data_quality }).toBuffer();
    tex.setImage(new Uint8Array(img)).setMimeType('image/webp');
  }
  await doc.transform(
    reorder({ encoder: MeshoptEncoder }),
    quantize({ pattern: /^(NORMAL|TANGENT|TEXCOORD)/ }),   // POSITION は float のまま(ノードに変換を足さない)
  );
  doc.createExtension(EXTMeshoptCompression).setRequired(true)
    .setEncoderOptions({ method: EXTMeshoptCompression.EncoderMethod.QUANTIZE });
  await io.write(dst, doc);
  const a = fs.statSync(src).size, b = fs.statSync(dst).size;
  before += a; after += b; rows[name] = { before: a, after: b, texture: size };
}
fs.writeFileSync(path.join(arg.outdir, 'report.json'), JSON.stringify({ parts: rows, before, after }, null, 1));
console.log(arg.variant, (before / 1e6).toFixed(2), 'MB ->', (after / 1e6).toFixed(2), 'MB');
