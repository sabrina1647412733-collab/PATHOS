# 红点图层加载异常修复记录（2026-11-07）

- 修复范围：PATHOS 前端地图初始化、生产预览静态资源类型
- 影响文件：`frontend/src/Atlas.tsx`、`backend/app/preview.py`、新增 `scripts/verify_atlas_offline.js`
- 数据库与业务数据：无变更，无需迁移、无需重新导入（仅清理了测试失败遗留的 `TEST ONLY` 验收夹具记录）
- 结论：**已定位根因并修复；离线/底图不可用场景下，国界、统计与红点图层均可正常加载**

---

## 1. 现象

服务器本机打开 `http://127.0.0.1:5180` 时：

- 页面可以打开，国家边界正常显示；
- 居民点红点不出现；
- 图例一直显示「加载中…」，居民点数量为「— 处」；
- 底部状态显示「正在加载地理影像…」或「部分地图资源加载失败」。

旧版截图：`docs/ui-review/20-red-dot-offline-before.png`

---

## 2. 根因

`frontend/src/Atlas.tsx` 原先在 MapLibre 的 `load` 事件中才执行以下动作并设置 `ready`：

1. 添加 `case-points` / `settlement-proxy` 数据源；
2. 添加红点、区域底色和省级边界图层；
3. 调用 `R(true)`（`ready` 置真）。

`useAtlasMotion` 只有在 `ready === true` 后才请求 `/api/atlas/case-points` 和 `/settlements.geojson`。

而 MapLibre 的 `load` 事件要求整个地图（包括栅格底图的 TileManager）完成加载。服务器无外网时，Esri 卫星瓦片请求会长时间挂起，`load` 事件永远不触发 → `ready` 永远为 false → 图例一直「加载中」、红点永远不加载。

国家边界之所以正常，是因为它们在 style 初始化阶段就已定义并渲染；它们不受 `ready` 控制，所以出现「国界正常、红点没有」的假象。

---

## 3. 复现

把 Esri 卫星瓦片请求保持挂起（模拟服务器无法出网、连接被防火墙静默丢弃），无需断网即可稳定复现：

```powershell
node scripts/verify_atlas_offline.js --base http://127.0.0.1:5180
```

复现脚本通过 Edge DevTools Protocol 的 `Fetch.requestPaused` 拦截 `*arcgisonline.com*`，页面其余请求正常放行。

修复前结果（`/api/atlas/case-points` 与 `/settlements.geojson` 均返回 200，但前端未进入加载流程）：

```json
{
  "paused_tile_requests": 16,
  "legend": "居民点加权示意 ... 加载中… ... 真实城镇坐标 · — 处",
  "status": "正在加载地理影像…"
}
```

---

## 4. 修复

### 4.1 `frontend/src/Atlas.tsx`

- 将地图图层与数据源的挂载逻辑从 `m.on('load', ...)` 改为 `style.load` 优先、`load` 兜底：

```ts
const mount = () => {...};
m.once('style.load', mount);
m.once('load', mount);
```

- `ready` 在 `style.load` 时即置真，不再等待栅格瓦片。
- 底图错误提示改为：「卫星底图不可用（可能离线）；国界、统计与红点仍可正常使用。」
- 红点仅在 `ready` 后启动，但 `ready` 现在与底图瓦片解耦。

### 4.2 `backend/app/preview.py`

- 生产预览为 `.geojson` 返回正确的 `application/geo+json`（此前 Windows 上会猜测为 `text/plain`），避免中间代理或浏览器按错误类型缓存。

### 4.3 回归验证脚本

- 新增 `scripts/verify_atlas_offline.js`：无头 Edge + CDP，挂起 Esri 请求，断言图例同时包含 `YYYY-MM-DD · N 个国家/地区` 报告期与居民点数量、无「加载中」、页面无「正在加载地理影像」。

---

## 5. 验证结果

### 5.1 离线场景

```text
paused_tile_requests: 16
legend: 居民点加权示意 | WHO · 新增报告病例 | 2023-01-01 · 140 个国家/地区 | 真实城镇坐标 · 6690 处
status: WHO · 周报告 2020-01-05 — 2026-10-18 | 未报告值保留为空
checks: 全部通过
```

证据：

- 修复前：`docs/ui-review/20-red-dot-offline-before.png`
- 修复后：`docs/ui-review/20-red-dot-offline-fixed.png`
- 机器可读结果：`docs/red-dot-offline-verification.json`

### 5.2 正常页面模式（本机无公网出口）

- 2026-11-07 本机没有公网出口，`services.arcgisonline.com` 与 `www.google.com` 均超时，因此无法验证“卫星影像成功加载”的视觉结果；本机实测的是“卫星瓦片不可用”的正常回退：图例显示 2023-01-01 · 140 个国家/地区 · 6690 处居民点，页面无「加载中」。
- 建议在有外网的机器补一次卫星底图成功加载的可视确认；业务图层逻辑与底图瓦片无关。

### 5.3 自动化回归

- `backend/.venv/Scripts/python.exe -m pytest -q`（`RUN_POSTGIS_TESTS=1`）：**38 passed, 0 skipped**
  - 验收时发现历史失败测试遗留的 `TEST ONLY` 记录导致 `test_acceptance.py` 偶发 409；已清理遗留记录，并把该测试的清理逻辑改为 `finally` 必执行、ISO2 改为从数据库未占用编码中选择，避免再次污染。
- `npm.cmd test --prefix frontend`：**11/11 passed**
- `npm.cmd run build --prefix frontend`：**通过**（保留既有 Atlas/HumanExplorer >500kB 体积警告）
- `scripts/verify_http.py`：28 项正向 + 5 项拒绝访问检查通过

---

## 6. 服务器更新步骤（最小改动）

1. 停止 5180 服务（Ctrl+C 或按 PID 结束）。
2. 用本包/本目录中的新 `frontend/dist` 替换服务器 `C:\PATHOS\frontend\dist`（整个目录替换）。
3. 用新 `backend/app/preview.py` 覆盖服务器 `C:\PATHOS\backend\app\preview.py`。
4. 重新启动：

```powershell
cd C:\PATHOS\backend
.\.venv\Scripts\python -m uvicorn app.preview:app --host 127.0.0.1 --port 5180
```

5. 浏览器按 `Ctrl+F5` 强制刷新，确认图例出现报告日期与居民点数量（不再是「加载中」）。
6. 服务器无外网时，底部可能显示「卫星底图不可用（可能离线）」，这是预期降级，不影响国界、统计与红点。

> 若服务器继续使用旧 `dist`，页面会仍然复现「加载中」；请核对 `frontend/dist/index.html` 中引用的是新构建（当前为 `index-D3EyUVyi.js`）。

---

## 7. 后续建议

- 服务器长期无外网时，可再提供本地离线底图（低分辨率世界影像或矢量底图），当前修复只保证业务图层可用。
- 建议把 `scripts/verify_atlas_offline.js` 纳入服务器更新后的验收步骤；服务器未装 Node 时可在开发机对同一 `frontend/dist` 运行。
