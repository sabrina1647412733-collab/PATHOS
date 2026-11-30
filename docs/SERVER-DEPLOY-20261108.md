# PATHOS 服务器部署指南（2026-11-08）

本指南适用于当前版本：本地账号/服务端会话（方案 B）、显微真值评估、研究证据包、科研回测。

## 0. 一键 PowerShell（推荐）

在已解压的发布包根目录，以管理员 PowerShell 7 运行：

```powershell
Set-ExecutionPolicy Bypass -Scope Process -Force
.\scripts\Deploy-PATHOS-Server.ps1 `
  -InstallRoot C:\PATHOS `
  -PackageZip .\PATHOS-LOCAL-REVIEW-20261108.zip `
  -PgPort 5432 `
  -PgSuperUser postgres `
  -PgSuperPassword '你的postgres密码'
```

脚本会自动创建数据库/角色、写 `.env`、建 venv、安装依赖、执行 `alembic upgrade head`、导入种子数据、注册 `PATHOS-Preview` / `PATHOS-Sync` 计划任务并做健康检查。运行前请确认 PostgreSQL 17 + PostGIS 3.6 已安装，且当前用户是管理员。

## 1. 推荐部署方式

- **Windows Server + 原生部署**：项目原有服务器路线，目录 `C:\PATHOS`，不装 Docker/Node。
- 服务器需要：Windows PowerShell 7、Python 3.12、PostgreSQL 17 + PostGIS 3.6。
- 对外访问：只开放 443（或 80 跳 443），5180/8011 只绑定 `127.0.0.1`，由 Nginx/Caddy 反向代理。

## 2. 准备目录与数据库

假设部署目录为 `C:\PATHOS`。

```powershell
# 解压完整发布包
Expand-Archive .\PATHOS-LOCAL-REVIEW-20261108.zip -DestinationPath C:\PATHOS -Force
```

用 PostgreSQL 超级用户创建数据库：

```sql
CREATE ROLE pathos LOGIN PASSWORD '替换为URL安全随机密码';
CREATE DATABASE pathos OWNER pathos;
\c pathos
CREATE EXTENSION IF NOT EXISTS postgis;
SELECT PostGIS_Version();
```

## 3. 配置 `.env`

在 `C:\PATHOS\.env` 写入：

```ini
DATABASE_URL=postgresql+psycopg://pathos:替换为URL安全随机密码@localhost:5432/pathos
STORAGE_ROOT=C:/PATHOS/storage
PATHOS_API_TOKEN=替换为随机令牌
```

- `DATABASE_URL`、`STORAGE_ROOT` 不能保留 `#` 注释。
- `PATHOS_API_TOKEN` 只用于本地脚本/验收，不给普通使用人。
- 创建 `C:\PATHOS\storage`，该目录必须纳入备份。

## 4. 安装依赖并迁移

```powershell
cd C:\PATHOS\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.catalog_seed
.\.venv\Scripts\python -m app.covid ..\data\WHO-COVID-19-weekly.csv
.\.venv\Scripts\python -m app.geography
```

> 当前版本迁移到 `0003_auth_accounts` 后才有 `user_accounts` / `user_sessions`。部署时务必执行 `alembic upgrade head`。

## 5. 启动服务

```powershell
cd C:\PATHOS\backend

# 网页 + API 同源（主服务）
.\.venv\Scripts\python -m uvicorn app.preview:app --host 127.0.0.1 --port 5180

# WHO 周期同步（另开窗口）
.\.venv\Scripts\python -m app.sync_service
```

可选纯 API（供调试/接口文档）：

```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8011
```

## 6. 首次使用

1. 浏览器打开 `http://127.0.0.1:5180/login`
2. 首次没有账号时，页面显示「创建管理员账号」
3. 设置管理员用户名、显示名称、密码（至少 8 位）
4. 登录后进入科研工作台
5. 后续访问同一地址，用用户名/密码登录

## 7. 反向代理与 HTTPS

不要把 5180 直接暴露到公网。用 Caddy 示例：

```caddyfile
pathos.example.edu {
    encode gzip
    reverse_proxy 127.0.0.1:5180
}
```

或 Nginx：

```nginx
server {
    listen 443 ssl;
    server_name pathos.example.edu;
    ssl_certificate     C:/certs/pathos.pem;
    ssl_certificate_key C:/certs/pathos.key;

    location / {
        proxy_pass http://127.0.0.1:5180;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_http_version 1.1;
    }
}
```

防火墙只开放 443（80 可重定向到 443），不开放 5180/8011/5432。

## 8. 常驻运行

建议用 NSSM 或 Windows 计划任务，开机启动两个进程：

- `PATHOS-Preview`：`C:\PATHOS\backend\.venv\Scripts\python.exe -m uvicorn app.preview:app --host 127.0.0.1 --port 5180`
- `PATHOS-Sync`：`C:\PATHOS\backend\.venv\Scripts\python.exe -m app.sync_service`

日志重定向到 `C:\PATHOS\runtime\logs`，并定期检查。

## 9. 更新版本

```powershell
# 1. 停止 Preview / Sync
# 2. 替换 C:\PATHOS\frontend\dist 整个目录
# 3. 替换 C:\PATHOS\backend\app 与 backend\migrations
# 4. 执行迁移
cd C:\PATHOS\backend
.\.venv\Scripts\python -m alembic upgrade head
# 5. 重新启动
```

## 10. 健康检查

```powershell
Invoke-RestMethod http://127.0.0.1:5180/api/health/database
Invoke-RestMethod http://127.0.0.1:5180/api/auth/status
Invoke-RestMethod http://127.0.0.1:5180/api/atlas/source-status
```

浏览器检查 `/login`、`/`、`/micro`、`/studio`。

## 11. 备份

- 数据库：`pg_dump -U pathos -h 127.0.0.1 pathos > backup.sql`
- 文件：备份整个 `C:\PATHOS\storage`
- 恢复：先停写 → 恢复到独立空库和新目录 → 核验数据库与文件哈希 → 再切换

## 12. Docker（可选，未在本机实测）

如服务器是 Linux 且有 Docker：

```bash
cp .env.production.example .env.production
# 编辑数据库密码与令牌
docker compose --env-file .env.production up -d --build
```

容器方案仍需自行完成 TLS、反向代理、卷备份和恢复演练；本项目的正式验收以 Windows 原生部署为主。
