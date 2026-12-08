"""Mixamo FBX(Rifle Walk 等, Without Skin/In Place)から 腰・背骨・頭の回転、腰の移動、両足首の軌道と足の向きを
サンプルする。ここでは"読むだけ"。リグへの適用は walk_cycle.apply(cfg['mocap']=load(...)) 側。
Mixamo の骨は T ポーズ基準なので、各骨の「世界回転の変化量 Δ = R_pose·R_rest⁻¹」を取り、
こちらの骨には Δ·R_rest(こちら) として渡す（向きの規約が同じ: 前=-Y, 上=+Z, 左=+X）。
脚の長さが違うので、足首の軌道と腰の移動は脚長比 kl で拡大縮小する（接地固定は比例なので保たれる）。"""
import bpy
from mathutils import Matrix, Vector
MAP = {'hips': 'Hips', 'spine': 'Spine1', 'chest': 'Spine2', 'neck': 'Neck', 'head': 'Head'}
def load(path, frame_range=None):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    arm = [o for o in new if o.type == 'ARMATURE'][0]
    sc = bpy.context.scene; fps = sc.render.fps
    act = arm.animation_data.action; f0, f1 = [int(x) for x in act.frame_range]
    if frame_range: f0, f1 = frame_range
    W = arm.matrix_world; pb = arm.pose.bones
    def rest3(n): return (W @ pb['mixamorig:'+n].bone.matrix_local).to_quaternion().to_matrix()
    def pose3(n): return (W @ pb['mixamorig:'+n].matrix).to_quaternion().to_matrix()
    def headpos(n): return W @ pb['mixamorig:'+n].matrix.translation
    rest = {n: rest3(n) for n in list(MAP.values())+['LeftFoot', 'RightFoot']}
    rpos = {n: W @ pb['mixamorig:'+n].bone.head_local for n in ('Hips', 'LeftFoot', 'RightFoot', 'LeftUpLeg', 'LeftLeg')}
    leg = (rpos['LeftUpLeg']-W@pb['mixamorig:LeftFoot'].bone.head_local).length
    arml = (W@pb['mixamorig:RightArm'].bone.head_local-W@pb['mixamorig:RightHand'].bone.head_local).length
    frames = []
    for f in range(f0, f1+1):
        sc.frame_set(f); fr = {}
        for ours, mx in MAP.items(): fr[ours] = pose3(mx) @ rest[mx].inverted()
        fr['hips_pos'] = headpos('Hips')-rpos['Hips']
        for sd, mx in (('L', 'LeftFoot'), ('R', 'RightFoot')):
            fr['ank'+sd] = headpos(mx)-rpos[mx]            # 立ち姿からの足首の変位(世界,m)
            fr['foot'+sd] = pose3(mx) @ rest[mx].inverted()
            # 足裏の最低高さ(地面からの隙間)。踵は足首から(後ろ4cm,下8.7cm)と見なす。接地=0、遊脚=浮き量
            sdn = mx[:-4]
            heel = headpos(mx)+fr['foot'+sd]@Vector((0, 0.04, -0.0873))
            fr['clr'+sd] = max(0.0, min(heel.z, headpos(sdn+'ToeBase').z, headpos(sdn+'Toe_End').z))
        # 手の位置: 胸(Spine2)に対する位置を、胸の回転変化を打ち消した(=立ち姿基準の)座標で取る
        s2 = fr['chest']; s2h = headpos('Spine2')
        fr['hR'] = s2.inverted() @ (headpos('RightHand')-s2h); fr['hL'] = s2.inverted() @ (headpos('LeftHand')-s2h)
        frames.append(fr)
    for o in new: bpy.data.objects.remove(o)
    bpy.data.actions.remove(act)          # 取り込んだ元のアクションがGLBに紛れ込まないよう消す（書き出しで先頭の無関係なアニメになっていた）
    return dict(frames=frames, fps=fps, leg=leg, arm=arml, name=path)
