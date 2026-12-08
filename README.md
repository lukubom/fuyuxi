# fuyuxi

## 克隆

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
```

## 配置

```bash
cp .env.example .env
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

## 本地运行 (无 Docker 时备用)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
./scripts/run.sh
GO_MEDIA_PORT=8081 GO_MEDIA_DIR=web/assets ./bin/media-server
```

## 检查

```bash
go build -o bin/media-server ./cmd/media-server
python3 -m py_compile main.py backend/*.py backend/services/*.py backend/seed/*.py backend/tests/*.py
python3 -m pytest backend/tests/test_api.py -v
```
