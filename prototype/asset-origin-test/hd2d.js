// HD-2D判定テスト：夜の雪原。?stage=0..4（左=その段階まで入れた「あり」、右=素=段階0）&still=1 &split=0（分割しない）
// 段階1=人物の板（縦の傾きは見下ろし角の半分）＋足元の丸影
import * as THREE from 'three';
import { GLTFLoader } from './addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from './addons/utils/SkeletonUtils.js';
const P = new URLSearchParams(window.__QS ?? location.search);
let STAGE = parseInt(P.get('stage') ?? '3');
let SPLIT = P.get('split') !== '0', SOLO = parseInt(P.get('solo') || '0');
const STILL = (P.has('still') || navigator.webdriver) && !P.has('live');
const NSPR = parseInt(P.get('n') ?? '50');   // 作っておく人数（表示数は CNT で切り替え）
let CNT = parseInt(P.get('cnt') ?? '8');
const canvas = document.getElementById('gl');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, parseFloat(P.get('dpr') || '2'))); renderer.setSize(innerWidth, innerHeight, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.5; renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.autoClear = true;
const scene = new THREE.Scene(); scene.background = new THREE.Color(0x070d18); scene.fog = new THREE.FogExp2(0x0a1424, 0.012);
const hemi = new THREE.HemisphereLight(0x5a7aaa, 0x10141c, 1.2); scene.add(hemi);
const moon = new THREE.DirectionalLight(0x86a8e0, 3.2); moon.position.set(-14, 20, 8); moon.castShadow = true; moon.shadow.mapSize.set(2048, 2048);
Object.assign(moon.shadow.camera, { left: -18, right: 18, top: 18, bottom: -18, near: 5, far: 60 }); moon.shadow.bias = -0.0003; moon.shadow.normalBias = 0.04; scene.add(moon);
const TL = new THREE.TextureLoader(), GLL = new GLTFLoader();
const GL = { loadAsync: async (u) => { const b64 = (await import(u + '.js')).default, bin = atob(b64), buf = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i); return GLL.parseAsync(buf.buffer, './models/'); } };   // 配布先でGLBを置けないため、JSに埋め込んだ版を読む
const tex = (f, srgb) => { const t = TL.load('./textures/' + f); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(26, 26); t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
const ground = new THREE.Mesh(new THREE.PlaneGeometry(90, 90), new THREE.MeshStandardMaterial({ map: tex('snow_02_Diffuse.jpg', true), normalMap: tex('snow_02_nor_gl.jpg'), roughnessMap: tex('snow_02_Rough.jpg'), color: 0x9fb2d0, roughness: 1 }));
ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
// ヘリ
const heli = (await GL.loadAsync('./models/heli_v11_lite.glb')).scene;
heli.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material) o.material.metalness = Math.min(o.material.metalness ?? 0, 0.6); } });
heli.rotation.y = -0.55; scene.add(heli);
const rotor = heli.getObjectByName('rotor_main'), tail = heli.getObjectByName('rotor_tail');
const spot = new THREE.SpotLight(0xffe9c4, parseFloat(P.get('spi') || '650'), 80, 0.28, 0.6, 1.5); spot.position.set(2.8, 1.2, 0.3); spot.target.position.set(22, -3, 7); spot.castShadow = false; if (P.has('nospot')) spot.intensity = 0; spot.shadow.mapSize.set(1024, 1024); heli.add(spot, spot.target);
// 小屋（既存GLB。灯り付き）
const hut = (await GL.loadAsync('./models/hut.glb')).scene;
hut.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material) o.material.metalness = 0; } });
hut.position.set(-13, 0, -5); hut.rotation.y = 0.5; scene.add(hut);
for (const [x, y, z, k] of [[-1.35, 1.6, 3.2, 1], [1.4, 1.6, -3.2, .8]]) { const l = new THREE.PointLight(0xff8a35, 26 * k, 12, 2); l.position.copy(hut.localToWorld(new THREE.Vector3(x, y, z))); scene.add(l); }
// ---- 新世界：TRELLISで作ったヘリ・小屋（ローターは付いていない）。旧ヘリ・小屋と同じ大きさ・同じ場所に置いて入れ替え比較する ----
const sizeOf = (o, ry) => { const r0 = o.rotation.y; if (ry !== undefined) o.rotation.y = ry; o.updateMatrixWorld(true); const b = new THREE.Box3().setFromObject(o), v = b.getSize(new THREE.Vector3()); o.rotation.y = r0; o.updateMatrixWorld(true); return v; };
const oldHeliLen = sizeOf(heli, 0).x, oldHutW = Math.max(sizeOf(hut, 0).x, sizeOf(hut, 0).z);
const heliN = new THREE.Group(), hutN = new THREE.Group();
{ const g = (await GL.loadAsync('./models/heli_trellis.glb')).scene; g.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material) { o.material.metalness = Math.min(o.material.metalness ?? 0, 0.4); o.material.roughness = Math.max(o.material.roughness ?? .6, .6); } } });
  g.rotation.y = Math.PI / 2; const sz = sizeOf(g); g.scale.setScalar(oldHeliLen / sz.x * parseFloat(P.get('hs') || '0.62')); heliN.add(g); scene.add(heliN); heliN.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(heliN), c = b.getCenter(new THREE.Vector3()); g.position.set(-c.x, -b.min.y, -c.z);
  heliN.rotation.y = -0.55; const spotN = new THREE.SpotLight(0xffe9c4, parseFloat(P.get('spi') || '650'), 80, 0.28, 0.6, 1.5); spotN.position.set(oldHeliLen * 0.25, 1.1, 0.3); spotN.target.position.set(22, -3, 7); spotN.castShadow = false; spotN.shadow.mapSize.set(1024, 1024); heliN.add(spotN, spotN.target); }
{ const g = (await GL.loadAsync('./models/hut_trellis.glb')).scene; g.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; if (o.material) { o.material.metalness = 0; o.material.roughness = Math.max(o.material.roughness ?? .8, .8); } } });
  const sz = sizeOf(g); g.scale.setScalar(oldHutW / Math.max(sz.x, sz.z) * parseFloat(P.get('hts') || '0.62')); hutN.add(g); scene.add(hutN); hutN.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(hutN), c = b.getCenter(new THREE.Vector3()); g.position.set(-c.x, -b.min.y, -c.z); hutN.position.set(-13, 0, -5); hutN.rotation.y = 0.5; }
