"""
walk_cycle.py  --  計算で作る「歩き」(足の接地固定・腰/肩の逆回転・上下動つき)。再利用用の共通モジュール。

前提となるリグ（rig_rifle.py / rig_militia.py と同じ命名・向き）
  ・骨: hips, spine, chest, neck, head, thighL/R, shinL/R, footL/R, uarmL/R, farmL/R
  ・向き: 前 = -Y、上 = +Z、キャラの左 = +X。足元が z=0
  ・腕は呼び出し側で farm に IK(chain 2)を付け、握り位置の Empty を grips に渡す（胸の動きに追従させる）
使い方（ポーズモードで呼ぶ）:
  import walk_cycle; walk_cycle.apply(arm, grips=[G_R,G_L,P_R,P_L], cfg={...})
  → アクション 'walk' を作る。N+1 フレーム(最終=最初)、ループ可。
中身は全て FK で解析的に計算（IK拘束を使わないので結果が決定的）：足は世界座標で接地固定した目標点を
2ボーンIKの式で解き、足首の向きは踵→足裏→つま先の転がり(heel/ball ピボットが地面に固定)で決める。
"""
import bpy, math
from mathutils import Vector, Matrix

DEF = dict(
    N=24, fps=24,
    D=0.78,          # 1周期で体が進む距離[m] (=歩幅×2)。速度 = D*fps/N
    duty=0.60,       # 1周期のうち接地している割合
    heel_u=0.10, toe_u=0.45,   # 接地の何割までが踵ピボット／足裏全体／つま先ピボット
    heel_deg=12, toe_deg=30, # 接地時のつま先上げ／蹴り出しのつま先下げ
    y0=-0.215,       # 接地直後の足首の前後位置(腰基準, 前=-)
    foot_x=0.115, lift=0.075, bob=0.024, sway=0.022,
    hip_yaw=5.0, chest_yaw=6.5, hip_roll=2.5, lean=3.0, head_stab=0.8,
    chest_pitch2=1.2, zmin_phase=0.03,
)
def R(ax, a): return Matrix.Rotation(a, 3, ax)
def smooth(x): x = max(0.0, min(1.0, x)); return x*x*(3-2*x)

