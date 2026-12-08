#!/usr/bin/env bash
# fuyuxi 一键启动脚本 (macOS / Linux / Ubuntu VM)
# 用法: ./scripts/run.sh
# 作用: 建 venv (如无) -> 装依赖 -> 补 .env (如无) -> python main.py
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -d ".venv" ]; then
  echo "[run] creating venv..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate
echo "[run] installing dependencies..."
pip install -q -r requirements.txt
if [ ! -f ".env" ]; then
  echo "[run] .env not found, copying from .env.example"
  cp .env.example .env
fi
echo "[run] starting fuyuxi..."
python main.py
