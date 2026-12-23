---
name: robot-parts-pipeline
description: 外部で生成した全身ロボットのGLBを15部位に分割し、骨組みに取り付ける換装式のWeb用3Dモデル(プレイ用と高精細版)に仕上げる。「別の機体を作る」「次のロボット」「GLBを部位分けして」「工程4〜7」などで使う。三面図から形そのものを作る場合は threeview-to-glb を使う。
---

# 換装式ロボット部位パイプライン

正本の仕様は `prototype/robot-pipeline/指示書.md`、初号機の記録は同じフォルダの `引き継ぎ.md`。
以下のコマンドはすべて `prototype/robot-pipeline/` で実行する。

## 始める前にユーザーに確認する
- 全身GLB(と元の4面図)。外部で生成するのはユーザー。画像を外部へ送る操作は必ず確認してから。
- 初号機と部位を交換する予定があるか。あるなら関節位置を全機で揃える(今の方針は換装なし)。
- 背中の装備を分けるか(初号機は胴に含めた)、高精細版のテクスチャ(初号機は2048)。

## 準備
```
bash scripts/setup.sh                                   # コンテナごとに1回
.venv/bin/python scripts/new_unit.py <名前> <GLB> [4面図]   # units/<名前>/ ができる
```
`rig_spec.json` の下書きは初号機の写し。直す箇所は `references/rig_spec.md`。

## 手順(各段で画像を確認してから次へ)
| 段 | コマンド `bash scripts/build.sh units/<名前> …` | 見るもの・やること |
|---|---|---|
| 1 | `rig` | 左右差の数値(**`WARN` が出たら止まってユーザーに確認**)。4面図があれば `ref_views` を書き `source.ref` を入れる。`review/01` の色分けと関節。直して繰り返し、**ユーザーの確認を取る** |
| 2 | `game` | `.work/asm.png` `close.png` `knee.png`。背面・膝裏・腰・曲げ姿勢を重点的に |
| 3 | (同上) | **`.work/three.png` も必ず見る。** 黒い面は Blender の画像には出ない |
| 4 | `game` を繰り返す | `.work/cmp/` で4面図と比べ、失われた部品を `rebuild` で補う。不具合は `references/troubleshooting.md` |
| 5 | `full` → `web` | 問題がなくなってから1回ずつ。`review/02〜14` を確認 |
| 6 | `node three/check.mjs <画像先> units/<名前>` | 取り付け・換装・解放の検査。表示は `node three/serve.mjs` → `/three/?unit=units/<名前>/` |

- `full` は両版で10分を超える。`run_in_background` で実行して完了通知を待つ。
- 工程5の報告は「①不具合箇所 ②原因 ③修正値」の一覧にする。
- 工程の区切りで止まり、画像を添えて報告する。ユーザーは先走りを嫌う。
- ゲームへの組み込みは別セッション。引き継ぎは `ゲーム組み込み引き継ぎ.md` を手本にする。

## 武器を持たせる
`weapons/rifle01/` が手本。新しい武器は `input/raw.glb` と `hold.json` を用意する。
1. 大きさと構えは画像で確認を取る。片手で置いただけの姿勢は不自然と指摘された。構えは Mixamo の FBX を参考にする(コミットしない)。
2. `bash scripts/build_weapon.sh weapons/<名前> <FBXのフォルダ>` が全部を実行する:
   握り手 `grip_hands.py` → 構えの保存 `mx_hold.py` → `weapon.py` → `compress.mjs` → `three/check_weapon.mjs` → 歩き・走り `motion.py`(脚は足の軌跡へのIK。回転を写すだけだと足が浮いて滑る) → `three/check_motion.mjs`
   `motion/` は Mixamo 由来。公開リポジトリに入れる前にユーザーに確認する。
3. 握り手は**元の手のデザインのまま**曲げる(作り替えた機械式の指は不採用になった)。指の通り道は `grip_hands.py` の `gun_paths` にあり、
   銃の断面の高さと引き金の位置の数値は銃ごとに測り直す。`hold.json` の `wrist_hint`(手首をひじ側へ向ける目安)が悪いと手首が大きく曲がる。
4. 確認は、手首の曲がり(`wrist_bend_deg`)、腕と銃の接触(`ARM_vs_GUN`)、手元の左右の拡大。`palm_gap_mm` は IK の結果なので握れている証拠にならない。

## アーティファクトで見せる(頼まれたときだけ)
```
python3 -I three/build_artifact.py <出力先> units/<名前>
node three/check_artifact.cjs <出力先> <画像の接頭辞>
```
非圧縮の `out/` を base64 で載せる。meshopt の `WebAssembly` が CSP で止まるが表示に影響しないので、検査では除外している。

## コンテキストの節約
- ログは全部読まない。`build.sh` は `ERROR|TOTAL` と失敗時の該当行だけを出す。
- 画像は `build.sh` が1枚にまとめる。関門ごとに1回見る。個別の画像は原因を追うときだけ。
- `process.py` などの中身は、直すときだけ読む。

## コミット
- `units/<名前>/` の `input` `rig_spec.json` `review` はコミットする。
- `out/` `web/` は完成時に1回だけ(作り直すたびに数十MBが履歴に残る)。`.work/` は対象外。

## 肩武器(固定)
`weapons/missile01/` が手本。`input/raw.glb` と `mount.json` を用意して `bash scripts/build_shoulder.sh weapons/<名前>`。
作り込む前に、大きさと向きの案を画像で出して了承をもらう。親は `spine`(腕と一緒に動かない)。向きは構えで正面に固定する(構えは胴が大きくひねる)。

## 敵(人型でない一体モデル)
`enemies/garm01/` と `scripts/garm.py` が手本。断面の図で境目を読み、`parts.json` に座標で書く。切り分け→部位ごとに間引き→1枚のアトラスに焼き直し→切り口をふさぎ軸を足す。
焼き込みの前に、作業用の元メッシュを `hide_render` にする(写り込むと陰影がまだらになる)。先に分け方と大きさの案を画像で見せて了承をもらう。
