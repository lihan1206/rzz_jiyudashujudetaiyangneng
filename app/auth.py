import hashlib
import os
from flask import Blueprint, request, session, jsonify, redirect, url_for, send_file
from .database import get_db

auth_bp = Blueprint('auth', __name__)

# index.html 包含 Vue.js 插值语法，必须绕过 Jinja2 直接发送原始文件
_TEMPLATE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'templates', 'index.html'
)



def hash_password(pwd):
    return hashlib.sha256(pwd.encode('utf-8')).hexdigest()


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'code': 401, 'msg': '未登录'}), 401
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'code': 401, 'msg': '未登录'}), 401
        if session.get('role') != 'admin':
            return jsonify({'code': 403, 'msg': '权限不足'}), 403
        return f(*args, **kwargs)
    return decorated


@auth_bp.route('/')
def index():
    # 直接发送原始 HTML 文件，避免 Jinja2 错误解析 Vue 插值表达式
    return send_file(_TEMPLATE_PATH, mimetype='text/html')


@auth_bp.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = (data or {}).get('username', '').strip()
    password = (data or {}).get('password', '').strip()

    if not username or not password:
        return jsonify({'code': 400, 'msg': '用户名和密码不能为空'})

    conn = get_db()
    user = conn.execute(
        'SELECT * FROM users WHERE username=? AND status=1', (username,)
    ).fetchone()
    conn.close()

    if not user:
        return jsonify({'code': 400, 'msg': '用户名或密码错误'})

    if user['password'] != hash_password(password):
        return jsonify({'code': 400, 'msg': '用户名或密码错误'})

    session['user_id'] = user['id']
    session['username'] = user['username']
    session['role'] = user['role']
    session['real_name'] = user['real_name']

    return jsonify({'code': 200, 'msg': '登录成功', 'data': {
        'username': user['username'],
        'real_name': user['real_name'],
        'role': user['role']
    }})


@auth_bp.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'code': 200, 'msg': '已退出'})


@auth_bp.route('/api/current_user')
def current_user():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    return jsonify({'code': 200, 'data': {
        'user_id': session['user_id'],
        'username': session['username'],
        'real_name': session['real_name'],
        'role': session['role']
    }})


@auth_bp.route('/api/users', methods=['GET'])
def list_users():
    if 'user_id' not in session:
        return jsonify({'code': 401, 'msg': '未登录'})
    if session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    conn = get_db()
    rows = conn.execute('SELECT id, username, real_name, role, status, created_at FROM users ORDER BY id').fetchall()
    conn.close()
    return jsonify({'code': 200, 'data': [dict(r) for r in rows]})


@auth_bp.route('/api/users', methods=['POST'])
def create_user():
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    data = request.get_json()
    username = (data or {}).get('username', '').strip()
    password = (data or {}).get('password', '').strip()
    real_name = (data or {}).get('real_name', '').strip()
    role = (data or {}).get('role', 'operator')

    if not username or not password or not real_name:
        return jsonify({'code': 400, 'msg': '参数不完整'})

    conn = get_db()
    existing = conn.execute('SELECT id FROM users WHERE username=?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'code': 400, 'msg': '用户名已存在'})

    conn.execute(
        'INSERT INTO users (username, password, real_name, role, status) VALUES (?,?,?,?,1)',
        (username, hash_password(password), real_name, role)
    )
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '创建成功'})


@auth_bp.route('/api/users/<int:uid>', methods=['PUT'])
def update_user(uid):
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})

    data = request.get_json()
    real_name = (data or {}).get('real_name', '').strip()
    role = (data or {}).get('role', '')
    status = (data or {}).get('status')
    new_password = (data or {}).get('password', '').strip()

    conn = get_db()
    if new_password:
        conn.execute('UPDATE users SET real_name=?, role=?, status=?, password=? WHERE id=?',
                     (real_name, role, status, hash_password(new_password), uid))
    else:
        conn.execute('UPDATE users SET real_name=?, role=?, status=? WHERE id=?',
                     (real_name, role, status, uid))
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '更新成功'})


@auth_bp.route('/api/users/<int:uid>', methods=['DELETE'])
def delete_user(uid):
    if 'user_id' not in session or session.get('role') != 'admin':
        return jsonify({'code': 403, 'msg': '权限不足'})
    if uid == session.get('user_id'):
        return jsonify({'code': 400, 'msg': '不能删除当前登录账号'})

    conn = get_db()
    conn.execute('DELETE FROM users WHERE id=?', (uid,))
    conn.commit()
    conn.close()
    return jsonify({'code': 200, 'msg': '删除成功'})
