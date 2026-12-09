#!/usr/bin/env python3
"""fuyuxi 主程序入口.

用途: 加载 .env, 必选启动 Go 媒体服务 (后端 Go + Python 双组件),
再创建 Flask 应用, 在 HOST:PORT 上提供服务 (容器内为 0.0.0.0:5000).
Go 二进制由镜像构建阶段编好, 缺失或健康检查超时时直接退出.
Go 生命周期全部在 backend/go_runner.py, 本文件只做组装与启动.
作者: Xi (占位)
日期: 2026-12-08
"""

import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from backend.app import create_app  # noqa: E402
from backend.config import Config  # noqa: E402
from backend.go_runner import ensure_go_media_server  # noqa: E402

logger = logging.getLogger(__name__)


def main() -> None:
    """程序入口: 配置日志, 必选启动 Go 服务, 再运行 Flask."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    try:
        config = Config()
    except ValueError as exc:
        # 生产环境未配真实 SECRET_KEY: 拒绝启动, 不输出堆栈.
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
    go_proc = ensure_go_media_server(config)
    try:
        # create_app() 也在 try 里: 它一旦抛错, finally 仍会停掉 Go,
        # 不留孤儿进程.
        app = create_app(config)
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
