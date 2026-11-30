from pathlib import Path
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.oxml.ns import qn

BASE = Path(__file__).parent
FIG = BASE / 'figures'
OUT = BASE / 'PATHOS-论文-20261108.docx'

doc = Document()
doc.core_properties.author = '苏钦晨'
doc.core_properties.title = 'PATHOS：面向传染病监测与显微图像分析的科研工作台设计与实现'
for section in doc.sections:
    section.top_margin = Cm(2.3)
    section.bottom_margin = Cm(2.3)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(2.5)

styles = doc.styles
normal = styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(10.5)
normal._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
normal.paragraph_format.line_spacing = 1.35
normal.paragraph_format.space_after = Pt(4)

for name, size in [('Title', 20), ('Heading 1', 14), ('Heading 2', 12), ('Heading 3', 11)]:
    style = styles[name]
    style.font.name = 'Times New Roman'
    style._element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
    style.font.size = Pt(size)
    style.font.bold = True
    style.font.color.rgb = RGBColor(0x1d, 0x2a, 0x30)

def p(text='', style=None, bold=False, size=None, align=None, italic=False, space_after=None):
    paragraph = doc.add_paragraph(style=style)
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    if size: run.font.size = Pt(size)
    if align is not None: paragraph.alignment = align
    if space_after is not None: paragraph.paragraph_format.space_after = Pt(space_after)
    return paragraph

def h(text, level=1):
    return doc.add_heading(text, level=level)

def caption(text):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x55, 0x66, 0x6c)
    return paragraph