// ---- 新ヘリにローターを移植（旧ヘリの main rotor を複製し、新ヘリのマスト先端＝一番高い頂点に付ける）----
let rotorN = null;
{ const rm = heli.getObjectByName('rotor_main'); if (rm) { rotorN = rm.clone(true); let top = null; heliN.updateMatrixWorld(true); const inv = new THREE.Matrix4().copy(heliN.matrixWorld).invert(), v = new THREE.Vector3();
    heliN.traverse(o => { if (!o.isMesh) return; const pos = o.geometry.attributes.position; for (let i = 0; i < pos.count; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld).applyMatrix4(inv); if (Math.abs(v.x) < oldHeliLen * parseFloat(P.get('mw') || '0.12') && (!top || v.y > top.y)) top = v.clone(); } });
    rotorN.position.copy(top).add(new THREE.Vector3(0, parseFloat(P.get('rdy') || '0.0'), 0)); rotorN.scale.multiplyScalar(parseFloat(P.get('rs') || '0.6')); heliN.add(rotorN); } }
// ---- 段階4：サーチライトの光の筋（二重の円錐）と舞う雪 ----
const shafts = [];
const coneMat = (c, aMul, edgePow, L, baseFade) => new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false,
  uniforms: { c: { value: new THREE.Color(c) }, L: { value: L }, t: { value: 0 }, aMul: { value: aMul }, ep: { value: edgePow }, bf: { value: baseFade } },
  vertexShader: 'varying float vT; varying vec3 vN; varying vec3 vV; varying vec3 vW; uniform float L; void main(){ vT=-position.y/L; vN=normalize(normalMatrix*normal); vec4 mv=modelViewMatrix*vec4(position,1.); vV=normalize(-mv.xyz); vW=(modelMatrix*vec4(position,1.)).xyz; gl_Position=projectionMatrix*mv; }',
  fragmentShader: `varying float vT; varying vec3 vN; varying vec3 vV; varying vec3 vW; uniform vec3 c; uniform float t,aMul,ep,bf;
    float h(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
    float n(vec3 x){ vec3 i=floor(x), f=fract(x); f=f*f*(3.-2.*f);
      return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y), mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z); }
    void main(){ float e=pow(abs(dot(vN,vV)),ep);
      vec3 q=vW*.28+vec3(t*.35,-t*.15,t*.25); float d=.5*n(q)+.3*n(q*2.1+7.)+.2*n(q*4.3+3.);
      float tail=bf>0.?(1.-smoothstep(1.-bf,1.,vT)):pow(1.-vT,1.6);
      float a=pow(1.-vT,1.2)*tail*smoothstep(0.,.08,vT)*e*(.25+1.15*d)*aMul; gl_FragColor=vec4(c,a); }` });
{ const L = 34, Rr = Math.tan(0.28) * L, sl = new THREE.Vector3(2.8, 1.2, 0.3), dir = new THREE.Vector3(22, -3, 7).sub(sl).normalize();
  for (const [g, pos] of [[heli, sl], [heliN, new THREE.Vector3(oldHeliLen * 0.25, 1.1, 0.3)]]) for (const [sc, m] of [[0.78, coneMat(0xffe2b0, 0.28, 1.5, L, 0.35)], [1.12, coneMat(0xffd9a0, 0.09, 0.9, L, 0.5)]]) {
    const cg = new THREE.ConeGeometry(Rr * sc, L, 40, 1, true); cg.translate(0, -L / 2, 0); const mesh = new THREE.Mesh(cg, m); mesh.position.copy(pos); mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, -1, 0), dir); g.add(mesh); shafts.push(mesh); } }
// 舞う雪：頂点シェーダーで落下・横風・揺れを計算（毎フレームのJS計算なし）
const SNOWN = parseInt(P.get('snow') ?? '2200'), snowG = new THREE.BufferGeometry(), sp0 = new Float32Array(SNOWN * 3), sph = new Float32Array(SNOWN);
for (let i = 0; i < SNOWN; i++) { sp0[i * 3] = (Math.random() - .5) * 46; sp0[i * 3 + 1] = Math.random() * 16; sp0[i * 3 + 2] = (Math.random() - .5) * 46 + 2; sph[i] = Math.random(); }
snowG.setAttribute('position', new THREE.BufferAttribute(sp0, 3)); snowG.setAttribute('ph', new THREE.BufferAttribute(sph, 1));
const snowM = new THREE.ShaderMaterial({ transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false, uniforms: { time: { value: 0 }, scale: { value: innerHeight * renderer.getPixelRatio() / 2 } },
  vertexShader: 'attribute float ph; uniform float time,scale; varying float vA; void main(){ vec3 p=position; float fall=mod(p.y-time*(0.9+ph*0.8),16.); p.y=fall; p.x+=sin(time*.7+ph*40.)*.6+time*.5; p.z+=cos(time*.5+ph*30.)*.5; p.x=mod(p.x+23.,46.)-23.; vec4 mv=viewMatrix*modelMatrix*vec4(p,1.); gl_Position=projectionMatrix*mv; gl_PointSize=scale*(.03+ph*.03)/-mv.z*8.; vA=smoothstep(0.,1.,fall)*(.35+ph*.5); }',
  fragmentShader: 'varying float vA; void main(){ vec2 q=gl_PointCoord-.5; float d=1.-smoothstep(.0,.5,length(q)); gl_FragColor=vec4(vec3(.75,.85,1.)*d*vA,d*vA); }' });
