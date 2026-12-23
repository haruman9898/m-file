"""確認ページを非公開アーティファクト用に組み直す:  python three/build_artifact.py <出力先> [機体フォルダ]
GLB は配信されないので base64 の JSON にし、three は jsDelivr から読む。モデルは out/(meshopt の WASM を使わない版)。"""
import base64,json,os,re,shutil,sys
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));out=sys.argv[1]
unit=os.path.abspath(sys.argv[2]) if len(sys.argv)>2 else root
spec=json.load(open(f'{unit}/rig_spec.json',encoding='utf-8'))
ver=json.load(open(f'{root}/node_modules/three/package.json'))['version']
for v in ('game','high'):
    os.makedirs(f'{out}/data/{v}',exist_ok=True)
    for n in spec['parts']:
        json.dump(base64.b64encode(open(f'{unit}/out/{v}/{n}.glb','rb').read()).decode(),open(f'{out}/data/{v}/{n}.json','w'))
shutil.copy(f'{root}/three/robot.js',f'{out}/robot.js')
shutil.copy(f'{unit}/rig_spec.json',f'{out}/rig_spec.json')
h=open(f'{root}/three/index.html',encoding='utf-8').read()
def sub(a,b):
    global h
    assert h.count(a)==1,a;h=h.replace(a,b)
cdn=f'https://cdn.jsdelivr.net/npm/three@{ver}'
sub('"../node_modules/three/build/three.module.js"',f'"{cdn}/build/three.module.js"')
sub('"../node_modules/three/examples/jsm/"',f'"{cdn}/examples/jsm/"')
sub('<title>ロボット組み立て確認</title>','<title>ロボット組み立て確認</title>\n<meta name="claude:search" content="A 3D viewer for a white humanoid robot assembled from separate parts. Rotate it, bend its joints with sliders, switch between low and high detail, and remove the armor to see the inner skeleton.">')
sub("import { loadSpec, setupLighting, RobotAssembler } from './robot.js';","""import { loadSpec, setupLighting, RobotAssembler } from './robot.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

self.createImageBitmap = undefined;   // テクスチャを <img> で読む(blob: の fetch を避ける)
const gltf = new GLTFLoader();
const loader = { async loadAsync(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url} (${r.status})`);
  const bytes = Uint8Array.from(atob(await r.json()), c => c.charCodeAt(0));
  return gltf.parseAsync(bytes.buffer, '');
} };""")
sub("loadSpec(`${base}rig_spec.json`)","loadSpec('./rig_spec.json')")
sub("new RobotAssembler(spec);","new RobotAssembler(spec, { loader });")
sub("robot.partUrls(`${base}web/${variant}`)","Object.fromEntries(Object.keys(spec.parts).map(n => [n, `./data/${variant}/${n}.json`]))")
sub("info.textContent = '読込中';","info.textContent = variant === 'game' ? '読込中（約13MB）' : '読込中（約40MB）';")
open(f'{out}/index.html','w',encoding='utf-8').write(h)
print(ver,round(sum(os.path.getsize(os.path.join(d,f)) for d,_,fs in os.walk(out) for f in fs)/1e6,1),'MB')
