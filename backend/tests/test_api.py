"""fuyuxi 接口测试 (pytest, Flask 测试客户端, MySQL 测试库, 无网络).

每个测试用独立清空的 MySQL 测试库; Go 媒体服务不在测试中启动,
因此 /api/health 在测试环境下应返回 503 (Go 不可达), 这也是被测行为.
没有配 MySQL 或连不上时, 全部测试 SKIP (不失败, 不回退到别的数据库).

测试库安全规则: 只认 TEST_DATABASE_URL, 且库名必须以 _test 结尾;
不设 TEST_DATABASE_URL、或库名不对时拒绝运行 (绝不回落到
DATABASE_URL, 绝不 DROP 正式库的表).
配置示例:
  TEST_DATABASE_URL=mysql://user:password@127.0.0.1:3306/fuyuxi_test
作者: Xi (占位)
日期: 2026-12-09
"""

import os
import sys
from pathlib import Path

import pytest

mysql_connector = pytest.importorskip(
    "mysql.connector", reason="mysql-connector-python is not installed"
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app import create_app  # noqa: E402
from backend.config import Config, _parse_mysql_url  # noqa: E402

VALID_BAG_ITEM = {
    "look_id": "xiangyunsha",
    "colourway": "Classic",
    "size": "M",
    "qty": 1,
}

# 建表顺序的反向: 先删子表 (有外键) 再删父表.
TABLES_TO_DROP = [
    "look_regions", "bag_items", "colourways", "looks",
    "materials", "dyes", "craft_steps",
]


def _test_database_url() -> str | None:
    """测试库连接串: 只认 TEST_DATABASE_URL, 不回落到 DATABASE_URL."""
    return os.environ.get("TEST_DATABASE_URL") or None


def _reset_test_database(database_url: str) -> None:
    """连 MySQL 服务器建测试库 (不存在时才建), 再清空全部业务表.

    连不上时抛 mysql.connector.Error, 由 fixture 转为 pytest.skip.
    """
    params = _parse_mysql_url(database_url)
    server = mysql_connector.connect(
        host=params["host"], port=params["port"],
        user=params["user"], password=params["password"],
        connection_timeout=5,
    )
    try:
        cursor = server.cursor()
        cursor.execute(
            f"CREATE DATABASE IF NOT EXISTS `{params['database']}`"
            " CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        cursor.close()
        server.database = params["database"]
        cursor = server.cursor()
        for table in TABLES_TO_DROP:
            cursor.execute(f"DROP TABLE IF EXISTS `{table}`")
        server.commit()
        cursor.close()
    finally:
        server.close()


@pytest.fixture()
def mysql_test_db():
    """每个测试一个清空的 MySQL 测试库; 没配或连不上就 SKIP.

    TEST_DATABASE_URL 未设时 SKIP; 库名不以 _test 结尾时直接 FAIL
    (拒绝运行, 不碰任何非测试库).
    """
    database_url = _test_database_url()
    if database_url is None:
        pytest.skip(
            "No MySQL test database configured: set TEST_DATABASE_URL "
            "(e.g. mysql://user:password@127.0.0.1:3306/fuyuxi_test)."
        )
    database = _parse_mysql_url(database_url)["database"]
    if not database.endswith("_test"):
        pytest.fail(
            "Refusing to run tests: TEST_DATABASE_URL database "
            f"{database!r} must end with '_test'."
        )
    try:
        _reset_test_database(database_url)
    except mysql_connector.Error as exc:
        pytest.skip(f"MySQL test database not reachable: {exc.msg}.")
    return database_url


@pytest.fixture()
def client(mysql_test_db, monkeypatch):
    """每个测试一个全新应用 + 清空的 MySQL 测试库."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-for-pytest-only")
    monkeypatch.setenv("FLASK_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", mysql_test_db)
    app = create_app(Config())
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


def test_craft_steps_numbered_1_to_6(client):
    """工艺步骤按 1..6 编号, 无缺号、无重号."""
    steps = client.get("/api/craft").get_json()["data"]
    assert sorted(step["step"] for step in steps) == [1, 2, 3, 4, 5, 6]


def _connect_test_db(database_url: str):
    """直连 MySQL 测试库 (断言种子/状态用, 不走应用)."""
    params = _parse_mysql_url(database_url)
    return mysql_connector.connect(
        host=params["host"], port=params["port"],
        user=params["user"], password=params["password"],
        database=params["database"], connection_timeout=5,
    )


def _execute_test_db(mysql_test_db, sql, params=()):
    """直连测试库执行一条写 SQL (改状态/价格用)."""
    connection = _connect_test_db(mysql_test_db)
    cursor = connection.cursor()
    cursor.execute(sql, params)
    connection.commit()
    cursor.close()
    connection.close()


def test_seeded_looks_are_published(client, mysql_test_db):
    """种子造型的 status 全是 published, 能在网站上看到."""
    connection = _connect_test_db(mysql_test_db)
    cursor = connection.cursor()
    cursor.execute(
        "SELECT COUNT(*) FROM looks WHERE status = 'published'")
    count = cursor.fetchone()[0]
    cursor.close()
    connection.close()
    assert count == 4


def test_draft_look_hidden_from_looks(client, mysql_test_db):
    """管理后台新建的 draft 造型不在 /api/looks 列表里出现."""
    _execute_test_db(
        mysql_test_db,
        "INSERT INTO looks (id, name, material, description, price_usd,"
        " season, image, sort_order, status) VALUES"
        " ('draft-look', 'Draft Look', 'Xiangyunsha', 'draft', 1,"
        " 'SS27', 'assets/look-xiangyunsha.webp', 99, 'draft')",
    )
    body = client.get("/api/looks").get_json()
    assert body["code"] == 0
    assert len(body["data"]) == 4
    assert "draft-look" not in [look["id"] for look in body["data"]]


def test_bag_post_valid_persists(client, mysql_test_db):
    """POST /api/bag 合法返回 200, 且写入了 MySQL 测试库."""
    response = client.post("/api/bag", json=VALID_BAG_ITEM)
    assert response.status_code == 200
    assert response.get_json()["code"] == 0
    bag = client.get("/api/bag").get_json()["data"]
    assert len(bag) == 1
    assert bag[0]["look_id"] == "xiangyunsha"
    assert bag[0]["qty"] == 1
    assert bag[0]["price_usd"] == 1280
    params = _parse_mysql_url(mysql_test_db)
    connection = mysql_connector.connect(
        host=params["host"], port=params["port"],
        user=params["user"], password=params["password"],
        database=params["database"], connection_timeout=5,
    )
    cursor = connection.cursor()
    cursor.execute("SELECT COUNT(*) FROM bag_items")
    count = cursor.fetchone()[0]
    cursor.close()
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


def test_bag_post_draft_look_400(client, mysql_test_db):
    """POST /api/bag 草稿造型返回 400 (草稿不能买)."""
    _execute_test_db(
        mysql_test_db,
        "INSERT INTO looks (id, name, material, description, price_usd,"
        " season, image, sort_order, status) VALUES"
        " ('draft-look', 'Draft Look', 'Xiangyunsha', 'draft', 1,"
        " 'SS27', 'assets/look-xiangyunsha.webp', 99, 'draft')",
    )
    response = client.post("/api/bag", json={
        "look_id": "draft-look", "colourway": "Classic",
        "size": "M", "qty": 1})
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_bag_post_invalid_colourway_400(client):
    """POST /api/bag 不属于该造型的换色名返回 400."""
    response = client.post("/api/bag", json={
        "look_id": "xiangyunsha", "colourway": "No Such Colour",
        "size": "M", "qty": 1})
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_bag_post_bool_qty_400(client):
    """POST /api/bag qty=true (布尔值) 返回 400, 不当成 1."""
    response = client.post("/api/bag", json={
        "look_id": "xiangyunsha", "colourway": "Classic",
        "size": "M", "qty": True})
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_bag_merge_qty_cap_400(client):
    """同一条目合并数量超 99 返回 400, 袋中数量保持 99."""
    assert client.post("/api/bag", json=dict(VALID_BAG_ITEM,
                                             qty=99)).status_code == 200
    response = client.post("/api/bag", json=dict(VALID_BAG_ITEM, qty=1))
    assert response.status_code == 400
    assert response.get_json()["code"] == 400
    bag = client.get("/api/bag").get_json()["data"]
    assert len(bag) == 1
    assert bag[0]["qty"] == 99


def test_bag_merge_refreshes_price(client, mysql_test_db):
    """合并时刷新单价为当前售价 (改价后追加, 袋中单价跟着变)."""
    assert client.post("/api/bag", json=VALID_BAG_ITEM).status_code == 200
    _execute_test_db(
        mysql_test_db,
        "UPDATE looks SET price_usd = 100 WHERE id = 'xiangyunsha'")
    assert client.post("/api/bag", json=VALID_BAG_ITEM).status_code == 200
    bag = client.get("/api/bag").get_json()["data"]
    assert len(bag) == 1
    assert bag[0]["qty"] == 2
    assert bag[0]["price_usd"] == 100


def test_bag_item_unavailable_when_draft(client, mysql_test_db):
    """袋中条目的造型被下架后, 条目保留但标 available=false."""
    assert client.post("/api/bag", json=VALID_BAG_ITEM).status_code == 200
    _execute_test_db(
        mysql_test_db,
        "UPDATE looks SET status = 'draft' WHERE id = 'xiangyunsha'")
    bag = client.get("/api/bag").get_json()["data"]
    assert len(bag) == 1
    assert bag[0]["available"] is False


def test_bag_delete_one(client):
    """DELETE /api/bag/<id> 删一条, 返回删除后的购物袋."""
    assert client.post("/api/bag", json=VALID_BAG_ITEM).status_code == 200
    assert client.post("/api/bag", json=dict(
        VALID_BAG_ITEM, size="L")).status_code == 200
    bag = client.get("/api/bag").get_json()["data"]
    assert len(bag) == 2
    item_id = bag[0]["id"]
    response = client.delete(f"/api/bag/{item_id}")
    assert response.status_code == 200
    remaining = response.get_json()["data"]
    assert len(remaining) == 1
    assert remaining[0]["id"] != item_id
    assert client.get("/api/bag").get_json()["data"] == remaining


def test_bag_delete_unknown_404(client):
    """DELETE /api/bag/<不存在的 id> 返回 404 JSON."""
    response = client.delete("/api/bag/999999")
    assert response.status_code == 404
    assert response.get_json()["code"] == 404


def test_bag_delete_all(client):
    """DELETE /api/bag 清空购物袋, 返回空列表."""
    assert client.post("/api/bag", json=VALID_BAG_ITEM).status_code == 200
    assert client.post("/api/bag", json=dict(
        VALID_BAG_ITEM, size="L")).status_code == 200
    response = client.delete("/api/bag")
    assert response.status_code == 200
    assert response.get_json()["data"] == []
    assert client.get("/api/bag").get_json()["data"] == []


def test_method_not_allowed_405_json(client):
    """路径存在、方法不对时返回 405 JSON 信封 (不是 HTML)."""
    response = client.post("/api/looks")
    assert response.status_code == 405
    body = response.get_json()
    assert body["code"] == 405
    assert body["message"] == "Method not allowed"


def test_malformed_body_400_json(client):
    """请求体不是 JSON 对象时返回 400 JSON 信封 (不是 HTML)."""
    response = client.post(
        "/api/bag", data="{not json",
        content_type="application/json")
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_contact(client):
    """GET /api/contact 返回 WhatsApp 号码与 Telegram 用户名."""
    response = client.get("/api/contact")
    assert response.status_code == 200
    body = response.get_json()
    assert body["code"] == 0
    assert set(body["data"]) == {"whatsapp_number", "telegram_username"}


def test_unknown_route_404_json(client):
    """未知路径返回 404 JSON 信封, 不泄露堆栈."""
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert response.get_json()["code"] == 404


def test_bag_persists_across_restart(mysql_test_db, monkeypatch):
    """重启应用后购物袋仍在, 且种子数据不重复 (造型仍为 4 个)."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-for-pytest-only")
    monkeypatch.setenv("FLASK_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", mysql_test_db)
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
