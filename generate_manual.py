# -*- coding: utf-8 -*-
"""生成软件操作手册docx"""

from docx import Document
from docx.shared import Inches, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml.ns import qn
import os

doc = Document()

# 设置中文字体
def set_run_font(run, font_name='宋体', size=12):
    run.font.size = Pt(size)
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn('w:eastAsia'), font_name)

def add_heading(doc, text, level=1):
    p = doc.add_heading(text, level=level)
    for run in p.runs:
        run.font.name = '黑体'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')
    return p

def add_para(doc, text):
    p = doc.add_paragraph(text)
    for run in p.runs:
        run.font.name = '宋体'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        run.font.size = Pt(12)
    p.paragraph_format.line_spacing = 1.5
    return p

def add_short_para(doc, text):
    """添加短段落（每段不超过2句话，每句不超过30字）"""
    p = doc.add_paragraph(text)
    for run in p.runs:
        run.font.name = '宋体'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        run.font.size = Pt(12)
    p.paragraph_format.line_spacing = 1.5
    return p

# ============ 软件概述 ============
add_heading(doc, '一、软件概述', 1)
add_short_para(doc, '本软件是基于大数据分析技术开发的太阳能热水器健康度评估与故障诊断平台，使用Python语言和Flask框架构建，主要解决了太阳能热水器设备健康状态难以量化、故障发现滞后等痛点问题，适用于住宅小区、工业厂房、学校宿舍、商业建筑等场景下的太阳能热水系统运维管理。')

# ============ 部署与安装 ============
add_heading(doc, '二、运行环境配置说明', 1)

add_heading(doc, '1. 硬件环境要求', 2)
add_short_para(doc, '开发环境硬件配置为Intel酷睿i5处理器、16GB内存、256GB固态硬盘。')
add_short_para(doc, '运行环境的最低配置为Intel酷睿i3处理器、8GB内存、100GB可用磁盘空间，建议配置为Intel酷睿i5及以上处理器、16GB内存、256GB及以上固态硬盘。')

add_heading(doc, '2. 操作系统要求', 2)
add_short_para(doc, '开发环境采用Windows 10及以上64位操作系统。')
add_short_para(doc, '服务端支持Windows 7及以上操作系统或Linux服务器系统，客户端支持Windows、macOS、Linux等主流操作系统。')

add_heading(doc, '3. 软件依赖环境', 2)
add_short_para(doc, '后端开发语言为Python 3.10，使用的核心框架为Flask 2.3版本。')
add_short_para(doc, '前端开发语言为JavaScript，使用Vue.js 2.7版本和ECharts 5.4版本。')
add_short_para(doc, '数据库采用SQLite 3轻量级数据库，无需额外安装数据库服务器。')
add_short_para(doc, '报告导出功能依赖openpyxl库（生成Excel）和reportlab库（生成PDF）。')

add_heading(doc, '4. 浏览器要求', 2)
add_short_para(doc, '客户端浏览器建议使用Chrome 90及以上版本、Firefox 88及以上版本、Edge 90及以上版本，浏览器需要支持JavaScript和Cookie。')

add_heading(doc, '5. 网络要求', 2)
add_short_para(doc, '服务器需要部署在可访问的网络环境中，客户端通过浏览器访问服务器IP和端口即可使用系统。')

add_heading(doc, '三、部署与安装', 1)

add_heading(doc, '安装步骤', 2)
add_short_para(doc, '一是解压软件包到本地目录。')
add_short_para(doc, '二是打开终端，进入软件根目录，执行pip install -r requirements.txt安装依赖包。')
add_short_para(doc, '三是执行python init_db.py初始化数据库和测试数据。')
add_short_para(doc, '四是执行python run.py启动应用服务器。')
add_short_para(doc, '五是在浏览器中访问http://localhost:5000即可打开系统登录页面。')

# ============ 登录与初始化 ============
add_heading(doc, '三、登录与初始化', 1)
add_short_para(doc, '打开系统后，在登录页面输入用户名和密码，默认管理员账号为admin，密码为admin123。')
add_short_para(doc, '输入完成后点击登录按钮即可进入系统主界面，首次登录建议修改默认密码。')
add_short_para(doc, '登录成功后界面顶部显示了当前登录用户信息和退出登录按钮。')

