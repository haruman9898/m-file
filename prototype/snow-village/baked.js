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
  for (let j = 0; j < h - 1; j++) for (let i = 0; i < w - 1; i++) {
    const a = j * w + i, b = a + 1, c = a + w, d = c + 1;
    const pa = P(a), thr = 0.022 * pa.distanceTo(cam) + 0.05;
    const pb = P(b), pc = P(c), pd = P(d);
    if (pa.distanceTo(pb) > thr || pa.distanceTo(pc) > thr || pb.distanceTo(pd) > thr || pc.distanceTo(pd) > thr || pa.distanceTo(pd) > thr * 1.5) continue;
    idx.push(a, c, b, b, c, d);
  }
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
