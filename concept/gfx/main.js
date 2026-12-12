import * as THREE from 'three';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import { EffectComposer } from './addons/postprocessing/EffectComposer.js';
import { RenderPass } from './addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from './addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from './addons/postprocessing/ShaderPass.js';
import { OutputPass } from './addons/postprocessing/OutputPass.js';

const Q = new URLSearchParams(location.search);
const VIEW = Q.get('view') || 'wide';
const W = innerWidth, H = innerHeight;

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setSize(W, H); renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.8;
document.body.appendChild(renderer.domElement);

const scene = new THREE.Scene();
const FOG = 0x9a7d62;
scene.fog = new THREE.FogExp2(FOG, 0.0046);

// ---- 空（グラデーション球）＋ 反射用の環境マップ ----
const skyMat = new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, fog: false,
  uniforms: {},
  vertexShader: 'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `varying vec3 p;void main(){
    float h=clamp(p.y,-0.1,1.);
    vec3 top=vec3(.06,.08,.11), mid=vec3(.42,.33,.27), low=vec3(.92,.58,.28);
    vec3 c=mix(low,mid,smoothstep(0.,.28,h)); c=mix(c,top,smoothstep(.22,.9,h));
    vec3 sd=normalize(vec3(-.35,.16,-.9)); float s=max(dot(p,sd),0.);
    c+=vec3(1.,.62,.28)*pow(s,24.)*.9 + vec3(1.,.8,.5)*pow(s,400.)*3.;
    gl_FragColor=vec4(c,1.);}`
});
const sky = new THREE.Mesh(new THREE.SphereGeometry(3000, 32, 16), skyMat);
scene.add(sky);
{
  const pm = new THREE.PMREMGenerator(renderer);
  const es = new THREE.Scene(); es.add(new THREE.Mesh(new THREE.SphereGeometry(50, 32, 16), skyMat));
  scene.environment = pm.fromScene(es, 0.02).texture;
  scene.environmentIntensity = 0.9;
}

// ---- ライト ----
const sun = new THREE.DirectionalLight(0xffb77a, 4.2);
sun.position.set(-350, 140, -900); sun.castShadow = true;
sun.shadow.mapSize.set(4096, 4096);
Object.assign(sun.shadow.camera, { left: -200, right: 200, top: 200, bottom: -200, near: 1, far: 2400 });
sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.6;
sun.target.position.set(0, 0, -100);
scene.add(sun, sun.target);
scene.add(new THREE.HemisphereLight(0x6a7f9a, 0x3a2e24, 0.7));

// ---- テクスチャ ----
const tl = new THREE.TextureLoader();
function pbr(name, rep, color = 0xffffff) {
  const set = (t, srgb) => { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(rep, rep); t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
  return { map: set(tl.load(`textures/${name}_Diffuse.jpg`), true), roughnessMap: set(tl.load(`textures/${name}_Rough.jpg`)), normalMap: set(tl.load(`textures/${name}_nor_gl.jpg`)), color };
}
const armorMat = new THREE.MeshStandardMaterial({ ...pbr('bitumen', 2, 0x6a6e70), metalness: 0.85, roughness: 1, normalScale: new THREE.Vector2(1.4, 1.4) });
const armorMat2 = new THREE.MeshStandardMaterial({ ...pbr('rock_wall_08', 3, 0x5a5d5e), metalness: 0.75, roughness: 1, normalScale: new THREE.Vector2(1.2, 1.2) });
const darkMetal = new THREE.MeshStandardMaterial({ color: 0x15171a, metalness: 0.9, roughness: 0.45 });
const pistonMat = new THREE.MeshStandardMaterial({ color: 0xa8aaa8, metalness: 1, roughness: 0.22 });
const hazard = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'); g.fillStyle = '#2a2a28'; g.fillRect(0, 0, 128, 128); g.fillStyle = '#b8902c'; for (let i = -2; i < 6; i++) { g.beginPath(); g.moveTo(i * 32, 128); g.lineTo(i * 32 + 16, 128); g.lineTo(i * 32 + 144, 0); g.lineTo(i * 32 + 128, 0); g.fill(); } const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t; })();
const hazardMat = new THREE.MeshStandardMaterial({ map: hazard, metalness: 0.6, roughness: 0.6 });
const glowMat = new THREE.MeshStandardMaterial({ color: 0x220800, emissive: 0xff7a1a, emissiveIntensity: 6 });
const redGlow = new THREE.MeshStandardMaterial({ color: 0x300000, emissive: 0xff2a1a, emissiveIntensity: 8 });

// ---- 地面 ----
{
  const g = new THREE.PlaneGeometry(3000, 3000, 220, 220); g.rotateX(-Math.PI / 2);
  const pos = g.attributes.position, uv = g.attributes.uv;
  const h = (x, z) => Math.sin(x * 0.011) * Math.cos(z * 0.013) * 2.2 + Math.sin(x * 0.05 + z * 0.03) * 0.5;
  // クレーター
  const craters = [[-40, -60, 22], [55, -20, 14], [-90, -150, 34], [30, -190, 26], [120, -90, 18]];
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i); let y = h(x, z);
    for (const [cx, cz, r] of craters) { const d = Math.hypot(x - cx, z - cz); if (d < r * 1.5) y += d < r ? -Math.cos(d / r * Math.PI / 2) * 3.5 * (r / 20) * 0.9 : Math.exp(-(((d - r) / 6) ** 2)) * 1.4; }
    pos.setY(i, y);
  }
  g.computeVertexNormals();
  const mud = pbr('aerial_mud_1', 700, 0x5d544d);
  const gm = new THREE.MeshStandardMaterial({ ...mud, roughness: 1, metalness: 0, normalScale: new THREE.Vector2(1.5, 1.5) });
  const ground = new THREE.Mesh(g, gm); ground.receiveShadow = true; scene.add(ground);
  window.__h = h;
}
const gh = (x, z) => window.__h(x, z);

// ---- 巨大兵器（脚付き砲台）----
const walker = new THREE.Group(); scene.add(walker);
const add = (m, parent = walker) => { m.castShadow = true; m.receiveShadow = true; parent.add(m); return m; };
function cyl(r1, r2, len, mat, seg = 20) { const g = new THREE.CylinderGeometry(r1, r2, len, seg); g.translate(0, len / 2, 0); return new THREE.Mesh(g, mat); }
function bevelBox(w, h, d, b, mat) { const s = new THREE.Shape(); const x = w / 2, y = h / 2; s.moveTo(-x, -y); s.lineTo(x, -y); s.lineTo(x, y); s.lineTo(-x, y); s.closePath(); const g = new THREE.ExtrudeGeometry(s, { depth: d - b * 2, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 2 }); g.translate(0, 0, -(d - b * 2) / 2); return new THREE.Mesh(g, mat); }

function makeLeg(sx, sz, yaw) {
  const leg = new THREE.Group(); leg.position.set(sx, 0, sz); leg.rotation.y = yaw; walker.add(leg);
  const hip = new THREE.Vector3(0, 52, 0), knee = new THREE.Vector3(26, 36, 0), foot = new THREE.Vector3(38, 0, 0);
  const seg = (a, b, r1, r2, mat) => { const d = b.clone().sub(a), len = d.length(); const m = cyl(r1, r2, len, mat, 8); m.position.copy(a); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); return add(m, leg); };
  // 大腿・脛（多角形の装甲柱）
  const up = seg(hip, knee, 4.2, 3.4, armorMat2); const lo = seg(knee, foot.clone().setY(3), 3.2, 2.6, armorMat);
  // 関節
  for (const p of [hip, knee]) { const j = add(new THREE.Mesh(new THREE.SphereGeometry(5.2, 24, 16), darkMetal), leg); j.position.copy(p); const ring = add(new THREE.Mesh(new THREE.TorusGeometry(5.6, 0.9, 10, 32), hazardMat), leg); ring.position.copy(p); ring.rotation.y = Math.PI / 2; }
  // 油圧ピストン
  for (const k of [-1, 1]) {
    const a = new THREE.Vector3(2, 56, k * 5), b = new THREE.Vector3(24, 42, k * 5.5);
    const sl = seg(a, b, 0.7, 0.7, pistonMat); const d = b.clone().sub(a);
    const outer = cyl(1.3, 1.3, d.length() * 0.55, darkMetal, 12); outer.position.copy(a); outer.quaternion.copy(sl.quaternion); add(outer, leg);
  }
  // 装甲板（リベット付きプレート）
  for (let i = 0; i < 6; i++) { const t = (i + 0.5) / 6; const p = hip.clone().lerp(knee, t), n = new THREE.Vector3(0, 0, 1); const pl = add(bevelBox(5, 5.4, 0.7, 0.18, armorMat), leg); pl.position.copy(p).add(new THREE.Vector3(0, 0, 3.6 - t)); pl.lookAt(p.clone().add(new THREE.Vector3(0, 0, 10))); const pl2 = pl.clone(); pl2.position.z = p.z - 3.6 + t; leg.add(pl2); }
  // 足（大型パッド）
  const pad = add(bevelBox(18, 3, 18, 0.9, armorMat2), leg); pad.rotation.x = Math.PI / 2; pad.position.set(foot.x, 2.2, 0);
  const pad2 = add(bevelBox(14, 2, 14, 0.7, hazardMat), leg); pad2.rotation.x = Math.PI / 2; pad2.position.set(foot.x, 0.8, 0);
  return leg;
}
const legs = [makeLeg(-40, -20, Math.PI), makeLeg(40, -20, 0), makeLeg(-40, 20, Math.PI), makeLeg(40, 20, 0)];
legs[0].position.set(-38, 0, -22); legs[2].position.set(-38, 0, 22);

// 胴体
const hull = new THREE.Group(); hull.position.y = 58; walker.add(hull);
{
  const sh = new THREE.Shape(); const R = 34; for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + Math.PI / 6; (i ? sh.lineTo : sh.moveTo).call(sh, Math.cos(a) * R * 1.25, Math.sin(a) * R); } sh.closePath();
  const g = new THREE.ExtrudeGeometry(sh, { depth: 12, bevelEnabled: true, bevelSize: 2, bevelThickness: 2, bevelSegments: 3 }); g.rotateX(Math.PI / 2); g.translate(0, 8, 0);
  const body = add(new THREE.Mesh(g, armorMat2), hull);
  const top = add(bevelBox(46, 10, 40, 1.2, armorMat), hull); top.rotation.x = Math.PI / 2; top.position.set(0, 12, 0);
  // 外周の装甲ブロック
  for (let i = 0; i < 14; i++) { const a = i / 14 * Math.PI * 2; const b = add(bevelBox(9, 5, 5, 0.5, i % 3 ? armorMat : hazardMat), hull); b.rotation.x = Math.PI / 2; b.position.set(Math.cos(a) * 41, 7, Math.sin(a) * 33); b.rotation.z = -a; }
  // 砲塔
  const tur = new THREE.Group(); tur.position.set(0, 17, 0); tur.rotation.y = 0.15; hull.add(tur);
  const tb = add(bevelBox(26, 12, 24, 1.4, armorMat), tur); tb.rotation.x = Math.PI / 2; tb.position.y = 5;
  const cannon = add(cyl(3.4, 2.8, 70, darkMetal, 24), tur); cannon.rotation.x = -Math.PI / 2 + 0.05; cannon.position.set(0, 6, -10);
  for (let i = 0; i < 4; i++) { const ring = add(new THREE.Mesh(new THREE.TorusGeometry(3.9, 0.6, 8, 24), armorMat2), tur); ring.position.set(0, 6.2, -24 - i * 12); }
  const brake = add(bevelBox(8, 6, 10, 0.6, darkMetal), tur); brake.position.set(0, 6.4, -78);
  const eye = add(new THREE.Mesh(new THREE.SphereGeometry(1.7, 16, 12), redGlow), tur); eye.position.set(0, 7, -13.5);
  // 腹の弱点（動力部）
  const cav = add(new THREE.Mesh(new THREE.CylinderGeometry(15, 12, 7, 6), darkMetal), hull); cav.position.y = -4;
  const core = add(new THREE.Mesh(new THREE.SphereGeometry(5.5, 32, 20), glowMat), hull); core.position.y = -6.8;
  const cl = new THREE.PointLight(0xff7a2a, 5000, 90, 2); cl.position.set(0, -8, 0); hull.add(cl);
  for (let i = 0; i < 8; i++) { const a = i / 8 * Math.PI * 2; const fin = add(bevelBox(1, 8, 12, 0.2, armorMat), hull); fin.position.set(Math.cos(a) * 11, -3, Math.sin(a) * 11); fin.rotation.y = -a; }
  // 赤い警告灯
  for (let i = 0; i < 6; i++) { const a = i / 6 * Math.PI * 2 + 0.3; const l = add(new THREE.Mesh(new THREE.SphereGeometry(0.9, 10, 8), redGlow), hull); l.position.set(Math.cos(a) * 44, 11, Math.sin(a) * 36); }
}
walker.position.set(0, 0, -140); walker.rotation.y = 0.35;
// 脚ごとに地面へ
legs.forEach(l => { const w = new THREE.Vector3(); l.updateWorldMatrix(true, false); });

// ---- 散乱物（瓦礫・戦車の残骸・岩）----
let sd = 7; const rnd = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
for (let i = 0; i < 140; i++) {
  const x = (rnd() - 0.5) * 520, z = 80 - rnd() * 520; if (Math.abs(x) < 6 && z > -6 && z < 8) continue;
  const s = 0.5 + rnd() ** 2 * 5; const m = new THREE.Mesh(new THREE.DodecahedronGeometry(s, 1), rnd() < 0.4 ? armorMat : new THREE.MeshStandardMaterial({ ...pbr('rock_wall_08', 1, 0x5a524a), metalness: 0, roughness: 1 }));
  m.position.set(x, gh(x, z) + s * 0.4, z); m.rotation.set(rnd() * 3, rnd() * 3, rnd() * 3); m.scale.y = 0.6; m.castShadow = m.receiveShadow = true; scene.add(m);
}
// 破壊された戦車
function tank(x, z, ry) {
  const t = new THREE.Group(); const y = gh(x, z);
  const hullM = add(bevelBox(5.5, 1.4, 9, 0.25, armorMat), t); hullM.rotation.x = Math.PI / 2; hullM.position.y = 1.3;
  for (const k of [-1, 1]) { const tr = add(bevelBox(1.3, 1.6, 10, 0.3, darkMetal), t); tr.rotation.x = Math.PI / 2; tr.position.set(k * 3, 0.9, 0); }
  const tu = add(bevelBox(3.6, 1.2, 4, 0.3, armorMat2), t); tu.rotation.x = Math.PI / 2; tu.position.set(0.3, 2.5, -0.5); tu.rotation.z = 0.4;
  const gun = add(cyl(0.22, 0.22, 6, darkMetal, 10), t); gun.rotation.x = -Math.PI / 2 + 0.5; gun.rotation.z = 0.2; gun.position.set(0.5, 2.8, -2);
  t.position.set(x, y, z); t.rotation.set(0.08, ry, 0.12); scene.add(t);
  return t;
}
tank(-22, -38, 0.6); tank(30, -70, 2.3); tank(-60, -95, -0.4);
// 煙（柱状）
const smokeTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'); const gr = g.createRadialGradient(64, 64, 4, 64, 64, 62); gr.addColorStop(0, 'rgba(255,255,255,.55)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
const smokes = [];
function smokeColumn(x, z, n, tint) { for (let i = 0; i < n; i++) { const m = new THREE.SpriteMaterial({ map: smokeTex, color: tint, opacity: 0.35 * (1 - i / n) + 0.05, depthWrite: false, fog: true }); const s = new THREE.Sprite(m); const t = i / n; s.scale.setScalar(6 + t * 40); s.position.set(x + (rnd() - 0.5) * 6 + t * 30, gh(x, z) + 2 + t * 70, z + (rnd() - 0.5) * 6); scene.add(s); smokes.push(s); } }
smokeColumn(-22, -38, 26, 0x1c1814); smokeColumn(30, -70, 30, 0x24201a); smokeColumn(-60, -95, 34, 0x1a1612);
// 火花・塵
const N = 900; const pg = new THREE.BufferGeometry(); const pp = new Float32Array(N * 3);
for (let i = 0; i < N; i++) { pp[i * 3] = (rnd() - 0.5) * 120; pp[i * 3 + 1] = rnd() * 28; pp[i * 3 + 2] = -rnd() * 120 + 20; }
pg.setAttribute('position', new THREE.BufferAttribute(pp, 3));
scene.add(new THREE.Points(pg, new THREE.PointsMaterial({ color: 0xffc080, size: 0.28, transparent: true, opacity: 0.7, depthWrite: false, blending: THREE.AdditiveBlending, map: smokeTex })));

// ---- 兵士 ----
const SX = 0, SZ = 4;
const hudText = document.getElementById('t');
const loader = new GLTFLoader();
const soldier = await new Promise(r => loader.load('models/soldier.glb', g => r(g.scene), undefined, () => r(null)));
if (soldier) {
  soldier.position.set(SX, gh(SX, SZ), SZ); soldier.rotation.y = Math.PI; // 巨大兵器の方を向く
  soldier.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; if (o.material) { o.material.envMapIntensity = 1.2; } } });
  scene.add(soldier);
  const rim = new THREE.PointLight(0xff9a5a, 90, 18, 2); rim.position.set(SX, 3.2, SZ - 3); scene.add(rim);
}

// ---- カメラ ----
const cam = new THREE.PerspectiveCamera(46, W / H, 0.1, 4000);
const views = {
  wide:   { p: [3.6, 1.7, 10.5], t: [0, 36, -140], fov: 62 },        // 兵士の後ろから見上げる
  low:    { p: [-5, 1.0, 11], t: [4, 28, -140], fov: 70 },           // 地面すれすれ
  mid:    { p: [15, 4.5, -75], t: [-8, 30, -140], fov: 52 },         // 近づいた位置
  detail: { p: [30, 6, -105], t: [10, 45, -140], fov: 46 },          // 装甲ディテール
  core:   { p: [8, 4, -118], t: [0, 55, -140], fov: 70 },            // 腹の動力部を真下から
};
const v = views[VIEW] || views.wide;
cam.position.set(...v.p); cam.lookAt(...v.t); cam.fov = v.fov; cam.updateProjectionMatrix();
hudText.textContent = '';

// ---- 後処理 ----
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, cam));
composer.addPass(new UnrealBloomPass(new THREE.Vector2(W, H), 0.55, 0.8, 0.82));
const grade = new ShaderPass({
  uniforms: { tDiffuse: { value: null } },
  vertexShader: 'varying vec2 vUv;void main(){vUv=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: `uniform sampler2D tDiffuse;varying vec2 vUv;
    float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
    void main(){vec2 uv=vUv;vec2 d=uv-.5;float r=dot(d,d);
      vec3 c;c.r=texture2D(tDiffuse,uv+d*.0016).r;c.g=texture2D(tDiffuse,uv).g;c.b=texture2D(tDiffuse,uv-d*.0016).b;
      float l=dot(c,vec3(.3,.59,.11));c=mix(vec3(l),c,.82);          // 彩度を少し落とす
      c=c*vec3(1.04,1.0,.94)+vec3(.0,.004,.012);                     // 暗部に冷色
      c*=1.-smoothstep(.12,.62,r)*.62;                               // ビネット
      c+=(h(uv*vec2(1280.,720.))-.5)*.035;                           // フィルムグレイン
      gl_FragColor=vec4(c,1.);}`
});
composer.addPass(grade);
composer.addPass(new OutputPass());

composer.render();
requestAnimationFrame(() => { composer.render(); window.__ready = true; });
