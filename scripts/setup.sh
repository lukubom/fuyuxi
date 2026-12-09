#!/usr/bin/env bash
# fuyuxi 一键环境安装 (Ubuntu / macOS)
# 用法: ./scripts/setup.sh            检查每一项依赖, 缺失的就安装
#       ./scripts/setup.sh --check    只检查不安装, 缺失时退出码为 1
# 规则: 有就用, 没有就装; 各步骤失败时记为 [FAILED] 并继续往下检查,
# 最后汇总时退出码为 1 (不是第一步失败就立刻退出), 汇总里列出
# 所有失败的步骤. (set -u 但不用 set -e, 正是为了聚合失败。)
# 首选部署方式是 Docker: cp -n .env.example .env 后 docker compose up -d
# (见 README.md); 本脚本负责无 Docker 时的手动本地环境 (Python + Go
# + 虚拟环境 + .env), MySQL 8 需自备 (见 docs/environment.md).
set -uo pipefail
cd "$(dirname "$0")/.."

CHECK_ONLY=0
if [ "${1:-}" = "--check" ]; then CHECK_ONLY=1; fi

GO_VERSION="1.21.13"
GO_TARBALL="go${GO_VERSION}.linux-amd64.tar.gz"
FAILED=0

step_ok()      { echo "[OK]        $1"; }
step_installed() { echo "[INSTALLED] $1"; }
step_missing() { echo "[MISSING]   $1"; }
step_failed()  { echo "[FAILED]    $1"; FAILED=1; }

# 系统判定: Darwin (macOS) 或带 apt 的 Linux (Ubuntu/Debian).
OS="$(uname -s)"
has_apt() { command -v apt-get >/dev/null 2>&1; }
has_brew() { command -v brew >/dev/null 2>&1; }

# apt-get update 整个脚本只跑一次 (多次调用 apt_install 也不重复 update).
APT_UPDATED=0
apt_install() {
  if [ "$APT_UPDATED" = 0 ]; then
    sudo apt-get update -qq || true
    APT_UPDATED=1
  fi
  sudo apt-get install -y "$@"
}

# 版本比较: ver_ge "3.12.3" "3.9" 为真时返回 0.
# 纯 awk 实现, 不依赖 GNU sort -V (macOS 自带 BSD sort 没有 -V).
ver_ge() {
  awk -v a="$1" -v b="$2" 'BEGIN {
    na = split(a, av, "."); nb = split(b, bv, ".")
    n = na > nb ? na : nb
    for (i = 1; i <= n; i++) {
      x = (i <= na && av[i] != "") ? av[i] + 0 : 0
      y = (i <= nb && bv[i] != "") ? bv[i] + 0 : 0
      if (x > y) exit 0
      if (x < y) exit 1
    }
    exit 0
  }'
}

# shell 启动文件: Darwin 默认 zsh 读 ~/.zshrc (不读 ~/.profile),
# Linux 用 ~/.profile. 写 PATH 前先去重, 避免重复追加.
shell_rc_file() {
  if [ "$OS" = "Darwin" ]; then printf '%s' "$HOME/.zshrc"; else printf '%s' "$HOME/.profile"; fi
}
ensure_shell_path() {
  local dir="$1" rc
  rc="$(shell_rc_file)"
  if grep -qsF "$dir" "$rc" 2>/dev/null; then return 0; fi
  printf '%s\n' "export PATH=\$PATH:$dir" >> "$rc"
}

# sha256_of: 输出文件的 SHA-256 (Linux 用 sha256sum, macOS 用 shasum).
sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | awk '{print $1}'
  else
    shasum -a 256 "$1" | awk '{print $1}'
  fi
}

# verify_go_tarball: 按 go.dev 官方 JSON API 的 SHA-256 校验下载的 Go 包.
# (go.dev 不再提供 .sha256 文件, 校验和只能从
# https://go.dev/dl/?mode=json&include=all 取。)
# 校验失败返回 1, 调用方不得安装、不得删旧版 /usr/local/go。
verify_go_tarball() {
  local tarball="$1" json expected actual
  json="$(curl -fsSL 'https://go.dev/dl/?mode=json&include=all')" || return 1
  expected="$(printf '%s' "$json" | python3 -c 'import json,sys
for rel in json.load(sys.stdin):
    for f in rel.get("files", []):
        if f.get("filename") == sys.argv[1]:
            print(f["sha256"]); raise SystemExit(0)' "$tarball" 2>/dev/null || true)"
  if [ -z "$expected" ]; then
    expected="$(printf '%s' "$json" | sed -n "s/.*\"filename\": *\"$tarball\"[^}]*\"sha256\": *\"\([0-9a-f]*\)\".*/\1/p" | head -n1)"
  fi
  [ -n "$expected" ] || return 1
  actual="$(sha256_of "$tarball")"
  [ "$actual" = "$expected" ]
}