def picture(name, width=6.3):
    doc.add_picture(str(FIG / name), width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

def table(headers, rows, widths=None, caption_text=None):
    if caption_text:
        caption(caption_text)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, text in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ''
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
        run.font.size = Pt(9)
        cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ''
            run = cells[i].paragraphs[0].add_run(str(value))
            run.font.size = Pt(9)
    if widths:
        for row in t.rows:
            for i, width in enumerate(widths):
                row.cells[i].width = Cm(width)
    doc.add_paragraph()
    return t

# --- title page ---
p('系统设计与实现类论文', align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
p('PATHOS：面向传染病监测与显微图像分析的科研工作台设计与实现', style='Title', align=WD_ALIGN_PARAGRAPH.CENTER)
p('PATHOS: A Research Workbench for Infectious Disease Surveillance and Microscopy Image Analysis', align=WD_ALIGN_PARAGRAPH.CENTER, italic=True, size=11)
p('', space_after=18)
p('作者：苏钦晨    学号：102400126', align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
p('单位：福州大学', align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
p('日期：2026 年 11 月 8 日', align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
p('', space_after=20)
p('说明：本文为系统类论文，重点评价平台的设计、实现与可复现研究流程；不将系统中的示意数据或候选区域分割结果表述为临床诊断或流行病学因果结论。', size=9, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
doc.add_page_break()

# --- abstract ---
h('摘要', 1)
p('传染病监测、公共卫生数据阅读与显微图像分析通常分散在不同的软件与工作流中。本文设计并实现了一个名为 PATHOS 的本地科研工作台，将全球疫情观测、疾病与人体解剖阅读、显微图像候选区域分割、时序回测、SEIR 情景模拟和研究档案整合到同一个 Web 系统中。系统采用 React 19、TypeScript、MapLibre GL 与 Three.js 构建前端，使用 FastAPI、SQLAlchemy、PostgreSQL/PostGIS 与独立计算 worker 构建后端；同时实现本地用户名/密码账号与 12 小时服务端会话。')
p('针对显微分析缺少真值评估的问题，本文在原有 Otsu、形态学和分水岭流程上增加可选的真值掩膜评估，支持 Dice、IoU、精确率、召回率与像素准确率，并生成包含原图、掩膜、轮廓、CSV、参数和 SHA256 的研究证据包。针对预测回测只报告点估计的问题，系统增加固定种子 bootstrap 95% 置信区间以及 Ridge 与持平基线的配对 MAE 差值。本文使用真实 WHO COVID-19 周报数据对德国等五个国家进行固定起点回测，并报告 Ridge 未优于持平基线的负结果；该结果说明基线比较和不确定性报告的必要性。')
p('本文的贡献是工程与可复现流程层面的：系统提供可追溯的数据、参数、评估指标和证据导出，但不宣称临床诊断能力，也不把示意性情景模型当作真实预测。系统通过 39 项后端测试、11 项前端测试、7 个主要路由的浏览器检查及 HTTP 烟测。')
p('关键词：传染病监测；数据可视化；显微图像分割；真值评估；可复现研究；FastAPI；Web 应用', bold=True)
doc.add_page_break()

# --- 1 introduction ---
h('1 引言', 1)
h('1.1 研究背景', 2)
p('COVID-19 大流行推动了公共卫生数据开放，但也暴露出数据阅读、模型解释与研究记录之间的割裂：疫情数据常以周报或事件表发布，显微图像分析常依赖独立桌面软件，预测模型又常缺少基线比较与不确定性说明。对于课程设计、毕业设计或方法学研究，一个能够把数据、可视化、分析与证据导出连接起来的轻量平台，具有实际教学与科研价值。')
p('现有通用 BI 工具擅长仪表盘，但不提供显微图像分割和候选区域评估；通用图像处理工具可以分割，却缺少疫情时序、研究档案和统一身份系统。本文选择“系统工作台”作为定位：不试图替代临床信息系统，也不声称发现新的流行病学规律，而是把可复现的研究流程做成一个可操作、可检查的 Web 应用。')
h('1.2 本文工作', 2)
p('本文的主要工作包括：（1）设计并实现统一的 PATHOS Web 工作台，覆盖全球观测、疾病图鉴、人体探索、显微实验室、科研工作台和研究档案六个页面；（2）实现本地用户名/密码登录与服务端会话，替代单用户令牌模型；（3）在显微分析中加入可选真值掩膜评估和可复现证据 ZIP；（4）在时序回测中加入 bootstrap 置信区间与配对基线比较；（5）使用真实 WHO 数据和合成显微数据完成系统级验证。')
h('1.3 范围与声明', 2)
p('本文属于系统设计与实现类研究，不是临床诊断研究、流行病学因果研究或生物学机制研究。系统中的全球情景模型为客户端 SIR 示意，SEIR 为封闭均匀人群假设下的情景模拟；显微分析输出的是“候选区域”，只有在用户提供可信真值掩膜时才计算分割指标。所有图表与页面中的提示均保留这些边界。')

# --- 2 design ---
h('2 系统需求与总体设计', 1)
h('2.1 使用场景与需求', 2)
p('目标用户为进行传染病数据阅读、公共卫生课程作业、显微图像分析练习或方法学比较的研究生与教师。核心需求包括：统一入口与账号；真实数据与示意数据明确区分；显微分析可复核；预测回测可复现；研究记录可导出；系统可在单机或实验室局域网部署。')
h('2.2 总体架构', 2)
p('系统采用前后端分离架构，如图 1 所示。浏览器端负责地图、图表、图像查看和交互；FastAPI 提供 REST API、认证和业务编排；独立 worker 执行图像分割与计算；PostgreSQL/PostGIS 保存地理、时序、用户、会话和研究记录；本地证据存储保存原始图像、掩膜、轮廓、CSV 和证据 ZIP。')
picture('architecture.png', 6.3)
caption('图 1  PATHOS 总体架构：数据源、API、计算 worker 与可复现证据层。')
h('2.3 模块划分', 2)
p('前端包含六个业务页面与登录页：全球观测（全屏地图与时间轴）、疾病图鉴、人体探索（3D 人体与器官卡）、显微实验室（上传/ROI/分割/评估）、科研工作台（全球情景、时序预测、SEIR）和研究档案（历史实验筛选与重开）。后端按认证、地图数据、显微、研究和预览服务拆分路由，显微计算在独立 worker 中执行，避免阻塞 API 进程。')
picture('home_ui.png', 6.3)
caption('图 2  PATHOS 全屏全球观测首页（1440×900）：地图、时间轴与报告期控制。')

# --- 3 data ---
h('3 数据与数据治理', 1)
h('3.1 数据源与规模', 2)
p('当前本地数据库包含 234 个国家/地区、369,999 条流行病学观测和 5 种疾病。观测主要来自 WHO COVID-19 周报（332,280 条）与 JHU CSSE 中国省级累计数据（37,719 条）；其余数据源提供疾病资料、病原体图像、解剖素材和官方事件。表 1 给出了论文实验中使用的核心数据与许可说明。')
doc.add_page_break()
table(['数据源', '用途', '规模/粒度', '许可与说明'], [
    ['WHO COVID-19 weekly', '全球周报病例时序', '332,280 条周度观测', 'WHO 数据页面；保留报告期与修订信息'],
    ['JHU CSSE China provincial', '中国省级累计序列', '37,719 条', 'CC BY 4.0；不编造 2023-03-09 后报告'],
    ['Natural Earth', '国家边界与制图锚点', '234 个国家/地区', '公共领域；不作为疫情边界'],
    ['WHO Disease Outbreak News', '五种疾病官方事件', '事件表', '原文链接与地理精度保留'],
    ['HuBMAP CCF', '人体与肺 3D 参考模型', 'GLB 资产', 'CC BY 4.0；仅改变材质与相机'],
    ['Pressbooks / Blausen', '疾病相关器官教学图', '7 张器官图', '开放教育资料；逐图见 data/ORGAN-IMAGES.json'],
], widths=[3.5, 3.3, 4.0, 5.0], caption_text='表 1  核心数据源与使用边界')
h('3.2 缺失、修订与质量规则', 2)
p('系统不把缺失值填成零。回测要求连续周记录、报告状态为 reported、数值非负且有限；训练集至少 30 周，测试集 4—26 周。对于缺失、负修订或不连续报告，API 直接返回 422，而不是进行静默插值。每次回测保存输入快照、数据源 URL、快照 SHA256 和依赖版本，以便复核。')
h('3.3 疾病覆盖边界', 2)
p('COVID-19 具有全球周报时序，可进行回测；流感、登革热、埃博拉病毒病和麻疹目前主要接入 WHO 官方事件，不伪造全球周报病例。疾病页面对每种疾病显示其可用数据类型；人体探索的器官卡是教学性关联示意，不替代医学资料。')

# --- 4 methods ---
h('4 关键方法', 1)
h('4.1 地图与时间序列阅读', 2)
p('全球观测页使用 MapLibre GL 渲染地图，以真实年份边界生成时间刻度，红点按报告国家/地区和报告期展示。疫情数据与官方事件分开展示，事件保留原文地理精度；地图底图在离线环境下回退到本地边界，不把制图锚点当作病例坐标。')
h('4.2 全球情景模型', 2)
p('科研工作台的全球情景使用客户端 SIR 模型作教学性示意：参数包括起点国家、R₀、感染期、初始病例、流动强度和模拟天数；居民点分布来自 Natural Earth populated places。该模型明确标注“示意、非真实预测、非病例数”，不写入数据库，也不用于论文中的真实传播估计。')
h('4.3 显微候选区域分割', 2)
p('显微实验室接受 PNG/JPEG/TIFF 图像，支持整图和矩形 ROI。预处理将图像转为灰度并归一化；使用高斯平滑、Otsu 自动阈值（或手动阈值）、形态学去除小目标和填洞；若启用分水岭，则用距离变换和局部峰值拆分粘连区域。输出为实例标签图、轮廓叠加图、逐对象 CSV 和参数 JSON。所有输出被定义为“候选细胞核/前景区域”，不是病原体识别。')
h('4.4 真值评估指标', 2)
p('用户可上传与图像同尺寸的二值真值掩膜。设预测前景与真值前景的像素混淆矩阵为 TP、FP、FN、TN，则 Dice = 2TP/(2TP+FP+FN)，IoU = TP/(TP+FP+FN)，Precision = TP/(TP+FP)，Recall = TP/(TP+FN)，Pixel Accuracy = (TP+TN)/(TP+FP+FN+TN)。若分析使用了 ROI，真值先按整图尺寸校验，再裁剪到对应 ROI。没有真值时系统不报告准确率。')
h('4.5 回测与不确定性', 2)
p('时序预测采用固定起点递归留出：训练集拟合 StandardScaler + Ridge，使用 4 个滞后周预测下一周，再递归预测整个测试区间；持平基线一直使用最后训练周值。测试值只参与评价，不参与特征或调参。对测试期逐周绝对误差进行固定种子（20261108）非参数 bootstrap，重采样 2000 次，报告 MAE/RMSE 的 95% 区间，并计算 Ridge 与基线的配对 MAE 差值和其 95% 区间。')
h('4.6 账号与会话', 2)
p('系统使用本地用户名/密码账号。密码以 PBKDF2-SHA256（随机盐、180,000 次迭代）保存；登录成功后生成随机会话令牌，数据库只保存令牌 SHA-256 哈希，会话默认 12 小时有效。首次运行通过 bootstrap 流程创建管理员；旧 PATHOS_API_TOKEN 仅保留为本地脚本通道。')
h('4.7 研究证据包', 2)
p('每次显微分析可导出 ZIP，内容包括原始图像、labels.png、overlay.png、objects.csv、result.json、evidence.json 和 README.txt。evidence.json 记录图像 SHA256、参数、算法版本、文件清单和真值评估；这使得论文中的每个数值都能追溯到具体输入与输出。')

# --- 5 implementation ---
h('5 系统实现', 1)
h('5.1 技术栈', 2)
p('前端使用 React 19、TypeScript、Vite 7、MapLibre GL 6、Three.js 0.187 和 Zustand。后端使用 FastAPI、SQLAlchemy 2、Alembic、PostgreSQL 17 + PostGIS 3.6；显微 worker 使用 scikit-image、SciPy、NumPy 和 Pillow；预测与 SEIR 使用 scikit-learn 和 SciPy solve_ivp。生产预览由 FastAPI 静态服务提供，API 默认绑定 127.0.0.1:8011，预览默认 127.0.0.1:5180。')
table(['层', '关键实现', '作用'], [
    ['前端', 'React 19 + TypeScript + Vite；MapLibre；Three.js；Zustand', '页面、地图、3D 人体、状态管理'],
    ['API', 'FastAPI；SQLAlchemy；Alembic；Pydantic', '认证、数据、显微、科研接口'],
    ['计算', 'scikit-image；SciPy；scikit-learn；独立 worker', '分割、SEIR、Ridge 回测'],
    ['存储', 'PostgreSQL 17 + PostGIS；本地文件系统', '地理/时序/用户/会话/证据'],
    ['部署', 'Uvicorn；本地预览；PATHOS_API_TOKEN 兼容', '单机/实验室局域网'],
], widths=[2.5, 7.5, 5.5], caption_text='表 2  系统技术栈与职责')
h('5.2 后端与数据库', 2)
p('数据库迁移分为初始研究 schema、地理/事件来源字段和 0003 认证表。认证表包括 user_accounts 与 user_sessions；研究记录通过 owner_id 隔离。显微记录包括 image_analysis_jobs、segmentation_results 和 research_artifacts；预测与模拟分别保存 forecast_experiments 和 simulation_experiments。所有结果保存参数、时间戳、算法版本和来源哈希。')
h('5.3 前端交互与可访问性', 2)
p('前端采用深色分层界面，但保留输入、选中态和弹窗的必要边界；地图页支持抽屉导航与全屏；显微页支持缩放、平移、ROI、原图/轮廓/掩膜切换；研究页支持方向键读取曲线、Home/End 跳转首尾。错误提示使用 role="alert"，加载状态使用 role="status"，按钮与输入具有可读标签。')
picture('studio_ui.png', 6.3)
caption('图 3  科研工作台：全球情景地图与参数控制。')
picture('micro_ui.png', 6.3)
caption('图 4  显微实验室：图像、ROI、候选区域与结果核查。')
h('5.4 系统访问与演示', 2)
p('系统演示地址：http://47.114.60.34:5180/login。首次打开时，如果系统还没有账号，页面会显示「创建管理员账号」；设置用户名、显示名称和密码后即可进入科研工作台。之后访问同一地址使用用户名和密码登录。')
p('登录后可通过左侧导航进入全球观测、疾病图鉴、人体探索、显微实验室、科研工作台和研究档案。显微实验室需要先登录并填写图像来源与授权；科研工作台的预测回测和 SEIR 模拟需要先登录。建议演示时使用 Chrome 或 Edge 浏览器，并在服务器本机或同一网络环境中访问。')

# --- 6 experiments ---
h('6 实验与结果', 1)
h('6.1 实验环境与验证方法', 2)
p('系统在 Windows 本机运行：前端生产构建由 Vite 生成，API 由 Uvicorn 运行，数据库为本地 PostgreSQL/PostGIS。浏览器验收使用 headless Edge 在 1440×900 和 390×844 两种视口下访问七个路由；同时执行后端 pytest、前端 node test 与 HTTP 烟测。表 3 汇总了验证结果。')
table(['验证项', '方法', '结果'], [
    ['后端测试', 'RUN_POSTGIS_TESTS=1 pytest -q', '39 passed / 0 skipped'],
    ['前端测试', 'npm test', '11/11 passed'],
    ['生产构建', 'npm run build（tsc --noEmit + vite build）', '通过'],
    ['HTTP 烟测', 'scripts/verify_http.py', '28 正向 + 5 拒绝检查通过'],
    ['路由检查', 'headless Edge 访问 7 个路由', '控制台错误 0；API 4xx/5xx 0；无横向溢出'],
], widths=[3.2, 7.0, 5.3], caption_text='表 3  系统验证结果')
h('6.2 显微分割流程验证', 2)
p('为验证“真值上传—指标计算—结果恢复”链路，使用 128×128 合成灰度图：深色背景上有两个亮色椭圆目标，并加入标准差 12 的高斯噪声；以生成掩膜作为真值。对平滑参数 σ 和小目标面积阈值进行网格测试，结果如表 4。该实验只验证流程和指标计算，不代表临床或真实显微图像的泛化性能。')
table(['σ', 'min_area', '候选对象', 'Dice', 'Precision', 'Recall'], [
    ['0', '30', '2', '1.0000', '1.0000', '1.0000'],
    ['1', '30', '2', '0.9978', '1.0000', '0.9955'],
    ['2', '30', '2', '0.9959', '0.9968', '0.9949'],
], widths=[1.8, 2.6, 2.6, 3.0, 3.0, 3.0], caption_text='表 4  合成显微数据上的流程验证（非临床基准）')
h('6.3 真实 WHO 数据回测', 2)
p('以 WHO COVID-19 周报中德国、美国、日本、巴西和英国的 2021-01-03 至 2023-01-01 连续周序列为对象，训练截止 2022-10-02，测试 14 周。表 5 给出 Ridge 与持平基线的 MAE。可以看到在本设定下 Ridge 的 MAE 在所有五个国家都高于持平基线，说明“模型比基线更好”不能默认成立；这恰好说明基线比较和置信区间是必要的。')
table(['国家', 'Ridge MAE', '持平基线 MAE', '差值（Ridge−基线）'], [
    ['德国 DE', '171,619.9', '141,937.5', '+29,682.4'],
    ['美国 US', '395,196.4', '85,775.4', '+309,421.0'],
    ['日本 JP', '381,351.8', '277,066.4', '+104,285.4'],
    ['巴西 BR', '139,598.8', '83,743.4', '+55,855.4'],
    ['英国 GB', '114,971.7', '12,839.0', '+102,132.7'],
], widths=[2.7, 3.5, 3.5, 4.5], caption_text='表 5  五个国家的固定起点留出回测（14 个测试周）')
p('图 5 展示了德国测试期的观测值、Ridge 递归预测和持平基线。德国 Ridge−基线 MAE 差值为 29,682.4，其 bootstrap 95% 区间约为 [−2,681.5, 61,796.1]，区间跨 0，不能据此宣称稳定优于或劣于基线；但点估计提示 Ridge 在该段下降期存在明显滞后。该结果是系统生成的负面/中性结果，不应被包装成“模型成功”。')
picture('forecast_de.png', 6.2)
caption('图 5  德国 COVID-19 周报固定起点回测：观测值、Ridge 与持平基线。')
h('6.4 SEIR 情景模拟', 2)
p('使用默认参数（N=100,000，E=20，I=10，R=0，β=0.35/天，潜伏期 5.2 天，感染期 7 天，模拟 180 天）得到示意曲线。模型给出假定 R₀=2.45、感染峰值约 12,788 人、峰值日第 91 天。该数值只反映封闭均匀人群假设和固定参数，不是实际疫情预测，也不能用于政策推断。')
picture('seir_default.png', 6.2)
caption('图 6  默认参数下的 SEIR 情景模拟（示意，非真实预测）。')
h('6.5 登录与可复现证据', 2)
p('方案 B 登录已完成实测：首次创建管理员账号，用户名/密码登录后跳转科研工作台，顶栏显示账号名，sessionStorage 中存在会话，GET /api/auth/me 返回正确用户。显微证据包实测下载 ZIP，包含 README.txt、evidence.json、原始图像、labels.png、overlay.png、objects.csv 和 result.json。所有测试账号和测试记录在验证后清理。')

# --- 7 discussion ---
h('7 讨论', 1)
h('7.1 系统能支撑什么', 2)
p('本文系统适合支撑系统类、工具类、教学类和方法学预实验论文：可以描述平台架构、真实数据接入、显微候选区域分割、真值评估、预测回测与证据导出。对于“某模型优于基线”的结论，系统提供基线、MAE/RMSE、bootstrap 区间和配对差值，能够支持诚实的负面结果报告。对于“某疾病传播规律”或“某临床指标准确率”的结论，系统本身不足以支撑，还需要外部数据、标注与统计设计。')
h('7.2 局限', 2)
p('第一，COVID-19 之外四种疾病目前只有官方事件，不能做全球周报回测；第二，显微评估需要用户提供真值掩膜，系统没有内置公开标注数据集；第三，回测仅覆盖单一数据源和固定起点，未做多国分层、外部验证或因果识别；第四，系统只在本机/实验室环境验证，未进行真实用户研究和长期运行评估；第五，SEIR 与全球情景均为示意模型，不是预测工具。')
h('7.3 伦理与可复现性', 2)
p('系统明确标注非诊断、非预测、非病例数；不把候选区域或模型输出包装为临床结论。图像来源、许可、SHA256、参数和算法版本随结果保存；对于历史记录，用户可以重新打开并核对原图与参数。论文写作时应引用原始数据源和本文的证据包，不应只引用页面截图。')

# --- 8 conclusion ---
h('8 结论与未来工作', 1)
p('本文设计并实现了 PATHOS 科研工作台，将传染病地图、疾病/人体阅读、显微图像分割、时序回测、SEIR 情景和研究档案统一到一个可复现的 Web 系统中。新增的真值评估、bootstrap 置信区间、配对基线比较和研究证据包，使系统从“展示型页面”提升为可进行方法比较和可复现记录的科研工具。系统测试与真实 WHO 数据回测均已完成，其中 Ridge 未优于持平基线的负结果被如实保留。')
p('未来工作包括：接入有明确许可的公开显微标注数据集，建立多图像批处理与汇总统计；引入多中心外部验证和更严格的统计设计；扩展非 COVID-19 疾病数据；增加项目级协作与权限细化；在真实用户中评估可用性与工作流效率。')

# --- refs ---
h('参考文献', 1)
refs = [
    '[1] World Health Organization. WHO COVID-19 dashboard[EB/OL]. https://data.who.int/dashboards/covid19/data.',
    '[2] Johns Hopkins University. COVID-19 Data Repository by the Center for Systems Science and Engineering (CSSE)[EB/OL]. https://github.com/CSSEGISandData/COVID-19.',
    '[3] Natural Earth. Admin 0 countries and populated places[EB/OL]. https://www.naturalearthdata.com/.',
    '[4] HuBMAP Consortium. CCF 3D Reference Object Library[EB/OL]. https://hubmapconsortium.github.io/ccf/pages/ccf-3d-reference-library.html.',
    '[5] van der Walt S, Schönberger J L, Nunez-Iglesias J, et al. scikit-image: image processing in Python[J]. PeerJ, 2014, 2: e453.',
    '[6] Otsu N. A threshold selection method from gray-level histograms[J]. IEEE Transactions on Systems, Man, and Cybernetics, 1979, 9(1): 62-66.',
    '[7] Dice L R. Measures of the amount of ecologic association between species[J]. Ecology, 1945, 26(3): 297-302.',
    '[8] Efron B. Bootstrap methods: another look at the jackknife[J]. The Annals of Statistics, 1979, 7(1): 1-26.',
    '[9] Pedregosa F, Varoquaux G, Gramfort A, et al. Scikit-learn: machine learning in Python[J]. Journal of Machine Learning Research, 2011, 12: 2825-2830.',
    '[10] MapLibre GL JS[EB/OL]. https://maplibre.org/.',
    '[11] FastAPI[EB/OL]. https://fastapi.tiangolo.com/.',
    '[12] PostgreSQL Global Development Group. PostgreSQL 17 documentation[EB/OL]. https://www.postgresql.org/docs/17/.',
]
for ref in refs:
    p(ref, size=9.5)

# --- appendix ---
doc.add_page_break()
h('附录 A 网站使用说明', 1)
p('A.1 访问地址')
p('系统演示地址：http://47.114.60.34:5180/login。系统部署在阿里云服务器上，使用浏览器访问即可，不需要安装客户端。')
p('A.2 首次登录')
p('首次打开登录页时，系统会检测是否已有账号。如果没有账号，页面显示「创建管理员账号」，填写管理员账号、显示名称、密码（至少 8 位）并确认密码，点击「创建并登录」。账号创建成功后会自动进入科研工作台。')
p('A.3 主要页面')
p('全球观测：查看全球传染病地图、时间轴、报告期与地区统计；疾病图鉴：阅读五种疾病的病原体、传播和来源；人体探索：查看 3D 人体、肺部路径与疾病相关器官卡；显微实验室：上传显微图像、选择 ROI、运行候选区域分割、上传真值掩膜评估并导出证据包；科研工作台：查看全球情景、执行时序回测与 SEIR 情景模拟；研究档案：按类型、日期和关键词筛选已保存实验并重新打开。')
p('A.4 使用边界')
p('显微分割输出为候选细胞核/前景区域，不是病原体识别或临床诊断；没有真值掩膜时不报告准确率。全球情景和 SEIR 为示意/情景模型，不是真实疫情预测。')
picture('login_ui.png', 6.2)
caption('图 7  PATHOS 登录页：首次使用创建管理员账号，之后使用用户名和密码登录。')

# --- footer ---
for section in doc.sections:
    footer = section.footer.paragraphs[0]
    footer.text = 'PATHOS · 2026-11-08 · 系统类研究，非临床诊断'
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in footer.runs:
        run.font.size = Pt(8)
        run.font.color.rgb = RGBColor(0x77, 0x77, 0x77)

doc.save(OUT)
print(OUT)