def apply(arm, grips=(), cfg=None, action_name='walk'):
    c = dict(DEF); c.update(cfg or {})
    mc = c.get('mocap')                       # mixamo_walk.load() の結果。あれば 腰/背骨/頭/足首/足の向き を実測から取る
    if mc:
        c['fps'] = mc['fps']; c['N'] = N_mc = len(mc['frames'])-1     # 最終フレームは最初と同じ(ループ)なので捨てる
    N = c['N']
    sc = bpy.context.scene; sc.render.fps = int(c['fps']); sc.frame_start = 1; sc.frame_end = N+1
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='POSE')
    pb = arm.pose.bones
    for b in pb: b.rotation_mode = 'XYZ'
    rest4 = {b.name: b.bone.matrix_local.copy() for b in pb}
    hip0 = rest4['hips'].translation.z; k = hip0/0.72            # 体格スケール(1.8m級=1)
    l1 = (pb['thighL'].bone.tail_local-pb['thighL'].bone.head_local).length
    l2 = (pb['shinL'].bone.tail_local-pb['shinL'].bone.head_local).length
    ank0 = pb['shinL'].bone.tail_local.z                              # 立ち姿の足首高さ
    heelb, ballf = 0.06*k, 0.13*k                                     # 足首→踵 / 足首→つま先の付け根
    D = c['D']*k; Y0 = c['y0']*k; fx = c['foot_x']*k
    # --- 足首の軌道（腰基準。接地中は 地面に固定された踵/足裏/つま先が一定速度 D で後ろへ流れる）---
    def ankle(u):   # u: 0..1 の周期位相。戻り値 (y, z, pitch[rad, +が爪先下げ])
        duty, hu, tu = c['duty'], c['heel_u'], c['toe_u']
        th_h, th_t = math.radians(c['heel_deg']), math.radians(c['toe_deg'])
        def stance(u):
            flat_y = Y0 + D*u + 0.0
            if u < hu:                      # 踵ピボット: 踵が地面に固定、つま先が下りてくる
                s = 1-u/hu; th = -th_h*s*s
                Hy = Y0 + D*hu + heelb + D*(u-hu)
                wy, wz = -heelb, ank0
                return Hy + wy*math.cos(th) - wz*math.sin(th), wy*math.sin(th) + wz*math.cos(th), th
            if u < tu:                      # 足裏全体
                return flat_y, ank0, 0.0
            s = (u-tu)/(duty-tu); th = th_t*s*s   # つま先ピボット: 足裏の付け根が固定、踵が上がる
            By = Y0 + D*tu - ballf + D*(u-tu) + (0.0)
            vy, vz = ballf, ank0
            return By + vy*math.cos(th) - vz*math.sin(th), vy*math.sin(th) + vz*math.cos(th), th
        if u < duty: return stance(u)
        # 遊脚: 接地終了点 → 次の接地開始点を、持ち上げながら移動
        y1, z1, p1 = stance(duty-1e-6); y2, z2, p2 = stance(0.0)
        y2 += 0.0; t = (u-duty)/(1-duty)
        sy = smooth(t); sy = 0.5*sy + 0.5*t if t < 0.5 else sy   # 出だしは軽く振り出す
        lift = c['lift']*k*math.sin(math.pi*t)**0.8
        # 足首が一番上がる位相を前半寄りに（つま先を引きずらない）
        return y1+(y2-y1)*sy, z1+(z2-z1)*smooth(t)+lift, p1+(p2-p1)*smooth(min(1, t*1.25))
    # 周期合わせ: 次周期の接地開始と y2 が一致するよう stance(0) は u=0 の値。接地中の y は連続（D*u の流れ）
    ##  FK 計算の補助 ---------------------------------------------------------
    def pose_of(name, Mdes3, parent4, loc_world=None):
        par = pb[name].parent
        base4 = rest4[name] if par is None else parent4 @ rest4[par.name].inverted() @ rest4[name]
        b3 = base4.to_3x3(); basis3 = b3.inverted() @ Mdes3
        loc = (b3.inverted() @ loc_world) if loc_world is not None else Vector((0, 0, 0))
        P = base4 @ Matrix.Translation(loc) @ basis3.to_4x4()
        return P, basis3, loc
    def drot(yaw=0, pitch=0, roll=0): return R('Z', yaw) @ R('X', pitch) @ R('Y', roll)
    rad = math.radians; kfs = []
    plant = {'L': [], 'R': []}; CLAMPS = []
    if mc:
        kl = (l1+l2)/mc['leg']                # 脚長比（足首・腰の変位に掛ける）
        def yaw_of(M): return math.atan2(M[1][0], M[0][0])
        mean_yaw = {n: sum(yaw_of(mc['frames'][i][n]) for i in range(N))/N for n in ('hips', 'spine', 'chest', 'neck', 'head')} if c.get('mocap_demean', True) else {n: 0 for n in ('hips', 'spine', 'chest', 'neck', 'head')}
        ka = ((pb['uarmL'].bone.length+pb['farmL'].bone.length)/mc['arm'])     # 腕の長さ比
        fz = mc['frames'][:N]
        hmid = [(f_['hR']+f_['hL'])*0.5 for f_ in fz]; mid_mean = sum(hmid, Vector())/N
        dirs = [(f_['hL']-f_['hR']).normalized() for f_ in fz]; dir_mean = sum(dirs, Vector()).normalized()
        rest_ank = {sd: pb['shin'+sd].bone.tail_local.copy() for sd in 'LR'}
    act_made = False
    for f in range(N+1):
        t = (f % N)/N; ph = 2*math.pi*t
        zphase = t - c['zmin_phase']
        bobz = -(c['bob']*k/2)*math.cos(4*math.pi*zphase)                   # 接地付近で最低・通過で最高
        zc = 0.0
        # 腰: 沈み込みの基準 = 接地時に脚が届く高さ。 立ちの高さから少し下げる
        zbase = -(c['bob']*k*0.5 + 0.018*k)
        mid = ph - 2*math.pi*0.30                                         # 片脚の立脚中央
        hx = c['sway']*k*math.cos(mid)                                      # 立っている脚側へ体重移動
        d = Vector((hx, 0.0, zbase+bobz))
        yaw_h = -rad(c['hip_yaw'])*math.cos(ph); roll_h = -rad(c['hip_roll'])*math.cos(mid)
        D_h = drot(yaw_h, rad(c['lean']), roll_h)
        yaw_c = rad(c['chest_yaw'])*math.cos(ph)
        D_c = drot(yaw_c, rad(c['lean']+3.0)+rad(c['chest_pitch2'])*math.cos(4*math.pi*(t-0.08)), -roll_h*0.8)
        D_s = drot((yaw_h+yaw_c)/2 if False else (yaw_h*0.2+yaw_c*0.5), rad(c['lean']+1.5), -roll_h*0.4)
        D_n = drot(yaw_c*0.7, rad(c['lean']+3.0), -roll_h*0.6)
        D_hd = drot(yaw_c*(1-c['head_stab']), rad(-1.0), -roll_h*0.3)
        if mc:
            fr = mc['frames'][f % N]
            d = Vector(fr['hips_pos'])*kl
            def dem(n): return R('Z', -mean_yaw[n]) @ fr[n]
            D_h, D_s, D_c, D_n, D_hd = dem('hips'), dem('spine'), dem('chest'), dem('neck'), dem('head')
        P = {}; B3 = {}; L = {}
        if mc:   # 銃(= gun 骨)は 両手の動きに合わせて 胸に対して動かす
            q = dir_mean.rotation_difference(dirs[f % N]); Dgun = D_c @ q.to_matrix()
            gloc = D_c @ ((hmid[f % N]-mid_mean)*ka*c.get('arm_gain', 1.0))
        else:
            Dgun = D_c; gloc = None
        def fk(name, D3, par4=None, loc=None):
            Mdes = D3 @ rest4[name].to_3x3()
            P[name], B3[name], L[name] = pose_of(name, Mdes, par4, loc)
        fk('hips', D_h, None, d)
        fk('spine', D_s, P['hips']); fk('chest', D_c, P['spine']); fk('neck', D_n, P['chest']); fk('head', D_hd, P['neck'])
        HAS_GUN = 'gun' in pb
        if HAS_GUN: fk('gun', Dgun, P['chest'], gloc)
        # --- 脚（接地固定した足首目標 → 2ボーンIK）---
        for sd, off, sx in (('L', 0.0, 1), ('R', 0.5, -1)):
            u = (t - off) % 1.0
            if mc:
                A = rest_ank[sd] + Vector(fr['ank'+sd])*kl; footD = fr['foot'+sd]
                # --- 足の接地補正: 接地中は 足の横傾き(roll)を消し、足裏(踵/つま先の付け根)の最低点が ちょうど地面(z=0)に来るよう
                #     足首の高さを調整。遊脚は実測の浮き量(脚長比で縮尺)を保つ。 ---
                fwd = footD@Vector((0, -1, 0)); sidev = footD@Vector((1, 0, 0))
                yaw_f = math.atan2(-fwd.x, -fwd.y); pit_f = math.asin(max(-1, min(1, -fwd.z))); rol_f = math.asin(max(-1, min(1, sidev.z)))
                wc_ = 1.0-smooth((fr['clr'+sd]-0.015)/0.045)           # 1=接地 0=遊脚
                footD = R('Z', yaw_f) @ R('X', pit_f) @ R('Y', rol_f*(1-wc_))
                Mf = footD@rest4['foot'+sd].to_3x3()
                hz = (Mf@Vector((0, 0, 0)) ).z
                # 足首ローカル(足の立ち姿基準)で 踵(0,+heelb,-ank0) と つま先の付け根(0,-ballf,-ank0) の高さ
                hp = (footD@Vector((0, heelb, -rest_ank[sd].z))).z; bp = (footD@Vector((0, -ballf, -rest_ank[sd].z))).z
                A.z = max(0.0, fr['clr'+sd])*kl - min(hp, bp)
            else:
                ay, az, pit = ankle(u); A = Vector((sx*fx, ay, az)); footD = R('X', pit)
            tb = 'thigh'+sd; sb = 'shin'+sd; fb = 'foot'+sd
            base_t = P['hips'] @ rest4['hips'].inverted() @ rest4[tb]; Hh = base_t.translation
            v = A-Hh; dist = v.length; u_ = v/dist; reach = l1+l2
            if dist > reach*0.999:
                dist = reach*0.999; A = Hh+u_*dist; v = A-Hh; CLAMPS.append((f, sd))
            a = (l1*l1-l2*l2+dist*dist)/(2*dist); h = math.sqrt(max(l1*l1-a*a, 1e-9))
            pole = Vector((sx*0.25, -1.0, 0.0)); perp = pole-u_*pole.dot(u_); perp.normalize()
            K = Hh+u_*a+perp*h
            u1 = (K-Hh).normalized(); u2 = (A-K).normalized()
            r1 = rest4[tb].to_3x3()@Vector((0, 1, 0)); r2 = rest4[sb].to_3x3()@Vector((0, 1, 0))
            fk(tb, r1.rotation_difference(u1).to_matrix() , P['hips'])
            fk(sb, r2.rotation_difference(u2).to_matrix(), P[tb])
            fk(fb, footD, P[sb])
            ankle_world = P[sb] @ Vector((0, l2, 0)); P['_err'+sd] = (ankle_world-A).length
            P['_ank'+sd] = (ankle_world, u)
            if A.z < rest_ank[sd].z+0.012 if mc else (u < c['duty']): plant[sd].append((f, A.y, A.z))
        # --- 腕の握り位置(Empty)は胸の動きに追従 ---
        gl = []
        for e in grips:
            if 'rest' not in e: e['rest'] = tuple(e.location)
            rp = Vector(e['rest']); gl.append((e, P['gun' if HAS_GUN else 'chest'] @ rest4['gun' if HAS_GUN else 'chest'].inverted() @ rp))
        # --- キーフレーム ---
        for n in ('hips', 'spine', 'chest', 'neck', 'head') + (('gun',) if HAS_GUN else ()) + ('thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR'):
            b = pb[n]
            prev = b.rotation_euler.copy()
            b.rotation_euler = B3[n].to_euler('XYZ', prev)
            b.keyframe_insert('rotation_euler', frame=f+1)
        pb['hips'].location = L['hips']; pb['hips'].keyframe_insert('location', frame=f+1)
        if HAS_GUN: pb['gun'].location = L['gun']; pb['gun'].keyframe_insert('location', frame=f+1)
        for e, pos in gl: e.location = pos; e.keyframe_insert('location', frame=f+1)
        kfs.append((f, P['_errL'], P['_errR'], P['_ankL'], P['_ankR'], d.z))
    bpy.ops.object.mode_set(mode='OBJECT')
    if arm.animation_data and arm.animation_data.action: arm.animation_data.action.name = action_name
    # 診断: 足首の届き具合・接地中の足首の流れ速度（= D / duty時間 に一致すべき）
    mx = max(max(e[1], e[2]) for e in kfs)
    print('IK clamped frames:', CLAMPS)
    if mc:   # 接地中の足首が後ろへ流れる速さ = 地面の相対速度
        dy = []; dts = 0
        for sd in 'LR':
            pts = {p[0]: p[1] for p in plant[sd]}
            for f_, y_ in pts.items():
                f2 = (f_+1) % N
                if f_ < N and f2 in pts: dy.append(pts[f2]-y_ if f2 != 0 or True else 0)
        dy = [v for v in dy if abs(v) < 0.1]     # ループの継ぎ目などの外れ値を除く
        sp = [sum(dy)/len(dy)*c['fps']]
        speed = sum(sp)/len(sp)
        arm['walk_speed'] = speed; arm['walk_D'] = speed*N/c['fps']
        print('walk_cycle(mocap): max IK error %.4f m ; ground speed %.2f m/s ; D=%.3f m ; N=%d @%dfps ; kl=%.3f' % (mx, speed, speed*N/c['fps'], N, c['fps'], kl))
    else:
        arm['walk_speed'] = D/k*c['fps']/N; arm['walk_D'] = D/k
        print('walk_cycle: max IK error %.4f m ; speed %.2f m/s' % (mx, D/k*c['fps']/N))
    return kfs
