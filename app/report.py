import io
import os
from datetime import datetime
from flask import Blueprint, request, jsonify, session, send_file
from .database import get_db

report_bp = Blueprint('report', __name__)


def _get_report_data(device_id, start_date, end_date, conn):
    device = conn.execute('SELECT * FROM devices WHERE id=?', (device_id,)).fetchone()
    if not device:
        return None, None, None, None

    data_rows = conn.execute(
        '''SELECT * FROM device_data WHERE device_id=? AND collect_time >= ? AND collect_time <= ?
           ORDER BY collect_time''',
        (device_id, start_date, end_date + ' 23:59:59')
    ).fetchall()

    assessments = conn.execute(
        '''SELECT * FROM health_assessments WHERE device_id=?
           ORDER BY assess_date DESC LIMIT 5''',
        (device_id,)
    ).fetchall()

    faults = conn.execute(
        '''SELECT * FROM fault_records WHERE device_id=? AND trigger_date >= ? AND trigger_date <= ?
           ORDER BY trigger_date DESC''',
        (device_id, start_date, end_date)
    ).fetchall()

    return dict(device), [dict(r) for r in data_rows], [dict(r) for r in assessments], [dict(r) for r in faults]


@report_bp.route('/api/report/export/excel', methods=['GET'])
def export_excel():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    device_id = request.args.get('device_id', '')
    start_date = request.args.get('start_date', (datetime.now().replace(day=1)).strftime('%Y-%m-%d'))
    end_date = request.args.get('end_date', datetime.now().strftime('%Y-%m-%d'))

    if not device_id:
        return jsonify({'code': 400, 'msg': '未指定设备'})

    try:
        import openpyxl
        from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
    except ImportError:
        return jsonify({'code': 500, 'msg': '请先安装 openpyxl: pip install openpyxl'})

    conn = get_db()
    device, data_rows, assessments, faults = _get_report_data(int(device_id), start_date, end_date, conn)
    conn.close()

    if not device:
        return jsonify({'code': 404, 'msg': '设备不存在'})

    wb = openpyxl.Workbook()

    header_fill = PatternFill(start_color='1a2f5e', end_color='1a2f5e', fill_type='solid')
    header_font = Font(color='FFFFFF', bold=True)
    center = Alignment(horizontal='center', vertical='center')

    def style_header_row(ws, row_num, col_count):
        for col in range(1, col_count + 1):
            cell = ws.cell(row=row_num, column=col)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = center

    # Sheet1 设备信息
    ws1 = wb.active
    ws1.title = '设备信息'
    ws1.column_dimensions['A'].width = 18
    ws1.column_dimensions['B'].width = 30
    info_items = [
        ('设备编号', device['device_code']),
        ('设备名称', device['device_name']),
        ('安装地址', device['address']),
        ('安装日期', device['install_date']),
        ('型号规格', device['model']),
        ('集热面积(m²)', device['collector_area']),
        ('额定功率(W)', device['rated_power']),
        ('水箱容量(L)', device['tank_capacity']),
        ('当前状态', device['status']),
        ('报告期间', f'{start_date} 至 {end_date}'),
        ('生成时间', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
    ]
    ws1.cell(1, 1, '字段').fill = header_fill
    ws1.cell(1, 1).font = header_font
    ws1.cell(1, 2, '内容').fill = header_fill
    ws1.cell(1, 2).font = header_font
    for i, (k, v) in enumerate(info_items, start=2):
        ws1.cell(i, 1, k)
        ws1.cell(i, 2, str(v))

    # Sheet2 采集数据
    ws2 = wb.create_sheet('采集数据')
    headers2 = ['采集时间', '水温(℃)', '环境温度(℃)', '日照强度(W/m²)', '工作状态', '运行时长(h)', '能耗(kWh)']
    for ci, h in enumerate(headers2, 1):
        ws2.cell(1, ci, h)
    style_header_row(ws2, 1, len(headers2))
    for ri, row in enumerate(data_rows, 2):
        ws2.cell(ri, 1, row['collect_time'])
        ws2.cell(ri, 2, row['water_temp'])
        ws2.cell(ri, 3, row['env_temp'])
        ws2.cell(ri, 4, row['solar_irradiance'])
        ws2.cell(ri, 5, '正常' if row['work_status'] == 1 else '异常')
        ws2.cell(ri, 6, row['daily_runtime'])
        ws2.cell(ri, 7, row['daily_energy'])
    for col in ws2.columns:
        ws2.column_dimensions[col[0].column_letter].width = 18

    # Sheet3 健康评估记录
    ws3 = wb.create_sheet('健康评估')
    headers3 = ['评估时间', '健康分', '评级', '评估人员']
    for ci, h in enumerate(headers3, 1):
        ws3.cell(1, ci, h)
    style_header_row(ws3, 1, len(headers3))
    for ri, a in enumerate(assessments, 2):
        ws3.cell(ri, 1, a['assess_date'])
        ws3.cell(ri, 2, a['score'])
        ws3.cell(ri, 3, a['level'])
        ws3.cell(ri, 4, a.get('operator', ''))
    for col in ws3.columns:
        ws3.column_dimensions[col[0].column_letter].width = 22

    # Sheet4 故障记录
    ws4 = wb.create_sheet('故障记录')
    headers4 = ['触发日期', '规则编号', '故障名称', '故障类型', '处理建议', '状态', '备注']
    for ci, h in enumerate(headers4, 1):
        ws4.cell(1, ci, h)
    style_header_row(ws4, 1, len(headers4))
    for ri, f in enumerate(faults, 2):
        ws4.cell(ri, 1, f['trigger_date'])
        ws4.cell(ri, 2, f['rule_code'])
        ws4.cell(ri, 3, f['rule_name'])
        ws4.cell(ri, 4, f['fault_type'])
        ws4.cell(ri, 5, f['suggestion'])
        ws4.cell(ri, 6, f['status'])
        ws4.cell(ri, 7, f.get('remark', ''))
    for col in ws4.columns:
        ws4.column_dimensions[col[0].column_letter].width = 20

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    fname = f"健康评估报告_{device['device_code']}_{start_date}_{end_date}.xlsx"
    return send_file(buf, as_attachment=True, download_name=fname,
                     mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


@report_bp.route('/api/report/export/pdf', methods=['GET'])
def export_pdf():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    device_id = request.args.get('device_id', '')
    start_date = request.args.get('start_date', (datetime.now().replace(day=1)).strftime('%Y-%m-%d'))
    end_date = request.args.get('end_date', datetime.now().strftime('%Y-%m-%d'))

    if not device_id:
        return jsonify({'code': 400, 'msg': '未指定设备'})

    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, HRFlowable
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    except ImportError:
        return jsonify({'code': 500, 'msg': '请先安装 reportlab: pip install reportlab'})

    conn = get_db()
    device, data_rows, assessments, faults = _get_report_data(int(device_id), start_date, end_date, conn)
    conn.close()

    if not device:
        return jsonify({'code': 404, 'msg': '设备不存在'})

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2*cm, rightMargin=2*cm,
                             topMargin=2*cm, bottomMargin=2*cm)

    chinese_font = 'STSong-Light'
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('title', fontName=chinese_font, fontSize=16,
                                  alignment=1, spaceAfter=12, leading=24)
    h2_style = ParagraphStyle('h2', fontName=chinese_font, fontSize=12,
                               spaceAfter=6, spaceBefore=12, leading=18,
                               textColor=colors.HexColor('#1a2f5e'))
    normal_style = ParagraphStyle('normal', fontName=chinese_font, fontSize=9,
                                   leading=14, spaceAfter=4)

    def make_table(data, col_widths=None):
        t = Table(data, colWidths=col_widths)
        t.setStyle(TableStyle([
            ('FONTNAME', (0, 0), (-1, -1), chinese_font),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a2f5e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f4f6fb')]),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#cccccc')),
            ('ROWHEIGHT', (0, 0), (-1, -1), 16),
        ]))
        return t

    story = []
    story.append(Paragraph('基于大数据的太阳能热水器健康度评估报告', title_style))
    story.append(HRFlowable(width='100%', thickness=2, color=colors.HexColor('#f57c00')))
    story.append(Spacer(1, 12))

    story.append(Paragraph('一、设备基本信息', h2_style))
    dev_data = [
        ['设备编号', device['device_code'], '设备名称', device['device_name']],
        ['安装地址', device['address'], '安装日期', device['install_date']],
        ['型号规格', device['model'], '集热面积', f"{device['collector_area']} m²"],
        ['额定功率', f"{device['rated_power']} W", '水箱容量', f"{device['tank_capacity']} L"],
        ['当前状态', device['status'], '报告期间', f'{start_date} 至 {end_date}'],
    ]
    story.append(make_table(dev_data, col_widths=[3.5*cm, 5*cm, 3.5*cm, 5*cm]))
    story.append(Spacer(1, 8))

    story.append(Paragraph('二、健康评估摘要', h2_style))
    if assessments:
        a = assessments[0]
        story.append(Paragraph(f'最新健康分：{a["score"]} 分（{a["level"]}）  评估时间：{a["assess_date"]}', normal_style))
        assess_table_data = [['评估时间', '健康分', '评级', '评估人员']]
        for a in assessments:
            assess_table_data.append([a['assess_date'], str(a['score']), a['level'], a.get('operator', '-')])
        story.append(make_table(assess_table_data, col_widths=[5*cm, 3*cm, 3*cm, 5*cm]))
    else:
        story.append(Paragraph('本期暂无评估记录。', normal_style))

    story.append(Spacer(1, 8))
    story.append(Paragraph('三、故障诊断记录', h2_style))
    if faults:
        fault_table_data = [['触发日期', '规则编号', '故障类型', '状态', '处理建议']]
        for f in faults[:20]:
            fault_table_data.append([
                f['trigger_date'], f['rule_code'], f['fault_type'],
                f['status'], f['suggestion'][:20] + ('...' if len(f['suggestion']) > 20 else '')
            ])
        story.append(make_table(fault_table_data, col_widths=[3*cm, 2.5*cm, 3.5*cm, 2.5*cm, 5.5*cm]))
    else:
        story.append(Paragraph('本期未检测到故障记录。', normal_style))

    story.append(Spacer(1, 8))
    story.append(Paragraph('四、数据统计摘要', h2_style))
    if data_rows:
        temps = [r['water_temp'] for r in data_rows]
        energies = [r['daily_energy'] for r in data_rows]
        runtimes = [r['daily_runtime'] for r in data_rows]
        stats_data = [
            ['统计项', '数值'],
            ['采集数据条数', str(len(data_rows))],
            ['平均水温(℃)', f'{sum(temps)/len(temps):.1f}'],
            ['最高水温(℃)', f'{max(temps):.1f}'],
            ['最低水温(℃)', f'{min(temps):.1f}'],
            ['累计能耗(kWh)', f'{sum(energies):.2f}'],
            ['平均日运行时长(h)', f'{sum(runtimes)/len(runtimes):.1f}'],
        ]
        story.append(make_table(stats_data, col_widths=[8*cm, 8*cm]))
    else:
        story.append(Paragraph('本期暂无采集数据。', normal_style))

    story.append(Spacer(1, 20))
    story.append(Paragraph(f'报告生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}', normal_style))

    doc.build(story)
    buf.seek(0)

    fname = f"健康评估报告_{device['device_code']}_{start_date}_{end_date}.pdf"
    return send_file(buf, as_attachment=True, download_name=fname, mimetype='application/pdf')
