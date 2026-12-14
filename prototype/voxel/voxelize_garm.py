"""ガルムのTRELLIS部品(GLB)を、ゲーム用のボクセル体積(表面シェル)へ変換する。
出力: game/models/voxel-<part>.js (default export = base64(zlib(albedoRGBA + normalAO RGBA)))、メタ情報は META に書く。
アルベドのA=255 通常 / 250 発光(エミッシブ)。NAO: RGB=法線*0.5+0.5, A=AO。
実行: python3 voxelize_garm.py <vox_size> """
import json, struct, sys, zlib, base64, io, os
import numpy as np
from PIL import Image
VOX = float(sys.argv[1]) if len(sys.argv) > 1 else 0.32
PAL = int(sys.argv[2]) if len(sys.argv) > 2 else 0      # >0: 色をK色のパレットに量子化（フラットなボクセルアート調）
SUF = sys.argv[3] if len(sys.argv) > 3 else ''
ROOT = os.path.join(os.path.dirname(__file__), '..', '..', 'game', 'models')
# ゲームでのメッシュ倍率（main.js の SKIN メッシュ scale）→ 軸ごとの実寸
SCALES = {'torso': (30 / 0.478, 13 / 0.288, 46), 'turret': (18, 18, 18), 'core': (15.4, 15.4, 15.4), 'upper-leg': (35, 35, 35), 'lower-leg': (38, 38, 38)}
def load_glb(path):
    b = open(path, 'rb').read(); L = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + L]); off = 20 + L + 8; bin_ = b[off:]
    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]; ct = {5126: np.float32, 5123: np.uint16, 5125: np.uint32}[a['componentType']]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[a['type']]; o = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        st = bv.get('byteStride')
        if st:
            sz = np.dtype(ct).itemsize * n; base = np.frombuffer(bin_, dtype=np.uint8, count=a['count'] * st, offset=bv.get('byteOffset', 0)).reshape(a['count'], st)
            return np.ascontiguousarray(base[:, a.get('byteOffset', 0):a.get('byteOffset', 0) + sz]).view(ct).reshape(-1, n)
        return np.frombuffer(bin_, dtype=ct, count=a['count'] * n, offset=o).reshape(-1, n) if n > 1 else np.frombuffer(bin_, dtype=ct, count=a['count'], offset=o)
    p = j['meshes'][0]['primitives'][0]
    pos = acc(p['attributes']['POSITION']).astype(np.float64); uv = acc(p['attributes']['TEXCOORD_0']).astype(np.float64); idx = acc(p['indices']).astype(np.int64).reshape(-1, 3)
    def img(ti):
        im = j['images'][j['textures'][ti]['source']]; bv = j['bufferViews'][im['bufferView']]; o = bv.get('byteOffset', 0)
        return np.asarray(Image.open(io.BytesIO(bin_[o:o + bv['byteLength']])).convert('RGB'))
    mat = j['materials'][p['material']]
    col = img(mat['pbrMetallicRoughness']['baseColorTexture']['index']); emi = img(mat['emissiveTexture']['index']) if 'emissiveTexture' in mat else None
    return pos, uv, idx, col, emi
def sample(tex, uv):   # glTF: v は上から。バイリニア補間でJPEGのざらつきを抑える
    h, w = tex.shape[:2]; fx = np.clip((uv[:, 0] % 1.0) * w - 0.5, 0, w - 1.001); fy = np.clip((uv[:, 1] % 1.0) * h - 0.5, 0, h - 1.001)
    x0 = fx.astype(int); y0 = fy.astype(int); tx = (fx - x0)[:, None]; ty = (fy - y0)[:, None]; t = tex.astype(np.float64)
    return (t[y0, x0] * (1 - tx) + t[y0, x0 + 1] * tx) * (1 - ty) + (t[y0 + 1, x0] * (1 - tx) + t[y0 + 1, x0 + 1] * tx) * ty
def blur(a, r):
    for ax in range(3):
        c = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(3)]), axis=ax)
        n = a.shape[ax]; hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=ax); lo = np.take(c, np.arange(0, n), axis=ax); a = (hi - lo) / (2 * r + 1)
    return a
