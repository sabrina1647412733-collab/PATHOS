# PATHOS CODEX PACKAGE — 先看这里

这是 PATHOS 项目的完整开发交接包，**不是已经写好的网站代码**。

## 文件清单
- `PATHOS_CODEX_SPEC.md`：最终产品、UI、技术、科研和分阶段开发规格书。
- `CODEX_START_PROMPT.txt`：可以直接复制粘贴给 Codex 的启动提示词。
- `references/01_FINAL_FULLSCREEN_GLOBE.png`：最终默认首页，**视觉优先级最高**。
- `references/02_EXPANDED_RESEARCH_VIEW.png`：探索/研究面板展开态。
- `references/03_INITIAL_DASHBOARD_REFERENCE.png`：早期信息结构，仅辅助参考。

## Windows 11 使用方法
1. 解压 ZIP，把 `PATHOS_CODEX_PACKAGE` 文件夹放到准备开发 PATHOS 的项目目录里。
2. 在 Codex Windows 桌面版打开这个项目目录，确保 Codex 能读取参考图。
3. 打开 `CODEX_START_PROMPT.txt`，全选复制，发给 Codex。
4. 第一轮优先验证：真正可旋转的 3D 地球、2D/3D 切换、面板开合、基本导航、前后端可启动。
5. 后续让 Codex 根据 `PROGRESS.md` 按 Phase 2→6 继续，不必每次重发整份需求。

## 重要说明
- 三张图片是 UI 概念图；其中的疫情标记、数字、统计图均不保证真实。
- 科研模块必须运行真实算法，不能仅用假按钮或静态占位代替。
- 没有数据的地方必须显示缺失状态；不能把缺失值当零。
- 项目可以逐步交付；不要让 Codex 为了“一次完成”而降低可运行性和真实性。
