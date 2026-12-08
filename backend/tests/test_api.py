"""fuyuxi 接口测试 (pytest, Flask 测试客户端, 临时 SQLite, 无网络).

每个测试用独立的临时数据库文件; Go 媒体服务不在测试中启动,
因此 /api/health 在测试环境下应返回 503 (Go 不可达), 这也是被测行为.
作者: Xi (占位)
日期: 2026-12-08
"""

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app import create_app  # noqa: E402
from backend.config import Config  # noqa: E402

VALID_BAG_ITEM = {
    "look_id": "xiangyunsha",
    "colourway": "Classic",
    "size": "M",
    "qty": 1,
}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """每个测试一个全新应用 + 临时数据库文件."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-for-pytest-only")
    monkeypatch.setenv("FLASK_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    config = Config()
    app = create_app(config)
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def test_health_ok(client):
    """GET /health 返回 200 纯文本 ok."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.data == b"ok"


def test_api_health_degraded_without_go(client):
    """Go 未启动时 /api/health 返回 503 JSON (go_media down)."""
    response = client.get("/api/health")
    assert response.status_code == 503
    body = response.get_json()
    assert body["code"] == 503
    assert body["data"]["go_media"] == "down"


def test_looks_returns_four(client):
    """GET /api/looks 返回 4 个造型, 字段与价格与原来一致."""
    response = client.get("/api/looks")
    assert response.status_code == 200
    body = response.get_json()
    assert body["code"] == 0
    looks = body["data"]
    assert len(looks) == 4
    assert [look["id"] for look in looks] == [
        "xiangyunsha", "atlas-silk", "song-brocade", "hualuo",
    ]
    assert [look["price_usd"] for look in looks] == [1280, 980, 1180, 1080]
    assert looks[0]["season"] == "SS27"
    assert looks[0]["sizes"] == ["S", "M", "L", "XL"]
    assert len(looks[0]["colourways"]) == 2


def test_materials_dyes_craft_counts(client):
    """面料 4 种、染料 7 种、工艺 6 道."""
    assert len(client.get("/api/materials").get_json()["data"]) == 4
    assert len(client.get("/api/dyes").get_json()["data"]) == 7
    assert len(client.get("/api/craft").get_json()["data"]) == 6


def test_bag_post_valid_persists(client, tmp_path):
    """POST /api/bag 合法返回 200, 且写入了数据库文件."""
    response = client.post("/api/bag", json=VALID_BAG_ITEM)
    assert response.status_code == 200
    assert response.get_json()["code"] == 0
    bag = client.get("/api/bag").get_json()["data"]
    assert len(bag) == 1
    assert bag[0]["look_id"] == "xiangyunsha"
    assert bag[0]["qty"] == 1
    assert bag[0]["price_usd"] == 1280
    connection = sqlite3.connect(str(tmp_path / "test.db"))
    count = connection.execute("SELECT COUNT(*) FROM bag_items").fetchone()[0]
    connection.close()
    assert count == 1


def test_bag_post_invalid_look_400(client):
    """POST /api/bag 未知 look_id 返回 400 JSON."""
    response = client.post("/api/bag", json={"look_id": "nope", "size": "M"})
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_bag_post_invalid_size_400(client):
    """POST /api/bag 非法尺码返回 400 JSON."""
    response = client.post(
        "/api/bag", json={"look_id": "xiangyunsha", "size": "XXL"})
    assert response.status_code == 400


def test_unknown_route_404_json(client):
    """未知路径返回 404 JSON 信封, 不泄露堆栈."""
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert response.get_json()["code"] == 404


def test_bag_persists_across_restart(tmp_path, monkeypatch):
    """重启应用后购物袋仍在, 且种子数据不重复 (造型仍为 4 个)."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-for-pytest-only")
    monkeypatch.setenv("FLASK_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    app_one = create_app(Config())
    with app_one.test_client() as first_client:
        assert first_client.post("/api/bag", json=VALID_BAG_ITEM).status_code == 200
    app_two = create_app(Config())
    with app_two.test_client() as second_client:
        bag = second_client.get("/api/bag").get_json()["data"]
        assert len(bag) == 1
        assert bag[0]["look_id"] == "xiangyunsha"
        looks = second_client.get("/api/looks").get_json()["data"]
        assert len(looks) == 4
