# fuyuxi

## 克隆

```bash
git clone https://github.com/lukubom/fuyuxi.git
cd fuyuxi
```

## 配置

```bash
cp .env.example .env # 复制环境变量
python -c "import secrets; print(secrets.token_hex(32))"  # 生成 SECRET_KEY
```

必须修改 `.env` 里的占位值：`SECRET_KEY`、`MYSQL_PASSWORD`、`MYSQL_ROOT_PASSWORD`、

## 启动（唯一方式）

```bash
docker compose up -d --build
docker compose ps

```

## 打开

```bash
curl http://localhost:5000/health
curl http://localhost:5000/api/looks
# 管理后台: http://127.0.0.1:5000/admin
```