const snow = new THREE.Points(snowG, snowM); snow.frustumCulled = false; scene.add(snow);
heliN.visible = hutN.visible = false;
// 木（暗い背景用の円錐）
{ const cm = new THREE.MeshStandardMaterial({ color: 0x14241f, roughness: 1 }), tm = new THREE.MeshStandardMaterial({ color: 0x2a1d14 }); let s = 7; const r = () => (s = (s * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 70; i++) { const a = r() * Math.PI * 2, d = 22 + r() * 22, x = Math.cos(a) * d, z = Math.sin(a) * d - 6, h = 5 + r() * 5;
    const t = new THREE.Group(); for (let k = 0; k < 3; k++) { const c = new THREE.Mesh(new THREE.ConeGeometry(1.9 - k * 0.45, h * 0.5, 7), cm); c.position.y = h * 0.28 + k * h * 0.2; c.castShadow = true; t.add(c); }
    const tr = new THREE.Mesh(new THREE.CylinderGeometry(.18, .22, 1, 6), tm); tr.position.y = .5; t.add(tr); t.position.set(x, 0, z); scene.add(t); } }
// ---- 環境の密度：足跡・轍・ローター風の跡・土の見える所（canvas生成の薄いデカール）＋ヘリの汚れ ----
{ const N = 2048, c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d'); let sd = 11; const r = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
  const W = 60, px = v => (v / W + 0.5) * N;
  for (let i = 0; i < 220; i++) { const x = (r() - .5) * W, z = (r() - .5) * W, rad = 0.6 + r() * 3.2; const gr = g.createRadialGradient(px(x), px(z), 0, px(x), px(z), rad / W * N); const dark = r() < .55; gr.addColorStop(0, dark ? 'rgba(18,24,38,.30)' : 'rgba(190,210,240,.16)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.beginPath(); g.arc(px(x), px(z), rad / W * N, 0, 7); g.fill(); }
  for (let i = 0; i < 28; i++) { let x = (r() - .5) * 50, z = (r() - .5) * 50; const tx = (r() < .6 ? 1 : -9) + (r() - .5) * 4, tz = (r() < .6 ? 2.5 : -3) + (r() - .5) * 4, steps = 40; let side = 1;
    for (let k = 0; k < steps; k++) { const dx = tx - x, dz = tz - z, L = Math.hypot(dx, dz) || 1; x += dx / L * .55 + (r() - .5) * .08; z += dz / L * .55 + (r() - .5) * .08; side = -side;
      const ox = -dz / L * .14 * side, oz = dx / L * .14 * side; g.save(); g.translate(px(x + ox), px(z + oz)); g.rotate(Math.atan2(dz, dx)); g.fillStyle = 'rgba(14,20,34,.55)'; g.beginPath(); g.ellipse(0, 0, .17 / W * N, .08 / W * N, 0, 0, 7); g.fill(); g.fillStyle = 'rgba(200,220,255,.18)'; g.beginPath(); g.ellipse(-.02 / W * N, -.05 / W * N, .15 / W * N, .035 / W * N, 0, 0, 7); g.fill(); g.restore(); if (L < 1.2) break; } }
  for (let i = 0; i < 60; i++) { const a = r() * 6.283, d0 = 2 + r() * 2, d1 = d0 + 2 + r() * 5; g.strokeStyle = 'rgba(190,210,245,.05)'; g.lineWidth = 2 + r() * 3; g.beginPath(); g.moveTo(px(.5 + Math.cos(a) * d0), px(2.5 + Math.sin(a) * d0)); g.lineTo(px(.5 + Math.cos(a) * d1), px(2.5 + Math.sin(a) * d1)); g.stroke(); }   // ローターの風で吹き払った筋
  const tx = new THREE.CanvasTexture(c); tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 8;
  const dec = new THREE.Mesh(new THREE.PlaneGeometry(W, W), new THREE.MeshStandardMaterial({ map: tx, transparent: true, depthWrite: false, roughness: 1, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 })); dec.rotation.x = -Math.PI / 2; dec.position.y = 0.01; dec.receiveShadow = true; scene.add(dec); }
heli.traverse(o => { if (!o.isMesh || !o.material || !o.material.map || !o.material.map.image) return;
  const m = o.material, im = m.map.image, c = document.createElement('canvas'); c.width = c.height = 1024; const g = c.getContext('2d'); g.drawImage(im, 0, 0, 1024, 1024); let sd = 5; const r = () => (sd = (sd * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 160; i++) { const x = r() * 1024, y = r() * 1024, rad = 8 + r() * 60, gr = g.createRadialGradient(x, y, 0, x, y, rad); gr.addColorStop(0, `rgba(30,24,16,${.10 + r() * .14})`); gr.addColorStop(1, 'rgba(30,24,16,0)'); g.fillStyle = gr; g.fillRect(x - rad, y - rad, rad * 2, rad * 2); }
  for (let i = 0; i < 180; i++) { const x = r() * 1024, y = r() * 1024, L = 20 + r() * 90, gr = g.createLinearGradient(x, y, x, y + L); gr.addColorStop(0, `rgba(25,20,14,${.18 + r() * .12})`); gr.addColorStop(1, 'rgba(25,20,14,0)'); g.fillStyle = gr; g.fillRect(x, y, 1 + r() * 2.5, L); }
  const t2 = new THREE.CanvasTexture(c); t2.colorSpace = m.map.colorSpace; t2.flipY = m.map.flipY; t2.channel = m.map.channel; t2.anisotropy = 8; t2.wrapS = m.map.wrapS; t2.wrapT = m.map.wrapT; m.map = t2; m.roughness = Math.max(m.roughness ?? .5, .7); if (m.color) m.color.multiplyScalar(parseFloat(P.get('hb') || '0.72')); m.needsUpdate = true; });
// カメラ（ゲーム視点）。cfg=現行(遠景・見下ろし42度)／近景(寄って見下ろしを浅く)。
const AZ = THREE.MathUtils.degToRad(18);
const CAMS = { far: { dist: parseFloat(P.get('dist') || '40'), elev: THREE.MathUtils.degToRad(42), tgt: new THREE.Vector3(0.5, 0.7, 2.5) },
               hut: { dist: 17, elev: THREE.MathUtils.degToRad(28), tgt: new THREE.Vector3(-13, 1.6, -4.5) },
               near: { dist: parseFloat(P.get('ndist') || '29'), elev: THREE.MathUtils.degToRad(parseFloat(P.get('nelev') || '33')), tgt: new THREE.Vector3(0.6, 0.9, 3.0) } };
const cam = new THREE.PerspectiveCamera(parseFloat(P.get('fov') || '30'), innerWidth / innerHeight, 0.5, 200);
function setCam(c) { cam.position.set(c.tgt.x + Math.sin(AZ) * Math.cos(c.elev) * c.dist, c.tgt.y + Math.sin(c.elev) * c.dist, c.tgt.z + Math.cos(AZ) * Math.cos(c.elev) * c.dist); cam.lookAt(c.tgt); }
setCam(CAMS.far);
const camRight = new THREE.Vector3(Math.cos(AZ), 0, -Math.sin(AZ));
// 人物の板
const blobTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'); const gr = g.createRadialGradient(64, 64, 4, 64, 64, 62); gr.addColorStop(0, 'rgba(0,0,0,.75)'); gr.addColorStop(.55, 'rgba(0,0,0,.4)'); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, 128, 128); return new THREE.CanvasTexture(c); })();
const HUMAN = 1.8;
const SETS = { 6: { f: 'enemy_night_walk6', NF: 6, cell: 1024, foot: 760, h: 602 }, 8: { f: 'enemy_night_walk8', NF: 8, cell: 512, foot: 380, h: 300 } };   // 6=Muse夜色調版／8=元の8コマを夜色に寄せた版（元解像度が低い）
for (const k in SETS) { const S = SETS[k]; S.sheetN = await TL.loadAsync(`./models/${S.f}_n.png`); S.sheetN.anisotropy = 8; S.sheet = await TL.loadAsync(`./models/${S.f}.png`); S.sheet.colorSpace = THREE.SRGBColorSpace; S.sheet.anisotropy = 8;
  const QS = HUMAN * S.cell / S.h; S.geo = new THREE.PlaneGeometry(QS, QS); S.geo.translate(0, QS * (0.5 - (S.cell - S.foot) / S.cell), 0); }
const SB = { cell: 256, foot: 197, h: 147, NF: 12, ND: 5 };   // B方式：3Dモデルを描いたシート（横=12コマ 縦=5方向：手前・手前右・右・奥右・奥）
SB.sheet = await TL.loadAsync('./models/militia_b.png'); SB.sheet.colorSpace = THREE.SRGBColorSpace; SB.sheet.anisotropy = 8; SB.sheetN = await TL.loadAsync('./models/militia_b_n.png'); SB.sheetN.anisotropy = 8;
{ const QS = HUMAN * SB.cell / SB.h; SB.geo = new THREE.PlaneGeometry(QS, QS); SB.geo.translate(0, QS * (0.5 - (SB.cell - SB.foot) / SB.cell), 0); }
const SR = { cell: 256, foot: 190, h: 151, NF: 12, ND: 5, cyc: 1.12, secs: 1.3 };   // 救助隊員（Mixamo Rifle Walk）: 1周期1.12m・1.3秒 → 0.86m/s
SR.sheet = await TL.loadAsync('./models/rescue_walk_b.png'); SR.sheet.colorSpace = THREE.SRGBColorSpace; SR.sheet.anisotropy = 8; SR.sheetN = await TL.loadAsync('./models/rescue_walk_b_n.png'); SR.sheetN.anisotropy = 8;
{ const QS = HUMAN * SR.cell / SR.h; SR.geo = new THREE.PlaneGeometry(QS, QS); SR.geo.translate(0, QS * (0.5 - (SR.cell - SR.foot) / SR.cell), 0); }
const SOLD = await GL.loadAsync('./models/soldier_rig.glb');    // 3Dのまま（骨入り・Mixamo歩き・銃付き）。向きは glTF の +Z が正面
SOLD.scene.traverse(o => { if (o.isMesh) { const m = o.material; if (m.map) { m.emissiveMap = m.map; m.emissive = new THREE.Color(0xffffff); m.emissiveIntensity = parseFloat(P.get('em3') || '0.9'); m.color.multiplyScalar(0.8); } if (m.map) m.map.anisotropy = 8; } });
const clampLit = m => { m.onBeforeCompile = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <lights_fragment_end>', '#include <lights_fragment_end>\n reflectedLight.directDiffuse = min(reflectedLight.directDiffuse, vec3(' + (P.get('cl') || '0.3') + ')); reflectedLight.directSpecular = vec3(0.0);'); }; return m; };   // サーチライトなど強い光で人物が真っ白に飛ばないよう、直接光の寄与に上限を付ける
const sprites = [];
for (let i = 0; i < NSPR; i++) {
  const sp = { v: {}, base: null, ph: i * 0.37, sp: 1.1 + (i % 4) * 0.12, extra: i >= 4, head: null };
  for (const k in SETS) { const S = SETS[k];
    const t = S.sheet.clone(); t.needsUpdate = true; t.repeat.set(1 / S.NF, 1);
    const tn = S.sheetN.clone(); tn.needsUpdate = true; tn.repeat.set(1 / S.NF, 1);
    const matBasic = new THREE.MeshBasicMaterial({ map: t, transparent: true, alphaTest: 0.3, fog: false, color: 0xc4d0ea, side: THREE.DoubleSide });
    const matLit = new THREE.MeshStandardMaterial({ map: t, normalMap: tn, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: parseFloat(P.get('em') || '0.6'), normalScale: new THREE.Vector2(1.2, 1.2), transparent: true, alphaTest: 0.3, color: 0xd0d8ee, roughness: 1, metalness: 0, side: THREE.DoubleSide });
    matLit.shadowSide = THREE.DoubleSide; clampLit(matLit);
    const mesh = new THREE.Mesh(S.geo, matBasic); mesh.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: t, alphaTest: 0.3 });
    const grp = new THREE.Group(); grp.add(mesh); scene.add(grp); sp.v[k] = { grp, t, tn, mesh, matBasic, matLit, NF: S.NF }; }
  { const t = SB.sheet.clone(); t.needsUpdate = true; t.repeat.set(1 / SB.NF, 1 / SB.ND); const tn = SB.sheetN.clone(); tn.needsUpdate = true; tn.repeat.set(1 / SB.NF, 1 / SB.ND);
    const matBasic = new THREE.MeshBasicMaterial({ map: t, transparent: true, alphaTest: 0.3, fog: false, color: 0xc4d0ea, side: THREE.DoubleSide });
    const matLit = new THREE.MeshStandardMaterial({ map: t, normalMap: tn, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: parseFloat(P.get('emb') || '0.9'), normalScale: new THREE.Vector2(1.2, 1.2), transparent: true, alphaTest: 0.3, color: 0x6a7490, roughness: 1, metalness: 0, side: THREE.DoubleSide }); matLit.shadowSide = THREE.DoubleSide; clampLit(matLit);
    const mesh = new THREE.Mesh(SB.geo, matBasic); mesh.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: t, alphaTest: 0.3 });
    const grp = new THREE.Group(); grp.add(mesh); scene.add(grp); sp.v.B = { grp, t, tn, mesh, matBasic, matLit, NF: SB.NF }; }
  { const t = SR.sheet.clone(); t.needsUpdate = true; t.repeat.set(1 / SR.NF, 1 / SR.ND); const tn = SR.sheetN.clone(); tn.needsUpdate = true; tn.repeat.set(1 / SR.NF, 1 / SR.ND);
    const matBasic = new THREE.MeshBasicMaterial({ map: t, transparent: true, alphaTest: 0.3, fog: false, color: 0xc4d0ea, side: THREE.DoubleSide });
    const matLit = new THREE.MeshStandardMaterial({ map: t, normalMap: tn, emissive: 0xffffff, emissiveMap: t, emissiveIntensity: parseFloat(P.get('emr') || '1.6'), normalScale: new THREE.Vector2(1.2, 1.2), transparent: true, alphaTest: 0.3, color: 0x8a94b0, roughness: 1, metalness: 0, side: THREE.DoubleSide }); matLit.shadowSide = THREE.DoubleSide; clampLit(matLit);
    const mesh = new THREE.Mesh(SR.geo, matBasic); mesh.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: t, alphaTest: 0.3 });
    const grp = new THREE.Group(); grp.add(mesh); scene.add(grp); sp.v.R = { grp, t, tn, mesh, matBasic, matLit, NF: SR.NF }; }
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 1.0), new THREE.MeshBasicMaterial({ map: blobTex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 })); blob.rotation.x = -Math.PI / 2; blob.position.y = 0.02; scene.add(blob); sp.blob = blob;
  { const g = SkeletonUtils.clone(SOLD.scene), mx = new THREE.AnimationMixer(g), cl = SOLD.animations.find(a => a.name === 'walk_rifle') || SOLD.animations[SOLD.animations.length - 1]; mx.clipAction(cl).play();
    g.traverse(o => { if (o.isMesh) { o.frustumCulled = false; o.castShadow = true; } }); g.visible = false; scene.add(g); sp.m3 = { g, mx, dur: cl.duration }; }
  const a = i < 8 ? i / 8 * Math.PI * 2 : (i * 2.399963), rad = i < 8 ? 6 + (i % 3) * 3 : 3 + ((i * 37) % 100) / 100 * 11; sp.base = new THREE.Vector3(Math.cos(a) * rad + 0.5, 0, Math.sin(a) * rad + 2.5); sprites.push(sp);
}
{ const R = camRight, T = new THREE.Vector3(Math.sin(AZ), 0, Math.cos(AZ)), n = (a, b, ka, kb) => a.clone().multiplyScalar(ka).addScaledVector(b, kb).normalize();   // T=カメラの方へ
  const heads = [R, R, R, R, T, T.clone().negate(), n(R, T, -1, 1), n(R, T, 1, -1)];
  sprites.forEach((sp, i) => { sp.head = heads[i % heads.length].clone(); }); }
