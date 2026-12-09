# fuyuxi

## 克隆

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
```

## 配置

```bash
cp -n .env.example .env   # -n: 已有 .env 时不覆盖, 避免丢掉已填好的密钥
python -c "import secrets; print(secrets.token_hex(32))"
```

## 运行 (Docker, 首选)

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f app
```

## 打开

```bash
curl http://localhost:5000/health
curl http://localhost:5000/api/looks
```

## 停止

```bash
docker compose down
docker compose down -v
```

## 本地运行 (无 Docker 时备用, 三种方式三选一, 不要按顺序全跑)

### 方式 A: 一键启动 (推荐)

```bash
./scripts/run.sh
```

### 方式 B: 手动分步

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp -n .env.example .env   # -n: 已有 .env 时不覆盖, 避免丢掉已填好的密钥
go build -o bin/media-server ./cmd/media-server   # 先编 Go 二进制, main.py 启动时必用
python main.py
```

### 方式 C: 只跑 Go 媒体服务 (调试媒体服务时用, 不起 Flask)

```bash
go build -o bin/media-server ./cmd/media-server
GO_MEDIA_PORT=8081 GO_MEDIA_DIR=web/assets ./bin/media-server
```

## 检查

```bash
go build -o bin/media-server ./cmd/media-server
python3 -m py_compile main.py backend/*.py backend/services/*.py backend/seed/*.py backend/tests/*.py
# pytest 没有 TEST_DATABASE_URL 时自动 SKIP (等于没测); 先按下面配好再跑:
TEST_DATABASE_URL=mysql://fuyuxi:change-me@127.0.0.1:3306/fuyuxi_test python3 -m pytest backend/tests/test_api.py -v
# 注意: 密码用 .env 里 MYSQL_PASSWORD 的真实值替换 change-me;
# 库名必须以 _test 结尾, 否则测试直接 FAIL。
```
