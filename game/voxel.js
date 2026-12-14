// voxel.js — ガルムをボクセル（表面シェル）として描く簡易レイマーチャ。
// hybrid-voxel-sprite（Track A）の考え方：部品ごとに OBB 内の 3D ボクセル体積を DDA で追跡し、
// 焼き込み済みの法線/AO と、セル階調ライティングで描く。gl_FragDepth を書くので、既存の three.js シーン
// （地面・煙・ミサイル・爆発など）とそのままハードウェア深度で前後関係が合う（MRT/G-buffer は使わない簡易版）。
// 低解像度Gバッファ＋1px輪郭の第2パスは省略（輪郭は既存の ?toon / ?pixel 後処理が担当）。
import * as THREE from 'three';

const VERT = `
out vec3 vW;
void main(){ vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;

const FRAG = `
precision highp float; precision highp int; precision highp sampler3D;
in vec3 vW;
layout(location = 0) out highp vec4 oColor;
uniform sampler3D tAlb; uniform sampler3D tNao;
uniform vec3 uBmin; uniform vec3 uBmax; uniform vec3 uDims;
uniform mat4 uInv; uniform mat4 uVP;
uniform vec3 uSunDir; uniform vec3 uSunCol; uniform vec3 uSky; uniform vec3 uGnd;
uniform vec3 uFogCol; uniform float uFogD; uniform float uSmooth; uniform float uBands; uniform float uDark; uniform float uEmis; uniform float uFlash;
vec3 toLin(vec3 c){ return pow(c, vec3(2.2)); }
void main(){
  vec3 ro = cameraPosition; vec3 rd = normalize(vW - ro);
  vec3 rl = (uInv * vec4(ro, 1.0)).xyz; vec3 dl = (uInv * vec4(rd, 0.0)).xyz;
  vec3 inv = 1.0 / dl; vec3 t0 = (uBmin - rl) * inv, t1 = (uBmax - rl) * inv;
  vec3 tmn = min(t0, t1), tmx = max(t0, t1);
  float tn = max(max(tmn.x, tmn.y), max(tmn.z, 0.0)); float tf = min(min(tmx.x, tmx.y), tmx.z);
  if (tf <= tn) discard;
  vec3 cell = (uBmax - uBmin) / uDims;
  vec3 p = (rl + dl * (tn + 1e-4) - uBmin) / cell;
  ivec3 dim = ivec3(uDims); ivec3 c = clamp(ivec3(floor(p)), ivec3(0), dim - 1);
  vec3 stp = sign(dl); ivec3 si = ivec3(stp);
  vec3 tDelta = abs(cell * inv);
  vec3 nextB = (vec3(c) + max(stp, 0.0)) * cell + uBmin;
  vec3 tMax = (nextB - rl) * inv;
  int axis = 0; float tHit = tn; bool hit = false; vec4 alb = vec4(0.0);
  int maxSteps = dim.x + dim.y + dim.z + 4;
  for (int i = 0; i < 700; i++) {
    if (i >= maxSteps) break;
    alb = texelFetch(tAlb, c, 0);
    if (alb.a > 0.5) { hit = true; break; }
    if (tMax.x < tMax.y && tMax.x < tMax.z) { tHit = tMax.x; tMax.x += tDelta.x; c.x += si.x; axis = 0; if (c.x < 0 || c.x >= dim.x) break; }
    else if (tMax.y < tMax.z) { tHit = tMax.y; tMax.y += tDelta.y; c.y += si.y; axis = 1; if (c.y < 0 || c.y >= dim.y) break; }
    else { tHit = tMax.z; tMax.z += tDelta.z; c.z += si.z; axis = 2; if (c.z < 0 || c.z >= dim.z) break; }
  }
  if (!hit) discard;
  vec4 nao = texelFetch(tNao, c, 0);
  vec3 nb = nao.rgb * 2.0 - 1.0;
  vec3 fn = vec3(0.0); if (axis == 0) fn.x = -stp.x; else if (axis == 1) fn.y = -stp.y; else fn.z = -stp.z;
  vec3 nl = normalize(mix(fn, nb, uSmooth) + 1e-5);
  vec3 nw = normalize(transpose(mat3(uInv)) * nl);
  vec3 wp = ro + rd * tHit;
  vec4 clip = uVP * vec4(wp, 1.0); gl_FragDepth = clip.z / clip.w * 0.5 + 0.5;
  float ndl = dot(nw, uSunDir);
  float band = (uBands > 0.5) ? (floor(ndl * uBands + 0.5) / uBands) : ndl;
  band = mix(band, ndl, 0.15);
  float lit = max(band, 0.0); float lit2 = step(0.0, ndl);
  float hemi = nw.y * 0.5 + 0.5;
  float ao = mix(1.0, nao.a, 1.0);
  vec3 a0 = alb.rgb; float lm = dot(a0, vec3(.3, .59, .11));
  a0 = mix(vec3(lm), a0, 1.18); a0 = clamp((a0 - 0.42) * 1.35 + 0.42, 0.0, 1.0);   // 色を引き締める（彩度とコントラスト）
  vec3 base = toLin(a0) * uDark;
  vec3 col = base * (uSunCol * lit * (0.55 + 0.45 * ao) + mix(uGnd, uSky, hemi) * ao);
  float ndv = clamp(dot(nw, -rd), 0.0, 1.0); vec3 rf = reflect(rd, nw);
  col += mix(uGnd, uSky, rf.y * 0.5 + 0.5) * (0.03 + 0.22 * pow(1.0 - ndv, 3.0)) * (0.4 + 0.6 * ao);   // 空の映り込み（縁を持ち上げて形を出す）
  col *= 1.0;
  float emi = step(0.97, alb.a) * step(alb.a, 0.99); float metal = step(0.88, alb.a) * step(alb.a, 0.96);
  if (metal > 0.5) {   // 金属：拡散を落とし、空と地面の映り込み＋太陽のハイライトで光らせる
    vec3 hv = normalize(uSunDir - rd); float sp = pow(max(dot(nw, hv), 0.0), 18.0) * lit2;
    float up = smoothstep(-0.08, 0.12, rf.y); vec3 env = mix(uGnd * 0.5, uSky * 1.6, up);
    col = col * 0.45 + env * base * 1.6 + uSunCol * sp * 0.55 + base * uSunCol * pow(max(dot(rf, uSunDir), 0.0), 6.0) * 0.5;
  }
  if (emi > 0.5) col += base * uEmis;
  col += vec3(uFlash);
  float d = length(wp - ro); float fog = 1.0 - exp(-uFogD * uFogD * d * d);
  col = mix(col, uFogCol, clamp(fog, 0.0, 1.0));
  oColor = vec4(col, 1.0);
}`;

async function inflate(b64) {
  const bin = atob(b64), u = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
  const ds = new Blob([u]).stream().pipeThrough(new DecompressionStream('deflate'));
  return new Uint8Array(await new Response(ds).arrayBuffer());
}
export let VARIANT = '';
export const setVariant = v => { VARIANT = v; };
export async function loadVoxelPart(name, suf = VARIANT) {
  const mod = await import(`./models/voxel-${name}${suf}.js`); const m = mod.META, raw = await inflate(mod.default);
  const n = m.dims[0] * m.dims[1] * m.dims[2] * 4;
  const mk = off => { const t = new THREE.Data3DTexture(raw.slice(off, off + n), m.dims[0], m.dims[1], m.dims[2]); t.format = THREE.RGBAFormat; t.type = THREE.UnsignedByteType; t.minFilter = t.magFilter = THREE.NearestFilter; t.wrapS = t.wrapT = t.wrapR = THREE.ClampToEdgeWrapping; t.generateMipmaps = false; t.unpackAlignment = 1; t.needsUpdate = true; return t; };
  return { meta: m, tAlb: mk(0), tNao: mk(n) };
}

/** ライト等の共有ユニフォーム（毎フレーム main 側が更新） */
export const VX = {
  sunDir: new THREE.Vector3(0, 1, 0), sunCol: new THREE.Vector3(1, 1, 1), sky: new THREE.Vector3(.4, .45, .55), gnd: new THREE.Vector3(.25, .2, .16),
  fogCol: new THREE.Vector3(.6, .5, .4), fogD: 0.0042, bands: 4, smooth: 0.7, emis: 0.8,
};

/** srcMesh（旧メッシュ）と同じ親・同じ局所変換に、ボクセル用のプロキシ箱を置く。 */
export function addVoxelProxy(src, part) {
  const m = part.meta, size = new THREE.Vector3().fromArray(m.bmax).sub(new THREE.Vector3().fromArray(m.bmin)), ctr = new THREE.Vector3().fromArray(m.bmax).add(new THREE.Vector3().fromArray(m.bmin)).multiplyScalar(0.5);
  const geo = new THREE.BoxGeometry(size.x, size.y, size.z).translate(ctr.x, ctr.y, ctr.z);
  const U = {
    tAlb: { value: part.tAlb }, tNao: { value: part.tNao }, uBmin: { value: new THREE.Vector3().fromArray(m.bmin) }, uBmax: { value: new THREE.Vector3().fromArray(m.bmax) }, uDims: { value: new THREE.Vector3().fromArray(m.dims) },
    uInv: { value: new THREE.Matrix4() }, uVP: { value: new THREE.Matrix4() },
    uSunDir: { value: VX.sunDir }, uSunCol: { value: VX.sunCol }, uSky: { value: VX.sky }, uGnd: { value: VX.gnd }, uFogCol: { value: VX.fogCol },
    uFogD: { value: VX.fogD }, uBands: { value: VX.bands }, uSmooth: { value: VX.smooth }, uDark: { value: 1 }, uEmis: { value: VX.emis }, uFlash: { value: 0 },
  };
  const mat = new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms: U, side: THREE.BackSide, glslVersion: THREE.GLSL3, transparent: false });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.copy(src.position); mesh.quaternion.copy(src.quaternion); mesh.scale.copy(src.scale);
  mesh.frustumCulled = false; mesh.userData.voxel = U; mesh.castShadow = false; mesh.receiveShadow = false;
  const vp = new THREE.Matrix4();
  mesh.onBeforeRender = (r, s, cam) => {
    U.uInv.value.copy(mesh.matrixWorld).invert(); vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); U.uVP.value.copy(vp);
    U.uBands.value = VX.bands; U.uEmis.value = VX.emis; U.uFogD.value = VX.fogD;
  };
  src.parent.add(mesh);
  // 旧メッシュは影の投影だけ残し、見た目は描かない
  src.material = src.material.clone(); src.material.colorWrite = false; src.material.depthWrite = false; src.userData.mat0 = src.material;
  return mesh;
}