const lt = document.getElementById('tl'), rt = document.getElementById('tr'), st = document.getElementById('st');
const NAMES = ['素', '1 板の傾き＋丸影', '2 影・法線', '3 霧・ぼかし', '4 光の筋・雪'];
const DIRQ = Math.PI / 4;
function place(cfg, time) {
  const stage = cfg.stage, c = CAMS[cfg.cam], lean = stage >= 1 ? c.elev / 2 : c.elev;       // 素=見下ろし角ぶん全部傾く／段階1以降=半分
  setCam(c); const rate = cfg.rate, useB = cfg.walk === 'B' || cfg.walk === 'R' || cfg.walk === 'M', isR = cfg.walk === 'R' || cfg.walk === 'M', isM = cfg.walk === 'M';
  shafts.forEach(m => m.visible = stage >= 4); snow.visible = stage >= 4;
  heli.visible = hut.visible = cfg.world !== 'new'; heliN.visible = hutN.visible = cfg.world === 'new';
  for (const [si, s] of sprites.entries()) {
    if (si >= CNT) { s.m3.g.visible = false; for (const k in s.v) { s.v[k].grp.visible = false; s.v[k].mesh.castShadow = false; } s.blob.visible = false; continue; }
    s.m3.g.visible = isM;
    if (isM) {
      const u = ((time * 0.86 + s.ph * 3) % 8) - 4, x = s.base.x + s.head.x * u, z = s.base.z + s.head.z * u;
      s.m3.g.position.set(x, 0, z); s.m3.g.rotation.y = Math.atan2(s.head.x, s.head.z);
      s.m3.mx.setTime((((u + 4) / 1.12) % 1 + 1) % 1 * s.m3.dur * 0.9999);
      s.m3.g.traverse(o => { if (o.isMesh) o.castShadow = stage >= 2; });
      s.blob.position.set(x, 0.02, z); s.blob.visible = stage >= 1; s.blob.rotation.z = -Math.atan2(s.head.x, s.head.z);
    }
    for (const k in s.v) { const v = s.v[k], on = (k == cfg.walk) && !(s.extra && !useB); v.grp.visible = on; if (!on) { v.mesh.castShadow = false; continue; }
      const hv = useB ? s.head : camRight, sf = (rate / v.NF) / (8 / 6);               // 足運びの速さに合わせて進む（1周期あたりの歩幅を一定に）
      const u = isR ? (((time * 0.86 + s.ph * 3) % 8) - 4) : (((time * s.sp * sf + s.ph * 3) % 8) - 4), x = s.base.x + hv.x * u, z = s.base.z + hv.z * u, yaw = Math.atan2(cam.position.x - x, cam.position.z - z);
      v.grp.position.set(x, 0, z); v.grp.rotation.order = 'YXZ'; v.grp.rotation.y = yaw; v.grp.rotation.x = -lean;
      const fr = isR ? Math.floor((((u + 4) / SR.cyc) % 1 + 1) % 1 * v.NF) % v.NF : Math.floor((time + s.ph) * rate) % v.NF;   // R=移動距離に同期（0.86m/s・1周期1.12m）で接地が滑らない
      if (useB) {                                    // 歩く向きと、カメラから見た向きで、シートの行を選ぶ（左向きは右向きを反転）
        const tx = Math.sin(yaw), tz = Math.cos(yaw), phi = Math.atan2(hv.x * camRight.x + hv.z * camRight.z, hv.x * tx + hv.z * tz);
        let d = ((Math.round(phi / DIRQ) % 8) + 8) % 8; const mir = d > 4, row = mir ? 8 - d : d;
        v.t.offset.set(fr / SB.NF, (SB.ND - 1 - row) / SB.ND); v.tn.offset.copy(v.t.offset); v.mesh.scale.x = mir ? -1 : 1; v.matLit.normalScale.x = mir ? -1.2 : 1.2;
      } else { v.t.offset.set(fr / v.NF, 0); v.tn.offset.set(fr / v.NF, 0); v.mesh.scale.x = 1; }
      v.mesh.material = stage >= 2 ? v.matLit : v.matBasic; v.mesh.castShadow = stage >= 2;
      s.blob.position.set(x, 0.02, z); s.blob.visible = stage >= 1; s.blob.rotation.z = -yaw; }
    if (s.extra && !useB) s.blob.visible = false;
  }
}
let T0 = performance.now(), frames = 0, fpsT = T0, fps = 0;
// ---- 段階3：全画面の後処理（高さの霧・距離のぼかし・周辺減光・粒状感）----
const rtT = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 0 }); rtT.depthTexture = new THREE.DepthTexture(4, 4); rtT.depthTexture.type = THREE.UnsignedIntType;
const post = new THREE.ShaderMaterial({
  uniforms: { tC: { value: null }, tD: { value: null }, invP: { value: new THREE.Matrix4() }, camW: { value: new THREE.Matrix4() }, px: { value: new THREE.Vector2() }, time: { value: 0 },
    focus: { value: parseFloat(P.get('focus') || '40') }, blur: { value: parseFloat(P.get('blur') || '6') }, fogD: { value: parseFloat(P.get('fog') || '0.09') }, fogK: { value: 0.35 }, moonDir: { value: new THREE.Vector3(-14, 20, 8).normalize() },
    vig: { value: parseFloat(P.get('vig') || '0.55') }, grain: { value: parseFloat(P.get('grain') || '0.14') }, day: { value: 0 } },
  vertexShader: 'varying vec2 vUv; void main(){ vUv=uv; gl_Position=vec4(position.xy,0.,1.); }',
  fragmentShader: `precision highp float; varying vec2 vUv; uniform sampler2D tC,tD; uniform mat4 invP,camW; uniform vec2 px; uniform float time,focus,blur,fogD,fogK,vig,grain,day; uniform vec3 moonDir;
  vec3 wpos(vec2 uv,float d){ vec4 n=vec4(uv*2.-1.,d*2.-1.,1.); vec4 v=invP*n; v/=v.w; return (camW*v).xyz; }
  float hash(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
  float cocAt(vec2 uv){ float d=texture2D(tD,uv).x; if(d>=1.) return blur; vec3 w=wpos(uv,d); float L=length(w-camW[3].xyz); float t=(L-focus)/focus; return blur*clamp(t*t*6.,0.,1.); }   // 注視点（画面中央付近）から離れるほどぼける
  void main(){
    float d0=texture2D(tD,vUv).x; float coc=cocAt(vUv);
    vec3 col=texture2D(tC,vUv).rgb; vec3 acc=col; float ws=1.;
    for(int i=0;i<14;i++){ float a=float(i)*2.39996; float r=sqrt((float(i)+.5)/14.); vec2 o=vec2(cos(a),sin(a))*r*coc; vec2 uv=vUv+o*px; float cs=cocAt(uv); float w=(cs>=r*coc*.8)?1.:.12; acc+=texture2D(tC,uv).rgb*w; ws+=w; }
    col=acc/ws;
    vec3 P=wpos(vUv,d0); vec3 C=camW[3].xyz; vec3 dir=P-C; float L=length(dir); dir/=max(L,1e-3); if(d0>=1.) L=120.;
    float y0=C.y, y1=C.y+dir.y*L; float dy=y1-y0; float k=fogK; float ex=abs(dy)<1e-3? exp(-k*y0) : (exp(-k*y0)-exp(-k*y1))/(k*dy);
    float tau=fogD*L*ex; float f=1.-exp(-tau);
    vec3 base=mix(vec3(.05,.085,.15),vec3(.52,.65,.80),day); vec3 moonC=mix(vec3(.32,.43,.62),vec3(.92,.92,.88),day); vec3 fc=mix(base,moonC,pow(max(dot(dir,moonDir),0.),3.)*.8);
    col=mix(col,fc,clamp(f,0.,.85));
    vec2 q=vUv-.5; q.x*=px.y/px.x; float v=1.-smoothstep(.28,.75,length(q))*vig; col*=mix(v,1.-(1.-v)*.35,day);
    col*=1.+(hash(vUv/px*.37+fract(time)*91.)-.5)*grain;
    gl_FragColor=vec4(max(col,0.),1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`, depthTest: false, depthWrite: false });
