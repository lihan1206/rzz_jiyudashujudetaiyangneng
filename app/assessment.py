from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, session
from .database import get_db

assessment_bp = Blueprint('assessment', __name__)

# 各维度默认权重，数据库中存有可覆盖的配置
DEFAULT_WEIGHTS = {
    'temp_reach_rate': 30,
    'energy_efficiency': 25,
    'stability': 20,
    'runtime_reasonability': 15,
    'data_integrity': 10
}

TARGET_TEMP = 45.0       # 达标水温阈值
NORMAL_RUNTIME_MIN = 4   # 正常工作时长下限（小时）
NORMAL_RUNTIME_MAX = 8   # 正常工作时长上限（小时）


def _get_weights(conn):
    rows = conn.execute('SELECT key, value FROM assessment_weights').fetchall()
    weights = dict(DEFAULT_WEIGHTS)
    for r in rows:
        if r['key'] in weights:
            weights[r['key']] = float(r['value'])
    return weights


def calc_health_score(device_id, days=30, conn=None):
    """
    计算指定设备最近N天的健康分。
    各维度单独打分(0~100)后按权重加权求和，不直接做均值，
    这样极差维度能有更明显的拉低作用。
    """
    close_conn = False
    if conn is None:
        conn = get_db()
        close_conn = True

    since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
    rows = conn.execute(
        '''SELECT * FROM device_data
           WHERE device_id=? AND collect_time >= ?
           ORDER BY collect_time''',
        (device_id, since)
    ).fetchall()

    weights = _get_weights(conn)

    if close_conn:
        conn.close()

    if not rows:
        return None, {}

    total_weight = sum(weights.values()) or 100

    water_temps = [r['water_temp'] for r in rows]
    runtimes = [r['daily_runtime'] for r in rows]
    energies = [r['daily_energy'] for r in rows]
    statuses = [r['work_status'] for r in rows]

    # 温度达标率：达到目标温度的条数比例
    temp_ok = sum(1 for t in water_temps if t >= TARGET_TEMP)
    temp_score = (temp_ok / len(water_temps)) * 100

    # 能效比：实际平均能耗与理论期望对比
    # 期望：集热面积×日照折算，此处简化为历史均值的合理区间
    avg_energy = sum(energies) / len(energies) if energies else 0
    avg_runtime = sum(runtimes) / len(runtimes) if runtimes else 1
    # 单位运行时长能耗，参考值 0.5~1.5 kWh/h 为合理区间
    energy_per_hour = avg_energy / avg_runtime if avg_runtime > 0 else 0
    if 0.3 <= energy_per_hour <= 1.8:
        energy_score = 100 - abs(energy_per_hour - 0.9) / 0.9 * 40
    elif energy_per_hour > 1.8:
        energy_score = max(0, 100 - (energy_per_hour - 1.8) * 30)
    else:
        energy_score = max(0, energy_per_hour / 0.3 * 70)

    # 稳定性：work_status=1为正常，其他为异常
    abnormal = sum(1 for s in statuses if s != 1)
    stability_score = max(0, (1 - abnormal / len(statuses)) * 100)

    # 运行时长合理性：偏离[4,8]区间的天数扣分
    abnormal_runtime = sum(
        1 for r in runtimes if r < NORMAL_RUNTIME_MIN or r > NORMAL_RUNTIME_MAX
    )
    runtime_score = max(0, (1 - abnormal_runtime / len(runtimes)) * 100)

    # 数据完整性：以30天为基准，实际条数占比（每天应有数据）
    unique_days = len(set(str(r['collect_time'])[:10] for r in rows))
    integrity_score = min(100, unique_days / days * 100)

    dimension_scores = {
        'temp_reach_rate': round(temp_score, 1),
        'energy_efficiency': round(energy_score, 1),
        'stability': round(stability_score, 1),
        'runtime_reasonability': round(runtime_score, 1),
        'data_integrity': round(integrity_score, 1)
    }

    final_score = sum(
        dimension_scores[k] * weights.get(k, 0) / total_weight
        for k in dimension_scores
    )
    final_score = round(min(100, max(0, final_score)), 1)

    return final_score, dimension_scores


