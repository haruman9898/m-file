"""骨入りGLB(rig_soldier/enemy_rig 系: hips,spine,chest,neck,head,thigh/shin/foot L/R,uarm/farm L/R,(gun))に
Mixamoの任意クリップ(FBX Binary / Without Skin / In Place)を移植し、全アクションを1つのGLBに書き出す。
実行: bpyenv/bin/python retarget_clips.py -- <in.glb> <out.glb> name=clip.fbx [name=clip.fbx ...]
 方式: 胴・首・頭 = Mixamo骨の世界回転の変化量Δをそのまま適用 / 脚・腕 = 関節位置から骨の向きだけを合わせる(aim)
       腰の移動は脚長比で縮尺 / 銃(gun骨)は両手の中点に置き、右手→左手方向に銃口を向ける。
 既存の 'walk_rifle' アクション(歩行)はそのまま残す。"""
import bpy, sys, math
from mathutils import Matrix, Vector
A = sys.argv[sys.argv.index('--')+1:]
SRC, OUT = A[0], A[1]; CLIPS = [a.split('=', 1) for a in A[2:]]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
for o in list(bpy.data.objects):
    if o.type == 'MESH' and o.name.startswith('Icosphere'): bpy.data.objects.remove(o)
arm = [o for o in bpy.data.objects if o.type == 'ARMATURE'][0]
keep = {'walk_rifle'}
for a in list(bpy.data.actions):
    if a.name not in keep: bpy.data.actions.remove(a)
for a in bpy.data.actions: a.use_fake_user = True
bpy.context.view_layer.objects.active = arm
if 'gun' not in arm.data.bones:      # 銃用の骨が無いモデル(敵): 'rifle' メッシュの中心に gun 骨を足し、銃を100%スキンする
    rif = [o for o in bpy.data.objects if o.type == 'MESH' and o.name == 'rifle'][0]
    ws = [rif.matrix_world @ v.co for v in rif.data.vertices]
    ctr = sum(ws, Vector())/len(ws)
    bpy.ops.object.mode_set(mode='EDIT')
    gb = arm.data.edit_bones.new('gun'); gb.head = ctr; gb.tail = ctr+Vector((0, 0, 0.12)); gb.parent = arm.data.edit_bones['chest']
    bpy.ops.object.mode_set(mode='OBJECT')
    for g in list(rif.vertex_groups): rif.vertex_groups.remove(g)
    rif.vertex_groups.new(name='gun').add(list(range(len(rif.data.vertices))), 1.0, 'REPLACE')
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
pb = arm.pose.bones
for b in pb: b.rotation_mode = 'QUATERNION'
rest4 = {b.name: b.bone.matrix_local.copy() for b in pb}
HAS_GUN = 'gun' in pb
def blen(n): return pb[n].bone.length
L_LEG = blen('thighL')+blen('shinL')

MIX = lambda n: 'mixamorig:'+n
TORSO = {'hips': 'Hips', 'spine': 'Spine1', 'chest': 'Spine2', 'neck': 'Neck', 'head': 'Head'}
AIM = {}   # 骨名 -> (Mixamo 始点, 終点)
for sd, M in (('L', 'Left'), ('R', 'Right')):
    AIM['thigh'+sd] = (M+'UpLeg', M+'Leg'); AIM['shin'+sd] = (M+'Leg', M+'Foot'); AIM['foot'+sd] = (M+'Foot', M+'ToeBase')
    AIM['uarm'+sd] = (M+'Arm', M+'ForeArm'); AIM['farm'+sd] = (M+'ForeArm', M+'Hand')
ORDER = ['hips', 'spine', 'chest', 'neck', 'head', 'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR',
         'uarmL', 'farmL', 'uarmR', 'farmR'] + (['gun'] if HAS_GUN else [])

