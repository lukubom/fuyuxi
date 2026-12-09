#!/bin/sh
# MySQL entrypoint wrapper: 每次启动都把账号密码对齐到 .env 的值.
#
# 背景: MySQL 官方镜像只在数据卷【首次初始化】时用 MYSQL_* 环境变量建账号,
# 之后改 .env 的密码对已有卷不生效 —— app 用新密码连旧账号会被拒, 反复重启.
# 本 wrapper 处理两种情形:
#   1) 数据目录为空 (全新卷): 直接交给官方 entrypoint, 它按 .env 初始化账号;
#   2) 已有数据目录: 先以 --skip-grant-tables 临时启动, 用 .env 的密码
#      ALTER USER 修正 root / 业务账号, 再交给官方 entrypoint 正常启动.
# 这样 .env 始终是账号密码的唯一真相源, 改密码后重启 mysql 即可生效,
# 不需要手动进库改, 也不需要 down -v 清卷丢数据.
set -eu

DATADIR=/var/lib/mysql
SOCKET=/var/run/mysqld/fuyuxi-sync.sock
PIDFILE=/var/run/mysqld/fuyuxi-sync.pid
LOGFILE=/tmp/fuyuxi-mysql-sync.log
SYNCED_FLAG=/var/lib/mysql/.fuyuxi-synced

esc_sql() { printf '%s' "$1" | sed "s/'/''/g"; }

# 需要同步的变量都由 compose 从 .env 注入, 缺失则直接失败, 不用空密码覆盖.
: "${MYSQL_ROOT_PASSWORD:?MYSQL_ROOT_PASSWORD must be set}"
: "${MYSQL_USER:?MYSQL_USER must be set}"
: "${MYSQL_PASSWORD:?MYSQL_PASSWORD must be set}"
: "${MYSQL_DATABASE:?MYSQL_DATABASE must be set}"

root_pw=$(esc_sql "$MYSQL_ROOT_PASSWORD")
user_pw=$(esc_sql "$MYSQL_PASSWORD")

if [ -d "$DATADIR/mysql" ]; then
  echo "[fuyuxi] existing datadir: syncing accounts from .env values..."
  mkdir -p /var/run/mysqld
  chown mysql:mysql /var/run/mysqld

  # 以跳过授权表 + 仅本地 socket 方式临时启动, 绕过旧密码认证.
  mysqld --skip-grant-tables --skip-networking --user=mysql \
    --datadir="$DATADIR" --socket="$SOCKET" --pid-file="$PIDFILE" \
    >"$LOGFILE" 2>&1 &
  tmp_pid=$!

  ready=0
  i=0
  while [ "$i" -lt 60 ]; do
    if mysqladmin --socket="$SOCKET" ping >/dev/null 2>&1; then
      ready=1
      break
    fi
    i=$((i + 1))
    sleep 1
  done
  if [ "$ready" -ne 1 ]; then
    echo "[fuyuxi] ERROR: temporary mysqld did not start; log follows:" >&2
    cat "$LOGFILE" >&2
    kill "$tmp_pid" 2>/dev/null || true
    exit 1
  fi

  # FLUSH PRIVILEGES 让 --skip-grant-tables 下的 ALTER USER 可用.
  # 账号 host 以实际存在的为准: fuyuxi 通常是 '%', root 有 '%' 与 'localhost'.
  mysql --socket="$SOCKET" <<SQL
FLUSH PRIVILEGES;
CREATE USER IF NOT EXISTS '$MYSQL_USER'@'%' IDENTIFIED BY '$user_pw';
ALTER USER '$MYSQL_USER'@'%' IDENTIFIED BY '$user_pw';
CREATE USER IF NOT EXISTS 'root'@'%';
ALTER USER 'root'@'%' IDENTIFIED BY '$root_pw';
ALTER USER 'root'@'localhost' IDENTIFIED BY '$root_pw';
GRANT ALL PRIVILEGES ON \`$MYSQL_DATABASE\`.* TO '$MYSQL_USER'@'%';
FLUSH PRIVILEGES;
SQL

  kill "$tmp_pid" 2>/dev/null || true
  wait "$tmp_pid" 2>/dev/null || true
  rm -f "$SOCKET" "$PIDFILE"
  echo "[fuyuxi] accounts synced from .env."
  printf 'synced at %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$SYNCED_FLAG"
else
  echo "[fuyuxi] fresh datadir: official entrypoint will init from .env."
fi

# 交给官方 entrypoint 正常启动 (带 compose 传入的原始参数).
exec /usr/local/bin/docker-entrypoint.sh "$@"
