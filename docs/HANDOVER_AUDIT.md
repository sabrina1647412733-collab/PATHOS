# PATHOS 接手体检报告 (A) · HANDOVER_AUDIT

- 生成时间：2026-11-06T20:51+08:00（Asia/Shanghai）
- 汇总人：小新（汇总，不自行复跑）
- 数据来源：代码工（后端 pytest / 数据库 / 备份核对）、小桃（前端测试 / 生产构建 / 5178、5180），以及小新本机对运行端口、HTTP 与备份文件的独立复核
- 适用目录：`E:\AI-Platform\PATHOS`（交付包副本 `C:\Users\Sabrina\DS Bot\PATHOS` 仅作只读参考，未覆盖运行目录）
- 结论口径：本报告只记录命令输出与磁盘可核事实；**UI 本地验收就绪 ≠ 可上线**，正式部署（Docker/TLS/卷恢复）尚未执行

---

## 1. 测试复跑数字

### 1.1 后端 pytest（代码工复跑）

- 环境变量：`RUN_POSTGIS_TESTS=1`
- 工作目录：`E:\AI-Platform\PATHOS\backend`
- 命令：`backend\.venv\Scripts\python.exe -m pytest -q`
- 输出：`38 passed, 1 warning in 21.45s`，**退出码 0，无跳过**
- 唯一 warning：Starlette TestClient 的 DeprecationWarning，与项目逻辑无关
- 与 README 自述「38 项通过、无跳过」一致
- 说明：首次复跑曾被沙箱拦截（写 `E:\storage`、`E:\.pytest_cache`、临时目录被拒，报告为 4 失败 + 1 错误）；放开沙箱、干净复跑后得上述结果。中途产生的临时重定向目录已删除。
- 测试固定行为会写 `E:\storage` 与 `backend\.pytest_cache`（套件自身设计，非源码改动）

### 1.2 前端测试与构建（小桃复跑）

- 单元测试：`npm.cmd test --prefix frontend` → **11/11 通过，0 失败**，耗时 268.47 ms
- 生产构建：在 `frontend` 执行 `npm.cmd run build` → **成功**，`tsc --noEmit` 类型检查通过，Vite 构建 68 个模块，耗时 10.23 s
- 构建警告（保留，未抑制）：
  - `HumanExplorer` chunk 658.72 kB、`Atlas` chunk 1,086.48 kB，均超 500 kB 提示阈值
  - React Router 的 `"use client"` 指令被忽略
- 构建副产物：重新生成 `frontend/dist/index.html` 等产物；prebuild 重写 `frontend/public/anatomy/body.glb.gz`，无损 gzip 由 12,287,540 bytes 降至 7,601,435 bytes（解压后原字节不变）
- 源码零改动

**汇总：后端 38 + 前端 11 = 49 项通过，0 跳过，1 条与项目无关的弃用告警；前端生产构建通过。** 与 `docs/PREDEPLOY.json` 记录一致。

---

## 2. 运行状态（8011 / 5178 / 5180）

小新本机复核（2026-11-06T20:51+08:00）：

| 端口 | 监听 | 进程 (PID) | HTTP 复核 | 说明 |
|------|------|-----------|-----------|------|
| 8011 | LISTEN | python (25072) | `/docs` → 200（951 B）；`/api/health/database` → 200（321 B）；`/api/atlas/availability` → 200（8,419 B） | 后端 API 本体；根路径 `/` 返回 404 属预期（无根路由，接口文档在 `/docs`） |
| 5178 | LISTEN | node (28524) | `/` → 200（298 B） | Vite 开发服务器，含 `#root`，加载 `/@vite/client` 与 `/src/main.tsx` |
| 5180 | LISTEN | python (3088) | `/` → 200（327 B） | 生产预览（FastAPI preview），含 `#root`，加载 `/assets/index-B3rMt2kB.js` |

三个端口全部在线，前端开发版/生产预览版均可访问，后端 API 与数据库健康接口正常。

---

## 3. 数据库健康与备份核对

### 3.1 数据库在线健康

- `GET http://127.0.0.1:8011/api/health/database` → **200**
- 返回：`POSTGIS="3.6.2 3.6.2" ... PGSQL="170" ...`，即 **PostgreSQL 17 + PostGIS 3.6.2 在线正常**

### 3.2 备份清单（`.runtime/backups/LATEST.json`）

- `passed: true`
- `scope`: `native PostgreSQL/PostGIS recovery; not Docker acceptance`（**原生恢复演练，不等于 Docker 验收**）
- 备份时间：`20261105T110200Z-06fdfd60`
- 备份目录：`E:\AI-Platform\PATHOS\.runtime\backups\20261105T110200Z-06fdfd60`
- 文件（盘上已核对存在，字节数一致）：
  - `pathos.dump` = **13,094,191 bytes**
  - `files.tar.gz` = **3,886,276 bytes**
