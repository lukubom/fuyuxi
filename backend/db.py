"""fuyuxi 数据库层 (MySQL 8, mysql-connector-python).

职责: 每请求一个连接 (Flask g), 请求结束关闭;
建库建表 (不存在时) 与种子数据 (表空时才写入).
种子来源是 backend/seed/*, 数据模块本身不再被查询服务直接读取.
连接参数来自 backend/config.py 解析后的 DATABASE_URL,
密码只存在内存里, 永不记入日志.
作者: Xi (占位)
日期: 2026-12-09
"""

import json
import logging
import time

import mysql.connector
from flask import current_app, g

logger = logging.getLogger(__name__)

# 启动时等 MySQL 就绪: 最多等 30 秒, 每 3 秒重试一次 (命名常量).
DB_CONNECT_MAX_ATTEMPTS = 10
DB_CONNECT_RETRY_SECONDS = 3

SCHEMA = [
    """
CREATE TABLE IF NOT EXISTS lookbook_data (
    `key` VARCHAR(64) PRIMARY KEY COMMENT '数据块键: looks/cw_data/details/materials/scenes/opts/urls/main_feats/step_starts/dirs/curs/str/clabm/txm',
    payload JSON NOT NULL COMMENT '该数据块的 JSON (完全体 lookbook 的数据源)',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS looks (
    id VARCHAR(64) PRIMARY KEY COMMENT '造型唯一标识 (英文 slug, 如 xiangyunsha; URL 与接口共用)',
    name VARCHAR(255) NOT NULL COMMENT '造型名称',
    material VARCHAR(255) NOT NULL COMMENT '主面料名称',
    description TEXT NOT NULL COMMENT '造型描述',
    price_usd INT NOT NULL COMMENT '售价 (美元, 整数; 当前为占位价)',
    season VARCHAR(32) NOT NULL COMMENT '季节 (如 SS27)',
    image VARCHAR(512) NOT NULL COMMENT '主图相对路径 (web/assets 下)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序 (越小越靠前)',
    status ENUM('draft', 'published') NOT NULL DEFAULT 'published'
        COMMENT '上架状态: draft=草稿 (网站不显示), published=已上架 (默认)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)',
    KEY idx_looks_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS colourways (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '换色自增主键',
    look_id VARCHAR(64) NOT NULL COMMENT '所属造型 id (外键, 删造型时级联删除)',
    name VARCHAR(255) NOT NULL COMMENT '换色名称',
    image VARCHAR(512) NOT NULL COMMENT '换色图片相对路径 (web/assets 下)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)',
    KEY idx_colourways_look_id (look_id),
    FOREIGN KEY (look_id) REFERENCES looks(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS materials (
    id VARCHAR(64) PRIMARY KEY COMMENT '面料唯一标识 (英文 slug)',
    name VARCHAR(255) NOT NULL COMMENT '面料名称',
    description TEXT NOT NULL COMMENT '面料描述',
    image VARCHAR(512) NOT NULL COMMENT '面料图片相对路径 (web/assets 下)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序 (越小越靠前)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS dyes (
    id VARCHAR(64) PRIMARY KEY COMMENT '染料唯一标识 (英文 slug)',
    name VARCHAR(255) NOT NULL COMMENT '染料名称',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序 (越小越靠前)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS craft_steps (
    id VARCHAR(64) PRIMARY KEY COMMENT '工艺步骤唯一标识 (英文 slug)',
    name VARCHAR(255) NOT NULL COMMENT '工艺名称',
    `step` INT NOT NULL COMMENT '工艺序号 (第几道工序)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序 (越小越靠前)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS bag_items (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '购物袋条目自增主键',
    look_id VARCHAR(64) NOT NULL COMMENT '造型 id (外键, 删造型时级联删除)',
    colourway VARCHAR(255) NOT NULL COMMENT '换色名称',
    size VARCHAR(16) NOT NULL COMMENT '尺码 (S/M/L/XL)',
    qty INT NOT NULL COMMENT '数量 (1-99)',
    price_usd INT NOT NULL COMMENT '加入时单价 (美元, 整数)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)',
    KEY idx_bag_items_look_id (look_id),
    UNIQUE KEY uq_bag_items_variant (look_id, colourway, size),
    CONSTRAINT chk_bag_items_qty CHECK (qty BETWEEN 1 AND 99),
    FOREIGN KEY (look_id) REFERENCES looks(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS look_regions (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '区域自增主键',
    look_id VARCHAR(64) NOT NULL COMMENT '所属造型 id (外键, 删造型时级联删除)',
    colourway_id INT NULL COMMENT '所属换色 id (可为空; 为空表示属于整个造型)',
    x DECIMAL(5,2) NOT NULL COMMENT '区域左上角横坐标: 相对图片宽度的百分比 0-100',
    y DECIMAL(5,2) NOT NULL COMMENT '区域左上角纵坐标: 相对图片高度的百分比 0-100',
    w DECIMAL(5,2) NOT NULL COMMENT '区域宽度: 相对图片宽度的百分比 0-100',
    h DECIMAL(5,2) NOT NULL COMMENT '区域高度: 相对图片高度的百分比 0-100',
    part VARCHAR(64) NOT NULL COMMENT '部位 (如 袖口/领口/裙摆)',
    fabric VARCHAR(255) NOT NULL COMMENT '面料',
    color VARCHAR(64) NOT NULL COMMENT '颜色',
    note TEXT NULL COMMENT '备注 (可为空)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间 (自动更新)',
    KEY idx_look_regions_look_id (look_id),
    KEY idx_look_regions_colourway_id (colourway_id),
    CONSTRAINT chk_look_regions_x CHECK (x >= 0 AND x <= 100),
    CONSTRAINT chk_look_regions_y CHECK (y >= 0 AND y <= 100),
    CONSTRAINT chk_look_regions_w CHECK (w >= 0 AND w <= 100),
    CONSTRAINT chk_look_regions_h CHECK (h >= 0 AND h <= 100),
    FOREIGN KEY (look_id) REFERENCES looks(id) ON DELETE CASCADE,
    FOREIGN KEY (colourway_id) REFERENCES colourways(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_looks (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '商品自增主键',
    slug VARCHAR(64) NOT NULL UNIQUE COMMENT '商品标识 (英文 slug, 后台用)',
    collab VARCHAR(120) NOT NULL COMMENT '合作品牌名 (如 Xiangyunsha)',
    name_a VARCHAR(120) NOT NULL DEFAULT '' COMMENT '短名 A (字标上半)',
    name_b VARCHAR(120) NOT NULL DEFAULT '' COMMENT '短名 B (字标下半)',
    season VARCHAR(40) NOT NULL DEFAULT 'SS27' COMMENT '季节',
    pose VARCHAR(40) NOT NULL DEFAULT 'front' COMMENT '姿态',
    base_image VARCHAR(512) NOT NULL DEFAULT '' COMMENT '默认模特图 (颜色未单独配图时用)',
    dim_w INT NULL COMMENT '默认图宽 (px)',
    dim_h INT NULL COMMENT '默认图高 (px)',
    box_x1 DECIMAL(6,4) NULL COMMENT '人物框左上 x (0-1)',
    box_y1 DECIMAL(6,4) NULL COMMENT '人物框左上 y (0-1)',
    box_x2 DECIMAL(6,4) NULL COMMENT '人物框右下 x (0-1)',
    box_y2 DECIMAL(6,4) NULL COMMENT '人物框右下 y (0-1)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序 (越小越靠前)',
    status ENUM('draft', 'published') NOT NULL DEFAULT 'published'
        COMMENT 'draft=草稿 (前台不显示), published=已上架',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    KEY idx_lb_looks_sort (sort_order, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_items (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '单品自增主键',
    look_id INT NOT NULL COMMENT '所属商品 id',
    code VARCHAR(40) NOT NULL DEFAULT '' COMMENT '款号 (如 XS 01)',
    name VARCHAR(255) NOT NULL COMMENT '单品名',
    price DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '售价 (美元)',
    fabric VARCHAR(120) NOT NULL DEFAULT '' COMMENT '面料',
    colour VARCHAR(120) NOT NULL DEFAULT '' COMMENT '默认颜色名',
    tag TEXT NULL COMMENT '一句话卖点',
    `desc` TEXT NULL COMMENT '详细描述',
    comp TEXT NULL COMMENT '成分与洗护',
    x DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '主热点 x (0-1)',
    y DECIMAL(6,4) NOT NULL DEFAULT 0.3 COMMENT '主热点 y (0-1)',
    z DECIMAL(6,2) NOT NULL DEFAULT 2.6 COMMENT '主热点放大倍数',
    side VARCHAR(10) NOT NULL DEFAULT 'right' COMMENT '标签朝向 left/right',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    KEY idx_lb_items_look (look_id, sort_order),
    FOREIGN KEY (look_id) REFERENCES lb_looks(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_colourways (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '颜色自增主键',
    item_id INT NOT NULL COMMENT '所属单品 id',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序 (第 0 个是默认色)',
    name VARCHAR(120) NOT NULL COMMENT '颜色名 (如 Amber Bronze)',
    swatch VARCHAR(20) NOT NULL DEFAULT '#888888' COMMENT '色卡色值 (#rrggbb)',
    image VARCHAR(512) NOT NULL DEFAULT '' COMMENT '该色模特图 (空=用商品默认图)',
    dim_w INT NULL COMMENT '该色图宽 (px)',
    dim_h INT NULL COMMENT '该色图高 (px)',
    box_x1 DECIMAL(6,4) NULL COMMENT '人物框左上 x (0-1)',
    box_y1 DECIMAL(6,4) NULL COMMENT '人物框左上 y (0-1)',
    box_x2 DECIMAL(6,4) NULL COMMENT '人物框右下 x (0-1)',
    box_y2 DECIMAL(6,4) NULL COMMENT '人物框右下 y (0-1)',
    `desc` TEXT NULL COMMENT '该色专属描述 (空=用单品描述)',
    tagline TEXT NULL COMMENT '该色一句话 (热点标签里显示)',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    KEY idx_lb_cw_item (item_id, sort_order),
    FOREIGN KEY (item_id) REFERENCES lb_items(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_variants (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '变体自增主键',
    colourway_id INT NOT NULL COMMENT '所属颜色 id',
    variant_key VARCHAR(20) NOT NULL COMMENT '变体键 (s = 无袖)',
    image VARCHAR(512) NOT NULL DEFAULT '' COMMENT '变体模特图',
    dim_w INT NULL COMMENT '变体图宽 (px)',
    dim_h INT NULL COMMENT '变体图高 (px)',
    box_x1 DECIMAL(6,4) NULL COMMENT '人物框左上 x (0-1)',
    box_y1 DECIMAL(6,4) NULL COMMENT '人物框左上 y (0-1)',
    box_x2 DECIMAL(6,4) NULL COMMENT '人物框右下 x (0-1)',
    box_y2 DECIMAL(6,4) NULL COMMENT '人物框右下 y (0-1)',
    `desc` TEXT NULL COMMENT '变体专属描述',
    tagline TEXT NULL COMMENT '变体一句话',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    UNIQUE KEY uq_lb_variant (colourway_id, variant_key),
    FOREIGN KEY (colourway_id) REFERENCES lb_colourways(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_options (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '定制选项自增主键',
    opt_key VARCHAR(40) NOT NULL UNIQUE COMMENT '选项键 (如 lace / mesh)',
    label VARCHAR(120) NOT NULL COMMENT '选项名 (如 Lace Edge)',
    note TEXT NULL COMMENT '选项说明',
    delta DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '加价 (美元)',
    fx DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '选中后预览聚焦 x (0-1)',
    fy DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '选中后预览聚焦 y (0-1)',
    fz DECIMAL(6,2) NOT NULL DEFAULT 3 COMMENT '选中后预览放大倍数',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_hotspots (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '热点自增主键',
    look_id INT NOT NULL COMMENT '所属商品 id',
    colourway_id INT NULL COMMENT '所属颜色 id (NULL = 默认色)',
    variant_key VARCHAR(20) NULL COMMENT '所属变体键 (NULL = 不限变体)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序',
    zone VARCHAR(80) NOT NULL DEFAULT '' COMMENT '部位 (如 Anchor · Neckline)',
    label VARCHAR(120) NOT NULL COMMENT '热点标题',
    note TEXT NULL COMMENT '热点说明',
    tech JSON NULL COMMENT '技术标签数组',
    option_id INT NULL COMMENT '关联的定制选项 id (可为空)',
    side VARCHAR(10) NOT NULL DEFAULT 'left' COMMENT '标签朝向 left/right',
    x DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '热点 x (0-1, 相对图宽)',
    y DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '热点 y (0-1, 相对图高)',
    z DECIMAL(6,2) NOT NULL DEFAULT 3 COMMENT '点开后的放大倍数',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    KEY idx_lb_hs_look (look_id, colourway_id, variant_key, sort_order),
    FOREIGN KEY (look_id) REFERENCES lb_looks(id) ON DELETE CASCADE,
    FOREIGN KEY (colourway_id) REFERENCES lb_colourways(id) ON DELETE CASCADE,
    FOREIGN KEY (option_id) REFERENCES lb_options(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_feats (
    id INT AUTO_INCREMENT PRIMARY KEY COMMENT '特征标签自增主键',
    look_id INT NOT NULL COMMENT '所属商品 id',
    colourway_id INT NULL COMMENT '所属颜色 id (NULL = 默认色)',
    variant_key VARCHAR(20) NULL COMMENT '所属变体键 (NULL = 不限变体)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序',
    feat VARCHAR(120) NOT NULL COMMENT '特征标签文字',
    KEY idx_lb_feats_look (look_id, colourway_id, variant_key, sort_order),
    FOREIGN KEY (look_id) REFERENCES lb_looks(id) ON DELETE CASCADE,
    FOREIGN KEY (colourway_id) REFERENCES lb_colourways(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_colourway_options (
    colourway_id INT NOT NULL COMMENT '颜色 id',
    option_id INT NOT NULL COMMENT '定制选项 id (lb_options 的模板)',
    sort_order INT NOT NULL DEFAULT 0 COMMENT '展示顺序',
    label VARCHAR(120) NOT NULL COMMENT '该色下的显示名 (同一选项在不同颜色下名字/加价/位置都可能不同)',
    note TEXT NULL COMMENT '该色下的说明',
    delta DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '该色下的加价 (美元, 可为负)',
    fx DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '选中后预览聚焦 x (0-1)',
    fy DECIMAL(6,4) NOT NULL DEFAULT 0.5 COMMENT '选中后预览聚焦 y (0-1)',
    fz DECIMAL(6,2) NOT NULL DEFAULT 3 COMMENT '选中后预览放大倍数',
    PRIMARY KEY (colourway_id, option_id),
    KEY idx_lb_cwo_opt (option_id),
    FOREIGN KEY (colourway_id) REFERENCES lb_colourways(id) ON DELETE CASCADE,
    FOREIGN KEY (option_id) REFERENCES lb_options(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
    """
CREATE TABLE IF NOT EXISTS lb_contact (
    id INT PRIMARY KEY COMMENT '固定为 1 (只有一行)',
    whatsapp_number VARCHAR(40) NOT NULL DEFAULT '' COMMENT 'WhatsApp 号码 (留空=未配置)',
    telegram_username VARCHAR(80) NOT NULL DEFAULT '' COMMENT 'Telegram 用户名 (留空=未配置)',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP COMMENT '最后更新时间',
    CONSTRAINT chk_lb_contact_singleton CHECK (id = 1)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
""",
]


class _Cursor:
    """mysql-connector 游标的薄包装: execute() 返回它, 再调 fetch* 取行.

    行以字典方式访问 (dictionary=True), 服务层继续用 row["列名"] 取值,
    与原来一致. 游标由连接独占复用 (_Connection 只持有一个游标),
    close() 是空操作: 真正的关闭在连接关闭时做.
    """

    def __init__(self, cursor) -> None:  # noqa: ANN001
        self._cursor = cursor

    def fetchone(self):
        """取一行 (字典), 没有行时返回 None."""
        return self._cursor.fetchone()

    def fetchall(self):
        """取全部行 (字典列表)."""
        return self._cursor.fetchall()

    @property
    def lastrowid(self):
        """最后插入行的自增 id."""
        return self._cursor.lastrowid

    def close(self) -> None:
        """空操作: 游标归连接所有, 连接关闭时才关 (见 _Connection)."""


class _Connection:
    """mysql-connector 连接的薄包装, 只暴露服务层用到的接口.

    execute(sql, params) 用 %s 占位符 (MySQL 方言);
    commit() 提交; close() 关闭游标与连接.
    每个连接只持有一个游标并复用: 旧游标不再逐条新建、永不关闭,
    每次 execute 前先排空上一条语句未读完的结果, 连接关闭时统一关.
    """

    def __init__(self, connection) -> None:  # noqa: ANN001
        self._connection = connection
        self._cursor = None

    def execute(self, sql: str, params=()) -> _Cursor:
        """执行一条 SQL, 返回可 fetch 的游标包装."""
        if self._cursor is None:
            self._cursor = self._connection.cursor(dictionary=True)
        else:
            # 上一条语句如有未读完的结果 (如 fetchone 后还剩行),
            # 先排空, 否则复用游标会报 "Unread result found".
            try:
                self._cursor.fetchall()
            except Exception:  # noqa: BLE001, S110
                pass
        self._cursor.execute(sql, params)
        return _Cursor(self._cursor)

    def executescript(self, statements) -> None:
        """逐条执行建表语句 (建表用).

        statements 是语句列表 (见 SCHEMA): 一条一条执行, 不按分号
        切分字符串, COMMENT 里含分号也不会切错.
        """
        for statement in statements:
            statement = statement.strip()
            if statement:
                self.execute(statement)

    def commit(self) -> None:
        """提交当前事务."""
        self._connection.commit()

    def rollback(self) -> None:
        """回滚当前事务."""
        self._connection.rollback()

    def close(self) -> None:
        """关闭游标与连接."""
        if self._cursor is not None:
            try:
                self._cursor.close()
            except Exception:  # noqa: BLE001, S110
                pass
            self._cursor = None
        self._connection.close()


def _connect(params: dict, database: str | None = None) -> _Connection:
    """按连接参数打开一个 MySQL 连接 (行以字典方式访问).

    database 为 None 时不选库 (建库时用).
    """
    connection = mysql.connector.connect(
        host=params["host"],
        port=params["port"],
        user=params["user"],
        password=params["password"],
        database=database,
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
        connection_timeout=5,
    )
    return _Connection(connection)


def get_db() -> _Connection:
    """返回当前请求的数据库连接 (Flask g, 惰性创建, 请求结束关闭)."""
    if "db" in g:
        return g.db
    config = current_app.config["FUYUXI_CONFIG"]
    params = config.mysql_params
    connection = _connect(params, database=params["database"])
    g.db = connection
    return connection


def close_db(error=None):  # noqa: ANN001, ANN202
    """请求结束时关闭数据库连接."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def _ensure_database(params: dict) -> None:
    """库不存在时先建库 (不选库连接, CREATE DATABASE IF NOT EXISTS)."""
    connection = _connect(params, database=None)
    try:
        connection.execute(
            f"CREATE DATABASE IF NOT EXISTS `{params['database']}`"
            " CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
        connection.commit()
    finally:
        connection.close()


def init_db() -> None:
    """建库建表 (不存在时才建), 可重复调用.

    MySQL 刚启动时可能还没就绪 (Docker 里 depends_on 只保证容器
    健康检查通过后才起 app, 但仍可能有竞态), 建库与建表整个流程
    都在重试循环里, 最多重试 30 秒. 某次尝试中途失败时先关掉
    当次的连接 (可能已断), 再睡一会儿重试.
    """
    config = current_app.config["FUYUXI_CONFIG"]
    params = config.mysql_params
    last_error = None
    for attempt in range(1, DB_CONNECT_MAX_ATTEMPTS + 1):
        try:
            _ensure_database(params)
            db = get_db()
            db.executescript(SCHEMA)
            db.commit()
            return
        except mysql.connector.Error as exc:
            last_error = exc
            logger.warning(
                "MySQL not ready yet (attempt %d/%d): %s",
                attempt, DB_CONNECT_MAX_ATTEMPTS, exc.msg,
            )
            close_db()
            if attempt < DB_CONNECT_MAX_ATTEMPTS:
                time.sleep(DB_CONNECT_RETRY_SECONDS)
    raise last_error


def seed_db() -> dict:
    """表空时写入种子数据 (来自 backend/seed/*), 返回各表写入行数.

    种子只在表空时写一次, 重启不会重复插入.
    价格为占位价格 (USD), 待 Xi 确认真实售价后再改.
    种子造型显式写 status='published', 上架可见.
    """
    # 局部导入: 避免 db 与 data 层循环依赖.
    from .seed import CRAFT_STEPS, DYES, LOOKS, MATERIALS
    from .seed.lookbook import LOOKBOOK_DATA

    db = get_db()
    inserted = {"looks": 0, "materials": 0, "dyes": 0, "craft_steps": 0,
                "lookbook_data": 0, "lb_migrated": None}
    try:
        # 完全体 lookbook 数据: 按 key 逐块写入, 已有的 key 不动 (后台改动保留).
        for key, payload in LOOKBOOK_DATA.items():
            if db.execute(
                "SELECT COUNT(*) AS total FROM lookbook_data WHERE `key`=%s",
                (key,),
            ).fetchone()["total"] == 0:
                db.execute(
                    "INSERT INTO lookbook_data (`key`, payload) VALUES (%s, %s)",
                    (key, json.dumps(payload, ensure_ascii=False)),
                )
                inserted["lookbook_data"] += 1
        # 完全体商品: 把 lookbook_data 里的商品 JSON 反推进 lb_* 规范表
        # (幂等: lb_looks 已有数据时跳过, 后台改动不会被覆盖).
        try:
            from .lookbook_store import migrate_from_json
            inserted["lb_migrated"] = migrate_from_json()
        except Exception:  # noqa: BLE001
            logger.exception("lb_* 迁移失败, 前端将回退到 lookbook_data")
        if db.execute("SELECT COUNT(*) AS total FROM looks").fetchone()["total"] == 0:
            for order, look in enumerate(LOOKS):
                db.execute(
                    "INSERT IGNORE INTO looks (id, name, material, description,"
                    " price_usd, season, image, sort_order, status)"
                    " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'published')",
                    (look["id"], look["name"], look["material"],
                     look["description"], look["price_usd"], look["season"],
                     look["image"], order),
                )
                for colourway in look["colourways"]:
                    db.execute(
                        "INSERT IGNORE INTO colourways (look_id, name, image)"
                        " VALUES (%s, %s, %s)",
                        (look["id"], colourway["name"], colourway["image"]),
                    )
                inserted["looks"] += 1
        if db.execute("SELECT COUNT(*) AS total FROM materials").fetchone()["total"] == 0:
            for order, material in enumerate(MATERIALS):
                db.execute(
                    "INSERT IGNORE INTO materials (id, name, description, image, sort_order)"
                    " VALUES (%s, %s, %s, %s, %s)",
                    (material["id"], material["name"],
                     material["description"], material["image"], order),
                )
                inserted["materials"] += 1
        if db.execute("SELECT COUNT(*) AS total FROM dyes").fetchone()["total"] == 0:
            for order, dye in enumerate(DYES):
                db.execute(
                    "INSERT IGNORE INTO dyes (id, name, sort_order) VALUES (%s, %s, %s)",
                    (dye["id"], dye["name"], order),
                )
                inserted["dyes"] += 1
        if db.execute("SELECT COUNT(*) AS total FROM craft_steps").fetchone()["total"] == 0:
            for order, step in enumerate(CRAFT_STEPS):
                db.execute(
                    "INSERT IGNORE INTO craft_steps (id, name, `step`, sort_order)"
                    " VALUES (%s, %s, %s, %s)",
                    (step["id"], step["name"], step["step"], order),
                )
                inserted["craft_steps"] += 1
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("seed_db failed, rolled back")
        raise
    logger.info("seed_db: %s", inserted)
    return inserted
