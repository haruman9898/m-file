# 歩行アニメ手順（TRELLIS人物 → 骨入れ → 計算で作る歩き）

## 結論（2026-12-07）
- Mixamo は Adobe アカウントでのログインと FBX の手動ダウンロードが必要で、このクラウド環境からは取得できない。
  → まず**計算で作る歩き**（`prototype/blender/walk_cycle.py`）で自然さを確保した。
- Mixamo を使いたい場合：Mixamo で「Rifle Walk」等を **FBX Binary / Without Skin / 30fps / In Place** で
  ダウンロードして共有してもらえれば、骨名対応表（Mixamo `mixamorig:*` → 本リグ）でリターゲットする
  スクリプトを後から足せる。ただし銃を構える動作は手の位置が銃依存なので、腕は今のIK（握り位置固定）のまま、
  脚と腰・背骨だけ取り込むのが現実的。

## 手順（人物1体 = 30〜40分）
1. 入力GLB：TRELLIS出力（身長1.0・正面 -Y・A字ポーズ）。
2. 骨入れ＋武器＋腕IK：`blender/rig_soldier.py`（救助隊員・M4系）／`blender/rig_militia.py`（民兵・AK）
   `bpyenv/bin/python rig_xxx.py -- <outdir> <input.glb>`
   - 骨名は共通：hips, spine, chest, neck, head, thigh/shin/foot L/R, uarm/farm L/R。身長 1.8m に正規化。
   - 武器は胸の骨に100%スキン。両手は farm の IK、目標 Empty（grip_R/L, pole_R/L）。
   - 別の人物でも**骨の位置(`pt()`の値)と腕ゾーンのスキン規則**を合わせれば同じ歩きが使える。
3. 歩き：`blender/walk_cycle.py` の `apply(arm, grips=[...], cfg={...})`（リグスクリプトから呼ばれる）。
   `WALK_CFG='{"D":0.9,"hip_yaw":7}'` のように環境変数でも調整可。
4. 確認動画：`blender/render_walk.py -- <blend> <outdir> <q|s|f> <D> [N] [loops]`
   → ffmpeg で連結。**地面の市松がキャラ速度で流れる**ので、足が滑ればすぐ分かる。
5. 出力：glTF（IK焼き込み）。ゲーム側は 24 コマ/1周期、`speed = D*24/N` m/s で移動させると接地が合う。

## 歩きの中身（walk_cycle.py）
| 要素 | 実装 |
|---|---|
| 足の接地固定 | 足首目標を腰基準で `+D·u` の一定速度で後方へ流す（=世界で固定）。接地 60%・遊脚 40% |
| 踵→足裏→つま先の転がり | 踵ピボット(0–10%)→フラット→つま先ピボット(45–60%)。ピボット点は地面固定、足首はそこから回転で算出 |
| 脚 | 解析的2ボーンIK（膝は前向き）。届かない場合は到達上限でクランプ（診断: `max IK error`） |
| 上下動 | 接地直後が最低・通過が最高。振幅 2.4cm×体格 |
| 体重移動 | 立脚側へ腰を左右 2.2cm、遊脚側の腰を 2.5° 落とす |
| 逆回転 | 腰ヨー ∓5°、胸 ±6.5°（逆）、頭は胸の回転を80%打ち消して前を向く |
| 銃・腕 | 握り位置 Empty を毎フレーム胸の姿勢に追従（銃は胸にスキン）。胸の前傾 + 2倍周期の小さなピッチで揺れる |

## 調整つまみ（cfg）
`D`(歩幅×2) `duty` `bob` `sway` `hip_yaw` `chest_yaw` `hip_roll` `lean` `lift` `heel_deg` `toe_deg` `head_stab`
走り・警戒歩き・しゃがみ歩きは `D`/`duty`/`lean`/`bob` を変えたプリセットで作る予定（走りは duty<0.5 で両足が浮く）。

## 注意・既知の限界
- 足首の届く範囲が脚長で決まるので、歩幅 D を大きくすると膝が伸び切って IK クランプが出る（脚長 0.657m×体格 で D≲0.85）。
- 手の握りと銃の相対位置は固定。引き金を引く・リロードなどは別アニメ（腕の IK 目標をキーする）で足す。
- 民兵（AK）用の `rig_militia.py` も同じ walk_cycle を使うように置換済みだが、再生成GLB到着時に再検証する。

