# fuyuxi 环境依赖

先装环境，再跑项目。一个命令就够：有就用，没有就装。

## 一个命令 (Docker, 首选)

```bash
cp .env.example .env
# 填 .env: SECRET_KEY 换成随机长字符串, MYSQL_PASSWORD 与
# MYSQL_ROOT_PASSWORD 换成真实密码. DATABASE_URL 默认是注释掉的,
# 留空/注释时自动按 MYSQL_* 拼出连接, 不用填; 只有需要自定义连接
# (如连另一台 MySQL) 时才取消注释, 且密码须与 MYSQL_PASSWORD 一致.
docker compose up -d --build
```

只检查不安装：

```bash
docker compose config
./scripts/setup.sh --check
```

`docker compose up -d` 会起两个容器: `app` (Flask + Go 媒体服务)
和 `mysql` (MySQL 8, 数据存在命名卷 `mysql_data`)。MySQL 只映射
回环地址 `127.0.0.1:3306` (本机测试连库用, 局域网/外网连不上),
app 容器内走内部网络访问 `mysql` 服务。首次启动自动建库建表播种。
查看状态与日志：

```bash
docker compose ps
docker compose logs -f app
docker compose logs -f mysql
```

## 本地一个命令 (无 Docker 时备用)

```bash
./scripts/setup.sh
```

只检查不安装：

```bash
./scripts/setup.sh --check
```

脚本按顺序检查 git、Python、Go、虚拟环境、`.env`，缺失的就安装，
每一步打印 `[OK]` / `[INSTALLED]` / `[FAILED]`，失败的步骤会汇总
在最后并退出码 1 (不是第一步失败就立刻退出)。
本地跑还需要一台 MySQL 8 (见下表)，脚本不装数据库。

## 前端效果要什么

| 效果 | 需要什么 |
| --- | --- |
| 6 步影片（20 秒，1x 播放） | 浏览器能播 H.264 MP4 视频（`assets/home-seg1.mp4`、`home-seg2.mp4`，1280×720，24fps），支持 ES 模块和 `fetch` |
| Made by Hand 视频 | 同上，`assets/made-by-hand.mp4` |
| 造型图、场景图 | 浏览器支持 WebP（`assets/look-*.webp`），面料图为 PNG（`assets/material-fabrics.png`） |
| 语言切换、中英文德三语 | ES 模块 + `localStorage`（语言存在 `obverse-lang`） |
| 购物袋、搜索、快速查看 | ES 模块 + `localStorage`（购物袋存在 `obverse-bag`）+ `fetch` 请求 `/api/*` |
| 手机版排版 | 支持 `viewport` 的现代移动浏览器 |

浏览器底线：当前版本的 Chrome / Edge / Firefox / Safari 均可。不支持 IE，不需要任何插件。
前端不依赖任何构建工具，也不依赖任何外部图片/视频链接，媒体全在 `web/assets/` 里用相对路径引用。

## 后端效果要什么

| 效果 | 需要什么 |
| --- | --- |
| 页面 + 接口（`/`、`/api/looks`、`/api/bag` 等） | Docker 首选: `docker compose up -d` (镜像里已有 Python 3.12 + Flask)；本地: Python 3.9+ + Flask（`requirements.txt`，见下） |
| 影片断点续播、缓存（Range、Cache-Control） | Flask 静态托管 `web/` (Werkzeug 提供 Range/Cache-Control); Go 媒体服务仍由 `main.py` 必选启动并健康检查 (`/healthz`), 但当前没有 `/assets` 代理到 Go 的路由, 媒体请求不经过 Go。Go 代码里仍实现了 Range/ETag/gzip, 供直接跑 Go 服务时用 (见 `internal/media`) |
| 购物袋重启不丢 | MySQL 8 数据库 `fuyuxi` (Docker 里是 `mysql` 服务 + `mysql_data` 卷；本地需自备 MySQL 8, `MYSQL_HOST=127.0.0.1`), 首次启动自动建表播种 |
| 密钥、数据库地址等敏感信息 | 全部走 `.env`（`SECRET_KEY`、`MYSQL_*`，以及仅在自定义连接时才取消注释的 `DATABASE_URL`），代码里没有真实密钥；生产环境没配 `SECRET_KEY` 时拒绝启动 |

