from flask import Blueprint, request, jsonify, session
from .database import get_db

device_bp = Blueprint('device', __name__)


@device_bp.route('/api/devices', methods=['GET'])
def list_devices():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    page = int(request.args.get('page', 1))
    page_size = int(request.args.get('page_size', 10))
    keyword = request.args.get('keyword', '').strip()
    status_filter = request.args.get('status', '').strip()

    conn = get_db()
    conditions = []
    params = []

    if keyword:
        conditions.append('(device_code LIKE ? OR device_name LIKE ? OR address LIKE ?)')
        params.extend([f'%{keyword}%', f'%{keyword}%', f'%{keyword}%'])

    if status_filter:
        conditions.append('status=?')
        params.append(status_filter)

    where = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''
    total = conn.execute(f'SELECT COUNT(*) FROM devices {where}', params).fetchone()[0]
    offset = (page - 1) * page_size

    rows = conn.execute(
        f'SELECT * FROM devices {where} ORDER BY id DESC LIMIT ? OFFSET ?',
        params + [page_size, offset]
    ).fetchall()
    conn.close()

    return jsonify({'code': 200, 'data': {
        'total': total,
        'page': page,
        'page_size': page_size,
        'list': [dict(r) for r in rows]
    }})


@device_bp.route('/api/devices/<int:did>', methods=['GET'])
def get_device(did):
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    device = conn.execute('SELECT * FROM devices WHERE id=?', (did,)).fetchone()
    conn.close()

    if not device:
        return jsonify({'code': 404, 'msg': '设备不存在'})
    return jsonify({'code': 200, 'data': dict(device)})


@device_bp.route('/api/devices', methods=['POST'])
def create_device():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    if session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    data = request.get_json()
    required_fields = ['device_code', 'device_name', 'address', 'install_date', 'model']
    for f in required_fields:
        if not (data or {}).get(f):
            return jsonify({'code': 400, 'msg': f'字段 {f} 不能为空'})

    conn = get_db()
    existing = conn.execute('SELECT id FROM devices WHERE device_code=?', (data['device_code'],)).fetchone()
    if existing:
        conn.close()
        return jsonify({'code': 400, 'msg': '设备编号已存在'})

    conn.execute(
        '''INSERT INTO devices (device_code, device_name, address, install_date, model,
           collector_area, rated_power, tank_capacity, status)
           VALUES (?,?,?,?,?,?,?,?,?)''',
        (data['device_code'], data['device_name'], data['address'],
         data['install_date'], data['model'],
         data.get('collector_area', 0), data.get('rated_power', 0),
         data.get('tank_capacity', 0), data.get('status', '在线'))
    )
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '添加成功'})


@device_bp.route('/api/devices/<int:did>', methods=['PUT'])
def update_device(did):
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    if session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    data = request.get_json()
    conn = get_db()
    conn.execute(
        '''UPDATE devices SET device_name=?, address=?, install_date=?, model=?,
           collector_area=?, rated_power=?, tank_capacity=?, status=?
           WHERE id=?''',
        (data.get('device_name'), data.get('address'), data.get('install_date'),
         data.get('model'), data.get('collector_area'), data.get('rated_power'),
         data.get('tank_capacity'), data.get('status'), did)
    )
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '更新成功'})


@device_bp.route('/api/devices/<int:did>', methods=['DELETE'])
def delete_device(did):
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    if session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    conn = get_db()
    conn.execute('DELETE FROM devices WHERE id=?', (did,))
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '删除成功'})


@device_bp.route('/api/devices/all', methods=['GET'])
def all_devices():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})

    conn = get_db()
    rows = conn.execute('SELECT id, device_code, device_name FROM devices ORDER BY device_code').fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})
