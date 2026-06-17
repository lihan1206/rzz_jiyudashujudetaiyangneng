import csv
import json
import io
from datetime import datetime
from flask import Blueprint, request, jsonify, session
from .database import get_db

upload_bp = Blueprint('upload', __name__)

REQUIRED_FIELDS = ['collect_time', 'device_id', 'water_temp', 'env_temp',
                   'solar_irradiance', 'work_status', 'daily_runtime', 'daily_energy']


def _parse_row(row_dict, device_map):
    """
    转换并校验一行数据，返回 (cleaned_dict, error_msg)
    device_id字段允许传设备编号或数据库ID，统一转为数据库ID
    """
    try:
        device_ref = str(row_dict.get('device_id', '')).strip()
        # 先按设备编号查，找不到再按数字ID查
        if device_ref in device_map:
            db_device_id = device_map[device_ref]
        else:
            db_device_id = int(device_ref)

        water_temp = float(row_dict['water_temp'])
        env_temp = float(row_dict['env_temp'])
        solar_irradiance = float(row_dict['solar_irradiance'])
        work_status = int(row_dict['work_status'])
        daily_runtime = float(row_dict['daily_runtime'])
        daily_energy = float(row_dict['daily_energy'])

        collect_time = str(row_dict['collect_time']).strip()
        # 兼容多种日期格式
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y/%m/%d %H:%M:%S', '%Y-%m-%d'):
            try:
                datetime.strptime(collect_time, fmt)
                break
            except ValueError:
                continue
        else:
            return None, f'时间格式无法识别: {collect_time}'

        return {
            'device_id': db_device_id,
            'collect_time': collect_time,
            'water_temp': water_temp,
            'env_temp': env_temp,
            'solar_irradiance': solar_irradiance,
            'work_status': work_status,
            'daily_runtime': daily_runtime,
            'daily_energy': daily_energy
        }, None
    except (KeyError, ValueError) as e:
        return None, str(e)


@upload_bp.route('/api/upload/preview', methods=['POST'])
def preview_upload():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    file = request.files.get('file')
    if not file:
        return jsonify({'code': 400, 'msg': '未选择文件'})

    filename = file.filename.lower()
    content = file.read().decode('utf-8-sig')

    conn = get_db()
    devices = conn.execute('SELECT id, device_code FROM devices').fetchall()
    conn.close()
    device_map = {d['device_code']: d['id'] for d in devices}

    records = []
    errors = []

    if filename.endswith('.csv'):
        reader = csv.DictReader(io.StringIO(content))
        for i, row in enumerate(reader, start=2):
            cleaned, err = _parse_row(dict(row), device_map)
            if err:
                errors.append({'row': i, 'msg': err})
            else:
                records.append(cleaned)
    elif filename.endswith('.json'):
        try:
            data = json.loads(content)
            if not isinstance(data, list):
                return jsonify({'code': 400, 'msg': 'JSON格式应为数组'})
            for i, row in enumerate(data, start=1):
                cleaned, err = _parse_row(row, device_map)
                if err:
                    errors.append({'row': i, 'msg': err})
                else:
                    records.append(cleaned)
        except json.JSONDecodeError as e:
            return jsonify({'code': 400, 'msg': f'JSON解析失败: {e}'})
    else:
        return jsonify({'code': 400, 'msg': '仅支持 CSV 和 JSON 文件'})

    return jsonify({'code': 200, 'data': {
        'total': len(records) + len(errors),
        'valid': len(records),
        'error_count': len(errors),
        'errors': errors[:20],
        'preview': records[:10]
    }})


@upload_bp.route('/api/upload/submit', methods=['POST'])
def submit_upload():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    file = request.files.get('file')
    if not file:
        return jsonify({'code': 400, 'msg': '未选择文件'})

    filename = file.filename.lower()
    content = file.read().decode('utf-8-sig')

    conn = get_db()
    devices = conn.execute('SELECT id, device_code FROM devices').fetchall()
    device_map = {d['device_code']: d['id'] for d in devices}

    records = []
    errors = []

    if filename.endswith('.csv'):
        reader = csv.DictReader(io.StringIO(content))
        for i, row in enumerate(reader, start=2):
            cleaned, err = _parse_row(dict(row), device_map)
            if err:
                errors.append({'row': i, 'msg': err})
            else:
                records.append(cleaned)
    elif filename.endswith('.json'):
        try:
            data = json.loads(content)
            for i, row in enumerate(data, start=1):
                cleaned, err = _parse_row(row, device_map)
                if err:
                    errors.append({'row': i, 'msg': err})
                else:
                    records.append(cleaned)
        except json.JSONDecodeError as e:
            conn.close()
            return jsonify({'code': 400, 'msg': f'JSON解析失败: {e}'})
    else:
        conn.close()
        return jsonify({'code': 400, 'msg': '仅支持 CSV 和 JSON 文件'})

    inserted = 0
    skipped = 0
    for rec in records:
        existing = conn.execute(
            'SELECT id FROM device_data WHERE device_id=? AND collect_time=?',
            (rec['device_id'], rec['collect_time'])
        ).fetchone()
        if existing:
            skipped += 1
            continue
        conn.execute(
            '''INSERT INTO device_data (device_id, collect_time, water_temp, env_temp,
               solar_irradiance, work_status, daily_runtime, daily_energy)
               VALUES (?,?,?,?,?,?,?,?)''',
            (rec['device_id'], rec['collect_time'], rec['water_temp'], rec['env_temp'],
             rec['solar_irradiance'], rec['work_status'], rec['daily_runtime'], rec['daily_energy'])
        )
        inserted += 1

    conn.commit()
    conn.close()

    return jsonify({'code': 200, 'msg': f'导入完成，新增 {inserted} 条，跳过重复 {skipped} 条，格式错误 {len(errors)} 条'})


@upload_bp.route('/api/upload/records', methods=['GET'])
def upload_records():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    device_id = request.args.get('device_id', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))

    conditions = []
    params = []

    if device_id:
        conditions.append('dd.device_id=?')
        params.append(int(device_id))
    if start_date:
        conditions.append('dd.collect_time >= ?')
        params.append(start_date)
    if end_date:
        conditions.append('dd.collect_time <= ?')
        params.append(end_date + ' 23:59:59')

    where = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''

    conn = get_db()
    total = conn.execute(
        f'SELECT COUNT(*) FROM device_data dd {where}', params
    ).fetchone()[0]

    offset = (page - 1) * page_size
    rows = conn.execute(
        f'''SELECT dd.*, d.device_code, d.device_name
            FROM device_data dd
            LEFT JOIN devices d ON dd.device_id=d.id
            {where}
            ORDER BY dd.collect_time DESC LIMIT ? OFFSET ?''',
        params + [page_size, offset]
    ).fetchall()
    conn.close()

    return jsonify({'code': 200, 'data': {
        'total': total, 'page': page, 'page_size': page_size,
        'list': [dict(r) for r in rows]
    }})
