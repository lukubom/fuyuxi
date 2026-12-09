"""fuyuxi 统一错误模型.

全站唯一的错误出口: ApiError + JSON 信封 {"code", "message", "data}.
控制器与服务只抛 ApiError, 不在各处手写错误字典.
作者: Xi (占位)
日期: 2026-12-08
"""

from flask import jsonify


class ApiError(Exception):
    """带 HTTP 状态码的业务错误, data 默认为 None."""

    def __init__(self, status: int, message: str, data=None) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.data = data


def ok(data, message: str = "ok", status: int = 200):
    """成功响应封装: {"code": 0, "message": "ok", "data": ...}.

    status 默认为 200; 新建资源时调用方传 201.
    """
    return jsonify({"code": 0, "message": message, "data": data}), status


def error_response(status: int, message: str, data=None):
    """错误响应封装: {"code": status, "message": ..., "data": ...}."""
    return jsonify({"code": status, "message": message, "data": data}), status
