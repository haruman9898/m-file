"""リグ版ロボット(out18/player-robot-rigged.glb のコピー)に銃を持たせる構え探索。numpy のFK+LBS、指は接触まで閉じる。
読み取り専用: rig/ のコピーのみ使う。bpyenv/bin/python から import する。"""
import bpy, os, sys, math, json, numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
B3 = np.array(((1, 0, 0), (0, 0, -1), (0, 1, 0)), float)
def Rx(a): c, s = math.cos(a), math.sin(a); return np.array(((1, 0, 0), (0, c, -s), (0, s, c)))
def Ry(a): c, s = math.cos(a), math.sin(a); return np.array(((c, 0, s), (0, 1, 0), (-s, 0, c)))
def Rz(a): c, s = math.cos(a), math.sin(a); return np.array(((c, -s, 0), (s, c, 0), (0, 0, 1)))
def Raxis(ax, a):
    ax = np.asarray(ax, float); ax = ax / np.linalg.norm(ax); K = np.array(((0, -ax[2], ax[1]), (ax[2], 0, -ax[0]), (-ax[1], ax[0], 0))); return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K
def rot_between(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b); v = np.cross(a, b); c = float(a @ b)
    if c < -0.999999: 
        p = np.cross(a, (1, 0, 0) if abs(a[0]) < .9 else (0, 1, 0)); return Raxis(p, math.pi)
    K = np.array(((0, -v[2], v[1]), (v[2], 0, -v[0]), (-v[1], v[0], 0))); return np.eye(3) + K + K @ K / (1 + c)
P = 'mixamorig:'
KEEP = ('torso', 'head', 'backpack', 'hand_L', 'hand_R', 'forearm_L', 'forearm_R', 'upperarm_L', 'upperarm_R', 'pelvis')
class Rig:
    def __init__(self, glb, prune=True):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb)
        self.ao = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]; ao = self.ao
        self.names = [b.name[len(P):] for b in ao.data.bones]; self.idx = {n: i for i, n in enumerate(self.names)}
        self.par = [self.idx[b.parent.name[len(P):]] if b.parent else -1 for b in ao.data.bones]
        self.head = np.array([tuple(b.head_local) for b in ao.data.bones], float)
        self.mesh = {}
        for o in list(bpy.data.objects):
            if prune and o.type == 'MESH' and o.name not in KEEP: bpy.data.objects.remove(o, do_unlink=True)
        for o in list(bpy.data.objects):
            if o.type != 'MESH' or o.name not in KEEP: continue
            n = len(o.data.vertices); co = np.empty(n * 3); o.data.vertices.foreach_get('co', co); co = co.reshape(-1, 3); M = np.array(o.matrix_world); co = co @ M[:3, :3].T + M[:3, 3]
            W = np.zeros((n, len(self.names))); gn = {vg.index: vg.name[len(P):] for vg in o.vertex_groups if vg.name.startswith(P)}
            for v in o.data.vertices:
                for g in v.groups:
                    if g.group in gn and gn[g.group] in self.idx: W[v.index, self.idx[gn[g.group]]] = g.weight
            s = W.sum(1, keepdims=True); s[s == 0] = 1; W = W / s
            tris = np.array([t.vertices[:] for t in (o.data.calc_loop_triangles() or o.data.loop_triangles)]) if False else None
            o.data.calc_loop_triangles(); tris = np.array([t.vertices[:] for t in o.data.loop_triangles])
            self.mesh[o.name] = dict(co=co, W=W, tris=tris, obj=o)
    def fk(self, rots, loc=(0, 0, 0)):
        nb = len(self.names); R = np.zeros((nb, 3, 3)); pos = np.zeros((nb, 3))
        for i in range(nb):
            p = self.par[i]; n = self.names[i]
            if p < 0: R[i] = rots.get(n, np.eye(3)); pos[i] = self.head[i] + np.asarray(loc)
            else: R[i] = rots.get(n, R[p]); pos[i] = pos[p] + R[p] @ (self.head[i] - self.head[p])
        return R, pos
    def skin(self, name, R, pos, idx=None):
        m = self.mesh[name]; co = m['co']; W = m['W']
        if idx is not None: co = co[idx]; W = W[idx]
        T = pos - np.einsum('bij,bj->bi', R, self.head)
        RW = np.einsum('vb,bij->vij', W, R); return np.einsum('vij,vj->vi', RW, co) + W @ T
def conj_local(Rrel): return B3.T @ Rrel @ B3
def apply_to_blender(rig, rots, loc=(0, 0, 0)):
    ao = rig.ao
    for pb in ao.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    R, pos = rig.fk(rots, loc)
    for i, n in enumerate(rig.names):
        p = rig.par[i]; Rp = R[p] if p >= 0 else np.eye(3)
        if n in rots: ao.pose.bones[P + n].rotation_quaternion = Matrix(conj_local(Rp.T @ rots[n]).tolist()).to_quaternion()
    ao.pose.bones[P + 'Hips'].location = (loc[0], -loc[2], loc[1]) if False else (0, 0, 0)
    bpy.context.view_layer.update()
