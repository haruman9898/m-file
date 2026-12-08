#!/usr/bin/env python3
"""三面図（正面・側面・背面）の画像1枚 → テクスチャ付きGLB。

方式：各ビューの輪郭（シルエット）から「ビジュアルハル」（3方向の輪郭の共通部分）を作り、
      マーチングキューブで面にし、平滑化・間引き・UV展開して、三面図の絵をテクスチャに焼き込む。
      AI生成（Tripo等）ではなく、幾何学的な再構成。くぼみ（輪郭に出ない凹み）は復元できない。

使い方: python threeview2glb.py sheet.png out_dir [--height 1.8] [--tris 15000] [--side-facing right]
依存  : numpy scipy scikit-image trimesh xatlas fast-simplification opencv-python-headless pillow
"""
import argparse, json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ap = argparse.ArgumentParser()
ap.add_argument('sheet'); ap.add_argument('out')
ap.add_argument('--height', type=float, default=1.8, help='モデルの高さ(m)')
ap.add_argument('--tris', type=int, default=15000, help='目標三角形数')
ap.add_argument('--voxels', type=int, default=170, help='高さ方向のボクセル数（細かさ）')
ap.add_argument('--order', default='front,side,back', help='左から並ぶビューの順')
ap.add_argument('--side-facing', default='right', choices=['right', 'left'], help='側面図で対象が向いている方向')
ap.add_argument('--bg-thresh', type=float, default=26.0, help='背景との色差のしきい値')
ap.add_argument('--tex', type=int, default=2048, help='テクスチャの一辺(px)')
ap.add_argument('--no-back-carve', action='store_true', help='背面の輪郭を形状に使わない')
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

# ---------- 1) ビューの切り出しと輪郭 ----------
img = np.asarray(Image.open(a.sheet).convert('RGB')).astype(np.float32)
H, W, _ = img.shape
border = np.concatenate([img[:8].reshape(-1, 3), img[-8:].reshape(-1, 3), img[:, :8].reshape(-1, 3), img[:, -8:].reshape(-1, 3)])
bg = np.median(border, 0)
# 背景は一様でないことがあるので、ぼかした背景を推定（四隅の傾斜に対応）
dist = np.linalg.norm(img - bg, axis=2)
mask_all = dist > a.bg_thresh
mask_all = ndi.binary_closing(mask_all, iterations=2)
lab, n = ndi.label(mask_all)
sizes = ndi.sum(mask_all, lab, range(1, n + 1))
keep = [i + 1 for i, s in enumerate(sizes) if s > 0.02 * H * W]
objs = ndi.find_objects(lab)
views = []
for i in keep:
    sl = objs[i - 1]
    # 小さな破片（文字など）は別ラベルなので除外される。大きな塊ごとに1ビュー
    views.append((sl[1].start, i, sl))
views.sort()
names = a.order.split(',')
if len(views) != len(names):
    sys.exit(f'ビュー数が合いません（検出 {len(views)} / 指定 {len(names)}）。--bg-thresh や --order を調整してください')
V = {}
for nm, (_, i, sl) in zip(names, views):
    m = ndi.binary_fill_holes(lab == i)
    m = ndi.binary_opening(m, iterations=1)
    ys, xs = np.where(m)
    V[nm] = dict(mask=m, x0=xs.min(), x1=xs.max(), y0=ys.min(), y1=ys.max())
    print(nm, 'bbox', V[nm]['x0'], V[nm]['x1'], V[nm]['y0'], V[nm]['y1'])
hf = V['front']['y1'] - V['front']['y0']
for nm in V:
    r = (V[nm]['y1'] - V[nm]['y0']) / hf
    if abs(r - 1) > 0.05: print(f'警告: {nm} の高さが正面と {100*(r-1):+.1f}% 違います（輪郭の取り違えの可能性）')
s = a.height / hf                      # m / px
ground = V['front']['y1']
cx_front = 0.5 * (V['front']['x0'] + V['front']['x1'])
cx_back = 0.5 * (V['back']['x0'] + V['back']['x1']) if 'back' in V else cx_front
sd = V['side']; cz = 0.5 * (sd['x0'] + sd['x1'])
fz = 1.0 if a.side_facing == 'right' else -1.0

def mask_at(m, u, v):
    ui = np.round(u).astype(int); vi = np.round(v).astype(int)
    ok = (ui >= 0) & (ui < m.shape[1]) & (vi >= 0) & (vi < m.shape[0])
    out = np.zeros(u.shape, bool); out[ok] = m[vi[ok], ui[ok]]; return out

# 世界座標：x=右、y=上、z=手前（正面を向く向き）
def px_front(x, y, z): return cx_front + x / s, ground - y / s
def px_back(x, y, z): return cx_back - x / s, ground - y / s
def px_side(x, y, z): return cz + fz * z / s, ground - y / s