## Mixamo 実測モーションの移植（2026-12-07 追加）
- 入力: Mixamo「Rifle Walk」FBX Binary / Without Skin / In Place（`prototype/mocap/` に置く。**生FBXは再配布禁止なので .gitignore 済み、コミットしない**）。
- 実行: `MIXAMO_FBX=prototype/mocap/Rifle_Walk.fbx bpyenv/bin/python rig_soldier.py -- <outdir> <glb>`（民兵も `rig_militia.py` で同じ）
- 仕組み（`blender/mixamo_walk.py` + `walk_cycle.apply(cfg['mocap'])`）:
  - 腰・背骨(Spine1→spine, Spine2→chest)・首・頭: 各骨の「世界回転の変化量 Δ=R_pose·R_rest⁻¹」をこちらの骨に Δ·R_rest として適用（向きの規約は同じ: 前=-Y, 上=+Z）。腕は移植せず、握り位置IK（胸に追従）のまま。
  - 脚: 骨の回転は移さず、足首の軌道（立ち姿からの変位）を**脚長比 kl（今回0.74）**で縮尺して2ボーンIKで解く。比例縮尺なので接地固定が保たれ、体型が違っても足が滑らない。足の向きは Mixamo の足の Δ を移す。
  - 腰の上下・横揺れも kl 倍。ループ継ぎ目（最終=最初）は捨てて 39 コマ/30fps。
  - 全周期の平均ヨー（銃を肩に構えた体の向き）は取り除き、銃が真正面を向くようにしている（`mocap_demean`）。
  - 地面速度は接地中の足首の流れから自動算出して armature のカスタムプロパティ `walk_speed`/`walk_D` に保存（今回 0.85 m/s、1周期 1.11m）。確認動画の市松は `render_walk.py ... 0 ...` でこの値を使う。
- 他のMixamoモーション（走り・警戒歩き・しゃがみ歩き等）も同じ手順で `MIXAMO_FBX` を差し替えるだけ。
- **腕・銃の移植（追加）**: 銃は胸ではなく専用の `gun` 骨（胸の子、両手の中点が原点）にスキン。Mixamo の両手の位置を
  胸基準(胸の回転変化を打ち消した座標)で取り、腕の長さ比 `ka` で縮尺した「平均からの変位」を gun 骨の移動に、
  両手を結ぶ方向の変化を gun 骨の回転にする。握り位置 Empty は gun 骨に追従し、腕は従来どおりIK。
  手とグリップのずれは数値確認済み（最大 0.0001m）。`arm_gain` で揺れの大きさを調整（既定1.0）。

## 不具合の記録と接地補正（2026-12-07）
- **左脚が変だった原因**: 銃骨追加時の書き換えミスで `thighL` のキーが抜けていた（左の腿が動かず、足首だけIK位置→膝がねじれ）。
  → 修正済み。**教訓: 書き出し後に「骨ごとのキー数」と「解析ポーズ vs Blenderの実ポーズ」の一致を数値で確認する。**
- 接地補正を追加: 足裏の最低点（踵・つま先の付け根）が接地中は z=0 に一致、遊脚は実測の浮き量×脚長比になるよう足首の高さを再計算。
  接地中は足の横傾き(roll)を消す。確認値: 足裏の最低高さ L/R とも −0.000〜+0.05m（めり込みなし）、IKクランプなし。
- **確認動画の地面の流れが逆だった**: Blender の Mapping ノードの Location は座標に足されるので、模様は −Location 方向へ動く。
  キャラは −Y へ進むので Location は −Y 向きに増やす。画像の相互相関でも「キャラの進行と逆(右)へ流れる」ことを確認。

## 人物作成の確定手順（Muse と合意, 2026-12-07）
1. 三面図の生成と切り出し（Muse） 2. TRELLISでGLB化（Muse, 無料枠1日5体前後。背面が黒い場合は正面・側面・背面の複数画像入力）
3. Mixamoモーション取得（ユーザー: FBX Binary / Without Skin / In Place。**生FBXは再配布禁止 → .gitignore 済み、リポジトリに入れない**）
4. リグ＋モーション流し込み＋スプライト化（Claude Code）:
   - `MIXAMO_FBX=… bpyenv/bin/python blender/rig_soldier.py -- <out> <glb>`（民兵は rig_militia.py）
   - `AMB=1.3 AMBC=0.75,0.8,0.9 SUN=1.6 RIM=0 SAMPLES=40 bpyenv/bin/python blender/militia_sprites.py -- <blend> <out> 384 33 3.06 12 0,1,2,3,4`
     → 5方向(左は反転)×12コマの色 `sheet.png` と法線 `sheet_n.png`。256px/コマに縮小して models/ へ。
   - 報告: 歩速と接地が合う移動速度（armature の `walk_speed`/`walk_D`）。
- 救助隊員 Rifle Walk: **0.86 m/s**（周期 39コマ@30fps=1.3秒, 1周期 1.12m）。スプライトは 12コマ/周期なので
  1コマ = 周期/12 = 0.108秒。ゲーム側の再生: `frame = floor(phase*12)`, `phase += speed/1.12 * dt`（移動距離に同期させると滑らない）。
