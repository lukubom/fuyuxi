"""fuyuxi 管理后台测试 (pytest, Flask 测试客户端, MySQL 测试库, 无网络).

测登录 (错密码 / 对密码 / 未登录拦截)、新建造型的事务性
(造型 + 换色 + 区域一次写入、非法区域全部回滚)、删除级联
(换色 / 区域 / 购物袋条目随造型一起消失) 与上架/下架。
每个测试用独立清空的 MySQL 测试库; 没有配 MySQL 或连不上时,
全部测试 SKIP (不失败, 不回退到别的数据库, 更不用 SQLite)。

测试库安全规则: 只认 TEST_DATABASE_URL, 且库名必须以 _test 结尾;
不设 TEST_DATABASE_URL、或库名不对时拒绝运行 (绝不回落到
DATABASE_URL, 绝不 DROP 正式库的表).
配置示例:
  TEST_DATABASE_URL=mysql://user:password@127.0.0.1:3306/fuyuxi_test
作者: Xi (占位)
日期: 2026-12-09
"""

import io
import os
import sys
from pathlib import Path

import pytest

mysql_connector = pytest.importorskip(
    "mysql.connector", reason="mysql-connector-python is not installed"
)

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend import admin as admin_module  # noqa: E402
from backend.app import create_app  # noqa: E402
from backend.config import Config, _parse_mysql_url  # noqa: E402

# 测试专用管理员账号 (只存在于测试进程的环境变量里, 不是真实账号).
TEST_ADMIN_USERNAME = "test-admin"
TEST_ADMIN_PASSWORD = "test-admin-password-only"

