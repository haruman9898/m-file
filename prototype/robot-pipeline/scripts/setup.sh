#!/bin/bash
# 環境準備(新しいコンテナで1回):  bash scripts/setup.sh
set -e
cd "$(dirname "$0")/.."
PY=$(command -v python3.11) || { echo "ERROR python3.11 が必要(bpy 5.0.1 の対応版)"; exit 1; }
[ -x .venv/bin/python ] || "$PY" -m venv .venv
.venv/bin/pip install -q bpy==5.0.1 numpy pillow
npm ci --silent
.venv/bin/python -c "import bpy; print('OK bpy', bpy.app.version_string)"
