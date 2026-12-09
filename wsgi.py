#!/usr/bin/env python3
"""fuyuxi WSGI 入口 (gunicorn 生产部署用).

`from wsgi import app` 即得完整应用: 先启动必选的 Go 媒体服务,
再创建 Flask 应用. 不在这里启动开发服务器: 部署时由 gunicorn
接管, 如 `gunicorn -w 1 -b 0.0.0.0:5000 wsgi:app`.
导入即启动 Go 是刻意的 (与 main.py 一致: Go 是必选组件,
缺失或不健康时直接退出, 绝不只跑 Flask).
作者: Xi (占位)
日期: 2026-12-09
"""

import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

from backend.app import create_app  # noqa: E402
from backend.config import Config  # noqa: E402
from backend.go_runner import ensure_go_media_server  # noqa: E402

_config = Config()
_go_proc = ensure_go_media_server(_config)
app = create_app(_config)