# ============ 系统概览 ============
add_heading(doc, '四、系统概览功能', 1)
add_short_para(doc, '系统概览是登录后的默认主页面，展示了设备总数、在线设备数、平均健康分、本月故障数、待处理故障数等关键统计卡片。')
add_short_para(doc, '页面中间区域包含了近期水温趋势图、故障类型分布图、设备状态分布图等可视化图表。')
add_short_para(doc, '水温趋势图支持按时间范围和设备进行筛选查询，可以同时展示水温、环境温度和日照强度三条曲线。')
add_short_para(doc, '底部最新故障告警表格展示了最近触发的一些故障记录，点击查看全部按钮可以进入故障诊断页面。')

# ============ 设备管理 ============
add_heading(doc, '五、设备管理功能', 1)
add_short_para(doc, '在左侧菜单点击设备管理进入设备列表页面，可以查看所有已注册的太阳能热水器设备信息。')
add_short_para(doc, '搜索区域支持按设备编号、设备名称、安装地址进行关键词搜索，也可以按设备状态进行筛选。')
add_short_para(doc, '点击设备对应的详情按钮可以打开设备详情弹窗，查看设备完整信息和近30天的水温趋势图、健康分趋势图。')
add_short_para(doc, '管理员用户还可以点击编辑按钮修改设备信息，或点击删除按钮移除设备。')
add_short_para(doc, '点击新增设备按钮可以录入新设备信息，需要填写设备编号、设备名称、安装地址、安装日期、型号规格等必填项。')

# ============ 数据上传 ============
add_heading(doc, '六、数据上传功能', 1)
add_short_para(doc, '数据上传功能支持批量导入设备运行数据，点击左侧菜单的数据上传进入上传页面。')
add_short_para(doc, '点击选择文件按钮，从本地选择CSV或JSON格式的数据文件，文件内每条记录需包含采集时间、设备编号或ID、水温、环境温度、日照强度、工作状态、日均运行时长、日均能耗等字段。')
add_short_para(doc, '文件选择后系统会自动解析并显示数据预览和错误提示，确认无误后点击确认导入按钮将数据入库。')
add_short_para(doc, '导入完成后系统会显示新增记录数、重复跳过数、格式错误数等导入结果统计。')
add_short_para(doc, '页面下方还提供了上传记录查询功能，可以按设备、时间范围等条件查询已导入的历史数据。')

# ============ 健康评估 ============
add_heading(doc, '七、健康评估功能', 1)
add_short_para(doc, '健康评估模块是本软件的核心功能之一，点击左侧菜单的健康评估进入评估页面。')
add_short_para(doc, '在评估执行区域选择要评估的设备，输入评估周期天数，点击开始评估按钮执行健康度计算。')
add_short_para(doc, '评估算法从水温达标率、能效比、运行稳定性、运行时长合理性、数据完整性等五个维度进行综合打分。')
add_short_para(doc, '评估结果会以雷达图形式展示各维度得分，并给出综合健康分和等级（危险、较差、一般、良好、优秀）。')
add_short_para(doc, '评估历史区域展示了该设备历次评估的记录列表，支持分页查看和导出。')
add_short_para(doc, '管理员用户还可以通过调整权重功能修改各评估维度的权重比例，权重合计必须等于100。')

# ============ 故障诊断 ============
add_heading(doc, '八、故障诊断功能', 1)
add_short_para(doc, '故障诊断模块提供了设备故障的智能识别功能，点击左侧菜单的故障诊断进入诊断页面。')
add_short_para(doc, '系统内置了加热管效率低、温度传感器异常、夜间水温骤降、控制系统未响应、循环泵工作异常、能耗异常偏高、集热效率下降等七类典型故障规则。')
add_short_para(doc, '选择设备后点击开始诊断按钮，系统会根据最新采集的数据自动匹配故障规则并生成诊断结果。')
add_short_para(doc, '诊断出的故障会自动添加到故障记录列表中，支持对待处理、处理中、已处理等不同状态进行更新。')
add_short_para(doc, '故障记录列表支持按设备、状态、时间范围等条件进行筛选查询，便于运维人员跟踪处理进度。')

