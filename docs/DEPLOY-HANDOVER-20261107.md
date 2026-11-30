# PATHOS 交付与运维文档

- 日期：2026-11-07
- 交付方式：Windows 原生部署（非 Docker）
- 当前状态：**服务器本机回环可访问（127.0.0.1:5180），公网未开放；红点图层加载异常已定位并修复（2026-11-07，见 `docs/FIX-RED-DOT-OFFLINE-20261107.md`），待服务器更新验证**

---

## 1. 交付概况

| 项 | 内容 |
|---|---|
| 源码（本机） | `E:\AI-Platform\PATHOS` |
| 服务器目录 | `C:\PATHOS` |
| 数据库 | PostgreSQL 17 + PostGIS 3.6（与 GENESIS 共用同一 PG 实例） |
| 数据库名/用户 | `pathos` / `pathos` |
| Python 环境 | `C:\PATHOS\backend\.venv` |
| 网页服务 | `uvicorn app.preview:app`，绑定 `127.0.0.1:5180` |
| 同步服务 | `python -m app.sync_service`（默认每 6 小时刷新 WHO） |
| 配置 | `C:\PATHOS\.env`（密码/令牌只放这里，不进源码包） |

本次交付包含三阶段：
1. **接手体检**：`docs/HANDOVER_AUDIT.md`（后端 38 / 前端 11 测试全绿，数据库与备份核对，风险清单 R1–R7）
2. **全站 UI 去 AI 味优化**：`docs/ui-audit/`（方向 2 深色仪器风，7 条硬指标 7/7，三档断点零溢出）
3. **部署交付**：`docs/DEPLOY-WINDOWS-NATIVE.md`（本文件为其实施后的现场记录）

---

## 2. 服务器实际部署步骤（已执行）

### 2.1 打包（本机 E 盘）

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

- `robocopy` 退出码 0–7 均属成功。
- 不传：`.env`、`.runtime`、`node_modules`、`.venv`、`storage`、备份。
- 服务器只有 C 盘，因此解压到 `C:\PATHOS`（结构必须含 `C:\PATHOS\frontend\dist`）。

### 2.2 建库（已执行）

PostgreSQL 17 由 GENESIS 安装，超管为 `postgres`（密码已重置）；`genesis` 用户无 CREATEROLE 权限，不能用来建库。

```powershell
$env:PGPASSWORD='<postgres密码>'
$psql = 'C:\Program Files\PostgreSQL\17\bin\psql.exe'
& $psql -U postgres -h 127.0.0.1 -d postgres -c "CREATE ROLE pathos LOGIN PASSWORD '<pathos密码>';"
& $psql -U postgres -h 127.0.0.1 -d postgres -c "CREATE DATABASE pathos OWNER pathos;"
& $psql -U postgres -h 127.0.0.1 -d pathos -c "CREATE EXTENSION IF NOT EXISTS postgis;"
& $psql -U postgres -h 127.0.0.1 -d pathos -c "SELECT PostGIS_Version();"
```

- 服务器原先未装 PostGIS，已安装官方 **postgis-bundle-pg17x64-setup-3.6.2-1.exe**（OSGeo 官方 Windows 包）。
- 结果：`postgis_version = 3.6 USE_GEOS=1 USE_PROJ=1 USE_STATS=1`。

### 2.3 配置 `.env`（写在 `C:\PATHOS\.env`）

```
POSTGRES_PASSWORD=<postgres密码>
PATHOS_API_TOKEN=<随机令牌>
DATABASE_URL=postgresql+psycopg://pathos:<pathos密码>@localhost:5432/pathos
STORAGE_ROOT=C:/PATHOS/storage
```

- 必须**删掉** `.env.example` 中 `DATABASE_URL`、`STORAGE_ROOT` 行首的 `#`，否则回退默认账号连不上库。
- `db.py` 解析 `.env` 时会跳过注释行。
- 原生模式不读取 `POSTGRES_PASSWORD`（那是 Docker 用的），但保留无妨。

