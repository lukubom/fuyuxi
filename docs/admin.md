# fuyuxi 管理后台

商品管理后台, B2B 风格, 只做商品相关: 造型、配色、圈选区域、上架/下架。
数据库 (MySQL) 是唯一事实来源: 后台写库, 网站前端每次从 `/api/*` 读库渲染。

## 打开与登录

```bash
docker compose up -d --build   # 或本地 python main.py
```

浏览器打开 `http://127.0.0.1:5000/admin`, 未登录会跳到 `/admin/login`。
账号密码只从 `.env` 里的 `ADMIN_USERNAME` / `ADMIN_PASSWORD` 读
(见 `.env.example`, 占位符, 生产环境必须改掉); 代码与数据库里都没有账号密码。
登录失败只显示「用户名或密码错误」, 不透露是哪边错。

## 两种新建 (二选一)

- **新配色**: `/admin/products/new?type=colourway` — 选一个已有造型,
  加一个换色 (名称 + 图片)。只写 `colourways` 表一行。
- **全新款型**: `/admin/products/new?type=look` — 填 slug、名称、主面料、
  季节、价格、描述、主图。新建默认为草稿; 可在主图上圈选区域
  (部位/面料/颜色/备注), 造型 + 区域在**一个事务**里一起写入,
  要么全成功, 要么全回滚, 不会出现半边写入。

注意: 造型表里没有尺码列, 尺码固定是 S/M/L/XL (见 `backend/seed/common.py`)。

## 上架流程

1. 上传一张模特穿衣服的照片 (webp/jpg/png, ≤10 MB)。
   文件存到 `web/assets/uploads/`, 数据库只存相对路径
   `assets/uploads/<文件名>`; 上传文件是运行时数据, 不进 Git。
2. 在照片上拖动鼠标画框 (可画多个, 点框选中, 右侧填部位/面料/颜色/备注,
   可删除框), 点「保存全部区域」一次写入 `look_regions` 表。
3. 点「发布」: `looks.status` 从 `draft` 改 `published`,
   造型出现在网站 Looks (`GET /api/looks` 只返回 published)。
   点「下架」改回 `draft`, 造型从网站消失。

## 删除

删造型只删 `looks` 一行; 换色、圈选区域、购物袋条目由数据库外键
`ON DELETE CASCADE` 级联删除, 前端与购物袋里不会残留。

## 路由与接口

页面路由 (打开与登录, 不要求已登录):

| 方法与路径 | 作用 |
| --- | --- |
| `POST /admin/login` | 表单提交用户名与密码登录, 成功进 `/admin`, 失败回 `/admin/login?error=1` |
| `GET /admin/logout` | 清 session, 回登录页 |

注意: `/admin/products/new?type=colourway` 与 `?type=look` 里的 `type`
是前端 JS 读的查询参数, 后端只有一条 `GET /admin/products/new` 路由,
不按 `type` 分路由; 新建页按 `type` 渲染两种表单。

API 接口 (全部要求登录, 未登录返回 401 JSON):

| 方法与路径 | 作用 |
| --- | --- |
| `GET /api/admin/looks` | 全部造型 (draft + published), 带配色数与区域数 |
| `POST /api/admin/looks` | 新建造型 (造型 + 换色 + 区域, 一个事务) |
| `GET/PATCH/DELETE /api/admin/looks/<id>` | 详情 / 更新字段 / 删除 |
| `POST /api/admin/looks/<id>/status` | 上架/下架 `{"status": "published" \| "draft"}` |
| `GET/POST /api/admin/looks/<id>/colourways` | 换色列表 / 新配色 |
| `PATCH/DELETE /api/admin/colourways/<id>` | 更新 / 删除换色 |
| `GET/POST /api/admin/looks/<id>/regions` | 区域列表 / 批量保存 (一次替换全部) |
| `DELETE /api/admin/regions/<id>` | 删除单个区域 |
| `POST /api/admin/upload` | 上传图片 (multipart, 字段名 `file`) |

写接口统一返回 `{code, message, data}` 信封, 校验失败返回 400。

## 测试

```bash
# 密码用 .env 里 MYSQL_PASSWORD 的真实值替换 change-me;
# 库名必须以 _test 结尾, 否则测试直接 FAIL。
# Docker 方式: compose 把 MySQL 只映射到 127.0.0.1:3306, 本机测试可用。
TEST_DATABASE_URL=mysql://fuyuxi:change-me@127.0.0.1:3306/fuyuxi_test \
  python3 -m pytest backend/tests/test_admin.py -v
```

没配 MySQL 或连不上时测试自动 SKIP, 不回退到别的数据库。

## 上传图备份

上传图存在 `web/assets/uploads/`, 不进 Git; Docker 下该目录挂在
命名卷 `uploads_data` 上, 镜像重建、容器删除后数据仍在,
但 `docker compose down -v` 会连卷一起删掉, 删之前先备份:

```bash
# Docker: 打包备份 (恢复时解压回同一目录即可)
docker compose exec app tar -czf /tmp/uploads-backup.tar.gz -C /app/web/assets/uploads .
docker compose cp app:/tmp/uploads-backup.tar.gz ./uploads-backup.tar.gz
# 本地: 直接复制目录
cp -r web/assets/uploads web/assets/uploads-backup
```
