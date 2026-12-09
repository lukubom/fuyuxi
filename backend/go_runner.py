"""fuyuxi Go 媒体服务生命周期管理.

唯一职责: 启动镜像内预编译好的二进制 -> 等 /healthz 健康.
二进制由 Dockerfile 构建阶段编入镜像, 运行时不在本机构建.
任一步失败即以退出码 2 退出, 绝不只启动 Flask.
作者: Xi (占位)
日期: 2026-12-09
"""

import logging
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from .config import Config

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Go 健康检查: 最长等待 15 秒, 每 0.5 秒轮询一次 (命名常量).
GO_HEALTH_WAIT_SECONDS = 15.0
GO_HEALTH_POLL_SECONDS = 0.5


def _fail(message: str) -> "SystemExit":
    """打印单行错误到 stderr 并以非零码退出."""
    print(f"ERROR: {message}", file=sys.stderr)
    return SystemExit(2)


def ensure_go_media_server(config: Config) -> subprocess.Popen:
    """启动预编译的 Go 媒体服务, 等 /healthz 健康后返回进程句柄.

    二进制已在镜像构建阶段编好, 这里只负责启动与健康检查;
    缺失时提示重建镜像.
    """
    binary = PROJECT_ROOT / config.go_media_bin
    if not binary.exists():
        raise _fail(
            f"Go media server binary not found: {binary}. "
            "Rebuild the image with: docker compose up -d --build"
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