# ---------- 2) ビジュアルハル ----------
pad = 0.06
xr = (-(max(cx_front - V['front']['x0'], V['front']['x1'] - cx_front)) * s - pad, (max(cx_front - V['front']['x0'], V['front']['x1'] - cx_front)) * s + pad)
z0 = (sd['x0'] - cz) * s * fz; z1 = (sd['x1'] - cz) * s * fz
zr = (min(z0, z1) - pad, max(z0, z1) + pad)
vox = a.height / a.voxels
xs_ = np.arange(xr[0], xr[1], vox); ys_ = np.arange(-pad, a.height + pad, vox); zs_ = np.arange(zr[0], zr[1], vox)
X, Y, Z = np.meshgrid(xs_, ys_, zs_, indexing='ij')
inside = mask_at(V['front']['mask'], *px_front(X, Y, Z))
inside &= mask_at(V['side']['mask'], *px_side(X, Y, Z))
if 'back' in V and not a.no_back_carve: inside &= mask_at(V['back']['mask'], *px_back(X, Y, Z))
print('grid', inside.shape, 'filled', int(inside.sum()))
# 小さな浮遊塊は除去
lab3, n3 = ndi.label(inside)
if n3 > 1:
    sz = ndi.sum(inside, lab3, range(1, n3 + 1)); big = 1 + int(np.argmax(sz))
    inside = np.isin(lab3, [i + 1 for i, v in enumerate(sz) if v > 0.02 * sz.max()])

# ---------- 3) 面の生成・平滑・間引き ----------
from skimage import measure
import trimesh, fast_simplification
dens = ndi.gaussian_filter(inside.astype(np.float32), 1.0)
verts, faces, _, _ = measure.marching_cubes(dens, 0.5, spacing=(vox, vox, vox))
verts += np.array([xs_[0], ys_[0], zs_[0]])
mesh = trimesh.Trimesh(verts, faces, process=True)
print('hull tris', len(mesh.faces))
trimesh.smoothing.filter_taubin(mesh, iterations=14)
if len(mesh.faces) > a.tris:
    v2, f2 = fast_simplification.simplify(mesh.vertices.astype(np.float32), mesh.faces.astype(np.int32), target_reduction=1 - a.tris / len(mesh.faces))
    mesh = trimesh.Trimesh(v2, f2, process=True)
mesh.fix_normals()
print('final tris', len(mesh.faces))

# ---------- 4) UV展開とテクスチャ焼き込み ----------
import xatlas
vm, idx, uv = xatlas.parametrize(mesh.vertices.astype(np.float32), mesh.faces.astype(np.uint32))
P = mesh.vertices[vm]; F = idx.astype(np.int64); N = trimesh.Trimesh(P, F, process=False).vertex_normals
T = a.tex
# 各ビューの奥行きマップ（隠れている面に色を載せないため）
def depth_map(kind):
    if kind == 'front': d = np.where(inside.any(2), np.argmax(inside[:, :, ::-1], axis=2), -1)   # 手前(+z)からの最初の占有
    return None
colors = {nm: np.asarray(Image.open(a.sheet).convert('RGB')).astype(np.float32) for nm in V}
img8 = np.asarray(Image.open(a.sheet).convert('RGB'))
def bilinear(u, v):
    u = np.clip(u, 0, W - 1.001); v = np.clip(v, 0, H - 1.001)
    u0 = u.astype(int); v0 = v.astype(int); fu = (u - u0)[:, None]; fv = (v - v0)[:, None]
    c = img8[v0, u0] * (1 - fu) * (1 - fv) + img8[v0, u0 + 1] * fu * (1 - fv) + img8[v0 + 1, u0] * (1 - fu) * fv + img8[v0 + 1, u0 + 1] * fu * fv
    return c
