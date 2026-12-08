// 焼き込み背景：Blender で夜のライティングまで焼いた画像＋ワールド座標/法線グリッド → 奥行き付きの面として表示。
// 動く物（ヘリ・雪・光）はリアルタイムで重ね、ヘリのサーチライトは法線で当て直す。
import * as THREE from 'three';

export async function buildBaked(dir = './baked/') {
  const meta = await (await fetch(dir + 'meta.json')).json();
  const buf = await (await fetch(dir + 'grid.bin')).arrayBuffer();
  const { w, h } = meta, N = w * h;
  const pos = new Float32Array(buf, 0, N * 3), nor = new Float32Array(buf, N * 12, N * 3);
  const uv = new Float32Array(N * 2);
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const k = (j * w + i) * 2; uv[k] = (i + 0.5) / w; uv[k + 1] = 1 - (j + 0.5) / h; }
  const cam = new THREE.Vector3(...meta.cam), idx = [];
  const P = (k) => new THREE.Vector3(pos[k * 3], pos[k * 3 + 1], pos[k * 3 + 2]);
  // 適応メッシュ：平らな2x2ブロックは2枚の三角形にまとめ、奥行きの段差（輪郭）付近だけ細かいまま残す
  const ok = (a, b, thr) => P(a).distanceTo(P(b)) <= thr;
  const fine = (a, b, c, d, thr) => {
    if (ok(a, b, thr) && ok(a, c, thr) && ok(b, d, thr) && ok(c, d, thr) && P(a).distanceTo(P(d)) <= thr * 1.5) idx.push(a, c, b, b, c, d);
  };
  for (let j = 0; j < h - 2; j += 2) for (let i = 0; i < w - 2; i += 2) {
    const v = (di, dj) => (j + dj) * w + i + di;
    const p00 = P(v(0, 0)), dist = p00.distanceTo(cam), thr = 0.022 * dist + 0.05, eps = 0.0035 * dist + 0.01;
    const p20 = P(v(2, 0)), p02 = P(v(0, 2)), p22 = P(v(2, 2));
    const flat = p00.distanceTo(p20) < thr * 2 && p00.distanceTo(p02) < thr * 2 && p22.distanceTo(p20) < thr * 2 && p22.distanceTo(p02) < thr * 2 &&
      P(v(1, 1)).distanceTo(p00.clone().add(p22).multiplyScalar(0.5)) < eps && P(v(1, 1)).distanceTo(p20.clone().add(p02).multiplyScalar(0.5)) < eps &&
      P(v(1, 0)).distanceTo(p00.clone().add(p20).multiplyScalar(0.5)) < eps && P(v(0, 1)).distanceTo(p00.clone().add(p02).multiplyScalar(0.5)) < eps &&
      P(v(2, 1)).distanceTo(p20.clone().add(p22).multiplyScalar(0.5)) < eps && P(v(1, 2)).distanceTo(p02.clone().add(p22).multiplyScalar(0.5)) < eps;
    if (flat) idx.push(v(0, 0), v(0, 2), v(2, 0), v(2, 0), v(0, 2), v(2, 2));
    else for (let dj = 0; dj < 2; dj++) for (let di = 0; di < 2; di++) fine(v(di, dj), v(di + 1, dj), v(di, dj + 1), v(di + 1, dj + 1), thr);
  }
  console.log('baked tris', idx.length / 3);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.BufferAttribute(nor, 3)); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.setIndex(idx);
  const tex = await new THREE.TextureLoader().loadAsync(dir + 'beauty.png'); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  const mat = new THREE.ShaderMaterial({
    uniforms: { map: { value: tex }, sPos: { value: new THREE.Vector3() }, sDir: { value: new THREE.Vector3(0, -1, 0) }, sOn: { value: 0 }, sK: { value: 55 } },
    vertexShader: 'varying vec2 vUv; varying vec3 vW; varying vec3 vN; void main(){ vUv=uv; vW=position; vN=normal; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    fragmentShader: `uniform sampler2D map; uniform vec3 sPos, sDir; uniform float sOn, sK; varying vec2 vUv; varying vec3 vW; varying vec3 vN;
      void main(){ vec3 c=texture2D(map,vUv).rgb;
        vec3 L=sPos-vW; float d=length(L); L/=d;
        float cone=smoothstep(cos(0.30),cos(0.17),dot(-L,sDir));
        float ndl=max(dot(normalize(vN),L),0.)*.8+.2;
        c+=vec3(1.,.86,.62)*cone*ndl*sK/(1.+.012*d*d)*sOn*.02;
        gl_FragColor=vec4(c,1.); }`,
  });
  const mesh = new THREE.Mesh(g, mat); mesh.frustumCulled = false;
  return { mesh, mat, meta };
}