def load_fbx(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    m = [o for o in new if o.type == 'ARMATURE'][0]
    return m, new

def pose_of(name, Mdes3, parent4, loc_world=None):
    par = pb[name].parent
    base4 = rest4[name] if par is None else parent4 @ rest4[par.name].inverted() @ rest4[name]
    b3 = base4.to_3x3(); basis3 = b3.inverted() @ Mdes3
    loc = (b3.inverted() @ loc_world) if loc_world is not None else Vector((0, 0, 0))
    return base4 @ Matrix.Translation(loc) @ basis3.to_4x4(), basis3, loc, base4

def retarget(name, path):
    rev = path.endswith('@rev'); path = path[:-4] if rev else path
    m, new = load_fbx(path)
    sc = bpy.context.scene; fps = sc.render.fps
    act_src = m.animation_data.action; f0, f1 = [int(x) for x in act_src.frame_range]
    W = m.matrix_world; mp = m.pose.bones
    rest3 = {n: (W @ mp[MIX(n)].bone.matrix_local).to_quaternion().to_matrix() for n in TORSO.values()}
    mleg = ((W@mp[MIX('LeftUpLeg')].bone.head_local)-(W@mp[MIX('LeftLeg')].bone.head_local)).length + \
           ((W@mp[MIX('LeftLeg')].bone.head_local)-(W@mp[MIX('LeftFoot')].bone.head_local)).length
    kl = L_LEG/mleg
    rest_hips = W@mp[MIX('Hips')].bone.head_local
    sc.frame_set(f0); hips0 = (W @ mp[MIX('Hips')].head).copy()
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    N = f1-f0+1
    for i, f in enumerate(range(f0, f1+1)):
        sc.frame_set(f1-(f-f0) if rev else f)
        pos = lambda n: W @ mp[MIX(n)].head
        rot = lambda n: (W @ mp[MIX(n)].matrix).to_quaternion().to_matrix()
        hp = pos('Hips')
        d = Vector(((hp.x-hips0.x)*kl, (hp.y-hips0.y)*kl, (hp.z-rest_hips.z)*kl))
        P = {}; B3 = {}; LOC = {}
        # 腰・胴・首・頭
        for ours, mx in TORSO.items():
            delta = rot(mx) @ rest3[mx].inverted()
            Mdes = delta @ rest4[ours].to_3x3()
            par = pb[ours].parent
            P[ours], B3[ours], LOC[ours], _ = pose_of(ours, Mdes, P[par.name] if par else None, d if ours == 'hips' else None)
        # 脚・腕: 関節位置から向きだけ合わせる
        for bn in ('thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR', 'uarmL', 'farmL', 'uarmR', 'farmR'):
            a_, b_ = AIM[bn]; u = (pos(b_)-pos(a_)).normalized()
            r0 = rest4[bn].to_3x3() @ Vector((0, 1, 0))
            Mdes = r0.rotation_difference(u).to_matrix() @ rest4[bn].to_3x3()
            par = pb[bn].parent
            P[bn], B3[bn], LOC[bn], _ = pose_of(bn, Mdes, P[par.name])
        # 銃: 両手の中点に置き、右手→左手の向きに銃口(-Y)を向ける
        if HAS_GUN:
            hR = P['farmR'] @ Vector((0, blen('farmR'), 0)); hL = P['farmL'] @ Vector((0, blen('farmL'), 0))
            fvec = hL-hR
            chest_up = P['chest'].to_3x3() @ Vector((0, 0, 1)); chest_fwd = P['chest'].to_3x3() @ Vector((0, -1, 0))
            if fvec.length < 0.12: fvec = chest_fwd
            x1 = fvec.normalized(); z1 = chest_up-x1*chest_up.dot(x1)
            if z1.length < 1e-4: z1 = Vector((0, 0, 1))
            z1.normalize(); y1 = z1.cross(x1)
            x0 = Vector((0, -1, 0)); z0 = Vector((0, 0, 1)); y0 = z0.cross(x0)
            M1 = Matrix((x1, y1, z1)).transposed(); M0 = Matrix((x0, y0, z0)).transposed()
            Rot = M1 @ M0.inverted()
            Mdes = Rot @ rest4['gun'].to_3x3()
            base4 = P['chest'] @ rest4['chest'].inverted() @ rest4['gun']
            target = (hR+hL)*0.5
            P['gun'], B3['gun'], LOC['gun'], _ = pose_of('gun', Mdes, P['chest'], target-base4.translation)
        fr = i+1
        for n in ORDER:
            b = pb[n]; q = B3[n].to_quaternion()
            if q.dot(b.rotation_quaternion) < 0: q.negate()
            b.rotation_quaternion = q; b.keyframe_insert('rotation_quaternion', frame=fr)
        pb['hips'].location = LOC['hips']; pb['hips'].keyframe_insert('location', frame=fr)
        if HAS_GUN: pb['gun'].location = LOC['gun']; pb['gun'].keyframe_insert('location', frame=fr)
    for o in new: bpy.data.objects.remove(o)
    bpy.data.actions.remove(act_src)
    print('clip', name, 'frames', N, 'fps', fps, 'kl %.3f' % kl)
    return N, fps

info = {}
for n, p in CLIPS: info[n] = retarget(n, p)
for k, (N, fps) in info.items(): arm['clip_'+k] = f'{N}f@{int(fps)}'
arm.animation_data.action = None
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_animations=True, export_animation_mode='ACTIONS', export_yup=True)
bpy.ops.wm.save_as_mainfile(filepath=OUT.rsplit('.', 1)[0]+'.blend')
print('done', OUT)
