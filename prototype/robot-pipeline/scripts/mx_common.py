"""Mixamo の姿勢を機体の骨の回転(世界基準、Blender 座標)へ移す。mx_hold.py と motion.py で共用"""
from common import bl
from mathutils import Quaternion as Q

def retarget(arm,S):
    J=S['joints'];W=arm.matrix_world.copy()
    def pb(n): return arm.pose.bones['mixamorig:'+n]
    def rb(n): return arm.data.bones['mixamorig:'+n]
    def D(n): return (W@pb(n).matrix).to_quaternion()@(W@rb(n).matrix_local).to_quaternion().inverted()
    def rdir(n,m): return (W@rb(m).head_local-W@rb(n).head_local).normalized()
    ours=lambda j,k:(bl(J[k])-bl(J[j])).normalized()
    # 機体の骨: (回転を写すMixamoの骨, 静止姿勢の向きを合わせる (機体の子, Mixamoの子) )
    MAP={'hips':('Hips',None),'spine':('Spine2',None),'neck':('Neck',None),'head':('Head',None)}
    for s,N in (('L','Left'),('R','Right')):
        MAP.update({f'shoulder_{s}':(N+'Arm',(f'elbow_{s}',N+'ForeArm')),f'elbow_{s}':(N+'ForeArm',(f'wrist_{s}',N+'Hand')),
          f'wrist_{s}':(N+'Hand',(f'weapon_{s}',N+'HandMiddle1')),f'hip_{s}':(N+'UpLeg',(f'knee_{s}',N+'Leg')),
          f'knee_{s}':(N+'Leg',(f'ankle_{s}',N+'Foot')),f'ankle_{s}':(N+'Foot',None)})
    R={}
    for b,(mx,c) in MAP.items():
        C=ours(b,c[0]).rotation_difference(rdir(mx,c[1])) if c else Q()
        R[b]=D(mx)@C
    for n,p in S['bones'].items():
        if n not in R: R[n]=R[p].copy() if p else Q()
    return R
