from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, session
from .database import get_db

diagnosis_bp = Blueprint('diagnosis', __name__)


def _load_rules(conn):
    rows = conn.execute('SELECT * FROM fault_rules WHERE enabled=1 ORDER BY rule_code').fetchall()
    return [dict(r) for r in rows]


def _check_rules(device_id, rows, rules):
    """
    对设备近期数据逐条匹配规则，同一规则对同一设备在同一日仅触发一次，
    避免重复告警淹没真正的新增故障。
    """
    if not rows or not rules:
        return []

    triggered = []
    recent_data = [dict(r) for r in rows]

    # 计算历史均值供相对规则使用
    hist_energy_avg = sum(r['daily_energy'] for r in recent_data) / len(recent_data)
    hist_runtime_avg = sum(r['daily_runtime'] for r in recent_data) / len(recent_data)

    # 按日期分组，取每天最后一条
    daily_last = {}
    for r in recent_data:
        day = str(r['collect_time'])[:10]
        daily_last[day] = r

    for day, rec in sorted(daily_last.items()):
        for rule in rules:
            matched = False
            rc = rule['rule_code']

            if rc == 'R001':
                matched = rec['water_temp'] < 30 and rec['daily_runtime'] > 4
            elif rc == 'R002':
                matched = rec['water_temp'] > 95 or rec['water_temp'] < -5
            elif rc == 'R003':
                # 夜间水温跌幅大，需要前后两天对比
                prev = daily_last.get(
                    (datetime.strptime(day, '%Y-%m-%d') - timedelta(days=1)).strftime('%Y-%m-%d')
                )
                if prev:
                    matched = prev['water_temp'] - rec['water_temp'] > 20
            elif rc == 'R004':
                matched = rec['solar_irradiance'] > 400 and rec['work_status'] == 0
            elif rc == 'R005':
                # 温差持续偏大，简化：水温与环境温差超过35℃
                matched = (rec['water_temp'] - rec['env_temp']) > 35 and rec['daily_runtime'] > 2
            elif rc == 'R006':
                matched = hist_energy_avg > 0 and rec['daily_energy'] > hist_energy_avg * 2
            elif rc == 'R007':
                matched = (rec['solar_irradiance'] > 400 and hist_energy_avg > 0
                           and rec['daily_energy'] < hist_energy_avg * 0.5)

            if matched:
                triggered.append({
                    'device_id': device_id,
                    'rule_code': rc,
                    'rule_name': rule['rule_name'],
                    'fault_type': rule['fault_type'],
                    'suggestion': rule['suggestion'],
                    'trigger_date': day,
                    'trigger_value': {
                        'water_temp': rec['water_temp'],
                        'solar_irradiance': rec['solar_irradiance'],
                        'work_status': rec['work_status'],
                        'daily_runtime': rec['daily_runtime'],
                        'daily_energy': rec['daily_energy']
                    }
                })

    return triggered


@diagnosis_bp.route('/api/diagnosis/run', methods=['POST'])
def run_diagnosis():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    data = request.get_json()
    device_id = (data or {}).get('device_id')
    days = int((data or {}).get('days', 30))

    if not device_id:
        return jsonify({'code': 400, 'msg': '未指定设备'})

    conn = get_db()
    device = conn.execute('SELECT * FROM devices WHERE id=?', (device_id,)).fetchone()
    if not device:
        conn.close()
        return jsonify({'code': 404, 'msg': '设备不存在'})

    since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    rows = conn.execute(
        'SELECT * FROM device_data WHERE device_id=? AND collect_time >= ? ORDER BY collect_time',
        (device_id, since)
    ).fetchall()

    rules = _load_rules(conn)
    triggered = _check_rules(device_id, rows, rules)

    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    saved_count = 0
    for item in triggered:
        existing = conn.execute(
            'SELECT id FROM fault_records WHERE device_id=? AND rule_code=? AND trigger_date=?',
            (device_id, item['rule_code'], item['trigger_date'])
        ).fetchone()
        if not existing:
            conn.execute(
                '''INSERT INTO fault_records (device_id, rule_code, rule_name, fault_type,
                   suggestion, trigger_date, status, created_at)
                   VALUES (?,?,?,?,?,?,?,?)''',
                (device_id, item['rule_code'], item['rule_name'], item['fault_type'],
                 item['suggestion'], item['trigger_date'], '待处理', now_str)
            )
            saved_count += 1

    conn.commit()
    conn.close()

    return jsonify({'code': 200, 'data': {
        'device_id': device_id,
        'device_code': device['device_code'],
        'new_faults': saved_count,
        'total_triggered': len(triggered),
        'faults': triggered
    }})