### 2.4 依赖与数据导入（已执行）

```powershell
cd C:\PATHOS\backend
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.catalog_seed
.\.venv\Scripts\python -m app.covid ..\data\WHO-COVID-19-weekly.csv
.\.venv\Scripts\python -m app.geography
```

实际结果：
- `catalog_seed`：Curated catalog saved
- `covid`：observations processed **332,280**
- `geography`：**171** 国家边界、**33** 省级边界、**37,719** 条省级观测
- 二次执行：0 新增（幂等正常）

### 2.5 启动（已执行）

两个独立窗口，均先 `cd C:\PATHOS\backend`：

```powershell
# 窗口 A：网页 + API（同源）
.\.venv\Scripts\python -m uvicorn app.preview:app --host 127.0.0.1 --port 5180

# 窗口 B：WHO 周期同步
.\.venv\Scripts\python -m app.sync_service
```

- 端口被占用时：`netstat -ano | findstr :5180` 查 PID，`Stop-Process -Id <PID> -Force`。
- `sync_service` 会占住窗口，Ctrl+C 可停止。

---

## 3. 日常运维

### 启动 / 停止

- 启动：重复上面 2.5 的两条命令（建议做成计划任务，见 3.1）。
- 停止：对应窗口 Ctrl+C；或 `Stop-Process -Id <PID>`。
- 健康检查：
```powershell
Invoke-RestMethod http://127.0.0.1:5180/api/health/database
Invoke-RestMethod http://127.0.0.1:5180/api/atlas/source-status
```

### 3.1 开机自启（待配置）

当前关窗口即停。建议用 Windows 计划任务或 NSSM：
```powershell
# 示例：计划任务（按实际路径调整）
schtasks /Create /TN "PATHOS-Preview" /TR "C:\PATHOS\backend\.venv\Scripts\python.exe -m uvicorn app.preview:app --host 127.0.0.1 --port 5180" /SC ONSTART /RU SYSTEM /RL HIGHEST
schtasks /Create /TN "PATHOS-Sync" /TR "C:\PATHOS\backend\.venv\Scripts\python.exe -m app.sync_service" /SC ONSTART /RU SYSTEM /RL HIGHEST
```

### 数据更新

- 自动：`sync_service` 默认每 6 小时刷新 WHO。
- 手动：
```powershell
.\.venv\Scripts\python -m app.sync who-don --max-pages 10
.\.venv\Scripts\python -m app.sync who-covid
```

### 备份与恢复

- 备份：`pg_dump -U postgres -d pathos -F c -f D:\backup\pathos.dump` + 打包 `C:\PATHOS\storage`。
- 恢复：停写 → 恢复到独立空库/新目录 → 核验数据与文件关联 → 切换。
- **禁止**在 Docker 场景执行 `docker compose down -v`（本项目为原生，不涉及）。

---

## 4. 已知问题

### 4.1 红点图层不显示（已定位并修复，2026-11-07）

**现象**：页面能打开，国家边界正常，但居民点红点不出现，图例一直「加载中」，底部提示「部分地图资源加载失败」或「正在加载地理影像…」。

**根因**：旧版前端在 MapLibre 的 `load` 事件里才挂载红点图层并设置 `ready`；`load` 需要等栅格底图瓦片完成。服务器无外网时 Esri 瓦片请求挂起，`load` 永不触发，红点初始化被卡住。国家边界在 style 初始化阶段即渲染，因此出现「国界正常、红点没有」的假象。API 本身正常（`/api/atlas/case-points` 返回 200 与 features）。

**修复**：`frontend/src/Atlas.tsx` 改为 `style.load` 优先、`load` 兜底挂载图层；`backend/app/preview.py` 为 `.geojson` 返回 `application/geo+json`。详见 `docs/FIX-RED-DOT-OFFLINE-20261107.md`。

