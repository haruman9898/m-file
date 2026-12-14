# プロジェクト運用ルール

## スキル `hybrid-voxel-sprite`（.claude/skills/）
- `mesh_source.mjs` の `--provider tripo` と `--provider command` は使わない。
- API鍵（`TRIPO_API_KEY` など）を渡さない・探させない（`--env-file`、`~/.env` の参照も使わない）。
- 外部への画像送信を伴う操作は、ユーザーに確認してから行う。
- スキルを更新する場合は、SOURCE.txt のコミットから差分を確認してから取り込む。