@diagnosis_bp.route('/api/diagnosis/records', methods=['GET'])
def list_fault_records():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    device_id = request.args.get('device_id', '')
    status = request.args.get('status', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))

    conditions = []
    params = []
    if device_id:
        conditions.append('fr.device_id=?')
        params.append(int(device_id))
    if status:
        conditions.append('fr.status=?')
        params.append(status)
    if start_date:
        conditions.append('fr.trigger_date >= ?')
        params.append(start_date)
    if end_date:
        conditions.append('fr.trigger_date <= ?')
        params.append(end_date)

    where = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''
    conn = get_db()
    total = conn.execute(f'SELECT COUNT(*) FROM fault_records fr {where}', params).fetchone()[0]
    offset = (page - 1) * page_size

    rows = conn.execute(
        f'''SELECT fr.*, d.device_code, d.device_name
            FROM fault_records fr
            LEFT JOIN devices d ON fr.device_id=d.id
            {where}
            ORDER BY fr.trigger_date DESC LIMIT ? OFFSET ?''',
        params + [page_size, offset]
    ).fetchall()
    conn.close()

    return jsonify({'code': 200, 'data': {
        'total': total, 'page': page, 'page_size': page_size,
        'list': [dict(r) for r in rows]
    }})


@diagnosis_bp.route('/api/diagnosis/records/<int:rid>', methods=['PUT'])
def update_fault_record(rid):
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    data = request.get_json()
    status = (data or {}).get('status', '')
    remark = (data or {}).get('remark', '')

    conn = get_db()
    conn.execute(
        'UPDATE fault_records SET status=?, remark=?, updated_at=? WHERE id=?',
        (status, remark, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), rid)
    )
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '更新成功'})


@diagnosis_bp.route('/api/diagnosis/rules', methods=['GET'])
def list_rules():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    conn = get_db()
    rows = conn.execute('SELECT * FROM fault_rules ORDER BY rule_code').fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@diagnosis_bp.route('/api/diagnosis/rules/<int:rid>', methods=['PUT'])
def update_rule(rid):
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    data = request.get_json()
    conn = get_db()
    conn.execute(
        'UPDATE fault_rules SET rule_name=?, fault_type=?, description=?, suggestion=?, enabled=? WHERE id=?',
        (data.get('rule_name'), data.get('fault_type'), data.get('description'),
         data.get('suggestion'), data.get('enabled', 1), rid)
    )
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '更新成功'})


@diagnosis_bp.route('/api/diagnosis/batch', methods=['POST'])
def batch_diagnosis():
    """对全部设备批量执行故障诊断"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    conn = get_db()
    devices = conn.execute('SELECT id, device_code FROM devices').fetchall()
    rules = _load_rules(conn)
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    since = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

    total_new = 0
    for device in devices:
        rows = conn.execute(
            'SELECT * FROM device_data WHERE device_id=? AND collect_time >= ? ORDER BY collect_time',
            (device['id'], since)
        ).fetchall()
        triggered = _check_rules(device['id'], rows, rules)
        for item in triggered:
            existing = conn.execute(
                'SELECT id FROM fault_records WHERE device_id=? AND rule_code=? AND trigger_date=?',
                (device['id'], item['rule_code'], item['trigger_date'])
            ).fetchone()
            if not existing:
                conn.execute(
                    '''INSERT INTO fault_records (device_id, rule_code, rule_name, fault_type,
                       suggestion, trigger_date, status, created_at)
                       VALUES (?,?,?,?,?,?,?,?)''',
                    (device['id'], item['rule_code'], item['rule_name'], item['fault_type'],
                     item['suggestion'], item['trigger_date'], '待处理', now_str)
                )
                total_new += 1

    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': f'批量诊断完成，新增故障记录 {total_new} 条'})