**复验命令**（服务器更新后）：
```powershell
curl.exe "http://127.0.0.1:5180/api/atlas/case-points?day=2020-10-11&metric=new_cases"
# 浏览器 Ctrl+F5 后，图例应显示“2023-01-01 · 140 个国家/地区”与“真实城镇坐标 · 6690 处”
# 服务器无外网时底部可能显示“卫星底图不可用（可能离线）”，属预期降级
```

**服务器更新**：替换 `C:\PATHOS\frontend\dist` 整个目录与 `C:\PATHOS\backend\app\preview.py`，重启 5180 服务；数据库与数据无需变更。

### 4.2 卫星底图加载失败

Esri 底图需要外网。服务器若不能出网，卫星影像为空白/灰底，但 2D 国界与红点应仍可显示。可考虑换成自带离线底图，或确保服务器出网。

---

## 5. 公网上线（待做）

1. 域名解析到服务器；
2. 安装 Nginx 或 Caddy，反代到 `127.0.0.1:5180`；
3. 配置 TLS 证书（Let's Encrypt / 现有证书）；
4. 保持研究令牌鉴权；
5. 注意：当前是**单用户内存令牌模型**，不适合多用户上传托管；如需多用户需另做账号/权限设计。

---

## 6. 剩余未完成项（来自体检风险清单）

- 部署链路：Docker 容器、TLS、容器卷恢复未验收（本项目走原生，Docker 相关不适用）
- 数据覆盖：国家几何 171/234，省级仅中国 33 个；WHO DON 事件 1268 篇中 529 篇关联到国家
- 功能缺口：人体路径仅 COVID-19；高分辨率显微样本未接入；科研项目编辑/归档管理未做；多用户账号缺失
- 性能：Atlas/HumanExplorer 包体积 >500kB；跨浏览器与长期 GPU 性能未测
- 同步进程需手工保持（建议按 3.1 配计划任务）

---

## 7. 关键文件

| 文件 | 说明 |
|---|---|
| `E:\AI-Platform\PATHOS\docs\HANDOVER_AUDIT.md` | 接手体检报告（A） |
| `E:\AI-Platform\PATHOS\docs\ui-audit\REVIEW_7-INDICATORS.md` | UI 七条硬指标复核（B） |
| `E:\AI-Platform\PATHOS\docs\DEPLOY-WINDOWS-NATIVE.md` | 原生部署清单（C，已二轮复核） |
| `E:\AI-Platform\PATHOS\docs\DEPLOY-WINDOWS-NATIVE-REVIEW.md` | 部署清单复核记录 |
| `E:\AI-Platform\PATHOS\docs\FIX-RED-DOT-OFFLINE-20261107.md` | 红点离线加载修复记录 |
| `E:\AI-Platform\PATHOS\docs\UI-REVAMP-20261107.md` | 全屏地图与界面重做记录 |
| `C:\PATHOS\.env` | 服务器运行配置（密码/令牌在此） |
| `E:\PATHOS-server.zip` | 本机打包产物 |

---

## 8. 经验记录（本次踩坑）

1. `D:\` 在本机不可写，暂存目录必须放 `E:\`；服务器只有 C 盘，解压到 `C:\PATHOS`。
2. 服务器没有 PowerShell 7（`pwsh`），只能用系统 `powershell`（Win 5.1）。
3. 复制多行命令会因折行导致引号被截断；多行脚本请用 here-string 落盘后执行，或逐行输入。
4. `genesis` 用户无 CREATEROLE，建库必须用 `postgres` 超管；超管密码忘了可用 `pg_hba.conf` 临时 trust 重置。
5. 服务器原本没装 PostGIS，需装 `postgis-bundle-pg17x64-setup-3.6.2-1.exe`。
6. `DATABASE_URL`、`STORAGE_ROOT` 在 `.env.example` 里是注释行，必须去掉 `#` 才生效。
7. 端口占用（10048）用 `netstat -ano` 查 PID 后结束进程。