# ============ 报告导出 ============
add_heading(doc, '九、报告导出功能', 1)
add_short_para(doc, '报告导出功能支持生成专业的设备健康评估报告，点击左侧菜单的报告导出进入导出页面。')
add_short_para(doc, '在报告导出区域选择目标设备，设置报告的时间范围，点击导出Excel或导出PDF按钮即可生成相应格式的报告文件。')
add_short_para(doc, 'Excel报告包含设备信息、采集数据、健康评估记录、故障记录等四个工作表，数据完整、格式规范。')
add_short_para(doc, 'PDF报告采用中文标准格式，包含了设备基本信息、健康评估摘要、故障诊断记录、数据统计摘要等章节，便于打印存档。')

# ============ 规则配置 ============
add_heading(doc, '十、规则配置功能', 1)
add_short_para(doc, '规则配置是管理员专属功能，用于管理系统内置的故障诊断规则，点击左侧菜单的规则配置进入配置页面。')
add_short_para(doc, '页面展示了所有故障规则的详细信息，包括规则编号、规则名称、故障类型、描述、建议处理方式、启用状态等。')
add_short_para(doc, '管理员可以修改规则的名称、类型、描述、建议等属性，也可以通过启用开关控制规则是否参与诊断匹配。')
add_short_para(doc, '合理配置规则能够提高故障诊断的准确性和针对性，建议根据实际设备情况调整规则参数。')

# ============ 用户管理 ============
add_heading(doc, '十一、用户管理功能', 1)
add_short_para(doc, '用户管理是管理员专属功能，用于管理系统使用人员账户，点击左侧菜单的用户管理进入用户页面。')
add_short_para(doc, '管理员可以查看所有用户列表，了解每个用户的账号、姓名、角色、状态、创建时间等信息。')
add_short_para(doc, '点击新增用户按钮可以创建新账户，需要设置用户名、初始密码、真实姓名、角色（管理员或运维人员）。')
add_short_para(doc, '点击编辑按钮可以修改用户信息或重置密码，点击删除按钮可以移除用户账户。')
add_short_para(doc, '管理员账户拥有全部功能权限，运维人员账户可以使用除规则配置和用户管理之外的其他功能。')

# ============ 常见问题 ============
add_heading(doc, '十二、常见问题与故障排除', 1)

p = doc.add_paragraph()
run = p.add_run('Q1：登录时提示用户名或密码错误怎么解决？')
run.font.name = '宋体'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
run.bold = True

add_short_para(doc, 'A1：请检查输入的用户名和密码是否正确，注意区分大小写。如果忘记了密码，可以联系系统管理员在数据库中重置密码，或者使用默认管理员账号admin和密码admin123登录后修改。')

p = doc.add_paragraph()
run = p.add_run('Q2：数据导入时提示格式错误怎么处理？')
run.font.name = '宋体'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
run.bold = True

add_short_para(doc, 'A2：请确保CSV或JSON文件中的字段名称与系统要求完全一致，日期格式使用yyyy-mm-dd或yyyy-mm-dd HH:MM:SS，数值字段不包含单位符号，设备编号或ID必须在系统中存在。')
add_short_para(doc, '导入前可以先点击预览按钮查看解析结果和错误提示，根据提示修改文件内容后再重新导入。')

p = doc.add_paragraph()
run = p.add_run('Q3：设备健康分显示为空或暂无数据是什么原因？')
run.font.name = '宋体'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
run.bold = True

add_short_para(doc, 'A3：健康分计算需要该设备有足够的历史采集数据，请先通过数据上传功能导入至少30天的设备运行数据后再执行健康评估。')

p = doc.add_paragraph()
run = p.add_run('Q4：故障诊断结果为空是设备没有故障吗？')
run.font.name = '宋体'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
run.bold = True

add_short_para(doc, 'A4：诊断结果为空说明在评估周期内没有检测到符合故障规则条件的数据，但不代表设备完全没有潜在问题，建议定期执行健康评估综合判断设备状态。')

p = doc.add_paragraph()
run = p.add_run('Q5：报告导出失败或文件无法下载怎么解决？')
run.font.name = '宋体'
run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
run.bold = True

add_short_para(doc, 'A5：导出Excel需要先安装openpyxl库，导出PDF需要先安装reportlab库，终端执行pip install openpyxl reportlab即可。如果浏览器阻止了弹出窗口，请允许站点弹窗后重新导出。')

# 保存文档
output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '操作手册.docx')
doc.save(output_path)
print(f'操作手册已生成: {output_path}')
