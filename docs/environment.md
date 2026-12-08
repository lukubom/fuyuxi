# fuyuxi 环境依赖

先装环境，再跑项目。一个命令就够：有就用，没有就装。

## 一个命令

```bash
# Ubuntu / macOS:
./scripts/setup.sh
# Windows:
scripts\setup.bat
```

只检查不安装：

```bash
./scripts/setup.sh --check
scripts\setup.bat --check
```

脚本按顺序检查 git、Python、Go、虚拟环境、`.env`，缺失的就安装，
每一步打印 `[OK]` / `[INSTALLED]` / `[FAILED]`，失败直接退出并报出步骤名。
Windows 上 Python 和 Go 没有可靠的静默安装，缺失时脚本只给官方下载地址，
手动装完重跑即可。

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
| 页面 + 接口（`/`、`/api/looks`、`/api/bag` 等） | Python 3.9+ + Flask（`requirements.txt`，见下） |
| 影片断点续播、缓存（Range、Cache-Control） | Go 1.21+ 媒体服务，必选，没有 Go 时 `main.py` 直接退出码 2 |
| 购物袋重启不丢 | SQLite 文件 `instance/fuyuxi.db`，Python 标准库 `sqlite3`，不用装数据库服务器，首次启动自动建表播种 |
| 密钥、数据库地址等敏感信息 | 全部走 `.env`（`SECRET_KEY`、`DATABASE_URL`），代码里没有真实密钥；生产环境没配 `SECRET_KEY` 时拒绝启动 |

Python 包只有 `requirements.txt` 里的三项：`Flask>=3.0`、`python-dotenv>=1.0`、`pytest>=8.0`（`gunicorn` 是注释掉的可选项）。
Go 没有外部依赖，`go.mod` 里没有任何 `require`，只用标准库。

## 装不上时手动装（备用）

脚本装不了某一步时，按这个顺序一个一个装：

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
# 1. Git：https://git-scm.com/downloads
# 2. Python 3.9+：https://www.python.org/downloads/（Windows 装时勾选 Add Python to PATH）
#    Ubuntu：sudo apt install -y python3 python3-venv python3-pip
# 3. Go 1.21+：https://go.dev/dl/
#    Ubuntu：下载 go1.21.13.linux-amd64.tar.gz，解到 /usr/local/go，把 /usr/local/go/bin 加进 PATH
# 4. Python 依赖：
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# 5. Go 构建验证：
go build -o bin/media-server ./cmd/media-server
```

## 常见问题

1. **启动直接退出码 2，报 Go 找不到。** `go version` 没输出就是 Go 没装好或没加进 PATH，重跑 `./scripts/setup.sh`，或按上面第 3 步手动装。
2. **报 `ModuleNotFoundError: No module named 'flask'`。** 虚拟环境没激活，先 `source .venv/bin/activate`，再 `pip install -r requirements.txt`。
3. **Ubuntu 上 `pip install` 报 `externally-managed-environment`。** 系统 pip 不允许往系统里装包，必须先建虚拟环境并激活，再装。