# 占有グリッドからの可視判定：視線方向に沿って最初に当たる面の位置
gx = lambda x: np.clip(np.round((x - xs_[0]) / vox).astype(int), 0, len(xs_) - 1)
gy = lambda y: np.clip(np.round((y - ys_[0]) / vox).astype(int), 0, len(ys_) - 1)
gz = lambda z: np.clip(np.round((z - zs_[0]) / vox).astype(int), 0, len(zs_) - 1)
zfront = np.full(inside.shape[:2], -1e9); zback = np.full(inside.shape[:2], 1e9)
occ_xy = inside.any(2)
zi_hi = len(zs_) - 1 - np.argmax(inside[:, :, ::-1], axis=2); zi_lo = np.argmax(inside, axis=2)
zfront = np.where(occ_xy, zs_[zi_hi], -1e9); zback = np.where(occ_xy, zs_[zi_lo], 1e9)
occ_zy = inside.any(0)      # (y,z)
xi_hi = len(xs_) - 1 - np.argmax(inside[::-1], axis=0); xi_lo = np.argmax(inside, axis=0)
xmax = np.where(occ_zy, xs_[xi_hi], -1e9); xmin = np.where(occ_zy, xs_[xi_lo], 1e9)
def sample(p, n):
    out = np.zeros((len(p), 3)); wsum = np.zeros(len(p))
    tol = 3 * vox
    # 正面（+z から見る）
    w = np.clip(n[:, 2], 0, None) ** 3
    vis = np.abs(p[:, 2] - zfront[gx(p[:, 0]), gy(p[:, 1])]) < tol
    u, v = px_front(*p.T); c = bilinear(u, v); out += c * (w * vis)[:, None]; wsum += w * vis
    # 背面（-z から見る）
    if 'back' in V:
        w = np.clip(-n[:, 2], 0, None) ** 3
        vis = np.abs(p[:, 2] - zback[gx(p[:, 0]), gy(p[:, 1])]) < tol
        u, v = px_back(*p.T); c = bilinear(u, v); out += c * (w * vis)[:, None]; wsum += w * vis
    # 側面（+x / -x）：側面図は一方向からの絵なので、向きに合わせて x の符号を決める（図は左から見た絵か右から見た絵か不明→ +x 側を採用）
    w = np.abs(n[:, 0]) ** 3
    vis = np.where(n[:, 0] > 0, np.abs(p[:, 0] - xmax[gy(p[:, 1]), gz(p[:, 2])]) < tol, np.abs(p[:, 0] - xmin[gy(p[:, 1]), gz(p[:, 2])]) < tol)
    u, v = px_side(*p.T); c = bilinear(u, v); out += c * (w * vis * 0.9)[:, None]; wsum += w * vis * 0.9
    ok = wsum > 1e-4
    out[ok] /= wsum[ok][:, None]
    out[~ok] = img8.reshape(-1, 3)[:5000].mean(0) * 0 + np.array([90, 94, 86])
    return out, ok
# UV空間でラスタライズ：各三角形の覆うテクセルを求め、3D位置・法線を補間
tex = np.zeros((T, T, 3), np.float32); filled = np.zeros((T, T), bool)
uvp = uv * (T - 1)
for fi in range(len(F)):
    tri = uvp[F[fi]]
    x0 = int(np.floor(tri[:, 0].min())) - 1; x1 = int(np.ceil(tri[:, 0].max())) + 1
    y0 = int(np.floor(tri[:, 1].min())) - 1; y1 = int(np.ceil(tri[:, 1].max())) + 1
    if x1 - x0 > 600 or y1 - y0 > 600: continue
    gxs, gys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1)); q = np.stack([gxs.ravel() + 0.5, gys.ravel() + 0.5], 1)
    d = (tri[1, 1] - tri[2, 1]) * (tri[0, 0] - tri[2, 0]) + (tri[2, 0] - tri[1, 0]) * (tri[0, 1] - tri[2, 1])
    if abs(d) < 1e-9: continue
    l0 = ((tri[1, 1] - tri[2, 1]) * (q[:, 0] - tri[2, 0]) + (tri[2, 0] - tri[1, 0]) * (q[:, 1] - tri[2, 1])) / d
    l1 = ((tri[2, 1] - tri[0, 1]) * (q[:, 0] - tri[2, 0]) + (tri[0, 0] - tri[2, 0]) * (q[:, 1] - tri[2, 1])) / d
    l2 = 1 - l0 - l1; inn = (l0 >= -0.02) & (l1 >= -0.02) & (l2 >= -0.02)
    if not inn.any(): continue
    q = q[inn]; L = np.stack([l0[inn], l1[inn], l2[inn]], 1)
    pp = L @ P[F[fi]]; nn = L @ N[F[fi]]; nn /= (np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9)
    c, ok = sample(pp, nn)
    xi = np.clip(q[:, 0].astype(int), 0, T - 1); yi = np.clip(q[:, 1].astype(int), 0, T - 1)
    tex[yi, xi] = c; filled[yi, xi] = True
# 継ぎ目のにじみ対策：空きテクセルを近傍で埋める
idxn = ndi.distance_transform_edt(~filled, return_distances=False, return_indices=True)
tex = tex[idxn[0], idxn[1]]
texi = Image.fromarray(np.clip(tex, 0, 255).astype(np.uint8)).transpose(Image.FLIP_TOP_BOTTOM)   # UVのv軸は上向き
texi.save(os.path.join(a.out, 'texture.png'))

# ---------- 5) GLBの書き出し ----------
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial
m2 = trimesh.Trimesh(P, F, process=False)
m2.visual = TextureVisuals(uv=uv, material=PBRMaterial(baseColorTexture=texi, metallicFactor=0.0, roughnessFactor=0.85))
# 座標：yが上。正面は +z（glTFの正面向き）
sc = trimesh.Scene(m2)
glb = os.path.join(a.out, 'model.glb'); sc.export(glb)
info = dict(tris=int(len(F)), verts=int(len(P)), height=a.height, glb_bytes=os.path.getsize(glb))
json.dump(info, open(os.path.join(a.out, 'info.json'), 'w'), indent=1); print(info)
