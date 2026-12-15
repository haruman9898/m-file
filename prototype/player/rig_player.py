"""stageA.blend（パーツ分解済み）に Mixamo 命名の骨を入れ、各パーツを骨1本に100%ウェイトで結び、機関銃を持たせ、GLBを書き出す。
実行: bpyenv/bin/python rig_player.py -- <stageA.blend> <machine-gun.glb> <出力dir>
座標: 全高2.0、足元z=0、正面=-Y（glTFでは+Z）。キャラクターの左=+X（Mixamoの Left* は +X）。
骨は全て「鉛直（先端が真上）」に作る → glTF上で全ボーンの rest 回転が単位（Mixamoと同じ：軸がワールド揃い）。"""
import bpy, sys, os, math, json
import numpy as np
from mathutils import Vector, Matrix, Euler
A = sys.argv[sys.argv.index('--') + 1:]; STAGE, GUN, OUT = A[0], A[1], A[2]; os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=STAGE); sc = bpy.context.scene
SC = 2.0
def N(p): return Vector((p[0] * SC, p[1] * SC, p[2] * SC + 1.0))
J = dict(hips=(0, 0, .04), spine=(0, 0, .105), spine1=(0, 0, .18), spine2=(0, 0, .26), neck=(0, -.005, .35), head=(0, -.005, .385),
         shoulder=(.15, .01, .285), elbow=(.178, .014, .175), wrist=(.216, -.028, .05), hip=(.085, 0, 0), knee=(.085, -.017, -.218), ankle=(.085, -.011, -.408), toe=(.085, -.09, -.47), clav=(.045, .0, .315))
import os
ARMS = float(os.environ.get('ARMS', 1.0))
for _k in ('elbow', 'wrist'):
    _sh = J['shoulder']; J[_k] = tuple(_sh[i] + ARMS * (J[_k][i] - _sh[i]) for i in range(3))
PFX = 'mixamorig:'
def X(p, s): return (p[0] * s, p[1], p[2])
# ---------- 骨 ----------
arm = bpy.data.armatures.new('Armature'); ao = bpy.data.objects.new('Armature', arm); sc.collection.objects.link(ao)
bpy.context.view_layer.objects.active = ao; ao.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
BONES = [('Hips', None, J['hips'], .12), ('Spine', 'Hips', J['spine'], .07), ('Spine1', 'Spine', J['spine1'], .07), ('Spine2', 'Spine1', J['spine2'], .08), ('Neck', 'Spine2', J['neck'], .04), ('Head', 'Neck', J['head'], .1)]
for sg, s in (('Left', 1), ('Right', -1)):
    BONES += [(sg + 'Shoulder', 'Spine2', X(J['clav'], s), .04), (sg + 'Arm', sg + 'Shoulder', X(J['shoulder'], s), .1), (sg + 'ForeArm', sg + 'Arm', X(J['elbow'], s), .1), (sg + 'Hand', sg + 'ForeArm', X(J['wrist'], s), .08),
              (sg + 'UpLeg', 'Hips', X(J['hip'], s), .2), (sg + 'Leg', sg + 'UpLeg', X(J['knee'], s), .2), (sg + 'Foot', sg + 'Leg', X(J['ankle'], s), .06), (sg + 'ToeBase', sg + 'Foot', X(J['toe'], s), .05)]
for nm, par, p, ln in BONES:
    b = arm.edit_bones.new(PFX + nm); h = N(p); b.head = h; b.tail = h + Vector((0, 0, ln)); b.roll = 0
    if par: b.parent = arm.edit_bones[PFX + par]; b.use_connect = False
bpy.ops.object.mode_set(mode='OBJECT')
# ---------- パーツ → 骨（100%ウェイト） ----------
MAP = {'head': 'Head', 'torso': 'Spine2', 'backpack': 'Spine2', 'pelvis': 'Hips'}
for sg, sn in (('L', 'Left'), ('R', 'Right')):
    MAP.update({f'upperarm_{sg}': sn + 'Arm', f'forearm_{sg}': sn + 'ForeArm', f'hand_{sg}': sn + 'Hand', f'thigh_{sg}': sn + 'UpLeg', f'shin_{sg}': sn + 'Leg', f'foot_{sg}': sn + 'Foot'})
rep = {}
for o in [o for o in bpy.data.objects if o.type == 'MESH']:
    base = o['parent_part'] if 'parent_part' in o.keys() else o.name
    bn = PFX + MAP[base]; vg = o.vertex_groups.new(name=bn); vg.add([v.index for v in o.data.vertices], 1.0, 'REPLACE')
    md = o.modifiers.new('Armature', 'ARMATURE'); md.object = ao; o.parent = ao; o.matrix_parent_inverse = ao.matrix_world.inverted()
    rep[o.name] = bn
json.dump(rep, open(os.path.join(OUT, 'part_to_bone.json'), 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'stageB_rigged.blend'))
print('RIGGED', len(rep), 'objects;', len(BONES), 'bones')
