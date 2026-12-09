# fuyuxi Docker 镜像 (多阶段构建, 无密钥 baked in)
# 阶段 1: 用 Go 1.21.13 编译媒体服务二进制;
# 阶段 2: Python 3.12 slim 运行 Flask + 已编好的 Go 二进制.
# Go 媒体服务不拆成单独容器: main.py 在 app 容器内启动 Go 子进程
# (同一容器内走 127.0.0.1:8081), 少一次跨容器网络跳转, 健康检查
# 与原来本地跑法一致. MySQL 是 compose 里的独立 mysql 服务.
# 构建: docker compose build / docker build -t fuyuxi .
# 运行: docker compose up -d (见 docker-compose.yml 与 README.md).
#
# 镜像加速: 基础镜像默认走国内源 docker.m.daocloud.io (DaoCloud),
# pip 默认走清华 PyPI. 三者都可在 .env 覆盖 (见 .env.example /
# docker-compose.yml 的 build.args), 源不可用时改回官方即可.

# 基础镜像 ARG 必须在第一个 FROM 之前声明 (全局作用域); 声明在某个
# stage 内部的 ARG 对后面的 FROM 不可见, 会报 "base name should not be blank".
# 值由 compose build.args 传入, 独立 docker build 时用这里的国内源默认值.
ARG GO_BASE_IMAGE=docker.m.daocloud.io/library/golang:1.21.13-bookworm
ARG PY_BASE_IMAGE=docker.m.daocloud.io/library/python:3.12-slim-bookworm
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

# ---------- 阶段 1: 编译 Go 媒体服务 ----------
FROM ${GO_BASE_IMAGE} AS go-build
WORKDIR /build
COPY go.mod ./
COPY cmd/ ./cmd/
COPY internal/ ./internal/
RUN CGO_ENABLED=0 go build -o /build/bin/media-server ./cmd/media-server

# ---------- 阶段 2: Python 运行时 ----------
FROM ${PY_BASE_IMAGE}
WORKDIR /app

# Python 依赖 (含 mysql-connector-python, 不装 MySQL 服务器).
# 默认走清华 PyPI 源; stage 内重新声明 ARG 继承全局值 (compose 可覆盖).
ARG PIP_INDEX_URL
COPY requirements.txt ./
RUN pip install --no-cache-dir -i "${PIP_INDEX_URL}" -r requirements.txt

# 应用代码 + 前端静态资源 + 已编好的 Go 二进制.
# 注意: .dockerignore 已排除 .env / .venv / .git / bin/,
# 真实密钥永远不会被 COPY 进镜像.
COPY main.py ./
COPY backend/ ./backend/
COPY web/ ./web/
COPY --from=go-build /build/bin/media-server ./bin/media-server
# 注意: 不再 touch 二进制改 mtime —— main.py 按源码与二进制的
# mtime 判断是否过期, 构建产物 mtime 天然新于 COPY 进来的源码,
# 人工 touch 会掩盖真正过期的二进制.

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=5000
EXPOSE 5000

# 非 root 运行 (5000/8081 均大于 1024, 不需要 root).
RUN useradd -m app && chown -R app:app /app
USER app

# 健康检查: Flask /health 返回纯文本 ok.
HEALTHCHECK --interval=10s --timeout=5s --retries=5 --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/health', timeout=5)"

# 唯一入口: python main.py。main.py 必选启动 Go 媒体服务, 再运行 Flask,
# 监听 HOST:PORT (compose 固定为 0.0.0.0:5000)。不再区分开发/生产入口。
CMD ["python", "main.py"]
