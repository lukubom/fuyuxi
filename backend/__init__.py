"""fuyuxi 后端包: Flask 应用工厂、配置、路由与 API.

分层: routes(页面控制器) -> api(接口控制器) -> data(数据层),
配置集中在 config.py, 业务逻辑不在模板中.
作者: Xi (占位)
日期: 2026-12-08
"""

from .app import create_app

__all__ = ["create_app"]
