// B1: プレイヤー機の3面図 -> ビジュアルハル -> 部位色塗り -> 貪欲メッシュ。usage: node build_player.mjs <voxelScale> <out.json>
import fs from 'node:fs';
import { VoxelGrid, MegaPalette, carveVisualHull, bakeMacroCavityAO, greedyQuad16Part, quad16ToMesh, shapes } from '../../../.claude/skills/hybrid-voxel-sprite/scripts/mega_voxel_kit.mjs';
import { readPNG } from '../../../.claude/skills/hybrid-voxel-sprite/scripts/mega_diff_utils.mjs';
const vs = +process.argv[2] || 0.1, out = process.argv[3] || `work_voxel/player_${vs}.json`;
const meta = JSON.parse(fs.readFileSync('work_voxel/_dbg_player.json', 'utf8')); const [bmin, bmax] = meta.bb;
const ext = [bmax[0] - bmin[0], bmax[1] - bmin[1], bmax[2] - bmin[2]];
const dx = Math.round(ext[0] / vs), dy = Math.round(ext[2] / vs), dz = Math.round(ext[1] / vs), pad = 2;
const grid = new VoxelGrid(dx + 4, dy + 4, dz + 4);
const pal = new MegaPalette(); const body = pal.add('body', '#6c7254'), dark = pal.add('dark', '#3b3f34'), pack = pal.add('pack', '#51563f'), head = pal.add('head', '#7b8160'), foot = pal.add('foot', '#2d3029');
grid.box([pad, pad, pad], [pad + dx, pad + dy, pad + dz], body);
const masks = Object.fromEntries(['top', 'side', 'front'].map(k => [k, readPNG(`work_voxel/player_${k}.png`)]));
const res = carveVisualHull(grid, masks, { min: [pad, pad, pad], max: [pad + dx, pad + dy, pad + dz] }, { maskOpts: { channel: 'luma', invert: true, threshold: 128 }, samples: 2 });
console.log('hull', JSON.stringify(res));
// 部位色: 高さ・前後で大づかみに分ける(この縮尺では細部は読めない)
grid.apply(shapes.box([0, 0, 0], [grid.nx, grid.ny, grid.nz]), (x, y, z, cur) => {
  if (!cur) return undefined; const h = (z - pad) / dz, f = (y - pad) / dy;
  if (h < 0.06) return foot; if (h < 0.46) return (z & 4) ? dark : body; if (h > 0.84) return head; if (f < 0.3 && h > 0.5) return pack; if (h < 0.55) return dark; return body;
}, { mode: 'paint' });
const macro = bakeMacroCavityAO(grid, { rays: 16, maxDist: 8, blurRadius: 1 });
const part = greedyQuad16Part(grid, pal, { voxelScale: vs, macroAo: macro, macroLevels: 8, name: 'player' });
console.log('quads', part.quadCount, 'tris', part.triangles, 'voxels', part.voxels, 'dims', part.dims);
const m = quad16ToMesh(part.bytes, part.quadCount, part.gridOrigin, vs);
const sx = ext[0] / (dx * vs), sz = ext[2] / (dy * vs), sy = ext[1] / (dz * vs);
const V = m.vertexCount, pos = new Float32Array(V * 3), nrm = new Float32Array(V * 3), col = new Float32Array(V * 3);
for (let i = 0; i < V; i++) {
  const o = i * 12, kx = m.verts[o] - pad * vs, ky = m.verts[o + 1] - pad * vs, kz = m.verts[o + 2] - pad * vs;
  pos[i * 3] = bmin[0] + kx * sx; pos[i * 3 + 1] = bmin[1] + kz * sy; pos[i * 3 + 2] = bmin[2] + ky * sz;
  nrm[i * 3] = m.verts[o + 3]; nrm[i * 3 + 1] = m.verts[o + 5]; nrm[i * 3 + 2] = m.verts[o + 4];
  const ao = m.verts[o + 10], mac = (m.verts[o + 11] % 256) / 255, k = (0.6 + 0.4 * ao) * (0.75 + 0.25 * mac);
  for (let c = 0; c < 3; c++) col[i * 3 + c] = m.verts[o + 6 + c] * k;
}
const idx = Array.from(m.idx); for (let t = 0; t < idx.length; t += 3) { const q = idx[t + 1]; idx[t + 1] = idx[t + 2]; idx[t + 2] = q; }
const r3 = a => Array.from(a, v => Math.round(v * 1000) / 1000);
fs.writeFileSync(out, JSON.stringify({ vs, tris: part.triangles, quads: part.quadCount, voxels: part.voxels, pos: r3(pos), nrm: Array.from(nrm), col: r3(col), idx }));
console.log('wrote', out);