# ---------- 0. Docker (首选部署方式, 有则提示, 没有也不失败) ----------
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  step_ok "docker $(docker --version | awk '{print $3}' | tr -d ',') + compose (首选: docker compose up -d)"
else
  step_missing "docker 未找到, 走手动本地环境 (Python + Go + 自备 MySQL 8)"
fi

# ---------- 1. Git (克隆用; 已在仓库里运行时也照常检查) ----------
if command -v git >/dev/null 2>&1; then
  step_ok "git $(git --version | awk '{print $3}')"
else
  step_missing "git 未找到"
  if [ "$CHECK_ONLY" = 1 ]; then
    FAILED=1
  elif [ "$OS" = "Darwin" ] && has_brew; then
    brew install git && step_installed "git" || step_failed "git 安装失败"
  elif has_apt; then
    apt_install git && step_installed "git" || step_failed "git 安装失败"
  else
    step_failed "git 未找到, 请手动安装: https://git-scm.com/downloads"
  fi
fi

# ---------- 2. Python >= 3.9 (Flask 后端) ----------
PY_OK=0
if command -v python3 >/dev/null 2>&1; then
  PY_VER="$(python3 --version 2>&1 | awk '{print $2}')"
  if ver_ge "$PY_VER" "3.9"; then PY_OK=1; step_ok "python3 $PY_VER"; fi
fi
if [ "$PY_OK" = 0 ]; then
  step_missing "python3 >= 3.9 未找到"
  if [ "$CHECK_ONLY" = 1 ]; then
    FAILED=1
  elif [ "$OS" = "Darwin" ] && has_brew; then
    brew install python && step_installed "python3" || step_failed "python3 安装失败"
  elif has_apt; then
    apt_install python3 python3-venv python3-pip && step_installed "python3" || step_failed "python3 安装失败"
  else
    step_failed "python3 >= 3.9 未找到, 请手动安装: https://www.python.org/downloads/"
  fi
  if [ "$CHECK_ONLY" = 0 ] && command -v python3 >/dev/null 2>&1; then
    PY_VER="$(python3 --version 2>&1 | awk '{print $2}')"
    ver_ge "$PY_VER" "3.9" || step_failed "python3 版本过旧 ($PY_VER), 需要 >= 3.9"
  fi
fi

# ---------- 3. Go >= 1.21 (媒体服务, 必选; main.py 无 Go 时退出码 2) ----------
GO_OK=0
for candidate in "$(command -v go 2>/dev/null || true)" /usr/local/go/bin/go; do
  [ -n "$candidate" ] && [ -x "$candidate" ] || continue
  GO_VER="$("$candidate" version 2>/dev/null | awk '{print $3}' | sed 's/^go//')"
  if [ -n "$GO_VER" ] && ver_ge "$GO_VER" "1.21"; then
    GO_OK=1; step_ok "go $GO_VER ($candidate)"; break
  fi
done
if [ "$GO_OK" = 0 ]; then
  step_missing "go >= 1.21 未找到"
  if [ "$CHECK_ONLY" = 1 ]; then
    FAILED=1
  elif [ "$OS" = "Darwin" ] && has_brew; then
    brew install go && step_installed "go" || step_failed "go 安装失败"
  elif has_apt; then
    # 子 shell 里下载安装: 任何一步失败都不影响当前目录.
    # 顺序是下载 -> 校验 SHA-256 -> 通过后才删旧版 /usr/local/go 再解压;
    # 下载失败或校验失败都只报 [FAILED], 不报 [INSTALLED], 旧版原样保留.
    (
      cd /tmp || exit 1
      if ! curl -fsSL -o "$GO_TARBALL" "https://go.dev/dl/$GO_TARBALL"; then
        echo "[FAILED]    go 下载失败, 请手动安装: https://go.dev/dl/"
        exit 1
      fi
      if ! verify_go_tarball "$GO_TARBALL"; then
        echo "[FAILED]    go 下载校验失败 (SHA-256 不符, 可能下载不完整), 未安装, 旧版未动; 请重跑 setup.sh 或手动安装: https://go.dev/dl/"
        exit 1
      fi
      if sudo rm -rf /usr/local/go && sudo tar -C /usr/local -xzf "$GO_TARBALL"; then
        export PATH="$PATH:/usr/local/go/bin"
        ensure_shell_path "/usr/local/go/bin"
        echo "[INSTALLED] go $GO_VERSION (PATH 已写入 $(shell_rc_file), 重开终端生效)"
        exit 0
      else
        echo "[FAILED]    go 安装失败 (解压 /usr/local/go 出错)"
        exit 1
      fi
    ) || FAILED=1
  else
    step_failed "go >= 1.21 未找到, 请手动安装: https://go.dev/dl/"
  fi
