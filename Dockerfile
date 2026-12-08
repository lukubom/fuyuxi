# fuyuxi Docker 镜像 (多阶段构建, 无密钥 baked in)
# 阶段 1: 用 Go 1.21 编译媒体服务二进制;
# 阶段 2: Python 3.12 slim 运行 Flask + 已编好的 Go 二进制.
# Go 媒体服务不拆成单独容器: main.py 在 app 容器内启动 Go 子进程
# (同一容器内走 127.0.0.1:8081), 少一次跨容器网络跳转, 健康检查
# 与原来本地跑法一致. MySQL 是 compose 里的独立 mysql 服务.
# 构建: docker compose build / docker build -t fuyuxi .
# 运行: docker compose up -d (见 docker-compose.yml 与 README.md).

# ---------- 阶段 1: 编译 Go 媒体服务 ----------
FROM golang:1.21-bookworm AS go-build
WORKDIR /build
COPY go.mod ./
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -o /build/bin/media-server ./cmd/media-server

# ---------- 阶段 2: Python 运行时 ----------
FROM python:3.12-slim-bookworm
WORKDIR /app

# Python 依赖 (含 mysql-connector-python, 不装 MySQL 服务器).
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# 应用代码 + 前端静态资源 + 已编好的 Go 二进制.
# 注意: .dockerignore 已排除 .env / .venv / .git / bin/,
# 真实密钥永远不会被 COPY 进镜像.
COPY main.py ./
COPY backend/ ./backend/
COPY web/ ./web/
COPY --from=go-build /build/bin/media-server ./bin/media-server
# 二进制 mtime 必须新于 Go 源码, 否则 main.py 启动时会误判过期
# 并尝试重新构建 (运行时镜像里没有 go 工具链).
RUN touch ./bin/media-server

ENV PYTHONUNBUFFERED=1 \
    GO_BUILD_ON_START=false \
    HOST=0.0.0.0 \
    PORT=5000
EXPOSE 5000

# 非 root 运行 (5000/8081 均大于 1024, 不需要 root).
RUN useradd -m app && chown -R app:app /app
USER app

# main.py: 先启动 Go 媒体服务 (子进程), 再跑 Flask.
CMD ["python", "main.py"]
