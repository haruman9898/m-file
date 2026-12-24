// proto_atb5 を非公開アーティファクト用に組み直す:  node atb5_artifact.mjs <出力先(空のフォルダ)>
// GLB は配信されないので base64 の glbdata.js に埋め込む。meshopt圧縮は展開しておく(WASMを使わないため)。
// 必要なパッケージ: @gltf-transform/core @gltf-transform/extensions meshoptimizer (NODE_MODULES で場所を指定)
import fs from 'fs'; import path from 'path'; import { pathToFileURL, fileURLToPath } from 'url';
const SRC = path.join(path.dirname(fileURLToPath(import.meta.url)), 'proto_atb5');
const OUT = process.argv[2], NM = process.env.NODE_MODULES;
const imp = p => import(pathToFileURL(path.join(NM, p)).href);
const { NodeIO } = await imp('@gltf-transform/core/dist/index.js');
const { ALL_EXTENSIONS } = await imp('@gltf-transform/extensions/dist/index.js');
const { MeshoptDecoder } = await imp('meshoptimizer/index.js');
await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({ 'meshopt.decoder': MeshoptDecoder });

const put = (rel, data) => { const f = path.join(OUT, rel); fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, data); };
const read = rel => fs.readFileSync(path.join(SRC, rel), 'utf-8');
const sub = (s, a, b) => { if (s.split(a).length !== 2) throw new Error('置換対象が1件でない: ' + a); return s.replace(a, () => b); };

const spec = JSON.parse(read('models/robot/rig_spec.json'));
const GLB = {};
for (const n of Object.keys(spec.parts)) {
  const doc = await io.read(path.join(SRC, 'models/robot', n + '.glb'));
  for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === 'EXT_meshopt_compression') e.dispose();
  GLB[n] = Buffer.from(await io.writeBinary(doc)).toString('base64');
}
GLB['sniper-rifle'] = fs.readFileSync(path.join(SRC, 'models', 'sniper-rifle.glb')).toString('base64');
for (const n of ['rifle', 'slot_arm_L_hand', 'slot_arm_R_hand']) {
  const doc = await io.read(path.join(SRC, 'models/rifle', n + '.glb'));
  for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === 'EXT_meshopt_compression') e.dispose();
  GLB['rifle/' + n] = Buffer.from(await io.writeBinary(doc)).toString('base64');
}
{ const doc = await io.read(path.join(SRC, 'models/missile/missile.glb'));
  for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === 'EXT_meshopt_compression') e.dispose();
  GLB['missile/missile'] = Buffer.from(await io.writeBinary(doc)).toString('base64'); }
{ const doc = await io.read(path.join(SRC, 'models/garm/garm.glb'));
  for (const e of doc.getRoot().listExtensionsUsed()) if (e.extensionName === 'EXT_meshopt_compression') e.dispose();
  GLB.garm = Buffer.from(await io.writeBinary(doc)).toString('base64'); }
put('glbdata.js', 'export const GLB = ' + JSON.stringify(GLB) + ';\n');

let p = read('player.js');
p = sub(p, "import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';\n", "import { GLB } from './glbdata.js';\nself.createImageBitmap = undefined;   // テクスチャを <img> で読む(blob: の fetch を避ける)\n");
p = sub(p, 'const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);', "const loader = new GLTFLoader();\n    const parse = n => loader.parseAsync(Uint8Array.from(atob(GLB[n]), c => c.charCodeAt(0)).buffer, '');");
p = sub(p, '(await loader.loadAsync(`./models/robot/${n}.glb`)).scene', '(await parse(n)).scene');
p = sub(p, '(await loader.loadAsync(`./models/${n}.glb`)).scene', '(await parse(n)).scene');
put('player.js', p);
let gm = read('garm.js');
gm = sub(gm, "import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';\n", "import { GLB } from './glbdata.js';\nself.createImageBitmap = undefined;\n");
gm = sub(gm, "await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync('./models/garm/garm.glb')", "await new GLTFLoader().parseAsync(Uint8Array.from(atob(GLB.garm), c => c.charCodeAt(0)).buffer, '')");
put('garm.js', gm);
put('addons/libs/meshopt_decoder.module.js', 'export const MeshoptDecoder = null;   // 公開版は展開済みのGLBを使う\n');

let h = read('index.html');
h = sub(h, ',viewport-fit=cover', '');
h = sub(h, '<title>ジオラマ風 試作 (ATB5)</title>', '<title>ARC-FALL 戦闘試作 (ATB4 武装と耐久表示)</title>\n<meta name="claude:search" content="Portrait miniature-diorama battle prototype: three small white humanoid robots run, aim and kneel to shoot while fighting a giant walker. Semi-real-time gauge combat with part targeting in a ring menu. Dark tilt-shift look.">');
put('index.html', h);
for (const f of ['main.js', 'game.js', 'garm_model.js', 'garm_walk.js', 'models/garm/garm_spec.json', 'post.js', 'world.js', 'robot.js', 'three.module.min.js', 'models/robot/rig_spec.json', 'models/rifle/attach.json', 'models/rifle/run.json', 'models/missile/attach.json',
  'addons/loaders/GLTFLoader.js', 'addons/utils/BufferGeometryUtils.js', 'addons/environments/RoomEnvironment.js']) put(f, fs.readFileSync(path.join(SRC, f)));
