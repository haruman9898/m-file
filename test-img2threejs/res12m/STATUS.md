# img2threejs RES-12M test — status (2026-12-04)

Stopped at pass `blockout` (hard gate). Not integrated into the game.

- Skill: img2threejs v2.0.1 (commit 0c0c49b), installed by symlink only (no npx install, no plugin, no settings.json change).
- Spec: `object-sculpt-spec.json` (44 components, 8 materials, 3 repetition systems, 17 detail-inventory entries) — `validate_sculpt_spec.py --strict-quality` = PASS.
- Generated: `src/createObjectModel.ts` (blockout pass only, 5,864 tris, 7 draw calls).
- Tier-1 diagnostics for blockout: FAIL (silhouette IoU 0.256 vs threshold 0.85, aspect delta 0.109 vs 0.05, scale delta 0.627 vs 0.08, stripped-render evidence missing).
- Later passes are locked until blockout is reviewed `continue`; gates were not bypassed.
- Rebuild: `./run_author.sh` (spec), then `generate_threejs_factory.py ... --pass-id blockout`, bundle `preview/main.ts` with esbuild.

## Camera search (option 1, 2026-12-04)
36 random views (az 105-165, el 2-28, framing 0.65-1.0) scored with the same diagnose_render.py metric.
Best silhouette IoU = 0.313 (view s1; aspect delta 0.091, scale delta 0.388). Threshold is 0.85.
Cause: blockout pass contains no rotor blades, landing gear or hoist detail, while the reference silhouette includes
rotor blades spanning most of the frame; a camera change cannot close that gap. Gate still failing; no pass unlocked.

## リトライ結果 (ロータ/ギア追加・影なし・FOV/距離込み 40視点探索)
- ベスト t20: IoU 0.359 / aspect差 0.162 / scale差 0.429 (基準 0.85 / 0.05 / 0.08) → Tier-1 ゲート不合格のまま。
- 前回ベスト 0.313 → 0.359 の微改善のみ。ゲートは迂回していない。
- 主因: ブロックアウトはロータが1枚のみ(radial-array未展開)、ラック/尾翼が板状、基準画像(AI生成)と投影が一致しない。
