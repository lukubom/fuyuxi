# fuyuxi

## 克隆

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
```

## 安装

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 配置

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

## 构建

```bash
go build -o bin/media-server ./cmd/media-server
python3 -m py_compile main.py backend/*.py backend/services/*.py backend/seed/*.py backend/tests/*.py
```

## 运行

```bash
python main.py
./scripts/run.sh
scripts\run.bat
GO_MEDIA_PORT=8081 GO_MEDIA_DIR=web/assets ./bin/media-server
```