const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), post); quad.frustumCulled = false;
const pScene = new THREE.Scene(); pScene.add(quad); const pCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
function renderPost(x, w, H, time, cfg) {
  post.uniforms.focus.value = CAMS[cfg.cam].dist;
  const dpr = renderer.getPixelRatio(), wp = Math.round(w * dpr), hp = Math.round(H * dpr);
  if (rtT.width !== wp || rtT.height !== hp) { rtT.setSize(wp, hp); rtT.depthTexture.image.width = wp; rtT.depthTexture.image.height = hp; }
  renderer.setScissorTest(false); renderer.setRenderTarget(rtT); renderer.render(scene, cam); renderer.setRenderTarget(null);
  post.uniforms.tC.value = rtT.texture; post.uniforms.tD.value = rtT.depthTexture; post.uniforms.invP.value.copy(cam.projectionMatrixInverse); post.uniforms.camW.value.copy(cam.matrixWorld);
  post.uniforms.px.value.set(1 / wp, 1 / hp); post.uniforms.time.value = time;
  renderer.setViewport(x, 0, w, H); renderer.setScissor(x, 0, w, H); renderer.setScissorTest(true); renderer.render(pScene, pCam);
}
const CFG = (o) => Object.assign({ stage: 3, cam: 'far', walk: 6, rate: 8, world: 'old' }, o);
const BB = { cam: 'near', walk: 'B', rate: 15 };
const PRESETS = { d3: () => [CFG({ cam: 'near', walk: 'M', world: 'new' }), CFG({ cam: 'near', walk: 'R', rate: 9.23, world: 'new' })], d3far: () => [CFG({ cam: 'far', walk: 'M', world: 'new' }), CFG({ cam: 'far', walk: 'R', rate: 9.23, world: 'new' })], res: () => [CFG({ cam: 'near', walk: 'R', rate: 9.23, world: 'new' }), CFG({ cam: 'near', walk: 'B', rate: 15, world: 'new' })], resfar: () => [CFG({ cam: 'far', walk: 'R', rate: 9.23, world: 'new' }), CFG({ cam: 'near', walk: 'R', rate: 9.23, world: 'new', stage: 0 })], s4: () => [CFG({ stage: 4, cam: 'near', walk: 'B', rate: 15, world: 'new' }), CFG({ stage: 3, cam: 'near', walk: 'B', rate: 15, world: 'new' })], hutcmp: () => [CFG({ cam: 'hut', walk: 'B', rate: 15, world: 'new' }), CFG({ cam: 'hut', walk: 'B', rate: 15 })], stage: () => [CFG({ stage: STAGE }), CFG({ stage: 0 })],
  near: () => [CFG({ cam: 'near' }), CFG()], walk8: () => [CFG({ walk: 8, rate: 12 }), CFG()], ab: () => [CFG(BB), CFG({ cam: 'near' })], heli: () => [CFG({ ...BB, world: 'new' }), CFG(BB)], all: () => [CFG({ ...BB, world: 'new' }), CFG({ cam: 'near' })], both: () => [CFG({ cam: 'near', walk: 8, rate: 12 }), CFG()] };