def score_to_level(score):
    if score is None:
        return '暂无数据'
    if score >= 85:
        return '优秀'
    if score >= 70:
        return '良好'
    if score >= 55:
        return '一般'
    if score >= 40:
        return '较差'
    return '危险'


@assessment_bp.route('/api/assessment/run', methods=['POST'])
def run_assessment():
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

    score, dimensions = calc_health_score(device_id, days=days, conn=conn)
    level = score_to_level(score)

    if score is not None:
        conn.execute(
            '''INSERT INTO health_assessments (device_id, score, level, dimensions, assess_date, operator)
               VALUES (?,?,?,?,?,?)''',
            (device_id, score, level, str(dimensions),
             datetime.now().strftime('%Y-%m-%d %H:%M:%S'), session.get('username'))
        )
        conn.commit()

    conn.close()
    return jsonify({'code': 200, 'data': {
        'device_id': device_id,
        'device_code': device['device_code'],
        'score': score,
        'level': level,
        'dimensions': dimensions
    }})


@assessment_bp.route('/api/assessment/history', methods=['GET'])
def assessment_history():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    device_id = request.args.get('device_id', '')
    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 20))

    conn = get_db()
    conditions = []
    params = []
    if device_id:
        conditions.append('ha.device_id=?')
        params.append(int(device_id))

    where = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''
    total = conn.execute(f'SELECT COUNT(*) FROM health_assessments ha {where}', params).fetchone()[0]
    offset = (page - 1) * page_size

    rows = conn.execute(
        f'''SELECT ha.*, d.device_code, d.device_name
            FROM health_assessments ha
            LEFT JOIN devices d ON ha.device_id=d.id
            {where}
            ORDER BY ha.assess_date DESC LIMIT ? OFFSET ?''',
        params + [page_size, offset]
    ).fetchall()
    conn.close()

    return jsonify({'code': 200, 'data': {
        'total': total, 'page': page, 'page_size': page_size,
        'list': [dict(r) for r in rows]
    }})


@assessment_bp.route('/api/assessment/weights', methods=['GET'])
def get_weights():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    conn = get_db()
    weights = _get_weights(conn)
    conn.close()
    return jsonify({'code': 200, 'data': weights})


@assessment_bp.route('/api/assessment/weights', methods=['PUT'])
def update_weights():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    data = request.get_json()
    total = sum(float(v) for v in (data or {}).values() if isinstance(v, (int, float)))
    if abs(total - 100) > 0.1:
        return jsonify({'code': 400, 'msg': f'权重合计必须为100，当前为{total}'})

    conn = get_db()
    for key, val in (data or {}).items():
        if key in DEFAULT_WEIGHTS:
            existing = conn.execute('SELECT id FROM assessment_weights WHERE key=?', (key,)).fetchone()
            if existing:
                conn.execute('UPDATE assessment_weights SET value=? WHERE key=?', (float(val), key))
            else:
                conn.execute('INSERT INTO assessment_weights (key, value) VALUES (?,?)', (key, float(val)))
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '权重更新成功'})


@assessment_bp.route('/api/assessment/batch', methods=['POST'])
def batch_assessment():
    """对所有设备批量执行健康评估，通常由定时任务或管理员手动触发"""
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    conn = get_db()
    devices = conn.execute('SELECT id, device_code FROM devices').fetchall()
    results = []
    for device in devices:
        score, dimensions = calc_health_score(device['id'], days=30, conn=conn)
        level = score_to_level(score)
        if score is not None:
            conn.execute(
                '''INSERT INTO health_assessments (device_id, score, level, dimensions, assess_date, operator)
                   VALUES (?,?,?,?,?,?)''',
                (device['id'], score, level, str(dimensions),
                 datetime.now().strftime('%Y-%m-%d %H:%M:%S'), session.get('username'))
            )
        results.append({
            'device_id': device['id'],
            'device_code': device['device_code'],
            'score': score,
            'level': level
        })

    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'data': results})
