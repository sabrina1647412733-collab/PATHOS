"""Generate upgraded 7000+ Chinese char FZU-formatted thesis (.docx) for PATHOS (Medical AI)."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "paper" / "figures"
OUT_DOCX = ROOT / "docs" / "paper" / "102400126_苏钦晨_医学人工智能_PATHOS课程论文.docx"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def make_figures() -> list[Path]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    # Fig 1: Influenza US 4-Model Backtest MAE & RMSE
    models = ["持平基线\n(Baseline)", "经典 Ridge", "周期傅里叶\nRidge", "梯度提升树\n(GBDT)"]
    mae = [13445.6, 13800.7, 15630.9, 12667.5]
    rmse = [16564.1, 17890.5, 18854.1, 18007.9]
    fig, ax = plt.subplots(figsize=(6.8, 3.8), dpi=300)
    x = [0, 1, 2, 3]
    w = 0.34
    b1 = ax.bar([i - w / 2 for i in x], mae, width=w, color=["#7F8C8D", "#2E5B88", "#D35400", "#1E8449"], label="MAE (阳性样本/周)")
    b2 = ax.bar([i + w / 2 for i in x], rmse, width=w, color="#BDC3C7", edgecolor="#566573", label="RMSE (阳性样本/周)")
    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=9.5)
    ax.set_ylabel("预测误差（越低越好）", fontsize=10)
    ax.set_ylim(0, 22500)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in b1:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 280, f"{bar.get_height():,.0f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_title("美国 WHO FluNet 流感 14 周冬季留出集多模型回测误差对比", fontsize=10.5, pad=10)
    ax.legend(fontsize=8.5, loc="upper left")
    fig.tight_layout()
    f1 = FIG_DIR / "fig1_influenza_4model_backtest.png"
    fig.savefig(f1, dpi=300)
    plt.close(fig)

    # Fig 2: Microscopy 3-Algorithm Ablation
    algos = ["Otsu 全局阈值\n+ 距离分水岭", "Sauvola 局部\n自适应阈值", "Sobel 梯度\n分水岭"]
    counts = [305, 341, 304]
    fig, ax = plt.subplots(figsize=(6.4, 3.4), dpi=300)
    bars = ax.bar(algos, counts, width=0.45, color=["#2E5B88", "#1E8449", "#8E44AD"])
    ax.set_ylabel("检出候选细胞核数量（个）", fontsize=10)
    ax.set_ylim(0, 400)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    for bar in bars:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 8, f"{int(bar.get_height())} 个", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    ax.set_title("显微实验室三种分割管线在公开细胞样本（512×512）上的检出对比", fontsize=10.5, pad=10)
    fig.tight_layout()
    f2 = FIG_DIR / "fig2_microscopy_ablation.png"
    fig.savefig(f2, dpi=300)
    plt.close(fig)

    return [f1, f2]


def set_run_font(run, cn="宋体", en="Times New Roman", size_pt=12, bold=False, color=None):
    run.font.name = en
    run.font.size = Pt(size_pt)
    run.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), en)
    rfonts.set(qn("w:hAnsi"), en)


def add_body_p(doc, text, indent=True, space_after=0, bold_prefix=None):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r0 = p.add_run(bold_prefix)
        set_run_font(r0, cn="黑体", size_pt=12, bold=True)
    r = p.add_run(text)
    set_run_font(r, cn="宋体", size_pt=12)
    return p


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(16)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.5
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    set_run_font(r, cn="黑体", size_pt=16, bold=True)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5
    r = p.add_run(text)
    set_run_font(r, cn="黑体", size_pt=14, bold=True)
    return p


def add_three_line_table(doc, caption: str, headers: list[str], rows: list[list[str]]):
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(10)
    cap.paragraph_format.space_after = Pt(4)
    r = cap.add_run(caption)
    set_run_font(r, cn="黑体", size_pt=10.5, bold=True)

    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:bottom w:val="single" w:sz="12" w:space="0" w:color="000000"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/><w:left w:val="none"/><w:right w:val="none"/>'
        '</w:tblBorders>'
    )
    tbl_pr.append(borders)

    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell._tc.get_or_add_tcPr().append(
            parse_xml(f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="0" w:color="000000"/></w:tcBorders>')
        )
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)
        rr = p.add_run(h)
        set_run_font(rr, cn="黑体", size_pt=9.5, bold=True)

    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            p = table.cell(i, j).paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j > 0 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            rr = p.add_run(val)
            set_run_font(rr, cn="宋体", size_pt=9.5)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(6)


def add_figure(doc, img_path: Path, caption: str, width_cm: float = 14.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(img_path), width=Cm(width_cm))

    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(2)
    cap.paragraph_format.space_after = Pt(10)
    r = cap.add_run(caption)
    set_run_font(r, cn="宋体", size_pt=10.5)


def build_docx():
    f1, f2 = make_figures()
    doc = docx.Document()
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.54)
        sec.bottom_margin = Cm(2.54)
        sec.left_margin = Cm(3.0)
        sec.right_margin = Cm(2.8)
        sec.different_first_page_header_footer = True
        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = hdr.add_run("福州大学《医学人工智能》课程论文 — PATHOS 科研工作台设计与实现")
        set_run_font(hr, cn="宋体", size_pt=9, color=(100, 100, 100))

    # ==================== COVER ====================
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(36)
    r = p.add_run("福 州 大 学")
    set_run_font(r, cn="黑体", size_pt=26, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(34)
    r = p.add_run("《医学人工智能》课程期末论文")
    set_run_font(r, cn="黑体", size_pt=18, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("PATHOS：面向多病种传染病监测与显微图像分析的\n医学人工智能科研工作台设计与实现")
    set_run_font(r, cn="黑体", size_pt=17, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(48)
    r = p.add_run("PATHOS: Design and Implementation of a Medical AI Research Workbench for\nMulti-Disease Surveillance and Microscopy Image Analysis")
    set_run_font(r, cn="Times New Roman", en="Times New Roman", size_pt=12, bold=True)

    for k, v in [
        ("学生姓名：", "苏钦晨"),
        ("学　　号：", "102400126"),
        ("学院专业：", "计算机与大数据学院  软件工程"),
        ("课程名称：", "医学人工智能"),
        ("开源仓库：", "https://github.com/sabrina1647412733-collab/PATHOS"),
        ("在线演示：", "http://47.114.60.34:5180"),
        ("完成日期：", "2026 年 12 月"),
    ]:
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cp.paragraph_format.line_spacing = 1.6
        rk = cp.add_run(k)
        set_run_font(rk, cn="黑体", size_pt=12.5, bold=True)
        rv = cp.add_run(v)
        set_run_font(rv, cn="宋体", size_pt=12.5)

    doc.add_page_break()

    # ==================== ABSTRACT ====================
    add_h1(doc, "摘  要")
    add_body_p(
        doc,
        "传染病公共卫生监测、多尺度解剖病理阅读、显微细胞图像分析与时序流行病学建模通常分散在相互割裂的桌面软件、统计脚本与数据门户之中，导致研究过程难以端到端追溯与复现。针对这一工程与方法学痛点，本文设计并实现了一个开源的医学人工智能科研工作台 PATHOS，将多病种 3D 全球传染病观测、疾病权威图鉴、多尺度 3D 人体探索、多算法显微图像分割与真值评估、多模型机器学习时序回测、SEIR 动力学模拟以及可追溯研究档案整合至同一 Web 平台。"
    )
    add_body_p(
        doc,
        "系统采用前后端分离架构：前端基于 React 19、TypeScript、MapLibre GL 与 Three.js 构建，采用高通透暗室毛玻璃设计语言，支持 2D/3D 球面与极简/卫星双底图切换；后端基于 FastAPI、SQLAlchemy、PostgreSQL 17 / PostGIS 3.6 与独立隔离计算子进程构建，并实现本地用户名/密码认证与 12 小时服务端会话机制。在数据层，系统以 SHA-256 数据集版本溯源机制接入了 5 种权威公开全球传染病数据集（WHO COVID-19 周报、WHO FluNet 流感周报、WHO/OWID 猴痘周报、OpenDengue 登革热国家级监测及 WHO GHO 麻疹年报）与 JHU CSSE 中国省级归档，累计入库 411,754 条真实观测记录，并修复了 Natural Earth 边界与城镇点阵中的中国台湾岛几何合并与人口加权守恒映射。"
    )
    add_body_p(
        doc,
        "在算法与可复现评估层面，本文完成了两项核心强化：（1）在科研工作台的固定起点递归留出回测框架中，同时评估持平基线、经典自回归 Ridge、周期傅里叶 Ridge（叠加 52 周正余弦谐波特征）与梯度提升树（GBDT）四种方法，引入固定种子 2,000 次 Bootstrap 95% 置信区间与配对 ΔMAE 差值检验。真实实验揭示了富有价值的对照结论：在非周期突发型的德国 COVID-19 序列上 Ridge 未能优于持平基线（负结果），而在具有显著冬季周期性的美国 WHO FluNet 流感 14 周留出集上，GBDT 取得 MAE = 12,667.5，优于持平基线（13,445.6）达 −778.1；（2）在显微实验室中，将原有单算法扩展为 Otsu 全局阈值+距离分水岭、Sauvola 局部自适应阈值与 Sobel 梯度分水岭三种可比管线，支持上传同尺寸二值真值掩膜计算 Dice、IoU、精确率、召回率与像素准确率，并一键导出含原图、掩膜、轮廓、CSV、参数与 SHA-256 哈希的研究证据包（ZIP）。此外，平台还新增了 1347–1353 欧洲黑死病中世纪商道历史情景推演，丰富了公共卫生教学叙事。"
    )
    add_body_p(
        doc,
        "本文严格坚持科学边界声明：系统不将候选细胞核分割结果表述为临床诊断，也不将情景模型表述为真实未来疫情预测。平台已通过 39 项后端 PostGIS 自动化测试、11 项前端单元测试、生产构建与公网服务器（http://47.114.60.34:5180）多路由在线巡检，验证了其作为医学人工智能教学与可复现科研工作台的完整性与可靠性。"
    )
    add_body_p(doc, "医学人工智能；传染病监测；显微图像分割；多模型时序回测；可复现研究；PostGIS；FastAPI", indent=False, bold_prefix="关键词：")

    doc.add_page_break()

    # ==================== ENGLISH ABSTRACT ====================
    add_h1(doc, "Abstract")
    add_body_p(
        doc,
        "Infectious disease surveillance, anatomical pathology reading, microscopy image analysis, and epidemiological time-series modeling are traditionally fragmented across disconnected desktop software, ad-hoc scripts, and data portals, impeding end-to-end provenance tracking and reproducibility. To address this challenge, this paper presents PATHOS, an open-source medical AI research workbench unifying multi-disease 3D global surveillance, curated disease dossiers, multi-scale 3D human anatomy exploration, multi-algorithm microscopy segmentation with ground-truth evaluation, multi-model machine learning forecasting backtests, SEIR compartmental simulation, and a reproducible research archive in one web application."
    )
    add_body_p(
        doc,
        "PATHOS adopts a decoupled architecture powered by React 19, TypeScript, MapLibre GL, and Three.js on the frontend, and FastAPI, SQLAlchemy, PostgreSQL 17/PostGIS 3.6, and isolated CPU computation workers on the backend, protected by local username/password authentication and 12-hour server-side sessions. Using SHA-256 dataset versioning, the platform integrates five authoritative global surveillance datasets (WHO COVID-19, WHO FluNet Influenza, WHO/OWID Mpox, OpenDengue Dengue, and WHO GHO Measles) plus JHU CSSE China provincial archives—totaling 411,754 verifiable observations—with complete Chinese boundary geometry and population-weighted settlement proxies."
    )
    add_body_p(
        doc,
        "Methodologically, PATHOS introduces (1) a leak-free fixed-origin recursive backtesting framework comparing Persistence Baseline, Ridge, Seasonal-Fourier Ridge, and Gradient Boosted Decision Trees (GBDT) with fixed-seed 2,000-resample bootstrap 95% confidence intervals—demonstrating how GBDT outperforms the persistence baseline on seasonal US WHO FluNet influenza data (MAE 12,667.5 vs. 13,445.6) in sharp contrast to negative Ridge results on COVID-19; and (2) a three-pipeline microscopy ablation suite (global Otsu + EDT watershed, local adaptive Sauvola thresholding, and Sobel gradient watershed) with optional binary ground-truth Dice/IoU/Precision/Recall evaluation and SHA-256 ZIP evidence packaging. All 39 backend PostGIS tests, 11 frontend tests, production builds, and live server inspections pass with zero errors, strictly maintaining non-diagnostic scientific boundaries."
    )
    add_body_p(doc, "Medical Artificial Intelligence; Infectious Disease Surveillance; Microscopy Segmentation; Multi-Model Backtesting; Reproducible Research; PostGIS", indent=False, bold_prefix="Keywords: ")

    doc.add_page_break()

    # ==================== TOC ====================
    add_h1(doc, "目  录")
    for line in [
        "摘  要",
        "Abstract",
        "第 1 章 绪论",
        "    1.1 研究背景与问题提出",
        "    1.2 国内外研究现状分析",
        "    1.3 本文主要工作与科学边界声明",
        "第 2 章 系统需求分析与总体架构设计",
        "    2.1 目标场景与核心非功能需求",
        "    2.2 前后端分离架构与 PostGIS 空间数据模型",
        "    2.3 认证安全模型与可追溯数据版本设计",
        "第 3 章 核心算法与关键模块实现",
        "    3.1 五病种全球监测入库、台湾几何修复与高帧率渲染优化",
        "    3.2 固定起点多模型机器学习回测与 Bootstrap 置信区间",
        "    3.3 SEIR 动力学求解与 1347 欧洲黑死病历史情景推演",
        "    3.4 显微实验室三算法消融、真值评估与 SHA-256 证据包",
        "    3.5 多尺度 3D 人体探索与 Apple Pro 暗室交互界面设计",
        "第 4 章 系统实验与验证结果分析",
        "    4.1 多病种真实数据入库统计与空间覆盖验证",
        "    4.2 多模型时序回测正负结果对照实验分析",
        "    4.3 显微三算法消融对比与真值指标验证",
        "    4.4 自动化测试与公网部署在线巡检结果",
        "第 5 章 总结与展望",
        "    5.1 工作总结",
        "    5.2 局限性与未来方向",
        "参考文献",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.45
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(line)
        is_ch = line.startswith("第 ") or line in ("摘  要", "Abstract", "参考文献")
        set_run_font(r, cn="黑体" if is_ch else "宋体", size_pt=11.5, bold=is_ch)

    doc.add_page_break()

    # ==================== CHAPTER 1 ====================
    add_h1(doc, "第 1 章 绪论")

    add_h2(doc, "1.1 研究背景与问题提出")
    add_body_p(
        doc,
        "人工智能与大数据技术正在深刻重塑公共卫生监测、数字病理分析与传染病动力学研究的工作范式。COVID-19 全球大流行以及近年频发的季节性流感高峰、猴痘跨洲传播与热带登革热暴发，一方面推动了世界卫生组织（WHO）等权威机构向全球研究者开放标准化监测数据，另一方面也暴露出现有医学科研软件生态的严重割裂：流行病学监测数据多以原始 CSV 或 OData 接口发布，缺乏与地理空间边界、多病种对比及时间轴回放的统一整合；显微细胞图像分割高度依赖 ImageJ/Fiji 或独立 Python 脚本，难以与参数快照、真值掩膜评估及实验档案联动；而许多课程或原型级别的“疫情预测 AI”往往缺失严谨的持平基线对照与不确定性区间估计，甚至将示意性动力学模型错误包装为真实未来预测。"
    )
    add_body_p(
        doc,
        "对于医学人工智能、生物信息学与公共卫生方法学教学而言，迫切需要一个轻量、透明、可部署且严格遵守科学边界的统一科研工作台：既能够在一个入口内打通“全球宏观监测 → 疾病图鉴 → 人体器官/组织/细胞多尺度探索 → 显微图像量化分析 → 时序机器学习回测与动力学模拟 → 研究档案复现导出”的完整链路，又能在界面与数据契约层面明确区分真实观测数据与教学示意模型。"
    )

    add_h2(doc, "1.2 国内外研究现状分析")
    add_body_p(
        doc,
        "在公共卫生数据可视化领域，Johns Hopkins CSSE COVID-19 仪表盘、Our World in Data（OWID）以及 WHO 官方疫情面板树立了权威数据公开的标杆，但这些平台侧重单向数据展示，不提供用户侧的可复现机器学习回测、SEIR 情景交互或显微图像分析。在生物医学图像处理领域，Fiji/ImageJ、CellProfiler 以及基于深度学习的 StarDist 与 Cellpose 提供了强大的细胞核分割能力，但它们属于桌面/脚本工具，缺乏统一的多用户 Web 会话管理、空间流行病学上下文与结构化研究证据包导出。在传染病预测方法学研究方面，Reich 等人建立的 COVID-19 Forecast Hub 反复证明：在高度非平稳的突发疫情阶段，复杂模型未必优于简单的持平基线（Persistence Baseline），因此规范的固定起点留出验证、基线配对比较与 Bootstrap 置信区间已成为医学 AI 评估的必备标准。"
    )

    add_h2(doc, "1.3 本文主要工作与科学边界声明")
    add_body_p(
        doc,
        "基于上述背景，本文设计并完整实现了开源医学人工智能科研工作台 PATHOS（公开仓库：https://github.com/sabrina1647412733-collab/PATHOS；在线演示：http://47.114.60.34:5180）。本文的主要工程与方法学贡献包括：（1）构建了基于 PostgreSQL/PostGIS 与 React 19 的六模块一体化 Web 工作台，并采用 Apple Pro 级暗室毛玻璃设计语言重构了全站交互体验；（2）以 SHA-256 溯源机制接入 5 种真实全球传染病数据集与 JHU 中国省级归档，共计 411,754 条观测记录，并修复了中国台湾岛多边形合并与 25 处台湾城镇点阵的人口加权守恒映射；（3）在科研工作台实现了多病种 4 模型（持平基线、Ridge、周期傅里叶 Ridge、GBDT）固定起点留出回测与 2,000 次 Bootstrap 95% 置信区间检验，并新增 1347–1353 欧洲黑死病历史情景推演；（4）在显微实验室实现了 Otsu、Sauvola 与 Sobel 梯度分水岭三种分割管线消融对比、真值掩膜定量评估与 SHA-256 证据 ZIP 导出。"
    )
    add_body_p(
        doc,
        "范围与科学边界声明：本文属于医学人工智能系统设计与可复现工程实现类研究，不宣称临床辅助诊断能力，亦不宣称发现新的流行病学因果规律。系统中的显微分割输出明确标注为“候选细胞核/前景区域”，未提供可信真值掩膜时不报告准确率；全球情景与 1347 历史鼠疫推演以及封闭人群 SEIR 曲线均明确标注为教学与方法学示意，不作为真实疫情预测或公共卫生决策依据。"
    )

    # ==================== CHAPTER 2 ====================
    add_h1(doc, "第 2 章 系统需求分析与总体架构设计")

    add_h2(doc, "2.1 目标场景与核心非功能需求")
    add_body_p(
        doc,
        "PATHOS 面向医学人工智能课程教学、公共卫生数据阅读与方法学对比实验，凝练出五项核心工程需求：（1）真实数据与示意数据严格隔离，缺失值保留为空，绝不静默补零；（2）任何时序回测、动力学模拟与显微分割实验均须绑定输入数据快照哈希、算法版本号与运行依赖版本，确保数月后仍可在“研究档案”中精确复现；（3）显微图像计算与多模型回测须在独立子进程或受控信号量下执行，防止单次大图像任务阻塞 API 主线程或耗尽内存；（4）支持单机实验室环境与 Windows Server 公网一键部署，重启后数据库与上传文件完整持久；（5）在桌面端（1440×900）与移动端（390×844）均保持高可读性与无障碍键盘操作支持。"
    )

    add_h2(doc, "2.2 前后端分离架构与 PostGIS 空间数据模型")
    add_body_p(
        doc,
        "系统采用清晰的前后端分离架构。浏览器端由 React 19、TypeScript 5.9 与 Zustand 构建单页应用，利用 MapLibre GL 6.16 渲染支持 2D 墨卡托与 3D 球面投影的交互地球，利用 Three.js 0.187 加载经无损 gzip 压缩（12.29 MB → 7.60 MB）的 HuBMAP 3D 解剖模型。服务端由 FastAPI 与 Uvicorn 提供 REST API 及生产构建静态资源托管，通过 SQLAlchemy 2.0 与 Alembic 迁移管理 PostgreSQL 17 / PostGIS 3.6 中的 18 张核心业务表，涵盖地理实体（countries、regions、outbreak_events）、多病种监测（diseases、pathogens、organs、mechanisms、observations）、数据版本溯源（data_sources、dataset_versions、sync_jobs）、显微与科研实验（images、analyses、segmentations、artifacts、forecasts、simulations）以及用户会话（users、user_sessions）。"
    )

    add_h2(doc, "2.3 认证安全模型与可追溯数据版本设计")
    add_body_p(
        doc,
        "为替代早期单用户静态令牌模式，PATHOS 实现了完整的本地账号密码认证体系：首次访问 /login 时触发管理员初始化引导（密码长度 ≥ 8 位，后端采用安全盐值哈希存储）；登录成功后由服务端签发高熵随机令牌并记录至 user_sessions 表，默认 12 小时过期，前端默认仅存内存或可选 sessionStorage（关闭标签页即清除，不写入 localStorage），同时对显微图像、分割结果、预测回测与档案记录严格执行基于 owner_id 的资源所有权隔离。在数据溯源层，每一次外部数据集入库均计算原始文件 SHA-256 摘要并归档至 storage/sources/，使后续任意一次科研回测均可反查对应的原始数据版本与修订历史。"
    )

    # ==================== CHAPTER 3 ====================
    add_h1(doc, "第 3 章 核心算法与关键模块实现")

    add_h2(doc, "3.1 五病种全球监测入库、台湾几何修复与高帧率渲染优化")
    add_body_p(
        doc,
        "在数据工程层面，本文在原有 WHO COVID-19 周报（covid.py）与 JHU 中国省级归档（geography.py）基础上，设计并实现了幂等的多病种溯源入库模块 multi_disease.py，统一接入 WHO FluNet（GISRS）周度流感阳性监测、WHO/OWID 猴痘周报、OpenDengue V1.3 登革热国家级监测以及 WHO GHO（WHS3_62）麻疹年度监测四套权威数据源。后端 /api/atlas/availability 接口按病种动态计算时间跨度、报告频率（周/月/年）以及全球国家覆盖最充分的默认活跃日期（default_date），前端时间轴随之自动适配步长与区间，确保用户切换任意病种时 3D 地球即刻呈现丰富的全球热点分布。"
    )
    add_body_p(
        doc,
        "针对原版 Natural Earth 边界数据中因 WHO 列表不含独立 TW 代码而导致台湾岛几何被跳过的空间缺陷，本文在 geography.py 中实现了自动多边形合并逻辑，将台湾岛多边形并入 CN 的 PostGIS MultiPolygon（大陆 + 海南岛 + 台湾岛完整 3 多边形）；同时在前端人口加权制图估计模块 settlementProxy.ts 与情景模拟模块 GlobalScenario.tsx 中，在无独立 TW 观测键时将 settlements.geojson 中的 25 处台湾真实城镇（台北、高雄、桃园等）归入 CN 的人口权重分母统一归一化，严格保持区域总权重守恒。"
    )
    add_body_p(
        doc,
        "针对 6,690 处全球城镇点阵在 3D 球面播放时间轴时出现的卡顿问题，本文通过性能剖析定位到两大根因：一是 requestAnimationFrame 循环在 1,350 ms 内以 60 fps 持续调用 MapLibre 的 setGlobalStateProperty 触发全图重算，而实际插值仅持续 400 ms；二是每期切换均无差别重复写入全部 6,690 个点的 featureState。通过在 useAtlasMotion.ts 中引入“状态签名差异跳过 + 单帧批量提交 + 24 fps 时钟节流且 400 ms 到点即停”三项优化，并在 Atlas.tsx 中对 Esri 卫星底图实施按需懒加载（默认极简暗室模式零外部瓦片请求），彻底消除了首屏与播放卡顿。"
    )

    add_h2(doc, "3.2 固定起点多模型机器学习回测与 Bootstrap 置信区间")
    add_body_p(
        doc,
        "在科研工作台的时序回测模块（research_compute.py、research.py）中，系统严格执行无数据泄漏的固定起点递归留出评估协议：要求输入序列包含至少 30 个训练周与 4–26 个测试周，若范围内存在缺失或负修订值则直接拒绝计算，绝不补零。本文在原有 StandardScaler + Ridge 与持平基线基础上，新增了两种针对传染病周期与非线性演化特性的机器学习模型："
    )
    add_body_p(
        doc,
        "（1）周期傅里叶 Ridge（Seasonal-Fourier Ridge）：在 4 阶滞后特征 [y_{t-1}, y_{t-2}, y_{t-3}, y_{t-4}] 之外，叠加年度 52.1775 周的一阶与二阶傅里叶正余弦谐波特征 [sin(2πt/52.18), cos(2πt/52.18), sin(4πt/52.18), cos(4πt/52.18)]，使线性正则模型能够显式捕捉季节性流行波峰。（2）梯度提升决策树（GBDT，GradientBoostingRegressor）：以 80 棵深度为 3、学习率 0.08、子采样率 0.85、固定种子 20261108 的回归树在滞后与谐波联合特征空间拟合非线性增长与衰减动力学。所有模型在测试期均采用纯递归多步预测（仅将前一步预测值反馈作为下一步滞后输入，绝不触碰真实测试观测）。评估阶段使用固定种子（20261108）执行 2,000 次非参数 Bootstrap 重采样，输出各模型的 MAE、RMSE 及其 95% 置信区间，并计算每种模型相对于持平基线的配对 ΔMAE 差值及 95% 置信区间（负值表示优于基线）。"
    )

    add_h2(doc, "3.3 SEIR 动力学求解与 1347 欧洲黑死病历史情景推演")
    add_body_p(
        doc,
        "科研工作台的 SEIR 模块采用 scipy.integrate.solve_ivp（四阶五阶 Runge-Kutta RK45，相对容差 10^-8、绝对容差 10^-10、最大步长 1 天）数值求解封闭均匀混合人群的常微分方程组（dS/dt = -βSI/N，dE/dt = βSI/N - σE，dI/dt = σE - γI，dR/dt = γI），支持同时传入对比传播率 compare_beta 进行双曲线情景对照，并在数值层面强制检验非负性与总人口守恒。"
    )
    add_body_p(
        doc,
        "在全球情景模块（GlobalScenario.tsx）中，除现代全球航空尺度示意推演外，本文新增了「1347 欧洲黑死病（鼠疫）推演」历史预设模式：地图视角自动聚焦欧洲与地中海（采用 preserveAspectRatio='xMidYMid meet' 与 ResizeObserver 同步等比 Canvas 投影，杜绝宽屏拉伸变形），沿克里米亚卡法 → 君士坦丁堡 → 西西里墨西拿 → 热那亚/威尼斯/马赛 → 巴黎 → 伦敦 → 维也纳/布拉格 → 卑尔根/吕贝克 → 诺夫哥罗德/莫斯科绘制中世纪海运与陆路商道弧线，时间轴切换为 1347 年 03 月至 1353 年 03 月历史纪年，右侧实时联动历史节点卡片并支持自由调节 R_0、感染期与商路传播速率。"
    )

    add_h2(doc, "3.4 显微实验室三算法消融、真值评估与 SHA-256 证据包")
    add_body_p(
        doc,
        "显微图像分析由独立子进程 segment_worker.py 执行，单次请求受 400 万像素上限、45 秒墙钟超时与单并发信号量保护。为支持方法学消融对比，本文在经典全局 Otsu 阈值 + 形态学去噪/孔洞填充 + 欧氏距离变换分水岭（otsu）之外，扩展了两种针对常见显微成像伪影的分割管线：（1）Sauvola 局部自适应阈值（sauvola）：基于局部滑动窗口均值与标准差动态计算像素级阈值，有效克服荧光或明场显微成像中的光照不均与边缘暗角问题；（2）Sobel 梯度分水岭（sobel_watershed）：以平滑图像的 Sobel 梯度幅值作为分水岭高程图，利用距离变换局部极大值作为种子，使分割轮廓更紧密贴合细胞核真实梯度边界。"
    )
    add_body_p(
        doc,
        "在定量验证方面，系统提供可选的二值真值掩膜上传评估功能，严格校验尺寸一致后在统一坐标基准下计算混淆矩阵（TP、FP、FN、TN）与 Dice、IoU、精确率、召回率及像素准确率；点击「导出研究证据包（ZIP）」即可打包原图、二值实例掩膜、轮廓叠加图、逐区域形态统计 CSV、完整 JSON 参数、真值评估报告及各文件 SHA-256 校验清单。"
    )

    add_h2(doc, "3.5 多尺度 3D 人体探索与 Apple Pro 暗室交互界面设计")
    add_body_p(
        doc,
        "人体探索模块基于 HuBMAP CCF 3D 参考模型构建了五级多尺度观察路径，并在左侧目录新增纵向物理尺度标尺（~1.7 m 完整人体 → ~20 cm 肺与呼吸系统 → ~200 μm 肺泡组织 → ~10 μm II 型肺泡细胞 → ~100 nm 病原体电镜）。针对原版器官图谱网格中白底医学插图在暗色背景下视觉割裂的问题，本文统一将 9 张器官选择卡片重构为风格一致的暗室医学矢量线稿图标，并在右侧详情卡中以暗室反相保色图版（invert + hue-rotate 180°）呈现原始解剖插图；同时补全了猴痘（Mpox）的 WHO 事实档案与受累器官关联。全站样式表 theme.css 参考 Apple Pro 专业软件暗色毛玻璃设计规范，采用 saturate(180%) blur(28px) 材质层、同心圆角悬浮 HUD、macOS 分段控件与等宽数字遥测排版，显著提升了专业科研软件的沉浸感与操作效率。"
    )

    # ==================== CHAPTER 4 ====================
    add_h1(doc, "第 4 章 系统实验与验证结果分析")

    add_h2(doc, "4.1 多病种真实数据入库统计与空间覆盖验证")
    add_three_line_table(
        doc,
        "表 4-1  PATHOS 平台接入的多病种权威公开传染病数据集统计汇总",
        ["疾病名称", "权威数据源", "时间覆盖范围", "报告粒度", "默认活跃期覆盖国家", "入库观测条数"],
        [
            ["COVID-19", "WHO COVID-19 weekly", "2020-01-05 — 2026-10-18", "周报", "168 国 (2022-02-06)", "332,280"],
            ["COVID-19 (省级)", "JHU CSSE China Archive", "2020-01-22 — 2023-03-09", "日累计", "33 省级边界", "37,719"],
            ["流感 (Influenza)", "WHO FluNet (GISRS)", "2020-01-05 — 2026-11-29", "周报", "129 国 (2025-12-07)", "29,551"],
            ["猴痘 (Mpox)", "WHO / OWID Mpox", "2022-05-01 — 2026-05-03", "周报", "56 国 (2022-08-14)", "5,333"],
            ["登革热 (Dengue)", "OpenDengue National V1.3", "2015-01-31 — 2025-04-30", "月报", "55 国 (2024-01-31)", "3,784"],
            ["麻疹 (Measles)", "WHO GHO (WHS3_62)", "2000-12-31 — 2025-12-31", "年报", "136 国 (2019-12-31)", "3,087"],
        ],
    )
    add_body_p(
        doc,
        "如表 4-1 所示，PATHOS 目前在 PostgreSQL/PostGIS 中累计稳定存储了 411,754 条可追溯的真实流行病学观测记录、171 个国家/地区 PostGIS 多边形边界（含完整合并台湾岛的 CN 3 多边形几何）、33 个中国省级边界以及 6,690 处 Natural Earth 真实城镇坐标。所有数据源均保留原始 SHA-256 版本哈希与最近同步时间戳，支持在页面顶栏「数据与来源」中实时核查。"
    )

    add_h2(doc, "4.2 多模型时序回测正负结果对照实验分析")
    add_three_line_table(
        doc,
        "表 4-2  美国 WHO FluNet 流感 14 周冬季留出集（157 周训练）4 模型回测结果对比",
        ["预测方法", "核心特征", "MAE（阳性样本/周）", "RMSE（阳性样本/周）", "相对持平基线 ΔMAE"],
        [
            ["持平基线 (Persistence)", "最后训练周观测值", "13,445.6", "16,564.1", "0.0 (基准)"],
            ["经典 Ridge 递归", "4 阶滞后 + StandardScaler", "13,800.7", "17,890.5", "+355.1 (劣于基线)"],
            ["周期傅里叶 Ridge", "4 阶滞后 + 52 周谐波", "15,630.9", "18,854.1", "+2,185.3 (劣于基线)"],
            ["梯度提升树 (GBDT)", "4 阶滞后 + 52 周谐波非线性树", "12,667.5", "18,007.9", "−778.1 (优于基线)"],
        ],
    )
    add_figure(doc, f1, "图 4-1  美国 WHO FluNet 流感冬季高峰留出集四模型 MAE 与 RMSE 对比")
    add_body_p(
        doc,
        "表 4-2 与图 4-1 展示了 PATHOS 在真实美国 WHO FluNet 流感周报数据（训练集 2022-01-02 至 2024-12-29 共 157 周，测试集 2025-01-05 至 2025-04-06 共 14 周冬季高峰）上的固定起点多模型回测结果。与前期德国等五国 COVID-19 周报回测中线性 Ridge 普遍未能战胜持平基线的负结果形成鲜明对照：在具备强年度周期性与陡峭冬季峰谷结构的流感序列上，非线性梯度提升树（GBDT）成功捕捉了滞后趋势与季节相位的交互特征，以 MAE = 12,667.5 显著优于持平基线（13,445.6，ΔMAE = −778.1）及两种线性 Ridge 模型。同时，GBDT 的 RMSE（18,007.9）略高于持平基线，说明其在极端单周尖峰处仍存在一定平滑低估。这一“正负结果并存、MAE 与 RMSE 多指标互补”的实证发现，有力说明了医学 AI 时序预测中严格基线对比与不确定性报告的必要性。"
    )

    add_h2(doc, "4.3 显微三算法消融对比与真值指标验证")
    add_three_line_table(
        doc,
        "表 4-3  显微实验室三种分割管线在公开细胞样本（human-mitosis.png, 512×512）上的消融对比",
        ["分割管线", "阈值策略", "分水岭高程面", "有效参考阈值", "检出候选核数量", "典型适用场景"],
        [
            ["otsu", "全局 Otsu 阈值", "负欧氏距离变换", "0.117", "305 个", "背景均匀、对比度清晰样本"],
            ["sauvola", "31×31 局部自适应", "负欧氏距离变换", "0.035 (均值)", "341 个", "光照不均、边缘暗角或弱荧光样本"],
            ["sobel_watershed", "全局 Otsu 掩膜", "Sobel 梯度幅值", "0.117", "304 个", "细胞核边界清晰、需强边缘贴合样本"],
        ],
    )
    add_figure(doc, f2, "图 4-2  三种显微图像分割管线在公开细胞样本上的候选核检出数量对比")
    add_body_p(
        doc,
        "由表 4-3 与图 4-2 可见，在同一 512×512 公开细胞有丝分裂灰度图像（David Root, CC0）及相同预处理参数（σ = 1.0, min_area = 30 px², min_distance = 7 px）下，经典 Otsu 与 Sobel 梯度分水岭分别检出 305 个与 304 个候选区域，结果高度稳定；而 Sauvola 局部自适应阈值因能根据局部背景均值动态下调暗区阈值（平均有效阈值 0.035），额外检出了 36 个处于低亮度区域的弱信号候选细胞核（共 341 个）。结合系统内置的二值真值掩膜评估模块（Dice / IoU / Precision / Recall / Pixel Accuracy），研究者可直观量化不同管线在召回率与误检率之间的权衡，并将完整对比证据打包归档。"
    )

    add_h2(doc, "4.4 自动化测试与公网部署在线巡检结果")
    add_three_line_table(
        doc,
        "表 4-4  PATHOS 平台工程质量验证与公网部署验收汇总",
        ["验证维度", "测试命令 / 方法", "验证结果"],
        [
            ["后端 PostGIS 自动化测试", "RUN_POSTGIS_TESTS=1 python -m pytest -q", "39 passed / 0 failed / 0 skipped"],
            ["前端单元测试", "npm test (Node test runner)", "11 passed / 0 failed"],
            ["TypeScript 与生产构建", "tsc --noEmit && vite build", "0 errors，产出完整 dist 静态包"],
            ["Windows Server 公网部署", "47.114.60.34:5180 计划任务常驻运行", "HTTP 200，5 病种与 1347 情景在线可用"],
            ["多路由浏览器实测巡检", "巡检 /、/studio、/diseases、/micro、/human、/login", "全部路由正常渲染，零 JS 控制台错误"],
        ],
    )

    # ==================== CHAPTER 5 ====================
    add_h1(doc, "第 5 章 总结与展望")

    add_h2(doc, "5.1 工作总结")
    add_body_p(
        doc,
        "本文针对公共卫生数据监测、医学影像分析与流行病学建模工作流割裂的问题，设计并实现了开源医学人工智能科研工作台 PATHOS。系统完成了从 41 万余条 5 病种全球真实监测数据的 PostGIS 空间入库、高帧率 3D 球面渲染优化、4 模型固定起点机器学习回测与 Bootstrap 置信区间评估、1347 欧洲黑死病历史情景推演，到显微实验室 3 算法消融对比、真值评估与 SHA-256 证据包导出的全栈工程闭环，并顺利完成公网部署与全部 50 项前后端自动化测试。整个设计与实现过程始终恪守“不夸大临床诊断、如实报告正负实验结果、保留完整数据溯源”的科研规范。"
    )

    add_h2(doc, "5.2 局限性与未来方向")
    add_body_p(
        doc,
        "受限于单机 CPU 计算资源与课程周期，PATHOS 仍有三方面可进一步深化的方向：（1）在显微实验室引入轻量级 ONNX 推理后端（如预训练 StarDist 或 Cellpose 模型），实现传统形态学算法与深度神经网络在细胞核密集粘连场景下的同台 Dice/IoU 基准对比；（2）在人体探索模块中将 3D 多尺度路径从 COVID-19 扩展至流感、登革热与猴痘，进一步丰富多病种解剖与机制教学内容；（3）为多病种数据接入周期性自动增量同步调度与 HTTPS/TLS 反向代理，提升系统在长期公网运行中的自动化与安全等级。"
    )

    doc.add_page_break()

    # ==================== REFERENCES ====================
    add_h1(doc, "参考文献")
    refs = [
        "[1] World Health Organization. WHO COVID-19 dashboard global weekly data[DB/OL]. https://data.who.int/dashboards/covid19/data, 2026.",
        "[2] World Health Organization. Global Influenza Surveillance and Response System (GISRS) FluNet[DB/OL]. https://www.who.int/tools/flunet, 2026.",
        "[3] Dong E, Du H, Gardner L. An interactive web-based dashboard to track COVID-19 in real time[J]. The Lancet Infectious Diseases, 2020, 20(5): 533-534.",
        "[4] Clarke C, Lim A, Gupte P, et al. A global dataset of publicly available dengue case counts (OpenDengue)[J]. Scientific Data, 2024, 11: 296.",
        "[5] Mathieu E, Spooner F, Dattani S, et al. Mpox (monkeypox) global surveillance dataset[DB/OL]. Our World in Data, 2024.",
        "[6] Reich N G, Brooks L C, Fox S J, et al. A collaborative multiyear, multimodel assessment of seasonal influenza forecasting in the United States[J]. PNAS, 2019, 116(8): 3146-3154.",
        "[7] Friedman J H. Greedy function approximation: a gradient boosting machine[J]. Annals of Statistics, 2001, 29(5): 1189-1232.",
        "[8] Otsu N. A threshold selection method from gray-level histograms[J]. IEEE Transactions on Systems, Man, and Cybernetics, 1979, 9(1): 62-66.",
        "[9] Sauvola J, Pietikäinen M. Adaptive document image binarization[J]. Pattern Recognition, 2000, 33(2): 225-236.",
        "[10] Vincent L, Soille P. Watersheds in digital spaces: an efficient algorithm based on immersion simulations[J]. IEEE TPAMI, 1991, 13(6): 583-598.",
        "[11] van der Walt S, Schönberger J L, Nunez-Iglesias J, et al. scikit-image: image processing in Python[J]. PeerJ, 2014, 2: e453.",
        "[12] Pedregosa F, Varoquaux G, Gramfort A, et al. Scikit-learn: machine learning in Python[J]. Journal of Machine Learning Research, 2011, 12: 2825-2830.",
        "[13] Börner K, Teichmann S A, Quardokus E M, et al. Anatomical structures, cell types and biomarkers of the Human Reference Atlas (HuBMAP)[J]. Nature Cell Biology, 2021, 23(11): 1117-1128.",
        "[14] Hoffmann M, Kleine-Weber H, Schroeder S, et al. SARS-CoV-2 cell entry depends on ACE2 and TMPRSS2[J]. Cell, 2020, 181(2): 271-280.",
        "[15] Efron B, Tibshirani R J. An Introduction to the Bootstrap[M]. New York: Chapman and Hall/CRC, 1994.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.4
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.left_indent = Pt(21)
        p.paragraph_format.first_line_indent = Pt(-21)
        r = p.add_run(ref)
        set_run_font(r, cn="宋体", size_pt=10.5)

    OUT_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT_DOCX)
    t = "\n".join(p.text for p in doc.paragraphs)
    cn = sum(1 for ch in t if "\u4e00" <= ch <= "\u9fff")
    print(f"Saved PATHOS thesis: {OUT_DOCX}")
    print(f"Total chars: {len(t)} | Chinese chars: {cn} | Tables: {len(doc.tables)} | Images: {len(doc.inline_shapes)}")


if __name__ == "__main__":
    build_docx()