const LABELS = { d3: () => ['3Dモデルのまま（近景）', 'スプライト（近景）'], d3far: () => ['3Dモデルのまま（遠景）', 'スプライト（遠景）'], res: () => ['救助隊員（Mixamo歩き・近景）', '敵民兵 B方式（前回）'], resfar: () => ['救助隊員・遠景（段階3）', '救助隊員・素（段階0）'], s4: () => ['段階4：光の筋＋舞う雪', '段階3'], hutcmp: () => ['新小屋（TRELLIS）', '従来の小屋'], stage: () => [`あり：${NAMES[STAGE]}`, '素'], near: () => ['近景（寄って・見下ろし浅く）', '現行（段階3）'], walk8: () => ['歩き8コマ・12fps', '現行 6コマ・8fps'], ab: () => ['B方式（3Dを描いたスプライト 12コマ・5方向）', 'A方式（AIの絵 6コマ）'], heli: () => ['新ヘリ・新小屋（TRELLIS）', '従来のヘリ・小屋'], all: () => ['B方式＋新ヘリ・新小屋', 'A方式＋従来'], both: () => ['近景＋8コマ12fps', '現行（段階3）'] };
let DAY = P.get('day') === '1';
function applyDay() {
  const d = DAY ? 1 : 0;
  scene.background = new THREE.Color(DAY ? 0x8fb3d6 : 0x070d18); scene.fog.color.set(DAY ? 0x9db9d4 : 0x0a1424); scene.fog.density = DAY ? 0.004 : 0.012;
  hemi.color.set(DAY ? 0xcfe3ff : 0x5a7aaa); hemi.groundColor.set(DAY ? 0x8f9aa6 : 0x10141c); hemi.intensity = DAY ? 1.7 : 1.2;
  moon.color.set(DAY ? 0xfff0d8 : 0x86a8e0); moon.intensity = DAY ? 4.2 : 3.2; renderer.toneMappingExposure = DAY ? 0.8 : 1.5; post.uniforms.fogD.value = DAY ? 0.025 : parseFloat(P.get('fog') || '0.09');
  scene.traverse(o => { if (o.isSpotLight || o.isPointLight) { if (o.userData.i0 === undefined) o.userData.i0 = o.intensity; o.intensity = DAY ? 0 : o.userData.i0; } });
  post.uniforms.day.value = d; post.uniforms.grain.value = DAY ? 0.06 : parseFloat(P.get('grain') || '0.14');
  const upd = (m, k) => { if (m.userData.e0 === undefined) m.userData.e0 = m.emissiveIntensity; m.emissiveIntensity = m.userData.e0 * (DAY ? k : 1); };   // 昼は 焼き込みが暗いスプライトを持ち上げ、3Dは光が当たるので下げる
  for (const sp of sprites) for (const k in sp.v) upd(sp.v[k].matLit, parseFloat(P.get('dk') || '1.8'));
  SOLD.scene.traverse(o => { if (o.isMesh && o.material.map) upd(o.material, parseFloat(P.get('d3k') || '0.4')); });
}
let MODE = P.get('mode') || 'd3far';
function draw(time) {
  if (rotor) rotor.rotation.y = time * 25; if (tail) tail.rotation.z = time * 30; if (rotorN) rotorN.rotation.y = time * 25; shafts.forEach(m => m.material.uniforms.t.value = time); snowM.uniforms.time.value = time;
  const W = innerWidth, H = innerHeight, cf = PRESETS[MODE]();
  const parts = SPLIT ? [[0, W / 2, cf[0]], [W / 2, W / 2, cf[1]]] : [[0, W, cf[SOLO]]];
  for (const [x, w, cfg] of parts) {
    place(cfg, time); cam.aspect = w / H; cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
    if (cfg.stage >= 3) renderPost(x, w, H, time, cfg);
    else { renderer.setViewport(x, 0, w, H); renderer.setScissor(x, 0, w, H); renderer.setScissorTest(true); renderer.render(scene, cam); }
  }
  renderer.setScissorTest(false);
}
const setLabels = () => { const L = LABELS[MODE](); lt.textContent = SPLIT ? (MODE === 'stage' ? L[0] : '左：' + L[0]) : L[SOLO]; rt.textContent = '右：' + L[1]; if (MODE === 'stage') rt.textContent = L[1]; rt.style.display = SPLIT ? '' : 'none'; document.getElementById('div').style.display = SPLIT ? '' : 'none'; };
applyDay(); setLabels();
document.getElementById('lg').textContent = '雪原：救助隊員を左は3Dのまま、右はスプライトで表示（同じ速さ・同じ向き）';
const ui = document.createElement('div'); ui.style.cssText = 'position:fixed;left:8px;bottom:44px;z-index:6;display:flex;gap:6px;flex-wrap:wrap;max-width:94vw';
const btns = [];
const mkB = (txt, fn) => { const a = document.createElement('button'); a.textContent = txt; a.onclick = () => { fn(); refresh(); }; a.style.cssText = 'background:#000b;color:#dff;border:1px solid #4a6a8a;border-radius:12px;padding:8px 13px;font:inherit'; ui.append(a); return a; };
const mbtn = {}; for (const [m, t] of [['d3far', '3D vs スプライト（遠景）'], ['d3', '3D vs スプライト（近景）']]) mbtn[m] = mkB(t, () => { MODE = m; SPLIT = true; });
const cbtn = {}; for (const c of [8, 20, 30, 50]) cbtn[c] = mkB(c + '人', () => { CNT = c; });
const bday = mkB('', () => { DAY = !DAY; applyDay(); });
const bsplit = mkB('', () => { SPLIT = true; });
const bs0 = mkB('3Dだけ全画面', () => { SPLIT = false; SOLO = 0; }), bs1 = mkB('スプライトだけ全画面', () => { SPLIT = false; SOLO = 1; });
const refresh = () => { btns.forEach((b, i) => b.style.background = (MODE === 'stage' && i === STAGE) ? '#2a5a8a' : '#000b'); for (const m in mbtn) mbtn[m].style.background = MODE === m ? '#2a5a8a' : '#000b'; for (const c in cbtn) cbtn[c].style.background = CNT == c ? '#2a5a8a' : '#000b';
  bday.textContent = DAY ? '夜にする' : '昼にする'; bsplit.textContent = '左右比較'; bsplit.style.background = SPLIT ? '#2a5a8a' : '#000b'; bs0.style.background = !SPLIT && SOLO === 0 ? '#2a5a8a' : '#000b'; bs1.style.background = !SPLIT && SOLO === 1 ? '#2a5a8a' : '#000b'; setLabels(); };
