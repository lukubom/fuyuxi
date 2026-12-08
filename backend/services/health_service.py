"""fuyuxi 健康检查服务: 检查必选 Go 媒体服务是否可达.

作者: Xi (占位)
日期: 2026-12-08
"""

import urllib.request

from ..config import GO_HEALTH_TIMEOUT_SECONDS, Config


def check_go_media(config: Config) -> tuple[bool, str]:
    """检查 Go 媒体服务 /healthz, 返回 (是否正常, 服务地址)."""
    url = config.go_media_url
    try:
        with urllib.request.urlopen(f"{url}/healthz", timeout=GO_HEALTH_TIMEOUT_SECONDS) as response:
            return response.status == 200, url
    except OSError:
        return False, url
