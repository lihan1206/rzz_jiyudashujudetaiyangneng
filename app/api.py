from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, session
from .database import get_db

api_bp = Blueprint('api', __name__)


@api_bp.route('/api/dashboard/stats', methods=['GET'])
def dashboard_stats():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()

    total_devices = conn.execute('SELECT COUNT(*) FROM devices').fetchone()[0]
    online_devices = conn.execute("SELECT COUNT(*) FROM devices WHERE status='在线'").fetchone()[0]

    month_start = datetime.now().replace(day=1).strftime('%Y-%m-%d')
    month_faults = conn.execute(
        'SELECT COUNT(*) FROM fault_records WHERE trigger_date >= ?', (month_start,)
    ).fetchone()[0]

    # 最新一批评估的平均健康分（每台设备取最新一次）
    avg_score_row = conn.execute(
        '''SELECT AVG(score) FROM health_assessments
           WHERE id IN (
               SELECT MAX(id) FROM health_assessments GROUP BY device_id
           )'''
    ).fetchone()
    avg_score = round(avg_score_row[0], 1) if avg_score_row[0] else 0

    pending_faults = conn.execute(
        "SELECT COUNT(*) FROM fault_records WHERE status='待处理'"
    ).fetchone()[0]

    conn.close()

    return jsonify({'code': 200, 'data': {
        'total_devices': total_devices,
        'online_devices': online_devices,
        'offline_devices': total_devices - online_devices,
        'avg_score': avg_score,
        'month_faults': month_faults,
        'pending_faults': pending_faults
    }})


@api_bp.route('/api/dashboard/temp_trend', methods=['GET'])
def temp_trend():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    device_id = request.args.get('device_id', '')
    days = int(request.args.get('days', 7))
    since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    conn = get_db()
    if device_id:
        rows = conn.execute(
            '''SELECT DATE(collect_time) as day, AVG(water_temp) as avg_temp,
               AVG(env_temp) as avg_env, AVG(solar_irradiance) as avg_solar
               FROM device_data WHERE device_id=? AND collect_time >= ?
               GROUP BY DATE(collect_time) ORDER BY day''',
            (int(device_id), since)
        ).fetchall()
    else:
        rows = conn.execute(
            '''SELECT DATE(collect_time) as day, AVG(water_temp) as avg_temp,
               AVG(env_temp) as avg_env, AVG(solar_irradiance) as avg_solar
               FROM device_data WHERE collect_time >= ?
               GROUP BY DATE(collect_time) ORDER BY day''',
            (since,)
        ).fetchall()
    conn.close()

    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@api_bp.route('/api/dashboard/fault_distribution', methods=['GET'])
def fault_distribution():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    rows = conn.execute(
        '''SELECT fault_type, COUNT(*) as cnt FROM fault_records
           GROUP BY fault_type ORDER BY cnt DESC'''
    ).fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@api_bp.route('/api/dashboard/score_distribution', methods=['GET'])
def score_distribution():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    # 每台设备取最新评估分
    rows = conn.execute(
        '''SELECT score FROM health_assessments
           WHERE id IN (SELECT MAX(id) FROM health_assessments GROUP BY device_id)'''
    ).fetchall()
    conn.close()

    buckets = {'危险(0-39)': 0, '较差(40-54)': 0, '一般(55-69)': 0, '良好(70-84)': 0, '优秀(85-100)': 0}
    for r in rows:
        s = r['score']
        if s < 40:
            buckets['危险(0-39)'] += 1
        elif s < 55:
            buckets['较差(40-54)'] += 1
        elif s < 70:
            buckets['一般(55-69)'] += 1
        elif s < 85:
            buckets['良好(70-84)'] += 1
        else:
            buckets['优秀(85-100)'] += 1

    return jsonify({'code': 200, 'data': [{'level': k, 'count': v} for k, v in buckets.items()]})


@api_bp.route('/api/dashboard/recent_faults', methods=['GET'])
def recent_faults():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    rows = conn.execute(
        '''SELECT fr.*, d.device_code, d.device_name
           FROM fault_records fr
           LEFT JOIN devices d ON fr.device_id=d.id
           ORDER BY fr.trigger_date DESC, fr.id DESC LIMIT 10'''
    ).fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@api_bp.route('/api/device/<int:device_id>/data_chart', methods=['GET'])
def device_data_chart(device_id):
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    days = int(request.args.get('days', 30))
    since = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

    conn = get_db()
    rows = conn.execute(
        '''SELECT DATE(collect_time) as day,
           AVG(water_temp) as avg_temp, MAX(water_temp) as max_temp, MIN(water_temp) as min_temp,
           AVG(solar_irradiance) as avg_solar, SUM(daily_energy) as total_energy,
           AVG(daily_runtime) as avg_runtime
           FROM device_data WHERE device_id=? AND collect_time >= ?
           GROUP BY DATE(collect_time) ORDER BY day''',
        (device_id, since)
    ).fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@api_bp.route('/api/device/<int:device_id>/score_trend', methods=['GET'])
def device_score_trend(device_id):
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    rows = conn.execute(
        '''SELECT assess_date, score, level FROM health_assessments
           WHERE device_id=? ORDER BY assess_date DESC LIMIT 30''',
        (device_id,)
    ).fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@api_bp.route('/api/device/status_summary', methods=['GET'])
def device_status_summary():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    rows = conn.execute(
        'SELECT status, COUNT(*) as cnt FROM devices GROUP BY status'
    ).fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})
