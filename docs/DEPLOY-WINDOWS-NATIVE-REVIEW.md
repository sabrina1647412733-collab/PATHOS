# 路线 B（Windows 原生）部署清单 · 复核报告

> **复审（2026-11-06 21:4x）**：
> - ✅ B1 已修：第 20 行 robocopy 目标改 `$stage\frontend\dist`，第 26 行结构改 `frontend/dist`，并补了说明。核对 `preview.py` 静态根一致。
> - ✅ H1 已修：第 50 行明确「删掉 DATABASE_URL、STORAGE_ROOT 行首 #」，并注明原生不读 POSTGRES_PASSWORD。
> - ✅ H2 已修：第 32 行加「先确认 GENESIS 的 PG17 实际端口，非 5432 就改 DATABASE_URL」。
> - ✅ S1 已修：第 70 行加无 py launcher 回退写法。
> - ✅ S3 已修：第 12 行列三条被阻验收项。
> - ⚠️ **R1 仍未解决（阻断打包）**：文件第 17 行仍是 `$stage='D:\PATHOS-upload'`、第 23 行 `DestinationPath D:\PATHOS-server.zip`——正是用户实机报「拒绝访问」的 D: 根路径，且与部署在群里给的 E: 版命令不一致。**须把文件同步为 E: 暂存**：`$stage='E:\PATHOS-upload'`（先 Remove-Item/New-Item 清理建目录）、压缩到 `E:\PATHOS-server.zip`。详见文末「复审补充」。
>
> 修复 B1 前的一次复核结论保留如下，供对照。

- 复核人：小新（复核，不开发）
- 复核对象：`E:\AI-Platform\PATHOS\docs\DEPLOY-WINDOWS-NATIVE.md`（部署交付）
- 复核结论：**清单整体可用，但含 1 个阻断性路径错误必须改**；另有 2 个高风险易错点与 3 条建议。改掉 B1 后可作为最终可照敲清单。
- 方法：逐条对照真实项目文件/模块/产物，并用 backend venv 实跑解析关键路径。

---

## ⛔ 阻断项（必须改，否则页面打不开）

**B1 · `dist` 放错目录层级 → preview 静态服务 404**
- 现状：doc 第 20 行 `robocopy ...\frontend\dist $stage\dist /E`，第 26 行结构图为 `dist/`。即服务器上产物落到 `D:\PATHOS\dist`。
- 但实测 `backend/app/preview.py` 的静态根：`DIST = <项目根>/frontend/dist`。venv 实跑输出：`preview.DIST = E:\AI-Platform\PATHOS\frontend\dist`（exists=True）。
- 后果：服务器按清单部署后，preview 找不到 `D:\PATHOS\frontend\dist`，`/`、`/diseases` 等页面全部 404（API 仍在，但页面打不开）。
- 修复（二选一，推荐前者）：
  1. 打包目标改为 `robocopy E:\AI-Platform\PATHOS\frontend\dist $stage\frontend\dist /E`，并把第 26 行结构改为 `frontend/dist/`；
  2. 或在解压后把 `D:\PATHOS\dist` 移动到 `D:\PATHOS\frontend\dist`。
- 依据：`preview.py` 第 5 行 `DIST=Path(__file__).resolve().parents[2]/'frontend'/'dist'`。

---

## ⚠️ 高风险易错点（不改大概率踩坑）

**H1 · `.env.example` 里 `DATABASE_URL`、`STORAGE_ROOT` 是注释行，直接复制不会被读取**
- 现状：`.env.example` 内容为：
  ```
  POSTGRES_PASSWORD=replace-with-url-safe-random-secret
  PATHOS_API_TOKEN=replace-with-random-researcher-token
  # DATABASE_URL=postgresql+psycopg://pathos:password@localhost:5432/pathos
  # STORAGE_ROOT=E:/AI-Platform/PATHOS/storage
  ```
- `backend/app/db.py` 的 .env 解析逻辑：`if '=' in line and not line.lstrip().startswith('#')` —— **跳过 `#` 开头的行**。若用户只在注释行里改值，`DATABASE_URL` 不会生效，`engine` 回退默认 `postgresql+psycopg://pathos:pathos@localhost:5432/pathos`；一旦实际库密码不是 `pathos` 就连不上。`STORAGE_ROOT` 同理，默认会指到 `E:/AI-Platform/PATHOS/storage`（服务器不存在该盘）。
- 修复：在第 3 步补一句硬提示：**"必须删除 `DATABASE_URL`、`STORAGE_ROOT` 两行行首的 `#`，写成解除注释的真实值；`POSTGRES_PASSWORD` 原生模式不读取，可删掉"**。核对依据：`db.py`、`dependencies.py`（`STORAGE_ROOT`、`PATHOS_API_TOKEN` 读取点）。

