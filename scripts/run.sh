#!/usr/bin/env bash
# fuyuxi 一键启动脚本 (macOS / Linux / Ubuntu VM)
# 用法: ./scripts/run.sh
# 作用: 检查 go 与 MySQL 可达性 -> 建 venv (如无) -> 按需装依赖
#       (只在 venv 新建或 requirements.txt 变了时装) -> 补 .env
#       (如无) -> exec python main.py (接管当前进程, Ctrl-C 即停服)。
set -euo pipefail
cd "$(dirname "$0")/.."

# Go 是必选组件: 没 go 又没预编好的二进制, main.py 会直接退出码 2,
# 这里先说明白, 不等 main.py 再报.
if ! command -v go >/dev/null 2>&1; then
  if [ -x "bin/media-server" ]; then
    echo "[run] go 未找到, 但 bin/media-server 已存在, 用现成二进制启动"
  else
    echo "[run] 错误: go 未找到且 bin/media-server 不存在; 先跑 ./scripts/setup.sh 装 Go" >&2
    exit 1
  fi
fi

# MySQL 可达性提示 (只提示, 不阻断: 数据库可能正在启动)。
# 地址从 .env 的 MYSQL_HOST/MYSQL_PORT 读, 默认 127.0.0.1:3306。
if [ -f ".env" ]; then
  MYSQL_HOST="$(grep -E '^MYSQL_HOST=' .env | cut -d= -f2- | tr -d '[:space:]' || true)"
  MYSQL_PORT="$(grep -E '^MYSQL_PORT=' .env | cut -d= -f2- | tr -d '[:space:]' || true)"
fi
MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
MYSQL_PORT="${MYSQL_PORT:-3306}"
# 只对本机地址做可达性检查: MYSQL_HOST=mysql 是 Docker 内部服务名,
# 本机直连本来就连不上, 不提示 (Docker 方式用 docker compose ps 看状态)。
if [ "$MYSQL_HOST" = "127.0.0.1" ] || [ "$MYSQL_HOST" = "localhost" ]; then
  if ! python3 -c "import socket,sys; s=socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=2); s.close()" "$MYSQL_HOST" "$MYSQL_PORT" 2>/dev/null; then
    echo "[run] 提示: 连不上 MySQL $MYSQL_HOST:$MYSQL_PORT —— 先确认数据库已起 (本地 MySQL, 或 docker compose up -d mysql), 否则 Flask 启动后会报连库失败"
  fi
fi

if [ ! -d ".venv" ]; then
  echo "[run] creating venv..."
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# 依赖只在需要时装: venv 新建, 或 requirements.txt 的内容变了。
# 上次装完的哈希存在 .venv/.requirements.sha256, 比对后决定。
REQ_HASH="$(python3 -c 'import hashlib; print(hashlib.sha256(open("requirements.txt","rb").read()).hexdigest())')"
REQ_MARKER=".venv/.requirements.sha256"
if [ ! -f "$REQ_MARKER" ] || [ "$(cat "$REQ_MARKER" 2>/dev/null)" != "$REQ_HASH" ]; then
  echo "[run] installing dependencies..."
  pip install -q -r requirements.txt
  printf '%s\n' "$REQ_HASH" > "$REQ_MARKER"
else
  echo "[run] dependencies up to date, skipping pip install"
fi

if [ ! -f ".env" ]; then
  echo "[run] .env not found, copying from .env.example"
  cp -n .env.example .env
fi
echo "[run] starting fuyuxi..."
exec python main.py
