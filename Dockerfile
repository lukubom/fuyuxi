# fuyuxi Docker 镜像 (多阶段构建, 无密钥 baked in)
# 阶段 1: 用 Go 1.21.13 编译媒体服务二进制;
# 阶段 2: Python 3.12 slim 运行 Flask + 已编好的 Go 二进制.
# Go 媒体服务不拆成单独容器: main.py 在 app 容器内启动 Go 子进程
# (同一容器内走 127.0.0.1:8081), 少一次跨容器网络跳转, 健康检查
# 与原来本地跑法一致. MySQL 是 compose 里的独立 mysql 服务.
# 构建: docker compose build / docker build -t fuyuxi .
# 运行: docker compose up -d (见 docker-compose.yml 与 README.md).

# ---------- 阶段 1: 编译 Go 媒体服务 ----------
FROM golang:1.21.13-bookworm AS go-build
WORKDIR /build
COPY go.mod ./
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -o /build/bin/media-server ./cmd/media-server

# ---------- 阶段 2: Python 运行时 ----------
FROM python:3.12-slim-bookworm
WORKDIR /app

# Python 依赖 (含 mysql-connector-python 与 gunicorn, 不装 MySQL 服务器).
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 应用代码 + 前端静态资源 + 已编好的 Go 二进制.
# 注意: .dockerignore 已排除 .env / .venv / .git / bin/,
# 真实密钥永远不会被 COPY 进镜像.
COPY main.py ./
COPY wsgi.py ./
COPY backend/ ./backend/
COPY web/ ./web/
COPY --from=go-build /build/bin/media-server ./bin/media-server
# 注意: 不再 touch 二进制改 mtime —— main.py 按源码与二进制的
# mtime 判断是否过期, 构建产物 mtime 天然新于 COPY 进来的源码,
# 人工 touch 会掩盖真正过期的二进制.

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=5000
# 注意: GO_BUILD_ON_START 不在这里设默认值, 唯一来源是 compose
# (false, 二进制已编好) 与 .env.example (true, 本地运行时用);
# Dockerfile 里设了就会与 compose 的值打架, 以 Dockerfile 为准
# 反而让本地 .env 的 true 失效, 所以这里不设.
EXPOSE 5000

# 非 root 运行 (5000/8081 均大于 1024, 不需要 root).
RUN useradd -m app && chown -R app:app /app
USER app

# 健康检查: Flask /health 返回纯文本 ok.
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=5)"

# 生产 (FLASK_ENV=production) 跑 gunicorn + wsgi:app, 其余跑
# python main.py (开发服务器)。wsgi.py 导入时即启动 Go 媒体服务
# (与 main.py 一致: Go 是必选组件), 所以两种模式都会起 Go。
CMD ["sh", "-c", "if [ \"$FLASK_ENV\" = \"production\" ]; then exec gunicorn --bind \"0.0.0.0:${PORT:-5000}\" wsgi:app; else exec python main.py; fi"]
