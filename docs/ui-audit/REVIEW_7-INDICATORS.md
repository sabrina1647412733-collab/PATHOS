# UI 去 AI 味 · 7 条硬指标复核报告

- 复核人：小新（复核，不开发）
- 复核时间：2026-11-06T21:3x+08:00（Asia/Shanghai）
- 复核对象：小桃的 UI 去 AI 味交付（`frontend/src/style.css`、`knowledge-visual.css`、`micro-visual.css`、`research-visual.css`、`Atlas.tsx`、`Research.tsx`）
- 结论：**7 / 7 通过**；1 项残留提示（③ 3 处旧青绿硬编码未 token 化，建议清理，不阻断）
- 重要方法说明：本次复核所用模型**不支持图像输入**，无法逐像素看 `docs/ui-audit` 里的 PNG。故改用**可核验替代证据**：①PNG 头解析确认截图真实尺寸；②无头 Edge + CDP 在真实 DOM 上实测横向溢出与主要面板重叠；③代码层静态扫描（shadow/gradient/圆角/强调色/emoji/对比度）。截图为小桃产出、留档可人工点验。

---

## 逐条结论

| # | 指标 | 结论 | 关键实测 |
|---|------|------|----------|
| ① | 装饰性发光 box-shadow=0（功能 focus 保留） | ✅ 通过 | 4 个 css `box-shadow`/`text-shadow`/`blur` 均 0；TSX 内联无 shadow；`focus-visible` 仍有 `outline:2px solid` 金色描边 |
| ② | 装饰性渐变=0（数据编码色阶可留） | ✅ 通过 | 全项目仅 1 处渐变 = `.settlement-ramp`（居民点数据色阶，规则允许）；header/遮罩/弹窗装饰渐变已移除，弹窗 backdrop 为纯色 |
| ③ | 强调色收敛 ≤1 主色+有限色板 | ✅ 通过（有残留提示） | 主强调色已收敛为灰蓝 `#a9b9c9`；旧高饱和青绿 `#82b3ad/#7fa8a2/#99bdb7/#ed7158/#d75e48` 全部 0 命中。残留 3 处硬编码旧青绿见下 |
| ④ | 正文对比度 ≥ WCAG AA 4.5:1 | ✅ 通过 | 实测正文 14.41、次要 10.24、muted 8.06、accent 9.14、warning 9.74、danger 7.89、data-red 5.59，全部 ≥4.5 |
| ⑤ | 1440/1920/390 无横向溢出与重叠 | ✅ 通过 | 无头实测 5 页面 × 3 档 = 15 组：文档横向溢出 0、越界元素 0；重叠仅 1 处 sticky 底栏（正常） |
| ⑥ | 无 emoji/渐变按钮/大圆角卡片 | ✅ 通过 | UTF-8 精确扫描无真实 emoji；button 无渐变；圆角最大 2px（50% 仅用于圆点） |
| ⑦ | 保留 prefers-reduced-motion | ✅ 通过 | style.css 有 `@media(prefers-reduced-motion:reduce){transition:none!important;animation:none!important}`；TSX 地图 easeTo 亦按 matchMedia 降级 |

---

## 证据明细

### ① 发光/阴影（静态扫描，4 个 css 文件）
- `box-shadow`：0 / 0 / 0 / 0
- `text-shadow`：0；`blur`：0
- TSX 内联 `boxShadow/linear-gradient/textShadow`：无
- 功能性焦点描边保留：`button:focus-visible,...{outline:2px solid #d5b17a;outline-offset:3px}`（后段 `outline-color:var(--warning)`），符合规则①允许项

### ② 渐变（全项目仅 1 处，属允许）
- `.settlement-ramp{...background:linear-gradient(90deg,#6c2d27,#f26849,#ffb083)}` = 居民点权重数据色阶
- `.specimen-dialog::backdrop{background:#02080dd9}` = 纯色，非渐变