Python 包只有 `requirements.txt` 里的五项：`Flask>=3.0,<4.0`、`python-dotenv>=1.0,<2.0`、`mysql-connector-python>=8.4.0,<9.0`、`gunicorn>=21.0,<22.0`（生产用，`FLASK_ENV=production` 时跑 `wsgi:app`）、`pytest>=8.0,<9.0`。
Go 没有外部依赖，`go.mod` 里没有任何 `require`，只用标准库。

## 装不上时手动装（备用）

脚本装不了某一步时，按这个顺序一个一个装：

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
# 1. Git：https://git-scm.com/downloads
# 2. Python 3.9+：https://www.python.org/downloads/
#    Ubuntu：sudo apt install -y python3 python3-venv python3-pip
# 3. Go 1.21+：https://go.dev/dl/
#    Ubuntu：下载 go1.21.13.linux-amd64.tar.gz，解到 /usr/local/go，把 /usr/local/go/bin 加进 PATH
# 4. MySQL 8：Ubuntu 上 sudo apt install -y mysql-server, 建库建用户:
#    注意: 用户宿主必须写 '127.0.0.1' 而不是 'localhost' —— .env 里
#    MYSQL_HOST=127.0.0.1 走 TCP 连接, 'localhost' 用户只认 Unix 套
#    接字, TCP 连上来会报 Access denied。
#    sudo mysql -e "CREATE DATABASE fuyuxi CHARACTER SET utf8mb4;
#      CREATE USER 'fuyuxi'@'127.0.0.1' IDENTIFIED BY '你的密码';
#      GRANT ALL ON fuyuxi.* TO 'fuyuxi'@'127.0.0.1';"
#    再把 .env 里的 MYSQL_HOST 改为 127.0.0.1, MYSQL_PASSWORD 改为同一密码
# 5. Python 依赖：
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# 6. Go 构建验证：
go build -o bin/media-server ./cmd/media-server
# 7. 启动：
python main.py
```

## 测试

```bash
# 需要一台可达的 MySQL (Docker: docker compose up -d mysql 即可;
# compose 把 MySQL 只映射到 127.0.0.1:3306, 本机测试可用):
# 密码用 .env 里 MYSQL_PASSWORD 的真实值替换 change-me;
# 库名必须以 _test 结尾, 否则测试直接 FAIL。
TEST_DATABASE_URL=mysql://fuyuxi:change-me@127.0.0.1:3306/fuyuxi_test python3 -m pytest backend/tests/test_api.py -v
# 没配 MySQL 或连不上时测试自动 SKIP, 不会失败也不会回退到别的数据库.
```

## 常见问题

1. **启动直接退出码 2，报 Go 找不到。** `go version` 没输出就是 Go 没装好或没加进 PATH，重跑 `./scripts/setup.sh`，或按上面第 3 步手动装。Docker 方式不受此影响（构建阶段已编好）。
2. **报 `ModuleNotFoundError: No module named 'flask'`。** 虚拟环境没激活，先 `source .venv/bin/activate`，再 `pip install -r requirements.txt`。
3. **Ubuntu 上 `pip install` 报 `externally-managed-environment`。** 系统 pip 不允许往系统里装包，必须先建虚拟环境并激活，再装。
4. **app 容器报连不上 MySQL (`Can't connect to MySQL server on 'mysql'` 或 `Access denied`)。** 先看 `docker compose ps` 里 mysql 是否 healthy (`docker compose logs mysql`)；`docker compose up -d` 会等 healthy 才起 app。仍失败先查两点：(1) `.env` 里 `DATABASE_URL` 如果取消了注释, 它的密码须与 `MYSQL_PASSWORD` 一致, 否则改回注释掉 (默认走 `MYSQL_*` 拼出)；(2) `MYSQL_PASSWORD` 须与 mysql 容器首次启动时用的密码一致——容器第一次建好后改 `.env` 里的密码不会生效 (密码已写进 `mysql_data` 卷), 要么改回原来的密码, 要么 `docker compose down -v` 清卷重建 (购物袋数据会丢)。改完后 `docker compose up -d --force-recreate app`。
5. **想彻底清库重建。** `docker compose down -v` 删掉 `mysql_data` 卷，下次启动自动重建并重新播种（购物袋数据会丢）。
