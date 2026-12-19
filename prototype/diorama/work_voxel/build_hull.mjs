// B1(オフライン): 3面図 -> ビジュアルハル -> 空洞カーブ -> 貪欲メッシュ(quad16) -> Three.js用の頂点配列JSON
// スキルは読み取り専用で import するだけ。mesh_source.mjs は使わない。ネット・子プロセスなし。
// usage: node build_hull.mjs <voxelScale> <out.json> [patch]
import fs from 'node:fs';
import { VoxelGrid, MegaPalette, carveVisualHull, bakeMacroCavityAO, greedyQuad16Part, quad16ToMesh, unpackQuad16, shapes } from '../../../.claude/skills/hybrid-voxel-sprite/scripts/mega_voxel_kit.mjs';
import { readPNG } from '../../../.claude/skills/hybrid-voxel-sprite/scripts/mega_diff_utils.mjs';
const vs = +process.argv[2] || 0.2, out = process.argv[3] || `work_voxel/garm_hull_${vs}.json`, PATCH = +(process.argv[4] || 4);
const meta = JSON.parse(fs.readFileSync('work_voxel/_dbg.json', 'utf8')); const [bmin, bmax] = meta.bb;
const ext = [bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]];            // three座標 (x, y上, z前)
const dx = Math.round(ext[0] / vs), dy = Math.round(ext[2] / vs), dz = Math.round(ext[1] / vs);   // kit座標 (x, y前, z上)
const pad = 2, nx = dx + 2 * pad, ny = dy + 2 * pad, nz = dz + 2 * pad;
const grid = new VoxelGrid(nx, ny, nz);
const pal = new MegaPalette(); const cA = pal.add('plateA', '#586166'), cB = pal.add('plateB', '#707a7f'), cC = pal.add('plateC', '#3e444a'), cR = pal.add('rim', '#7d868a');
grid.box([pad, pad, pad], [pad + dx, pad + dy, pad + dz], cA);                   // 塗りつぶしの箱 -> 3面で彫る(carve)
const masks = Object.fromEntries(['top', 'side', 'front'].map(k => [k, readPNG(`work_voxel/garm_${k}.png`)]));
const res = carveVisualHull(grid, masks, { min: [pad, pad, pad], max: [pad + dx, pad + dy, pad + dz] }, { maskOpts: { channel: 'luma', invert: true, threshold: 128 }, samples: 2 });
console.log('hull', JSON.stringify(res));
// 空洞(シルエットに現れない): 前面が開いたアーチ状トンネル(three座標の内壁寸法をkit voxel座標へ)
const RX = 3.5, WALL = 1.15, RY = 3.7, CY = 2.0, BASE = 2.3, DEPTH = 4.0;
const vx = x => (x - bmin[0]) / vs + pad, vy = zt => (zt - bmin[2]) / vs + pad, vz = yt => (yt - bmin[1]) / vs + pad;
const rxi = RX - WALL, ryi = RY - WALL, poly = [];
poly.push([vx(-rxi), vz(BASE)]);
for (let i = 0; i <= 20; i++) { const a = Math.PI - i / 20 * Math.PI; poly.push([vx(Math.cos(a) * rxi), vz(BASE + CY + Math.sin(a) * ryi)]); }
poly.push([vx(rxi), vz(BASE)]);
const cav = grid.subtract(shapes.prism(poly, 'y', vy(-DEPTH / 2 + 0.6), vy(DEPTH / 2 + 3)));
console.log('cavity cells', cav);
// 色: 大きめのパッチ(亀甲の板)ごとに3色、前縁リムは明るい色。パッチ単位なので貪欲マージが効く
const hash = (a, b, c) => { let h = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791); h = (h ^ (h >>> 13)) * 1274126177; return (h ^ (h >>> 16)) >>> 0; };
const frontY = vy(DEPTH / 2) ;
grid.apply(shapes.box([0, 0, 0], [nx, ny, nz]), (x, y, z, cur) => { if (!cur) return undefined; if (y >= frontY - 1) return cR; const r = hash(Math.floor(x / PATCH), Math.floor(y / PATCH), Math.floor(z / PATCH)) % 5; return r < 2 ? cA : r < 4 ? cB : cC; }, { mode: 'paint' });
const t0 = Date.now(); const macro = bakeMacroCavityAO(grid, { rays: 16, maxDist: 12, blurRadius: 1 });
const part = greedyQuad16Part(grid, pal, { voxelScale: vs, macroAo: macro, macroLevels: 8, name: 'garm_hull' });
console.log('quads', part.quadCount, 'tris', part.triangles, 'exposedFaces', part.exposedFaces, 'voxels', part.voxels, 'dims', part.dims, 'ms', Date.now() - t0);
const m = quad16ToMesh(part.bytes, part.quadCount, part.gridOrigin, vs);
// kit(x, y前, z上) -> three(x, y上, z前)。軸ごとに bbox へ合わせてスケールし直す。面の向きは反転(座標系の手系が変わるため)
const sx = ext[0] / (dx * vs), sz = ext[2] / (dy * vs), sy = ext[1] / (dz * vs);
const V = m.vertexCount, pos = new Float32Array(V * 3), nrm = new Float32Array(V * 3), col = new Float32Array(V * 3);
for (let i = 0; i < V; i++) {
  const o = i * 12, kx = m.verts[o] - pad * vs, ky = m.verts[o + 1] - pad * vs, kz = m.verts[o + 2] - pad * vs;
  pos[i * 3] = bmin[0] + kx * sx; pos[i * 3 + 1] = bmin[1] + kz * sy; pos[i * 3 + 2] = bmin[2] + ky * sz;
  nrm[i * 3] = m.verts[o + 3]; nrm[i * 3 + 1] = m.verts[o + 5]; nrm[i * 3 + 2] = m.verts[o + 4];
  const ao = m.verts[o + 10] /* 0..1 (ao/3) */, mac = (m.verts[o + 11] % 256) / 255, k = (0.55 + 0.45 * ao) * (0.7 + 0.3 * mac);
  for (let c = 0; c < 3; c++) col[i * 3 + c] = m.verts[o + 6 + c] * k;
}
const idx = Array.from(m.idx); for (let t = 0; t < idx.length; t += 3) { const q = idx[t + 1]; idx[t + 1] = idx[t + 2]; idx[t + 2] = q; }
const r3 = a => Array.from(a, v => Math.round(v * 1000) / 1000);
fs.writeFileSync(out, JSON.stringify({ vs, tris: part.triangles, quads: part.quadCount, voxels: part.voxels, pos: r3(pos), nrm: Array.from(nrm), col: r3(col), idx }));
console.log('wrote', out, (fs.statSync(out).size / 1024).toFixed(0) + 'KB');
