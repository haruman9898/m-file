import numpy as np
from PIL import Image, ImageDraw
from geom import K, GY, CXF, CXB, CYR, CYL
def project(V, vi):
    x, y, z = V[:, 0], V[:, 1], V[:, 2]; row = GY - z / K
    col = {0: CXF + x / K, 2: CXB - x / K, 1: CYR - y / K, 3: CYL + y / K}[vi]
    return col, row
def depth(V, vi):  # 大きいほど手前(カメラ側)
    x, y = V[:, 0], V[:, 1]
    return {0: -y, 2: y, 1: -x, 3: x}[vi]
def sil(V, F, vi, box):
    """master px の box=(c0,r0,c1,r1) 内のシルエット(bool)"""
    c0, r0, c1, r1 = box; W = c1 - c0; H = r1 - r0
    im = Image.new('L', (W * 2, H * 2), 0); d = ImageDraw.Draw(im)
    col, row = project(V, vi)
    for f in F:
        d.polygon([((col[i] - c0) * 2, (row[i] - r0) * 2) for i in f], fill=255)
    return np.array(im.resize((W, H), Image.BOX)) > 100
def shade(V, F, M, vi, box, light=(0.3, -0.5, 0.8)):
    """フラット陰影プレビュー(材質色M: 面ごとRGB)。奥から手前のペインタ法"""
    c0, r0, c1, r1 = box; W = c1 - c0; H = r1 - r0
    im = Image.new('RGB', (W * 2, H * 2), (255, 255, 255)); d = ImageDraw.Draw(im)
    col, row = project(V, vi); dp = depth(V, vi)
    fd = dp[F].mean(1); order = np.argsort(fd)
    L = np.array(light) / np.linalg.norm(light)
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); n /= (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)
    cam = {0: (0, -1, 0), 2: (0, 1, 0), 1: (-1, 0, 0), 3: (1, 0, 0)}[vi]
    for fi in order:
        f = F[fi]
        if n[fi] @ np.array(cam) < -0.05: continue   # 背面
        b = 0.45 + 0.55 * max(0, n[fi] @ L); c = tuple(int(min(255, ch * b)) for ch in M[fi])
        d.polygon([((col[i] - c0) * 2, (row[i] - r0) * 2) for i in f], fill=c)
    return im.resize((W, H), Image.LANCZOS)
def iou(a, b):
    u = (a | b).sum(); return float((a & b).sum() / u) if u else 0.0