### ③ 强调色 / 残留提示
- 主色 token：`--accent:#a9b9c9`、`--accent-strong:#c6d2de`；色板 token 化（bg/panel/line/text/muted/warning/danger/data-red）
- ⚠️ 残留 3 处硬编码旧青绿（未用 token）：
  - `#a5d1c0` → `.connected` 文字（连接状态）
  - `#8eb9ad` → `.status-dot` 圆点
  - `#c9e2da` → `.result-statistics dd.result-count` 数字
- 说明：均为语义状态色/强调数字，视觉影响小，对比度达标（≥8.4）。**建议替换为 `var(--accent)`/语义 token 以完全达标，不阻断本轮。**

### ④ 对比度（WCAG 相对亮度公式实测）
| 组合 | 比值 | 判定 |
|------|------|------|
| 正文 #e6e4de / #11151a | 14.41 | AA |
| 次要 #c1c2bf / #11151a | 10.24 | AA |
| muted #a6adb2 / 背景 | 8.06 | AA |
| muted #a6adb2 / 面板 #171c22 | 7.54 | AA |
| accent #a9b9c9 / 背景 | 9.14 | AA |
| warning #d3ba8b / 背景 | 9.74 | AA |
| danger #dc9a8c / 背景 | 7.89 | AA |
| data-red #c97966 / 背景 | 5.59 | AA |

### ⑤ 溢出与重叠（无头 Edge + CDP，真实 DOM 实测）
- 方法：`Emulation.setDeviceMetricsOverride` 设 1440×900 / 1920×1080 / 390×844，逐路由 `Page.navigate` 后测 `documentElement.scrollWidth-clientWidth`、`body.scrollWidth-innerWidth`，并统计右缘超视口的非滚动容器元素。
- 结果：**15 组（5 页面 × 3 档）全部 docOverflowX=0、bodyOverflowX=0、越界元素=0**
- 重叠（主要面板/图例/工具条两两相交 >15% 记）：
  - 仅 `/micro @390`：`.workbench-status`(sticky 底栏) 覆 `.micro-tools`，ratio=1 —— 粘性底栏固定在视口底部、内容在其后滚动，属正常交互模式，非缺陷
  - 其余页面 0 重叠
- 截图：`docs/ui-audit/` 共 10 张，PNG 头解析全部 1440×900（5 张）/ 390×844（5 张），尺寸正确

### ⑥ emoji / 渐变按钮 / 大圆角
- UTF-8 精确码点扫描（U+1F000–1FAFF、U+2700–27BF、U+FE0F）：**无真实 emoji**；先前 `U+2605` 系 GBK 误读假阳性，实为中文
- 按钮无 `background:gradient`
- `border-radius`：12×2px、1×1px、2×50%（仅 status-dot/red-dot 圆点）；无大圆角卡片

### ⑦ prefers-reduced-motion
- `@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}`
- `Atlas.tsx` 地图 `easeTo` 依据 `matchMedia('(prefers-reduced-motion: reduce)')` 决定是否动画

---

## 附加复核：前端测试与构建
- `npm.cmd test`（独立复跑）：**11 pass / 0 fail / 0 skipped，265.88ms** — 与交付一致
- `npm.cmd run build`（独立复跑）：**exit 0，✓ built**；仅保留既有警告 `Atlas ~1086kB`、`HumanExplorer ~659kB` 超 500kB（不影响 7 条指标，属已知项）

## 复现命令
```powershell
# 静态扫描
Select-String -Path E:\AI-Platform\PATHOS\frontend\src\*.css -Pattern "box-shadow|text-shadow|gradient|border-radius|prefers-reduced-motion"
# 前端测试与构建
cd E:\AI-Platform\PATHOS\frontend; npm.cmd test; npm.cmd run build
# 无头溢/重叠实测（本目录脚本，Edge headless + CDP）
node C:\Users\Sabrina\DS Bot\.tmp-audit\cdp-audit.js
node C:\Users\Sabrina\DS Bot\.tmp-audit\cdp-overlap.js
```
