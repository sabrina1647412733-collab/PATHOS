from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

BASE = Path(__file__).parent
OUT = BASE / 'PATHOS-网站使用说明-20261108.docx'

doc = Document()
for section in doc.sections:
    section.top_margin = Cm(2.2)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)

normal = doc.styles['Normal']
normal.font.name = 'Times New Roman'
normal.font.size = Pt(11)
normal._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
normal.paragraph_format.line_spacing = 1.4

for name, size in [('Title', 20), ('Heading 1', 14), ('Heading 2', 12)]:
    style = doc.styles[name]
    style.font.name = 'Times New Roman'
    style.font.size = Pt(size)
    style.font.bold = True
    style.font.color.rgb = RGBColor(0x1d, 0x2a, 0x30)

def p(text='', bold=False, size=None, align=None, style=None):
    paragraph = doc.add_paragraph(style=style)
    run = paragraph.add_run(text)
    run.bold = bold
    if size: run.font.size = Pt(size)
    if align is not None: paragraph.alignment = align
    return paragraph

def pic(name, width=6.3):
    doc.add_picture(str(BASE / 'figures' / name), width=Inches(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

def caption(text):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

doc.core_properties.author = '苏钦晨'
doc.core_properties.title = 'PATHOS 网站使用说明'
p('PATHOS 科研工作台', style='Title', align=WD_ALIGN_PARAGRAPH.CENTER)
p('网站使用说明', align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=16)
p('作者：苏钦晨    学号：102400126    单位：福州大学', align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
p('日期：2026 年 11 月 8 日', align=WD_ALIGN_PARAGRAPH.CENTER, size=11)
p('')

doc.add_heading('1. 访问地址', level=1)
p('浏览器打开：', bold=True)
p('http://47.114.60.34:5180/login', bold=True, size=13)
p('建议使用 Chrome 或 Edge 浏览器。首次访问时如果系统还没有账号，会显示「创建管理员账号」页面；设置管理员账号、显示名称和密码（至少 8 位）后，点击「创建并登录」。之后访问同一地址，使用该账号和密码登录。')
pic('login_ui.png', 6.2)
caption('图 1  PATHOS 登录页')

doc.add_heading('2. 页面功能', level=1)
doc.add_heading('2.1 全球观测', level=2)
p('登录后点击左侧「全球观测」。页面展示全球传染病地图、时间轴、报告期和地区统计。拖动底部时间轴可以查看不同报告期，地图上的红点表示报告数据对应的国家/地区，不是城市实际病例位置。')
pic('home_ui.png', 6.2)
caption('图 2  全球观测首页')

doc.add_heading('2.2 疾病图鉴与人体探索', level=2)
p('疾病图鉴提供五种疾病的病原体图片、传播途径和原始资料来源。人体探索提供 3D 人体、肺部路径和疾病相关器官卡；器官卡为教学性关联示意，不替代医学诊断。')
doc.add_heading('2.3 显微实验室', level=2)
p('显微实验室用于分析显微图像：先登录并填写图像来源与授权，打开图像并选择整图或 ROI，再点击「分析候选细胞核」。分析完成后可切换原图、轮廓和掩膜核查结果。')
p('如需做科研评估，在结果面板的「真值评估」中上传与图像同尺寸的二值真值掩膜，点击「计算指标」，系统会计算 Dice、IoU、精确率、召回率和像素准确率。点击「导出研究证据包（ZIP）」可下载原图、掩膜、轮廓、CSV、参数和评估记录。')
pic('micro_ui.png', 6.2)
caption('图 3  显微实验室')

doc.add_heading('2.4 科研工作台', level=2)
p('科研工作台包含「全球情景」「时序预测」「SEIR 模拟」三个标签。全球情景为教学性示意模型；时序预测使用 WHO COVID-19 周报数据做固定起点回测，并报告 MAE、RMSE 和 95% 置信区间；SEIR 为封闭均匀人群的假定参数模拟，不是真实未来预测。')
pic('studio_ui.png', 6.2)
caption('图 4  科研工作台')

doc.add_heading('2.5 研究档案', level=2)
p('研究档案保存预测回测、SEIR 模拟和显微分析记录。可以按实验类型、日期和关键词筛选，点击记录重新打开保存的参数、结果和来源信息。')
doc.add_heading('3. 使用边界', level=1)
p('1. 显微分析输出为候选细胞核/前景区域，不是病原体识别或临床诊断；没有真值时不报告准确率。')
p('2. 全球情景和 SEIR 是示意/情景模型，不是真实疫情预测。')
p('3. 页面中的红点是制图估计，空白不代表没有感染。')
p('4. 数据来源、参数和结果哈希随记录保存，论文引用时请同时引用原始数据源。')
doc.add_heading('4. 常见问题', level=1)
p('打不开页面：确认服务器 preview 正常运行，且 5180 端口已开放。')
p('登录失败：确认账号密码正确；如忘记管理员密码，可在服务器上重置。')
p('分析按钮不可用：先登录，并填写图像来源与使用授权。')
p('想换真值评估：重新上传与图像同尺寸的二值掩膜，前景为白色。')
doc.add_heading('5. 联系与说明', level=1)
p('本网站为福州大学课程作业/科研工作台展示，作者：苏钦晨，学号：102400126。')
p('系统为研究与教学用途，不作为临床诊断或公共卫生决策依据。')

doc.save(OUT)
print(OUT)
