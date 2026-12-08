"""fuyuxi 后端包: Flask 应用工厂、配置、路由与 API.

分层 (只允许向下依赖, 不得循环):
routes / api (控制器) -> services (服务层) -> data (数据层),
配置在 config.py, 错误模型在 errors.py, Go 生命周期在 go_runner.py.
作者: Xi (占位)
日期: 2026-12-08
"""

from .app import create_app

__all__ = ["create_app"]