- SHA256：
  - database `419665dc41e59334c63cff1b395d051632137df6b341b92bc3008753591d6228`
  - files `2b116e15bb19bf3c51a1e89da71cded17707b46ba57841c6520a5f0364860236`
- 18 张业务表计数（节选）：`epidemiological_observations` 369,999、`countries` 234、`outbreak_events` 1,268、`regions` 33、`research_artifacts` 28、`data_sync_jobs` 19、`alembic_version` 1，其余表计数见同目录 `RESTORE_VERIFICATION.json`
- `valid_country_geometries`: 171；`postgis`: 3.6.2；`research_files_verified`: 35
- `temporary_database_removed`: true（临时恢复库验证后已移除，未覆盖当前库）
- 同目录另有 `RESTORE_VERIFICATION.json` 与 `pg_dump.log` / `pg_restore.log`

**备份核对结论：原生一致快照恢复演练通过；备份文件在盘、字节数与 SHA256 可核；但此为 native 恢复，Docker 容器卷恢复仍未验。** 证据摘要见 `docs/native-restore-validation.json`。

---

## 4. 未完成项风险清单

> 以下为上线前必须正面处理的风险，按影响排序。均为「未完成/未验收」，不是失败。

**R1 · 部署链路未验收（阻断上线）**
- Docker 镜像构建、`docker compose up`、容器卷备份/恢复、TLS/反向代理配置**均未执行**；本机无 Docker 运行时。
- 见 `docs/PREDEPLOY.json` → `pending_deployment_gates`。
- 影响：当前只是本地闭环验收，不能声称「可上线」。

**R2 · 数据覆盖不全**
- 国家几何 171/234 覆盖；省级覆盖仅中国 33 个省级单位。
- WHO DON 事件 1,268 篇中仅保守关联 529 篇到国家，多国/未知报告保持空位置；刷新为有限批次，非全量历史。
- 影响：地图与事件存在空白区域，空白≠无疫情，需在 UI/文档持续说明。

**R3 · 功能模块未完成**
- 人体完整路径仅 COVID-19，其余疾病无人体路径；高分辨率公开显微样本/超大瓦片图未接入；科研项目编辑/归档管理未做；多用户账号系统缺失；TIFF 仅第一页。
- 见 `docs/PREDEPLOY.json` → `incomplete_product_modules`。

**R4 · 备份口径风险**
- `LATEST.json` 明确 `scope: native ...; not Docker acceptance`。服务器恢复需按 `docs/DEPLOYMENT.md` 先停写、恢复到独立空库/新目录、核验关联与哈希后切换；**禁止 `docker compose down -v`**（会删持久卷）。

**R5 · 安全与鉴权边界**
- 当前为单用户内存令牌模型，令牌只放 `.env`、不进前端构建/localStorage/源码包；不适合作为多用户上传托管服务。正式发布前须补账号/权限设计与 TLS。

**R6 · 测试/构建口径一致性**
- 后端 pytest 必须 `RUN_POSTGIS_TESTS=1`；沙箱受限时会出现伪失败（已排除，以放开后干净结果为准）。
- 前端 MapLibre/Three 包体积 >500 kB 警告保留；跨浏览器（仅单浏览器族）与长期 GPU/同步 soak 未做。

**R7 · 同步进程依赖手工保持**
- 周期同步为本地进程（Start-PATHOS 启动），未安装系统级计划任务；停机会中断刷新，需长期观察。

---

## 5. 复现命令清单

```powershell
# 后端测试（在 E:\AI-Platform\PATHOS\backend 下）
$env:RUN_POSTGIS_TESTS=1; .\.venv\Scripts\python.exe -m pytest -q

# 前端测试与构建
npm.cmd test --prefix frontend
npm.cmd run build --prefix frontend

# 数据库健康
Invoke-WebRequest http://127.0.0.1:8011/api/health/database -UseBasicParsing

# 备份清单与恢复核验
Get-Content E:\AI-Platform\PATHOS\.runtime\backups\LATEST.json
```

---

## 6. 改动与证据

- **改动文件**：仅新增本文件 `docs/HANDOVER_AUDIT.md`。项目源码零改动。
- **测试副产物（非源码变更）**：前端 `dist/` 与 `public/anatomy/body.glb.gz` 由构建重新生成；后端测试按其设计写 `E:\storage` 与 `backend\.pytest_cache`。
- **命令输出证据**：见第 1、2、3 节记录的具体数字；备份细节见 `.runtime/backups/LATEST.json` 与 `RESTORE_VERIFICATION.json`；验收摘要见 `docs/PREDEPLOY.json`、`docs/production-smoke.json`、`docs/native-restore-validation.json`。
