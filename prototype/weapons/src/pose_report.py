import json, math, sys
D = '/home/user/m-file/prototype/weapons/pose_r14'
m = json.load(open(f'{D}/measure.json')); h = json.load(open(f'{D}/r14_assault_pose_hands.json')); fr = json.load(open(f'{D}/r14_assault_pose_frames.json'))
dg = math.degrees
psi = dg(fr['psi'])
def row(k):
    out = []
    for r in ('0.03', '0.04', '0.06'):
        v = m[f'verify3_r{r}']['pen'][k]; out.append(f'{v[0]}/{v[1]}')
    return ' | '.join(out)
L = []
L.append('# R14 にアサルトを構えさせる(4面図用ポーズ) 結果\n')
L.append('作成: `prototype/weapons/pose_r14/`。ロボットは `output/r14_copy/player_robot_copy.glb`(承認済み R14 のコピー)、銃は `output/rifle_assault.glb`(最終版)。ロボット元ファイル(`player-rebuild/output/player_robot.*`)・ゲーム・`prototype/player` は未変更。コミットなし。\n')
L.append('## 出力\n- `r14_assault_4view.png` 正面(銃口側)/右/背面/左 を横並び、上段 dusk・下段 clay\n- `r14_assault_pose.blend` / `r14_assault_pose.glb` (ロボット19パーツ+握り手2+銃(別ルート `rifle_assault`・別パーツ11個))\n- `measure.json`(測定の生数値)、`r14_assault_pose_frames.json`(手の枠・IK)\n')
L.append('## 方式\n- R14 の19パーツはそのまま(剛体)。関節ピボット=各オブジェクト原点(肩・肘・手首)を回して腕を構成。ロボット側メッシュは変形しない(スキニングなし)ので、肩・肘に継ぎ目の隙間・段差が見える。\n- 手は R14 の手が曲がらないので、元の手の手首ブロック(カフ)だけ残して、握り手(掌ブロック+指4本+親指、各節は円柱+球)を別パーツで作成。材質は R14 のもの(`dark_metal`/`armor_grey`/`polished`)を共用。指の太さは半径 7.8-9.5mm(R14 元の指に合わせた)。手首ピボット=カフ原点=元の手と同じ位置(`hand_R`/`hand_L` は前腕の子)。元の手は削除。`grip_R`/`support_L` は新しい手の掌点へ付け替え済み。\n- 握りの形は、銃の形状から掌の位置・向きを格子探索し(`src/grip_design.py`)、指は銃面に接触するまで曲げる(接触探索)。右=ピストルグリップに掌(右面)、指は前方・下向きに巻く。左=ハンドガード下面に掌、指は右側面へ巻き上げる(Cグリップ)。\n- 腕: 肩ピボット・R14 の腕長(上腕0.320m+前腕0.269m=到達0.589m)で2リンク解析IK。探索変数=銃尻位置/銃の向き/胴yaw・lean/頭/肘スイベル/上腕・前腕ロール/掌点の微調整。評価=届き・貫通(胴・頭・上腕・前腕・手と銃)・銃尻の接触・肘/手首の角度上限・銃の水平。\n- 手首は R14 では自由関節なので回るが、角度は下の表のとおり。\n')
L.append('## 姿勢の値\n')
L.append(f'- 胴(ワールド回転): yaw -52.8 deg、前傾(lean) 21.3 deg。骨盤 yaw {psi:.1f} deg(脚ごと回転)なので、骨盤に対する胴ひねりは約 -31.7 deg。銃は水平・銃口は -Y(ワールドの前)。4面図の「正面」は銃口側から見た図。')
L.append('- 頭: ワールドで正面向き(回転なし)。ただし頭の位置は首ピボット固定のため、銃の中心線(x=-0.41)から左へ約0.26m ずれており、光学照準器への頬付け(チークウェルド)にはなっていない(R14 は首の並進がなく、腕が短いため銃を体の右に出す構え)。')
L.append(f'- 銃尻: 銃尻と胴/バックパック/右上腕の最短距離 {m["butt_gap_mm"]} mm(接触、めり込みは閾値0.5mm未満)。\n')
L.append('## 届き(必須): 両手とも手首ピボットが前腕先端に一致\n')
L.append('| | 右手 | 左手 |\n|---|---|---|')
a = m['arms']
L.append(f'| 肩→手首の距離 [m] (到達上限 {a["R"]["max_reach_m"]}) | {a["R"]["shoulder_to_wrist_m"]} | {a["L"]["shoulder_to_wrist_m"]} |')
L.append(f'| IK残差(手首の合わせ誤差) [mm] | {a["R"]["reach_residual_mm"]} | {a["L"]["reach_residual_mm"]} |')
L.append(f'| 肩の振り上げ(静止姿勢から) [deg] | {a["R"]["upperarm_swing_from_rest_deg"]} | {a["L"]["upperarm_swing_from_rest_deg"]} |')
L.append(f'| 肘の屈曲 [deg] | {a["R"]["elbow_flex_deg"]} | {a["L"]["elbow_flex_deg"]} |')
L.append(f'| 肘の軸外ずれ(Y,Z) [deg] | {a["R"]["elbow_offaxis_deg"]} | {a["L"]["elbow_offaxis_deg"]} |')
L.append(f'| 手首 屈曲/伸展 [deg] | {a["R"]["wrist_flex_deg"]} | {a["L"]["wrist_flex_deg"]} |')
L.append(f'| 手首 橈尺偏位 [deg] | {a["R"]["wrist_dev_deg"]} | {a["L"]["wrist_dev_deg"]} |')
L.append(f'| 手首 ねじり [deg] | {a["R"]["wrist_twist_deg"]} | {a["L"]["wrist_twist_deg"]} |')
L.append(f'| 前腕軸と手の軸のなす角 [deg] (R14静止時 {a["R"]["wrist_rest_bend_deg"]}) | {a["R"]["wrist_bend_deg"]} | {a["L"]["wrist_bend_deg"]} |')
L.append('\n左腕は肩→手首が到達上限の約97%(肘ほぼ伸びきり)。R14 は腕が短く(到達0.59m)、銃尻を右肩に付けると支持点は銃尻から約0.49m前方になるため、左は余裕が少ない。\n')
L.append('## 貫通(v3 方式: 銃全部品をボクセル2.5mmで結合した閉曲面と、各パーツ頂点の内外判定。探索半径 0.03/0.04/0.06 m。表記=頂点数/最大深さmm)\n')
L.append('| パーツ→銃の内側 | r=0.03 | r=0.04 | r=0.06 |\n|---|---|---|---|')
for k in ('hand_R', 'hand_L', 'forearm_R', 'forearm_L', 'upperarm_R', 'upperarm_L', 'torso', 'head', 'backpack'): L.append(f'| {k} | {row(k)} |')
for r in ('0.03', '0.04', '0.06'): pass
gb = [m[f'verify3_r{r}']['gun_in_body'] for r in ('0.03', '0.04', '0.06')]
L.append(f'| 銃→胴/頭/上腕の内側(gun_in_body) | {gb[0][0]}/{gb[0][1]} | {gb[1][0]}/{gb[1][1]} | {gb[2][0]}/{gb[2][1]} |')
L.append('\n銃の頂点が各腕パーツ(手・前腕・上腕、4mm結合)の内側に入る数: ' + ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in m['gun_in_arm'].items()))
L.append('\n腕パーツの頂点が胴(胴+バックパック+骨盤、5mm結合)の内側に入る数(頂点数/最大深さmm): ' + ', '.join(f'{k} {v[0]}/{v[1]}' for k, v in m['arm_in_torso'].items()) + '。これは R14 の肩周りの形状(肩アーマーと胴の元からの重なり)で、銃との貫通とは別。')
L.append('頭が腕・手の内側に入る数: ' + ', '.join(f'{k} {v[0]}' for k, v in m['head_in_arm'].items()) + '\n')
L.append('## 指の接触(verify3 の指ごとの最短符号つき距離 [mm]。0以上=めり込みなし、小さいほど接触)\n')
fg = m['verify3_r0.04']['fingers_mm']
L.append('| 指 | 右手 | 左手 |\n|---|---|---|')
for f in ('Index', 'Middle', 'Ring', 'Pinky', 'Thumb'): L.append(f'| {f} | {fg["R_" + f]} | {fg["L_" + f]} |')
L.append(f'\n右人差し指の先端とトリガー(中心点)の距離: {h["R_Index"].get("trig_dist_mm")} mm。')
open(f'{D}/result_head.md', 'w').write('\n'.join(L))
print('\n'.join(L)[:200])