const bb = document.createElement('button'); bb.textContent = 'fps計測(8秒)'; bb.style.cssText = 'background:#7a3a1a;color:#fff;border:1px solid #c98;border-radius:12px;padding:6px 12px;font:inherit';
bb.onclick = () => { bench = { t0: performance.now(), n: 0, worst: 0, last: performance.now(), ft: [] }; bb.textContent = '計測中…'; };
ui.append(bb); refresh(); if (!STILL) document.body.append(ui);
let bench = null;
addEventListener('resize', () => renderer.setSize(innerWidth, innerHeight, false));
if (STILL) { draw(parseFloat(P.get('t') || '1.3')); draw(parseFloat(P.get('t') || '1.3')); window.__stats = { calls: renderer.info.render.calls }; window.__ready = true; }
else (function loop() { const now = performance.now(); draw((now - T0) / 1000); frames++;
  if (bench) { const dt = now - bench.last; bench.last = now; bench.ft.push(dt); if (now - bench.t0 > 8000) { const f = bench.ft.slice(5).sort((a, b) => a - b), avg = f.reduce((a, b) => a + b, 0) / f.length, p99 = f[Math.floor(f.length * 0.99)]; const gl = renderer.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info'); document.getElementById('lg').textContent = `【計測結果】${SPLIT ? '左右比較' : (SOLO ? 'スプライト' : '3D')}・${DAY ? '昼' : '夜'}・${CNT}人・${MODE === 'd3' ? '近景' : '遠景'} / 段階${STAGE}${SPLIT ? '(左右比較=2回描画)' : ''} / 平均 ${(1000 / avg).toFixed(1)} fps / 最も遅い1% ${(1000 / p99).toFixed(1)} fps / 解像度 ${innerWidth}x${innerHeight} x${renderer.getPixelRatio()} / ${ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : '?'}`; bb.textContent = 'fps計測(8秒)'; bench = null; } } if (now - fpsT > 1000) { fps = frames * 1000 / (now - fpsT); frames = 0; fpsT = now; st.textContent = `${fps.toFixed(0)} fps`; } requestAnimationFrame(loop); })();