def voxelize(name):
    pos, uv, idx, col, emi = load_glb(os.path.join(ROOT, f'garm-{name}.glb'))
    lo = pos.min(0); hi = pos.max(0); sc = np.array(SCALES[name]); pad = 1.0
    ext = (hi - lo) * sc; dims = np.ceil(ext / VOX).astype(int) + 2 * int(pad)
    cell = (hi - lo) / np.maximum(dims - 2 * int(pad), 1)             # GLB単位での1ボクセル
    bmin = lo - cell * int(pad); bmax = hi + cell * int(pad)
    g = (pos - bmin) / cell                                            # ボクセル座標
    N = dims; acc_c = np.zeros((*N[::-1], 4)); cnt = np.zeros(N[::-1])  # [z,y,x]
    a, b, c = g[idx[:, 0]], g[idx[:, 1]], g[idx[:, 2]]; ua, ub, uc = uv[idx[:, 0]], uv[idx[:, 1]], uv[idx[:, 2]]
    el = np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1), np.linalg.norm(a - c, axis=1)])
    nsub = np.maximum(1, np.ceil(el / 0.45)).astype(int)
    for n in np.unique(nsub):
        sel = np.where(nsub == n)[0]; ij = np.array([(i, k) for i in range(n + 1) for k in range(n + 1 - i)], dtype=np.float64) / n
        w1 = ij[:, 0][None, :, None]; w2 = ij[:, 1][None, :, None]; w0 = 1 - w1 - w2
        P = w0 * a[sel][:, None, :] + w1 * b[sel][:, None, :] + w2 * c[sel][:, None, :]; U = w0 * ua[sel][:, None, :] + w1 * ub[sel][:, None, :] + w2 * uc[sel][:, None, :]
        P = P.reshape(-1, 3); U = U.reshape(-1, 2); C = sample(col, U); E = sample(emi, U).max(1) if emi is not None else np.zeros(len(P))
        v = np.floor(P).astype(int); ok = ((v >= 0) & (v < N)).all(1); v, C, E = v[ok], C[ok], E[ok]
        lin = (v[:, 2] * N[1] + v[:, 1]) * N[0] + v[:, 0]; tot = N[0] * N[1] * N[2]
        for ch in range(3): acc_c[..., ch] += np.bincount(lin, weights=C[:, ch], minlength=tot).reshape(N[::-1])
        acc_c[..., 3] += np.bincount(lin, weights=(E > 120).astype(float), minlength=tot).reshape(N[::-1]); cnt += np.bincount(lin, minlength=tot).reshape(N[::-1])
    occ = cnt > 0; rgb = np.where(occ[..., None], acc_c[..., :3] / np.maximum(cnt, 1)[..., None], 0); em = np.where(occ, acc_c[..., 3] / np.maximum(cnt, 1) > 0.5, False)
    # 6近傍で1回膨らませてシェルを厚く（2ボクセル以上、6連結）
    occ2 = occ.copy(); rgb2 = rgb.copy(); em2 = em.copy()
    for ax in range(3):
        for s in (-1, 1):
            sh = np.roll(occ, s, ax); shc = np.roll(rgb, s, ax); she = np.roll(em, s, ax); new = sh & ~occ2
            rgb2[new] = shc[new]; em2[new] = she[new]; occ2 |= new
    occ, rgb, em = occ2, rgb2, em2
    if PAL:   # k-means でパレット化。彩度を持ち上げ、明度は段階化してフラットに
        pts = rgb[occ]; rng = np.random.default_rng(1); cen = pts[rng.choice(len(pts), PAL, replace=False)]
        for _ in range(12):
            d = ((pts[:, None, :] - cen[None]) ** 2).sum(-1); lab = d.argmin(1)
            for k in range(PAL):
                m = lab == k
                if m.any(): cen[k] = pts[m].mean(0)
        l = cen.mean(1, keepdims=True); cen = np.clip(l + (cen - l) * 1.35, 0, 255); rgb = rgb.copy(); rgb[occ] = cen[lab]
    # 法線とAO（占有の平滑勾配）
    bl = blur(occ.astype(np.float64), 2); gz, gy, gx = np.gradient(bl); nrm = -np.stack([gx, gy, gz], -1); ln = np.linalg.norm(nrm, axis=-1, keepdims=True); nrm = np.where(ln > 1e-6, nrm / np.maximum(ln, 1e-6), 0)
    ao = 1 - np.clip((blur(occ.astype(np.float64), 3) - 0.30) * 1.5, 0, 0.65)
    alb = np.zeros((*N[::-1], 4), np.uint8); alb[..., :3] = np.clip(rgb, 0, 255); alb[..., 3] = np.where(occ, np.where(em, 250, 255), 0)
    nao = np.zeros((*N[::-1], 4), np.uint8); nao[..., :3] = np.clip((nrm * 0.5 + 0.5) * 255, 0, 255); nao[..., 3] = np.clip(ao * 255, 0, 255)
    raw = alb.tobytes() + nao.tobytes(); z = base64.b64encode(zlib.compress(raw, 9)).decode()
    meta = dict(name=name, dims=[int(x) for x in N], bmin=[float(x) for x in bmin], bmax=[float(x) for x in bmax], voxels=int(occ.sum()))
    open(os.path.join(ROOT, f'voxel-{name}{SUF}.js'), 'w').write('export const META=' + json.dumps(meta) + ';\nexport default "' + z + '";\n')
    print(name,flush=True) if False else print(name, 'dims', N, 'voxels', int(occ.sum()), 'bytes(js)', len(z))
for n in SCALES: voxelize(n)
