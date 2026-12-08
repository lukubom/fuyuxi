# fuyuxi

## 克隆

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
```

## 安装

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 构建

```bash
go -C go build -o ../bin/media-server .
python3 -m py_compile main.py backend/*.py backend/services/*.py backend/data/*.py backend/tests/*.py
```

## 测试

```bash
python -m pytest backend/tests/
```

## 运行

```bash
python main.py
```

```bash
./scripts/run.sh
```

```bash
scripts\run.bat
```

## 检查

```bash
curl http://127.0.0.1:5000/
curl http://127.0.0.1:5000/health
curl http://127.0.0.1:5000/api/health
curl http://127.0.0.1:5000/api/looks
curl http://127.0.0.1:5000/api/materials
curl http://127.0.0.1:5000/api/dyes
curl http://127.0.0.1:5000/api/craft
curl http://127.0.0.1:5000/api/bag
curl -X POST http://127.0.0.1:5000/api/bag -H "Content-Type: application/json" -d '{"look_id": "xiangyunsha", "colourway": "Classic", "size": "M", "qty": 1}'
ls data/
curl http://127.0.0.1:8081/healthz
curl -r 0-1023 http://127.0.0.1:8081/home-seg1.mp4 -o /tmp/part.mp4
```

## Go

```bash
GO_MEDIA_PORT=8081 GO_MEDIA_DIR=web/assets ./bin/media-server
gofmt -l go/
go -C go vet ./...
go -C go test ./...
```

## 提交

```bash
git status
git add .
git commit -m "fuyuxi"
git push
```
