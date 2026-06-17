"""
数据库初始化脚本，建立表结构并录入初始业务数据。
首次启动前执行，已存在数据库时跳过（通过判断users表是否有记录）。
"""
import sqlite3
import hashlib
import os
import random
from datetime import datetime, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'solar.db')


def hash_password(pwd):
    return hashlib.sha256(pwd.encode('utf-8')).hexdigest()


def init_schema(conn):
    conn.executescript('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        real_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'operator',
        status INTEGER NOT NULL DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_code TEXT NOT NULL UNIQUE,
        device_name TEXT NOT NULL,
        address TEXT,
        install_date TEXT,
        model TEXT,
        collector_area REAL DEFAULT 0,
        rated_power REAL DEFAULT 0,
        tank_capacity REAL DEFAULT 0,
        status TEXT DEFAULT '在线',
        created_at TEXT DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS device_data (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER NOT NULL,
        collect_time TEXT NOT NULL,
        water_temp REAL,
        env_temp REAL,
        solar_irradiance REAL,
        work_status INTEGER DEFAULT 1,
        daily_runtime REAL,
        daily_energy REAL,
        FOREIGN KEY (device_id) REFERENCES devices(id)
    );

    CREATE INDEX IF NOT EXISTS idx_device_data_device_time ON device_data(device_id, collect_time);

    CREATE TABLE IF NOT EXISTS health_assessments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER NOT NULL,
        score REAL,
        level TEXT,
        dimensions TEXT,
        assess_date TEXT,
        operator TEXT,
        FOREIGN KEY (device_id) REFERENCES devices(id)
    );

    CREATE TABLE IF NOT EXISTS fault_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_id INTEGER NOT NULL,
        rule_code TEXT,
        rule_name TEXT,
        fault_type TEXT,
        suggestion TEXT,
        trigger_date TEXT,
        status TEXT DEFAULT '待处理',
        remark TEXT,
        created_at TEXT,
        updated_at TEXT,
        FOREIGN KEY (device_id) REFERENCES devices(id)
    );

    CREATE TABLE IF NOT EXISTS fault_rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        rule_code TEXT NOT NULL UNIQUE,
        rule_name TEXT NOT NULL,
        fault_type TEXT,
        description TEXT,
        suggestion TEXT,
        enabled INTEGER DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS assessment_weights (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        key TEXT NOT NULL UNIQUE,
        value REAL NOT NULL
    );
    ''')
    conn.commit()


def insert_initial_data(conn):
    existing = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    if existing > 0:
        return

    # 用户数据
    conn.executemany(
        'INSERT INTO users (username, password, real_name, role, status) VALUES (?,?,?,?,?)',
        [
            ('admin', hash_password('admin123'), '张建国', 'admin', 1),
            ('wangfang', hash_password('wf123456'), '王芳', 'operator', 1),
            ('liuwei', hash_password('lw123456'), '刘威', 'operator', 1),
            ('chenjing', hash_password('cj123456'), '陈静', 'operator', 1),
        ]
    )

    # 设备数据（8台，覆盖不同状态和地区）
    devices = [
        ('SWH-000001', '兴华小区3号楼顶层', '山东省济南市历下区兴华路88号', '2022-03-15', 'SP-H300L', 4.2, 2000, 300, '在线'),
        ('SWH-000002', '阳光社区B栋12层', '山东省济南市槐荫区阳光路22号', '2021-11-20', 'SP-H200L', 3.0, 1500, 200, '在线'),
        ('SWH-000003', '城南农贸市场屋顶', '山东省济南市市中区玉函路56号', '2023-01-08', 'SP-H400L', 6.0, 3000, 400, '在线'),
        ('SWH-000004', '碧水苑D区会所', '山东省青岛市城阳区碧水路18号', '2022-07-22', 'SP-H250L', 3.6, 1800, 250, '在线'),
        ('SWH-000005', '泰华工业园厂房', '山东省泰安市岱岳区工业路101号', '2021-06-10', 'SP-H500L', 8.0, 4000, 500, '维修中'),
        ('SWH-000006', '锦绣花园别墅区', '山东省烟台市芝罘区锦绣路33号', '2023-05-18', 'SP-H200L', 2.8, 1500, 200, '在线'),
        ('SWH-000007', '东方明珠学校宿舍楼', '山东省潍坊市奎文区东方路67号', '2022-09-30', 'SP-H600L', 9.0, 4500, 600, '在线'),
        ('SWH-000008', '临沂物流中心办公楼', '山东省临沂市兰山区物流路88号', '2020-12-05', 'SP-H300L', 4.2, 2000, 300, '离线'),
    ]
    conn.executemany(
        '''INSERT INTO devices (device_code, device_name, address, install_date, model,
           collector_area, rated_power, tank_capacity, status) VALUES (?,?,?,?,?,?,?,?,?)''',
        devices
    )

    # 故障规则
    rules = [
        ('R001', '加热管效率低', '加热管故障', '水温低于30℃且设备工作时长超过4小时，加热效率明显不足', '检测加热管电阻值，阻值异常则更换加热管'),
        ('R002', '温度传感器异常', '温度传感器故障', '水温超过95℃或低于-5℃，属于传感器测量范围外异常值', '校准温度传感器，校准无效则更换传感器'),
        ('R003', '夜间水温骤降', '保温层损坏', '相邻两天水温差超过20℃，保温性能严重下降', '检查水箱外层保温棉是否破损脱落，必要时重新包裹保温材料'),
        ('R004', '控制系统未响应', '控制系统故障', '日照强度超过400W/m²但设备处于停机状态，控制器未正常启动设备', '检查控制器电路板及传感器接线，重启控制器或更换'),
        ('R005', '循环泵工作异常', '循环泵堵塞', '水温与环境温度差值持续超过35℃且运行时长超2小时，热量无法有效循环', '拆检循环泵过滤网，清除积垢后重新安装'),
        ('R006', '能耗异常偏高', '电热元件老化', '单日能耗超过近期均值的200%，辅热元件工作效率严重下降', '全面检测电气元件绝缘性和加热效率，更换老化部件'),
        ('R007', '集热效率下降', '集热管污垢', '日照条件良好但日能耗不足历史均值的50%，集热效果大幅衰减', '清洗集热管外表面污垢及水垢，必要时使用除垢剂'),
    ]
    conn.executemany(
        'INSERT INTO fault_rules (rule_code, rule_name, fault_type, description, suggestion, enabled) VALUES (?,?,?,?,?,1)',
        rules
    )

    conn.commit()

    # 生成近60天的设备采集数据
    _generate_device_data(conn)

    # 生成历史评估记录和故障记录
    _generate_history_records(conn)

    conn.commit()
    print('数据库初始化完成。')


def _generate_device_data(conn):
    """
    为每台设备生成近60天的日度采集数据，参数基于真实太阳能设备工况：
    - 不同设备有不同的基础水温，反映安装环境差异
    - 维修中的设备数据有明显故障特征
    - 离线设备最近15天无数据
    """
    random.seed(42)
    device_configs = {
        1: {'base_temp': 52, 'efficiency': 0.92, 'fault': None},
        2: {'base_temp': 48, 'efficiency': 0.88, 'fault': None},
        3: {'base_temp': 55, 'efficiency': 0.95, 'fault': None},
        4: {'base_temp': 50, 'efficiency': 0.90, 'fault': None},
        5: {'base_temp': 28, 'efficiency': 0.45, 'fault': 'R001'},  # 加热管故障设备
        6: {'base_temp': 46, 'efficiency': 0.85, 'fault': None},
        7: {'base_temp': 58, 'efficiency': 0.93, 'fault': None},
        8: {'base_temp': 44, 'efficiency': 0.80, 'fault': 'offline'},  # 离线设备
    }

    today = datetime.now().date()
    records = []

    for device_id, cfg in device_configs.items():
        # 离线设备只生成45天前的数据
        days_back = 45 if cfg['fault'] == 'offline' else 60

        for d in range(days_back, 0, -1):
            day = today - timedelta(days=d)
            day_str = day.strftime('%Y-%m-%d') + ' 08:00:00'

            # 季节性日照变化（6月夏季高，12月冬季低）
            month = day.month
            seasonal_factor = 0.6 + 0.4 * abs(6 - month) / 6 if month <= 6 else 0.6 + 0.4 * (month - 6) / 6
            solar = round(random.uniform(200, 600) * seasonal_factor, 1)

            if cfg['fault'] == 'R001':
                # 加热管故障：水温低，工作时间长，能耗高
                water_temp = round(random.uniform(22, 32), 1)
                runtime = round(random.uniform(5, 9), 1)
                energy = round(random.uniform(3.5, 6.0), 2)
                work_status = 1
            else:
                water_temp = round(cfg['base_temp'] + random.uniform(-8, 8) * cfg['efficiency'], 1)
                water_temp = max(15, min(85, water_temp))
                runtime = round(random.uniform(3, 8) * cfg['efficiency'], 1)
                energy = round(runtime * random.uniform(0.6, 1.2), 2)
                # 偶发异常状态，约5%概率
                work_status = 0 if random.random() < 0.05 else 1

            env_temp = round(random.uniform(8, 32) * seasonal_factor + 5, 1)

            records.append((device_id, day_str, water_temp, env_temp, solar, work_status, runtime, energy))

    conn.executemany(
        '''INSERT INTO device_data (device_id, collect_time, water_temp, env_temp,
           solar_irradiance, work_status, daily_runtime, daily_energy)
           VALUES (?,?,?,?,?,?,?,?)''',
        records
    )


def _generate_history_records(conn):
    """
    生成历史健康评估和故障记录，覆盖近3个月，让仪表盘图表有足够数据展示。
    """
    from app.assessment import calc_health_score, score_to_level

    devices = conn.execute('SELECT id, device_code FROM devices').fetchall()
    now = datetime.now()

    # 为每台设备生成最近3次评估记录（间隔约10天）
    for d in devices:
        for i in range(3, 0, -1):
            assess_date = (now - timedelta(days=i * 10)).strftime('%Y-%m-%d %H:%M:%S')
            score, dimensions = calc_health_score(d['id'], days=30, conn=conn)
            # 添加历史波动，避免所有评估分完全相同
            if score is not None:
                score = round(max(0, min(100, score + random.uniform(-8, 8))), 1)
            level = score_to_level(score)
            conn.execute(
                '''INSERT INTO health_assessments (device_id, score, level, dimensions, assess_date, operator)
                   VALUES (?,?,?,?,?,?)''',
                (d['id'], score, level, str(dimensions), assess_date, 'admin')
            )

    # 预置故障记录（覆盖近30天，含不同状态）
    today = datetime.now().date()
    fault_records = [
        # 设备5（维修中）的故障记录
        (5, 'R001', '加热管效率低', '加热管故障', '检测加热管电阻值，阻值异常则更换加热管',
         (today - timedelta(days=25)).strftime('%Y-%m-%d'), '已处理', '已更换加热管，需持续观察'),
        (5, 'R001', '加热管效率低', '加热管故障', '检测加热管电阻值，阻值异常则更换加热管',
         (today - timedelta(days=12)).strftime('%Y-%m-%d'), '处理中', '备件已采购，待安装'),
        (5, 'R006', '能耗异常偏高', '电热元件老化', '全面检测电气元件绝缘性和加热效率，更换老化部件',
         (today - timedelta(days=8)).strftime('%Y-%m-%d'), '待处理', ''),
        # 设备1 偶发故障
        (1, 'R003', '夜间水温骤降', '保温层损坏', '检查水箱外层保温棉是否破损脱落，必要时重新包裹保温材料',
         (today - timedelta(days=18)).strftime('%Y-%m-%d'), '已处理', '补充了外层保温棉'),
        # 设备3 控制系统故障
        (3, 'R004', '控制系统未响应', '控制系统故障', '检查控制器电路板及传感器接线，重启控制器或更换',
         (today - timedelta(days=5)).strftime('%Y-%m-%d'), '待处理', ''),
        # 设备7 集热效率问题
        (7, 'R007', '集热效率下降', '集热管污垢', '清洗集热管外表面污垢及水垢，必要时使用除垢剂',
         (today - timedelta(days=15)).strftime('%Y-%m-%d'), '处理中', '已安排清洗，本周完成'),
        # 设备2 循环泵问题
        (2, 'R005', '循环泵工作异常', '循环泵堵塞', '拆检循环泵过滤网，清除积垢后重新安装',
         (today - timedelta(days=3)).strftime('%Y-%m-%d'), '待处理', ''),
        # 设备4 传感器偶发
        (4, 'R002', '温度传感器异常', '温度传感器故障', '校准温度传感器，校准无效则更换传感器',
         (today - timedelta(days=22)).strftime('%Y-%m-%d'), '已处理', '重新校准后恢复正常'),
    ]
    now_str = now.strftime('%Y-%m-%d %H:%M:%S')
    conn.executemany(
        '''INSERT INTO fault_records (device_id, rule_code, rule_name, fault_type,
           suggestion, trigger_date, status, remark, created_at)
           VALUES (?,?,?,?,?,?,?,?,?)''',
        [(r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], now_str) for r in fault_records]
    )


if __name__ == '__main__':
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA foreign_keys=ON')

    init_schema(conn)
    insert_initial_data(conn)
    conn.close()
    print(f'数据库文件：{DB_PATH}')
