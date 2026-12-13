<div align="center">

# PATHOS

**医学 AI 传染病监测 · 多模型回测 · 显微仿真工作台**

![在线演示](https://img.shields.io/badge/在线演示-可访问-brightgreen?style=flat-square)
![真实数据](https://img.shields.io/badge/真实数据-41万条观测-blue?style=flat-square) ![病种](https://img.shields.io/badge/病种-5种-purple?style=flat-square) ![3D观测](https://img.shields.io/badge/3D全球观测-MapLibre-teal?style=flat-square)
![真实数据](https://img.shields.io/badge/真实数据-41万条观测-blue?style=flat-square)
![病种](https://img.shields.io/badge/病种-5种-purple?style=flat-square)

> 5 种传染病、41 万条真实观测、3D 全球观测与 1347 黑死病推演。

[🌐 在线演示](http://47.114.60.34:5180)

</div>

---

## ✨ 特色

- 🌍 **多病种 3D 全球观测**：COVID-19、流感、猴痘、登革热、麻疹，MapLibre GL + PostGIS，2D/3D 球面投影切换
- 📈 **多模型回测**：4 种方法无泄漏对比，Bootstrap 95% 置信区间
- 🦠 **SEIR 动力学模拟**：双情景参数对比，含 1347 欧洲黑死病历史推演
- 🔬 **显微实验室**：3 种分割算法消融对比，真值评估与 SHA-256 证据包
- ⚖️ **科学边界清晰**：真实统计与教学模型严格区分，不冒充临床诊断

## 🛠 技术栈

| 层 | 技术 |
|---|---|
| 前端 | MapLibre GL / React |
| 后端 | Python / FastAPI |
| 数据库 | PostgreSQL + PostGIS |
| 算法 | Ridge / GBDT / SEIR (scipy) |

---

# PATHOS — 面向传染病监测与显微图像分析的医学人工智能科研工作台

> **在线演示平台**：[http://47.114.60.34:5180](http://47.114.60.34:5180)  
> **课程定位**：福州大学《医学人工智能》课程期末开源项目（福州大学课程项目）  
> **科学边界声明**：本系统为系统设计与可复现科研工作台，明确区分真实监测统计与教学示意模型；不将候选细胞核分割结果表述为临床诊断，也不将情景模型表述为真实未来疫情预测。

---

## 核心特性

1. **多病种 3D 全球传染病观测（MapLibre GL + PostGIS）**
   - 接入 **5 种权威公开真实传染病数据集**（累计 **411,754** 条国家级/省级可追溯观测记录）：
     - **COVID-19**：WHO 周报（2020–2026，168 国覆盖）+ JHU CSSE 中国省级归档（33 省级边界）
     - **流感（Influenza）**：WHO FluNet (GISRS) 周度实验室阳性监测（2020–2026，29,551 条）
     - **猴痘（Mpox）**：WHO / OWID 周度全球监测（2022–2026，5,333 条）
     - **登革热（Dengue）**：OpenDengue V1.3 国家级监测（2015–2025，3,784 条）
     - **麻疹（Measles）**：WHO GHO 年度全球监测（2000–2025，3,087 条）
   - 支持 **极简暗室 / Esri 卫星实景** 底图切换、2D/3D 球面投影切换、完整中国边界（含台湾岛与 25 处台湾真实城镇点阵）及分帧节流平滑时间轴回放。

2. **科研工作台：多模型机器学习回测 + SEIR + 1347 欧洲黑死病推演**
   - **固定起点递归留出回测**：支持对 COVID-19、流感与猴痘周报数据，在严格无泄漏训练/测试切分下同步对比 **4 种方法**（持平基线、经典 Ridge、周期傅里叶 Ridge、梯度提升树 GBDT），自动计算固定种子 2,000 次 Bootstrap 95% 置信区间与配对 `ΔMAE vs 基线`。
   - **SEIR 传染病动力学模拟**：基于 `scipy.integrate.solve_ivp`（RK45）的双情景参数对比模拟。
   - **全球情景与 1347 欧洲黑死病历史推演**：支持现代全球航空尺度与 1347–1353 中世纪地中海—陆路商道鼠疫传播教学推演。

3. **显微实验室：3 种分割算法消融对比 + 真值评估与 SHA-256 证据包**
   - 独立隔离 CPU 分割 Worker，支持 **Otsu 全局阈值 + 距离分水岭**、**Sauvola 局部自适应阈值（抗光照不均）** 与 **Sobel 梯度分水岭** 三种管线同图消融对比。
   - 支持上传同尺寸二值真值掩膜计算 **Dice、IoU、精确率、召回率与像素准确率**，一键导出含原图、掩膜、轮廓、逐区域 CSV、参数与 SHA-256 的研究证据包（ZIP）。

4. **人体多尺度探索与疾病图鉴（Three.js + HuBMAP + CDC）**
   - 集成 HuBMAP CCF 3D 参考人体与肺部模型，配合 `~1.7 m → ~100 nm` 纵向尺度标尺与 6 种疾病权威档案（含猴痘 MPXV）及暗室器官关联图谱。

---

## 技术栈与质量验证
- **前端**：React 19 + TypeScript + Vite + MapLibre GL + Three.js + Zustand（Apple Pro 暗色毛玻璃 UI）
- **后端**：FastAPI + SQLAlchemy + PostgreSQL 17 / PostGIS 3.6 + Alembic + scikit-learn / scikit-image / SciPy
- **自动化测试**：
  - 后端 PostGIS 集成与单元测试：`RUN_POSTGIS_TESTS=1 python -m pytest -q` — **39 passed / 0 failed**
  - 前端单元测试：`npm test` — **11/11 passed**
  - TypeScript 与生产构建：`tsc --noEmit && vite build` — **零报错通过**

---

## 快速启动（本地开发 / 生产预览）
```powershell
# 一键启动 PostgreSQL、迁移/多病种数据导入、后端 API (8011) 与前端 (5178)
powershell -ExecutionPolicy Bypass -File scripts/Start-PATHOS.ps1

# 或启动生产构建预览 (5180)
powershell -ExecutionPolicy Bypass -File scripts/Start-PATHOS.ps1 -ProductionPreview
```