fi

# 若 go 只在 /usr/local/go/bin 而不在 PATH, 补进 PATH 供后续步骤使用.
if ! command -v go >/dev/null 2>&1 && [ -x /usr/local/go/bin/go ]; then
  export PATH="$PATH:/usr/local/go/bin"
fi

# ---------- 4. Python 依赖 (虚拟环境 + requirements.txt) ----------
if [ "$CHECK_ONLY" = 1 ]; then
  if [ -d ".venv" ] && [ -x ".venv/bin/python" ]; then
    step_ok ".venv 已存在"
    # 只检查存在不够: 逐个确认包真装上了 (pip show)。
    for pkg in Flask python-dotenv mysql-connector-python gunicorn pytest; do
      if .venv/bin/pip show "$pkg" >/dev/null 2>&1; then
        step_ok "pip show $pkg"
      else
        step_failed "Python 依赖缺失: $pkg (重跑 ./scripts/setup.sh 安装)"
      fi
    done
  else
    step_missing ".venv 不存在 (安装时会创建)"
    FAILED=1
  fi
  if [ -f "requirements.txt" ]; then step_ok "requirements.txt 已就绪"; fi
else
  if [ ! -d ".venv" ]; then
    python3 -m venv .venv && step_installed "虚拟环境 .venv" || step_failed "创建虚拟环境失败"
  else
    step_ok ".venv 已存在"
  fi
  if [ "$FAILED" = 0 ]; then
    .venv/bin/pip install -q -r requirements.txt \
      && step_installed "Python 依赖 (requirements.txt)" \
      || step_failed "pip install -r requirements.txt 失败"
  fi
fi

# ---------- 5. Go 构建验证 (证明工具链 + 模块可用) ----------
if [ "$CHECK_ONLY" = 1 ]; then
  if [ -f "go.mod" ]; then step_ok "go.mod 已就绪 (无外部依赖, 仅标准库)"; fi
  # --check 不是只看文件在不在: 真跑一次 go build, 编过才算通过.
  if command -v go >/dev/null 2>&1; then
    TMP_BUILD="$(mktemp -d)"
    if go build -o "$TMP_BUILD/media-server" ./cmd/media-server >/dev/null 2>&1; then
      step_ok "go build ./cmd/media-server"
    else
      step_failed "go build ./cmd/media-server 失败"
    fi
    rm -rf "$TMP_BUILD"
  fi
else
  if [ "$FAILED" = 0 ]; then
    export PATH="$PATH:/usr/local/go/bin"
    go build -o bin/media-server ./cmd/media-server \
      && step_ok "go build ./cmd/media-server" \
      || step_failed "go build ./cmd/media-server 失败"
  fi
fi

# ---------- 6. .env (不存在则从示例复制; 生产密钥需自行填) ----------
if [ -f ".env" ]; then
  step_ok ".env 已存在"
  # 扫占位符: 含 change-me 的 .env 上生产就是裸奔, --check 直接判失败.
  if grep -q "change-me" .env 2>/dev/null; then
    if [ "$CHECK_ONLY" = 1 ]; then
      step_failed ".env 仍含占位符 change-me, 请填真实值后再部署"
    else
      echo "[WARN]      .env 仍含占位符 change-me, 生产环境请填真实值"
    fi
  fi
elif [ "$CHECK_ONLY" = 1 ]; then
  step_missing ".env 不存在 (安装时会从 .env.example 复制)"
  FAILED=1
else
  cp -n .env.example .env && step_installed ".env (已从 .env.example 复制, 生产环境请填真实 SECRET_KEY)" \
    || step_failed ".env 复制失败"
fi

# ---------- 汇总 ----------
if [ "$FAILED" = 1 ]; then
  echo "setup 未完成: 上面标 [FAILED] / [MISSING] 的步骤需要处理."
  exit 1
fi
if [ "$CHECK_ONLY" = 1 ]; then
  echo "环境检查通过: 全部依赖齐全."
else
  echo "环境就绪. 首选 Docker: 填好 .env 后 docker compose up -d --build; 本地跑则激活虚拟环境 (source .venv/bin/activate), 再按 README.md 运行: python main.py (需自备 MySQL 8, MYSQL_HOST=127.0.0.1)"
fi
exit 0