VALID_LOOK = {
    "id": "test-look",
    "name": "Test Look",
    "material": "Xiangyunsha",
    "description": "Created by test_admin.py.",
    "price_usd": 100,
    "season": "SS27",
    "image": "assets/look-xiangyunsha.webp",
    "colourways": [
        {"name": "Classic", "image": "assets/look-xiangyunsha.webp"},
    ],
    "regions": [
        {"x": 10, "y": 10, "w": 20, "h": 15,
         "part": "袖口", "fabric": "香云纱", "color": "靛蓝", "note": None},
    ],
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
    """每个测试一个全新应用 + 清空的 MySQL 测试库 (未登录)."""
    monkeypatch.setenv("SECRET_KEY", "test-secret-for-pytest-only")
    monkeypatch.setenv("FLASK_ENV", "testing")
    monkeypatch.setenv("DATABASE_URL", mysql_test_db)
    monkeypatch.setenv("ADMIN_USERNAME", TEST_ADMIN_USERNAME)
    monkeypatch.setenv("ADMIN_PASSWORD", TEST_ADMIN_PASSWORD)
    # 登录失败锁定计数是进程级内存: 每个测试开始前清掉, 互不干扰.
    admin_module._FAILED_LOGIN_ATTEMPTS.clear()
    app = create_app(Config())
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture()
def admin_client(client):
    """已登录的测试客户端 (表单登录成功后复用同一 session).

    登录后访问一次 /admin 拿到 CSRF cookie; 写操作要随
    X-CSRF-Token 头回传 (见 _csrf_headers).
    """
    response = client.post("/admin/login", data={
        "username": TEST_ADMIN_USERNAME,
        "password": TEST_ADMIN_PASSWORD,
    })
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin")
    assert client.get("/admin").status_code == 200
    return client


def _csrf_headers(test_client):
    """已登录客户端的 CSRF 请求头 (从 /admin 下发的 cookie 里取)."""
    cookie = test_client.get_cookie("csrf_token")
    assert cookie is not None
    return {"X-CSRF-Token": cookie.value}


def _connect_test_db(database_url: str):
    """直连 MySQL 测试库 (断言行数用, 不走应用)."""
    params = _parse_mysql_url(database_url)
    return mysql_connector.connect(
        host=params["host"], port=params["port"],
        user=params["user"], password=params["password"],
        database=params["database"], connection_timeout=5,
    )


def _count_where(mysql_test_db, table, where, params):
    """直连测试库数行 (断言事务与级联用)."""
    connection = _connect_test_db(mysql_test_db)
    cursor = connection.cursor()
    cursor.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", params)
    count = cursor.fetchone()[0]
    cursor.close()
    connection.close()
    return count


def _fetch_one(mysql_test_db, sql, params):
    """直连测试库取一行 (断言字段值用)."""
    connection = _connect_test_db(mysql_test_db)
    cursor = connection.cursor(dictionary=True)
    cursor.execute(sql, params)
    row = cursor.fetchone()
    cursor.close()
    connection.close()
    return row


def test_admin_api_requires_login(client):
    """未登录时 /api/admin/* 返回 401 JSON (不跳登录页)."""
    response = client.get("/api/admin/looks")
    assert response.status_code == 401
    body = response.get_json()
    assert body["code"] == 401


def test_admin_page_redirects_to_login(client):
    """未登录时 /admin 重定向到 /admin/login."""
    response = client.get("/admin")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/login")


def test_admin_html_gated_when_logged_out(client):
    """未登录时直接取 /admin.html 也重定向到登录页 (静态直出不绕过)."""
    response = client.get("/admin.html")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/login")


def test_admin_login_html_stays_public(client):
    """登录页本身保持公开: 未登录也能打开 /admin-login.html."""
    assert client.get("/admin-login.html").status_code == 200


def test_admin_html_served_when_logged_in(admin_client):
    """已登录时 /admin.html 返回 200 (后台单页应用)."""
    assert admin_client.get("/admin.html").status_code == 200


def test_login_wrong_password(client):
    """错密码: 回登录页 ?error=1, 且之后仍未登录 (401)."""
    response = client.post("/admin/login", data={
        "username": TEST_ADMIN_USERNAME,
        "password": "wrong-password",
    })
    assert response.status_code == 302
    assert "/admin/login?error=1" in response.headers["Location"]
    assert client.get("/api/admin/looks").status_code == 401


def test_login_wrong_username_same_response(client):
    """错用户名与错密码的响应完全一样 (不透露哪边错)."""
    wrong_user = client.post("/admin/login", data={
        "username": "no-such-user", "password": TEST_ADMIN_PASSWORD,
    })
    wrong_password = client.post("/admin/login", data={
        "username": TEST_ADMIN_USERNAME, "password": "wrong-password",
    })
    assert wrong_user.status_code == wrong_password.status_code == 302
    assert (wrong_user.headers["Location"]
            == wrong_password.headers["Location"])


def test_login_lockout_after_five_failures(client):
    """同一 (IP, 用户名) 连续失败 5 次后锁定: 对密码也不给进."""
    for _ in range(5):
        response = client.post("/admin/login", data={
            "username": TEST_ADMIN_USERNAME,
            "password": "wrong-password",
        })
        assert response.status_code == 302
    response = client.post("/admin/login", data={
        "username": TEST_ADMIN_USERNAME,
        "password": TEST_ADMIN_PASSWORD,
    })
    assert response.status_code == 302
    assert "/admin/login?error=1" in response.headers["Location"]
    assert client.get("/api/admin/looks").status_code == 401


def test_login_correct_credentials(admin_client):
    """对密码: 登录成功, 之后 /api/admin/looks 返回 200."""
    response = admin_client.get("/api/admin/looks")
    assert response.status_code == 200
    body = response.get_json()
    assert body["code"] == 0
    assert len(body["data"]) == 4  # 种子造型


def test_logout_post_clears_session(admin_client):
    """POST 退出后 /api/admin/* 再次返回 401."""
    response = admin_client.post("/admin/logout")
    assert response.status_code == 302
    assert admin_client.get("/api/admin/looks").status_code == 401


def test_logout_get_does_not_log_out(admin_client):
    """GET /admin/logout 不退出: 只回登录页, 登录态原样保留."""
    response = admin_client.get("/admin/logout")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/admin/login")
    assert admin_client.get("/api/admin/looks").status_code == 200


def test_admin_api_csrf_required(admin_client):
    """已登录但无 CSRF 头时, 写操作返回 403 JSON."""
    response = admin_client.post("/api/admin/looks", json=VALID_LOOK)
    assert response.status_code == 403
    assert response.get_json()["code"] == 403
    response = admin_client.post("/api/admin/looks", json=VALID_LOOK,
                                 headers={"X-CSRF-Token": "wrong-token"})
    assert response.status_code == 403


def test_create_look_transaction(admin_client, mysql_test_db):
    """一次新建写入造型 + 换色 + 区域三张表 (一个事务)."""
    response = admin_client.post("/api/admin/looks", json=VALID_LOOK,
                                 headers=_csrf_headers(admin_client))
    assert response.status_code == 201
    body = response.get_json()
    assert body["code"] == 0
    assert body["data"]["id"] == "test-look"
    assert body["data"]["status"] == "draft"  # 新建默认草稿
    assert len(body["data"]["colourways"]) == 1
    assert len(body["data"]["regions"]) == 1
    assert _count_where(mysql_test_db, "looks", "id = %s",
                        ("test-look",)) == 1
    assert _count_where(mysql_test_db, "colourways", "look_id = %s",
                        ("test-look",)) == 1
    assert _count_where(mysql_test_db, "look_regions", "look_id = %s",
                        ("test-look",)) == 1
    # 草稿不在网站列表里.
    public = admin_client.get("/api/looks").get_json()["data"]
    assert "test-look" not in [look["id"] for look in public]


def test_create_look_duplicate_id_409(admin_client):
    """重复 id 新建返回 409 (不是 400)."""
    assert admin_client.post(
        "/api/admin/looks", json=VALID_LOOK,
        headers=_csrf_headers(admin_client)).status_code == 201
    response = admin_client.post(
        "/api/admin/looks", json=VALID_LOOK,
        headers=_csrf_headers(admin_client))
    assert response.status_code == 409
    assert response.get_json()["code"] == 409


def test_create_look_region_with_colourway_tmp_id(admin_client,
                                                  mysql_test_db):
    """新建时区域可用 colourway_tmp_id 引用同请求的换色."""
    payload = dict(VALID_LOOK)
    payload["colourways"] = [
        {"tmp_id": "cw-1", "name": "Classic",
         "image": "assets/look-xiangyunsha.webp"},
    ]
    payload["regions"] = [
        dict(VALID_LOOK["regions"][0], colourway_tmp_id="cw-1"),
    ]
    response = admin_client.post("/api/admin/looks", json=payload,
                                 headers=_csrf_headers(admin_client))
    assert response.status_code == 201
    region = response.get_json()["data"]["regions"][0]
    colourway = response.get_json()["data"]["colourways"][0]
    assert region["colourway_id"] == colourway["id"]
    assert region["colourway_id"] is not None
    row = _fetch_one(mysql_test_db,
                     "SELECT colourway_id FROM look_regions WHERE look_id = %s",
                     ("test-look",))
    assert row["colourway_id"] == colourway["id"]


def test_create_look_invalid_region_rolls_back(admin_client, mysql_test_db):
    """区域坐标非法 (x=150): 返回 400, 且造型/换色/区域一行都没写."""
    payload = dict(VALID_LOOK)
    payload["regions"] = [dict(VALID_LOOK["regions"][0], x=150)]
    response = admin_client.post("/api/admin/looks", json=payload,
                                 headers=_csrf_headers(admin_client))
    assert response.status_code == 400
    assert response.get_json()["code"] == 400
    assert _count_where(mysql_test_db, "looks", "id = %s",
                        ("test-look",)) == 0
    assert _count_where(mysql_test_db, "colourways", "look_id = %s",
                        ("test-look",)) == 0
    assert _count_where(mysql_test_db, "look_regions", "look_id = %s",
                        ("test-look",)) == 0


def test_create_look_season_too_long_400(admin_client):
    """season 超 32 字符返回 400 (列是 VARCHAR(32))."""
    payload = dict(VALID_LOOK, season="S" * 33)
    response = admin_client.post("/api/admin/looks", json=payload,
                                 headers=_csrf_headers(admin_client))
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_create_colourway(admin_client, mysql_test_db):
    """新配色: 给已有造型加一个换色."""
    response = admin_client.post(
        "/api/admin/looks/xiangyunsha/colourways",
        json={"name": "Test Colour",
              "image": "assets/look-xiangyunsha.webp"},
        headers=_csrf_headers(admin_client))
    assert response.status_code == 201
    assert response.get_json()["data"]["name"] == "Test Colour"
    assert _count_where(mysql_test_db, "colourways", "look_id = %s",
                        ("xiangyunsha",)) == 3  # 种子 2 个 + 新 1 个


def test_update_look_status_via_patch(admin_client):
    """PATCH 造型时也可直接改 status (与 /status 接口等效)."""
    admin_client.post("/api/admin/looks", json=VALID_LOOK,
                      headers=_csrf_headers(admin_client))
    response = admin_client.patch(
        "/api/admin/looks/test-look", json={"status": "published"},
        headers=_csrf_headers(admin_client))
    assert response.status_code == 200
    assert response.get_json()["data"]["status"] == "published"
    public_ids = [look["id"] for look in
                  admin_client.get("/api/looks").get_json()["data"]]
    assert "test-look" in public_ids


def test_publish_unpublish_flow(admin_client):
    """上架/下架: status 改 published 后网站可见, 改回 draft 后消失."""
    admin_client.post("/api/admin/looks", json=VALID_LOOK,
                      headers=_csrf_headers(admin_client))
    public_ids = [look["id"] for look in
                  admin_client.get("/api/looks").get_json()["data"]]
    assert "test-look" not in public_ids
    response = admin_client.post("/api/admin/looks/test-look/status",
                                 json={"status": "published"},
                                 headers=_csrf_headers(admin_client))
    assert response.status_code == 200
    assert response.get_json()["data"]["status"] == "published"
    public_ids = [look["id"] for look in
                  admin_client.get("/api/looks").get_json()["data"]]
    assert "test-look" in public_ids
    admin_client.post("/api/admin/looks/test-look/status",
                      json={"status": "draft"},
                      headers=_csrf_headers(admin_client))
    public_ids = [look["id"] for look in
                  admin_client.get("/api/looks").get_json()["data"]]
    assert "test-look" not in public_ids


def test_delete_look_cascades(admin_client, mysql_test_db):
    """删造型: 换色、区域、购物袋条目由外键级联删除, 不残留."""
    admin_client.post("/api/admin/looks", json=VALID_LOOK,
                      headers=_csrf_headers(admin_client))
    # 草稿不能进购物袋: 先上架再加.
    admin_client.post("/api/admin/looks/test-look/status",
                      json={"status": "published"},
                      headers=_csrf_headers(admin_client))
    bag = admin_client.post("/api/bag", json={
        "look_id": "test-look", "colourway": "Classic",
        "size": "M", "qty": 1})
    assert bag.status_code == 200
    assert _count_where(mysql_test_db, "bag_items", "look_id = %s",
                        ("test-look",)) == 1
    response = admin_client.delete(
        "/api/admin/looks/test-look",
        headers=_csrf_headers(admin_client))
    assert response.status_code == 200
    assert _count_where(mysql_test_db, "looks", "id = %s",
                        ("test-look",)) == 0
    assert _count_where(mysql_test_db, "colourways", "look_id = %s",
                        ("test-look",)) == 0
    assert _count_where(mysql_test_db, "look_regions", "look_id = %s",
                        ("test-look",)) == 0
    assert _count_where(mysql_test_db, "bag_items", "look_id = %s",
                        ("test-look",)) == 0


def test_upload_rejects_non_image(admin_client):
    """上传非图片 (txt) 返回 400."""
    response = admin_client.post("/api/admin/upload", data={
        "file": (io.BytesIO(b"not an image"), "evil.txt"),
    }, content_type="multipart/form-data",
        headers=_csrf_headers(admin_client))
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_upload_rejects_extension_content_mismatch(admin_client):
    """扩展名是 png、内容却是 JPEG 魔数时返回 400."""
    response = admin_client.post("/api/admin/upload", data={
        "file": (io.BytesIO(b"\xff\xd8\xfffake-jpeg"), "test.png"),
    }, content_type="multipart/form-data",
        headers=_csrf_headers(admin_client))
    assert response.status_code == 400
    assert response.get_json()["code"] == 400


def test_upload_accepts_png(admin_client):
    """上传 png 成功, 返回 assets/uploads/ 路径, 文件落盘后删掉."""
    response = admin_client.post("/api/admin/upload", data={
        "file": (io.BytesIO(b"\x89PNG\r\n\x1a\nfake-png"), "test.png"),
    }, content_type="multipart/form-data",
        headers=_csrf_headers(admin_client))
    assert response.status_code == 200
    path = response.get_json()["data"]["path"]
    assert path.startswith("assets/uploads/")
    assert path.endswith(".png")
    saved = Path(__file__).resolve().parents[2] / "web" / path
    try:
        assert saved.exists()
    finally:
        if saved.exists():
            saved.unlink()  # 测试不留运行时文件
