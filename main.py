#!/usr/bin/env python3
"""fuyuxi 主程序入口.

用途: 加载 .env, 必选启动 Go 媒体服务 (后端 Go + Python 双组件),
再创建 Flask 应用, 在本机 HOST:PORT 上运行开发服务器.
Go 缺失、构建失败或健康检查超时时直接退出, 绝不只跑 Flask.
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

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from backend.app import create_app  # noqa: E402
from backend.config import Config  # noqa: E402

logger = logging.getLogger(__name__)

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

    顺序: 检查 go 工具链 -> 按需构建 -> 启动子进程 -> 等健康检查.
    任一步失败即退出 (非零码), 不会只启动 Flask.
    """
    go_tool = shutil.which("go")
    if go_tool is None:
        raise _fail("Go toolchain not found. Install Go 1.21+ (https://go.dev/dl/) and retry.")
    binary = PROJECT_ROOT / config.go_media_bin
    go_sources = sorted((PROJECT_ROOT / "go").glob("*.go")) + [PROJECT_ROOT / "go" / "go.mod"]
    if config.go_build_on_start and _go_binary_is_stale(binary, go_sources):
        logger.info("Building Go media server: go build -o %s . (in go/)", binary)
        binary.parent.mkdir(parents=True, exist_ok=True)
        # go.mod 在 go/ 子目录下, 构建必须以 go/ 为工作目录.
        build = subprocess.run(
            ["go", "build", "-o", str(binary), "."],
            cwd=str(PROJECT_ROOT / "go"),
            capture_output=True,
            text=True,
        )
        if build.returncode != 0:
            logger.error("Go build failed: %s", build.stderr.strip())
            raise _fail(f"Go build failed: {build.stderr.strip().splitlines()[-1] if build.stderr.strip() else 'unknown error'}")
        logger.info("Go media server built: %s", binary)
    elif not binary.exists():
        raise _fail(f"Go media server binary not found: {binary}. Set GO_BUILD_ON_START=true or run: go -C go build -o ../bin/media-server .")
    env = os.environ.copy()
    env["GO_MEDIA_PORT"] = str(config.go_media_port)
    env["GO_MEDIA_DIR"] = str(PROJECT_ROOT / config.go_media_dir)
    proc = subprocess.Popen(
        [str(binary)], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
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


def main() -> None:
    """程序入口: 配置日志, 必选启动 Go 服务, 再运行 Flask 开发服务器."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    config = Config()
    go_proc = ensure_go_media_server(config)
    app = create_app(config)
    try:
        # 唯一允许的 print: 启动提示行, 其余日志一律走 logging.
        print(f"fuyuxi running at http://{config.host}:{config.port} "
              f"(env={config.flask_env}, go_media={config.go_media_url})")
        # use_reloader=False: 重载器会让 main.py 执行两次, 导致 Go 服务
        # 被重复启动; 调试器仍可用, 只关闭自动重载.
        app.run(host=config.host, port=config.port, debug=config.debug,
                use_reloader=False)
    finally:
        go_proc.terminate()
        logger.info("Go 媒体服务已停止.")


if __name__ == "__main__":
    main()