**H2 · `5432` 端口是假设，GENESIS 的 PG17 未必默认口**
- doc 第 51 行 `DATABASE_URL=...@localhost:5432/pathos`，第 117 行端口表写 5432。
- 服务器 PG17 由 GENESIS 在用，监听端口可能被改过。部署前需确认：`Get-NetTCPConnection -State Listen | ? LocalPort` 或看 `postgresql.conf`；非 5432 要同步改 `DATABASE_URL`。

---

## 💡 建议（非阻断）

- **S1 · `py -3.12 -m venv` 可能无 launcher**：若服务器只装了 GENESIS 用的 `python.exe` 而无 `py` 启动器，`py -3.12` 会失败。建议补"若 `py` 不可用，改用 `python -3.12 -m venv` 或 GENESIS 的 python 绝对路径"。
- **S2 · `POSTGRES_PASSWORD` 在原生路线不读取**：`.env.example` 保留它纯属历史（Docker compose 用）；建议注明原生模式忽略，避免用户误以为填了它就行。
- **S3 · 显式列出"被阻验收项"**：第 12 行与第 130 行已声明"本机无 Docker、Docker/卷恢复被阻"并引用 `docs/PREDEPLOY.json`，满足"如实记录"；建议在第 0 节直接列三条被阻项以对应阶段验收：①`docker compose config/build/up` 未执行 ②容器卷备份/恢复未执行 ③TLS/反代实测未执行。环境清单（pwsh7、PG17+PostGIS3.6、Python3.12、出网）已具备。

---

## ✅ 已核对通过项（无需改）

| 项 | 结论 | 证据 |
|----|------|------|
| app 入口模块 | 全部存在 | `app.catalog_seed/covid/geography/sync_service/preview/main` 均 Test-Path=True |
| alembic 读库地址 | 正确 | `migrations/env.py` `from app.db import Base, engine`；alembic.ini 无硬编码 url |
| `app.covid` 入参 | 正确 | `covid.py:70 ingest(sys.argv[1])`，`..\data\WHO-COVID-19-weekly.csv` 存在（3,953,945 B） |
| `app.geography` 数据依赖 | 齐备 | 读 `data/countries.geojson`、`china-provinces.geojson`、`JHU-confirmed-global.csv`，均在 data/ |
| dist 产物 | 齐全 | `dist/anatomy/body.glb.gz 2,688,483B`、`lungs.glb.gz 4,912,952B`、`pathogens/` 5 张 jpg 均在 |
| .env 位置 | 正确 | `db.config_path = <项目根>/.env`（实测 E:\AI-Platform\PATHOS\.env），doc 说"项目根与 backend 同级"一致 |
| 健康检查路由 | 存在 | `main.py` 有 `/api/health`、`/api/health/database`（PostGIS 版本），preview 同源可访问 |
| preview 同源服务 | 设计正确 | preview 挂 dist 并让 `/api/*` 走 main app；.js/.mjs 设 `application/javascript`（MapLibre worker 需要） |
| 迁移/种子/导入顺序 | 合理 | alembic → catalog_seed → covid → geography，均幂等 |

---

## 复现/核对命令与输出
```powershell
# preview 静态根与 .env 路径（在本机 backend 目录实跑）
.\.venv\Scripts\python.exe -c "import app.preview as p, app.db as d; print(p.DIST, p.DIST.exists(), d.config_path)"
# 输出: E:\AI-Platform\PATHOS\frontend\dist True E:\AI-Platform\PATHOS\.env

# .env.example 中 DATABASE_URL/STORAGE_ROOT 为注释行
Get-Content E:\AI-Platform\PATHOS\.env.example
# 输出含: # DATABASE_URL=... / # STORAGE_ROOT=...

# db.py 跳过注释行
Select-String -Path E:\AI-Platform\PATHOS\backend\app\db.py -Pattern "startswith"
# 命中: if '=' in line and not line.lstrip().startswith('#'):

# dist 产物
Get-ChildItem E:\AI-Platform\PATHOS\frontend\dist -Recurse -Include *.gz,*.jpg
```

---

## 复审补充 · R1（阻断打包，须改）

- 问题：更新后的 `DEPLOY-WINDOWS-NATIVE.md` 第 17 行 `$stage='D:\PATHOS-upload'`、第 23 行 `Compress-Archive ... -DestinationPath D:\PATHOS-server.zip` 仍指向 D: 根。用户实机已在 `D:\PATHOS-upload\scripts\` 报 `错误 5 拒绝访问`、`Compress-Archive 路径不存在`。
- 判断依据：该账号对 `D:\` 根无写权限；部署在群里给的命令已改用 `E:\PATHOS-upload`，但文件没同步，两者不一致。
- 建议把第 1 节整段替换为（与群里一致）：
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
- 其余步骤（2–10）在暂存改为 E: 后无需变动。
