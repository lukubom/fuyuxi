"""fuyuxi Go 媒体服务生命周期管理.

唯一职责: 找 go 工具链 -> 按需构建 -> 启动子进程 -> 等 /healthz 健康.
任一步失败即以退出码 2 退出, 绝不只启动 Flask.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from .config import Config

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GO_CMD_DIR = PROJECT_ROOT / "cmd" / "media-server"
GO_INTERNAL_DIR = PROJECT_ROOT / "internal" / "media"
GO_MOD_FILE = PROJECT_ROOT / "go.mod"

# Go 健康检查: 最长等待 15 秒, 每 0.5 秒轮询一次 (命名常量).
GO_HEALTH_WAIT_SECONDS = 15.0
GO_HEALTH_POLL_SECONDS = 0.5


def _fail(message: str) -> "SystemExit":
    """打印单行错误到 stderr 并以非零码退出."""
    print(f"ERROR: {message}", file=sys.stderr)
    return SystemExit(2)


def _go_binary_is_stale(binary: Path, sources: list[Path]) -> bool:
    """二进制缺失, 或任一 Go 源码比二进制新, 即判定为过期."""
    if not binary.exists():
        return True
    binary_mtime = binary.stat().st_mtime
    return any(src.stat().st_mtime > binary_mtime for src in sources if src.exists())


def ensure_go_media_server(config: Config) -> subprocess.Popen:
    """必选启动 Go 媒体服务.

    顺序: 二进制已就绪时直接启动 (不需要 go 工具链, Docker 运行时
    镜像里只有编好的二进制); 只有需要构建时才检查 go 工具链 ->
    按需构建 -> 启动子进程 -> 等健康检查.
    """
    binary = PROJECT_ROOT / config.go_media_bin
    go_sources = (
        sorted(GO_CMD_DIR.glob("*.go"))
        + sorted(GO_INTERNAL_DIR.glob("*.go"))
        + [GO_MOD_FILE]
    )
    needs_build = config.go_build_on_start and _go_binary_is_stale(binary, go_sources)
    if needs_build:
        go_tool = shutil.which("go")
        if go_tool is None:
            raise _fail("Go toolchain not found. Install Go 1.21+ (https://go.dev/dl/) and retry.")
        logger.info(
            "Building Go media server: go build -o %s ./cmd/media-server (in repo root)",
            binary,
        )
        binary.parent.mkdir(parents=True, exist_ok=True)
        # go.mod 在项目根目录, 构建以项目根目录为工作目录.
        build = subprocess.run(
            ["go", "build", "-o", str(binary), "./cmd/media-server"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
        )
        if build.returncode != 0:
            logger.error("Go build failed: %s", build.stderr.strip())
            last_line = build.stderr.strip().splitlines()[-1] if build.stderr.strip() else "unknown error"
            raise _fail(f"Go build failed: {last_line}")
        logger.info("Go media server built: %s", binary)
    elif not binary.exists():
        raise _fail(
            f"Go media server binary not found: {binary}. "
            "Set GO_BUILD_ON_START=true or run: go build -o bin/media-server ./cmd/media-server"
        )
    env = os.environ.copy()
    env["GO_MEDIA_PORT"] = str(config.go_media_port)
    env["GO_MEDIA_DIR"] = str(PROJECT_ROOT / config.go_media_dir)
    proc = subprocess.Popen(
        [str(binary)], env=env,
        # stdout 直接丢弃: Go 每个请求都记日志, PIPE 不读会攒满 64KB
        # 缓冲区堵死媒体服务; stderr 同样丢弃 (与 stdout 合并无意义).
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    health_url = f"{config.go_media_url}/healthz"
    deadline = time.monotonic() + GO_HEALTH_WAIT_SECONDS
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise _fail(f"Go media server exited early (code {proc.returncode}).")
        try:
            with urllib.request.urlopen(health_url, timeout=2) as response:
                if response.status == 200:
                    logger.info("Go media server healthy: %s", health_url)
                    return proc
        except OSError:
            time.sleep(GO_HEALTH_POLL_SECONDS)
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    raise _fail(f"Go media server did not become healthy in {GO_HEALTH_WAIT_SECONDS:.0f}s: {health_url}")
