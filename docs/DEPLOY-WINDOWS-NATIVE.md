# PATHOS Windows 原生部署清单（路线 B · 无 Docker）

依据：docs/DEPLOYMENT.md、compose.yaml、scripts/Start-PATHOS.ps1、backend/app/preview.py、backend/app/db.py。
服务器已有 PostgreSQL 17（GENESIS 在用），前端直接上传已构建的 frontend/dist，服务器不装 Node。

## 0. 前提

- Windows Server + PowerShell 7（pwsh）
- PostgreSQL 17 已在用；需要 PostGIS 3.6（没有则安装与 PG17 匹配的 OSGeo PostGIS bundle，再 CREATE EXTENSION）
- Python 3.12（`py -3.12` 可用）
- 出网：底图瓦片 Esri、WHO 周期同步需要联网
- 本机没有 Docker。被阻验收项（如实记录）：compose config --quiet/build/up 未执行；容器卷备份恢复未验收；TLS/反向代理仅有方案、未实测

## 1. 打包上传（在本机 E: 执行）

```powershell
$stage = 'E:\PATHOS-upload'
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force $stage | Out-Null
robocopy E:\AI-Platform\PATHOS\backend $stage\backend /E /XD .venv .pytest_cache __pycache__
robocopy E:\AI-Platform\PATHOS\data $stage\data /E
robocopy E:\AI-Platform\PATHOS\frontend\dist $stage\frontend\dist /E
robocopy E:\AI-Platform\PATHOS\scripts $stage\scripts /E
Copy-Item E:\AI-Platform\PATHOS\.env.example $stage\
Compress-Archive -Path $stage\* -DestinationPath E:\PATHOS-server.zip -Force
```

robocopy 退出码 0–7 均属成功。上传 zip 到服务器，解压到例如 `D:\PATHOS`（结构：backend/、frontend/dist/、data/、scripts/、.env.example）。dist 必须落在 `frontend/dist`，preview.py 的静态根是项目根下的 `frontend/dist`。

不传：`.env`、`.runtime/`、`node_modules/`、`backend/.venv/`、`storage/`、备份。

## 2. 建库（psql 以 superuser 执行）

先确认 GENESIS 的 PG17 实际监听端口（默认 5432；若不同，第 3 步 DATABASE_URL 同步改）。

```sql
CREATE ROLE pathos LOGIN PASSWORD '换成URL安全随机密码';
CREATE DATABASE pathos OWNER pathos;
\c pathos
CREATE EXTENSION IF NOT EXISTS postgis;
SELECT PostGIS_Version();
```

若 `postgis` 扩展不可用：先装 PostGIS bundle，再执行上面的 CREATE EXTENSION。

## 3. 建 .env（服务器项目根，与 backend 同级）

```powershell
Copy-Item .env.example .env
```

编辑 .env：把 `DATABASE_URL`、`STORAGE_ROOT` 两行行首的 `#` 删掉（db.py 跳过注释行，不删会回退默认 `pathos:pathos@localhost:5432` 而连不上库）。原生模式不读取 `POSTGRES_PASSWORD`。最终至少三行（密码用字母数字，URL 安全；令牌另生成一个）：

```
DATABASE_URL=postgresql+psycopg://pathos:你的密码@localhost:5432/pathos
STORAGE_ROOT=D:/PATHOS/storage
PATHOS_API_TOKEN=你的随机研究令牌
```

- 生成随机值：`[guid]::NewGuid().ToString('N')`
- 创建 `D:\PATHOS\storage` 目录（上传文件与科研结果持久化在这里，注意备份）
- 密码/令牌只放 .env，不进源码包

## 4. venv 与依赖（backend 目录）

```powershell
cd D:\PATHOS\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

没有 `py` launcher 时用 `python -3.12` 或 GENESIS 现有 Python 的绝对路径（版本须 3.12）。

## 5. 迁移 + 种子 + 导入（幂等，可重跑）

```powershell
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.catalog_seed
.\.venv\Scripts\python -m app.covid ..\data\WHO-COVID-19-weekly.csv
.\.venv\Scripts\python -m app.geography
```

geography 首次导入（171 国家几何、中国省级、JHU 归档）需观察耗时。

## 6. 启动（绑回环）

主服务（前端页面 + API 同源，preview 挂载 dist 并服务 /api）：

```powershell
cd D:\PATHOS\backend
.\.venv\Scripts\python -m uvicorn app.preview:app --host 127.0.0.1 --port 5180
```

WHO 同步服务（单独常驻，周期刷新）：

```powershell
.\.venv\Scripts\python -m app.sync_service
```

可选纯 API（不带页面）：

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8011
```

建议用计划任务或 NSSM 常驻（GENESIS 已有计划任务先例），日志重定向到文件。

## 7. 健康检查与验收

```powershell
Invoke-RestMethod http://127.0.0.1:5180/api/health/database
Invoke-RestMethod http://127.0.0.1:5180/api/atlas/source-status
```

浏览器打开 `http://127.0.0.1:5180`，逐页点验：地图 2D/3D、国家/省级、疾病页、人体五层、显微（上传/ROI/导出/恢复）、科研台（回测/SEIR/档案）；重启服务后复查数据仍在。

## 8. 端口

| 端口 | 用途 | 绑定 |
| --- | --- | --- |
| 5180 | 生产预览：页面 + API 同源 | 127.0.0.1 |
| 8011 | 可选纯 API（/docs） | 127.0.0.1 |
| 5432 | PostgreSQL | 本机 |

## 9. TLS / 反向代理提醒

- 5180/8011 只绑回环，不直接对公网开放。
- 对外：域名 + Nginx/Caddy + TLS，反代到 `http://127.0.0.1:5180`，保持研究令牌鉴权。
- 当前是单用户令牌模型，不适合作为多用户上传托管服务；该用途需账号/权限设计。

## 10. 备份与恢复

- 文件：`D:\PATHOS\storage` 定期备份。
- 库：`pg_dump` 定期备份。
- 恢复：先停止写入 → 备份目标 → 恢复到独立空库和新目录 → 核验数据库/文件关联与哈希 → 再切换。
- 本机原生演练证据见 docs/native-restore-validation.json；容器卷备份/TLS 未验收，见 docs/PREDEPLOY.json。
