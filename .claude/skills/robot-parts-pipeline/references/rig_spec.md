# rig_spec.json: 機体ごとに直す箇所
| 項目 | 内容 | 直し方 |
|---|---|---|
| `source.glb` / `ref` | 入力の相対パス | new_unit.py が記入。`ref` は `ref_views` を書いてから |
| `source.mirror_plane_x` | 元GLBの左右の中心(元の単位) | `build.sh … rig` の `SYM` の値を入れる |
| `joints` | 15前後の関節位置(1単位=1m、足底0、+X=左) | 重ね図を見て合わせる。`measure.py` で断面を測る。股は推定になりやすい |
| `regions` | 部位の区切り(上から順に当てはめる) | 色分け図を見て直す。`ax`=\|x\|、`y`、`z`、`poly_xy`、`poly_zy` |
| `rebuild` | 生成で失われた部品を足す。`type`: tube / plate、`remove` で元の形を箱で削除 | 最初は空。4面図と比べて必要な所だけ |
| `closeups` / `pose_closeups` | 拡大撮影の位置 | 関節の位置に合わせて直す |
| `ref_views` | 4面図の切り出し | `head_y` `foot_y` `half_width`(画素)、`views`=[名前,方位角,中心x]、`details`=[表示名,視点,切り出し枠] |
| `cut` `cleanup` | 任意。`cut`: zy_max_x, xy_max_x, zy_band, near(m)。`cleanup`: island_faces 1500, scrap_faces 3000 | 寸法や元メッシュの密度が違うときだけ |

共通でそのまま使う: `bones` `parts`(名前・取り付け先・上限)、`total_max_tris` `variants` `bake` `check` `web` `internal_frame` `poses` `mixamo`。

## 前提
- 左右対称(+X側を鏡映する)。`symmetry.py` が WARN を出したら進めずにユーザーへ確認。
- 人型で15部位。違う構成は `bones` `parts` から設計し直す(このスクリプトでは未検証)。

## 道具
```
.venv/bin/python scripts/measure.py -- --input units/N/input/raw.glb --spec units/N/rig_spec.json --x 0.12,0.19 --y 0.63,0.69 --hist 1
.venv/bin/python scripts/measure.py -- --input … --spec … --center 0,1.17,0 --size 0.34 --az 180,140 --out <dir>
node scripts/verify_web.mjs --before <out/game> --after <web> --spec <rig_spec> --shots <dir> --mode noao|nonrm|geo
```
