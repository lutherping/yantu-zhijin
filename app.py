import logging
import os
import threading
from logging.handlers import RotatingFileHandler
from flask import Flask, render_template, jsonify, session
from config import config_dict
#from openai import OpenAI
import requests

# 安全拼接工具，避免 join(None) / join(非可迭代) 报错
def safe_join(items, sep=', ', empty=''):
    if not items or not isinstance(items, (list, tuple, set)):
        return empty
    return sep.join([str(x) for x in items])
import heapq
import random
import time
import serial
import sqlite3
from serial_service import start_serial_service

# 创建Flask应用实例
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-change-me')  # 生产环境请通过环境变量 SECRET_KEY 注入

# 基本路由配置
@app.route('/')
@app.route('/index')
def index():
    return render_template('index.html')

# 获取最新的环境数据
def get_latest_data():
    try:
        conn = sqlite3.connect('static\\database\\sensor_data.db')
        cursor = conn.cursor()
        
        # 从wsd表获取数据，不限制条数，确保所有房间数据都返回
        cursor.execute('''
            SELECT 
                tamper,  -- 温度
                shidu,   -- 湿度
                yanwu,   -- 烟雾浓度
                roomid   -- 房间ID
            FROM wsd 
            WHERE tamper IS NOT NULL 
            AND shidu IS NOT NULL 
            AND yanwu IS NOT NULL
            ORDER BY roomid
        ''')
        data = cursor.fetchall()
        
        # 获取默认数据用于显示在首页
        if data:
            latest = data[0]  # 使用第一条记录作为最新数据
        else:
            latest = (20.0, 50.0, 0.02, "101")  # 默认值
            
        # 设置全局变量以供其他函数使用
        global temperature, humidity
        temperature = latest[0]
        humidity = latest[1]
        
        conn.close()
        return data
    except Exception as e:
        print("数据库错误:", str(e))
        return []

# 获取最新的一条数据（用于首页显示）
def get_latest_single():
    try:
        # 连接数据库
        conn = sqlite3.connect('static\\database\\sensor_data.db')
        cursor = conn.cursor()

        # 创建sensor_data表（如果不存在）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS sensor_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                temperature REAL,
                humidity REAL,
                smoke_concentration REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建room表（如果不存在）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS room (
                roomid INTEGER NOT NULL PRIMARY KEY,
                fid INTEGER,
                区域名称 TEXT
            )
        ''')
        
        # 创建wsd表（如果不存在）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS wsd (
                fid INTEGER,
                roomid INTEGER NOT NULL PRIMARY KEY,
                tamper REAL,
                shidu REAL,
                yanwu REAL
            )
        ''')
        
        # 检查sensor_data表是否有数据
        cursor.execute('SELECT COUNT(*) FROM sensor_data')
        count = cursor.fetchone()[0]

        # 如果没有数据，插入一些初始数据
        if count == 0:
            cursor.execute('''
                INSERT INTO sensor_data (temperature, humidity, smoke_concentration)
                VALUES (?, ?, ?)
            ''', (20.0, 25.0, 45.0))
            conn.commit()
        
        # 获取最新的传感器数据
        cursor.execute('''
            SELECT temperature, humidity, smoke_concentration, timestamp 
            FROM sensor_data 
            ORDER BY timestamp DESC 
            LIMIT 1
        ''')
        sensor_data = cursor.fetchone()
        
        # 获取所有房间数据
        cursor.execute('''
            SELECT r.roomid, r.fid, r.区域名称, w.tamper, w.shidu, w.yanwu
            FROM room r
            LEFT JOIN wsd w ON r.roomid = w.roomid
        ''')
        room_data = cursor.fetchall()
        
        conn.close()
        
        # 处理传感器数据
        if sensor_data:
            temperature = float(sensor_data[0]) if sensor_data[0] is not None else 20.0
            humidity = float(sensor_data[1]) if sensor_data[1] is not None else 25.0
            smoke_concentration = float(sensor_data[2]) if sensor_data[2] is not None else 45.0
            timestamp = sensor_data[3]
        else:
            temperature, humidity, smoke_concentration, timestamp = 20.0, 25.0, 45.0, None
            
        # 构建返回数据
        result = {
            'sensor_data': {
                'temperature': temperature,
                'humidity': humidity,
                'smoke_concentration': smoke_concentration,
                'timestamp': timestamp
            },
            'rooms': []
        }
        
        # 处理房间和传感器数据
        if room_data:
            for room in room_data:
                room_info = {
                    'roomid': room[0],
                    'fid': room[1],
                    'area_name': room[2],
                    'sensors': {
                        'temperature': room[3] if room[3] is not None else None,  # tamper
                        'humidity': room[4] if room[4] is not None else None,     # shidu
                        'smoke': room[5] if room[5] is not None else None         # yanwu
                    }
                }
                result['rooms'].append(room_info)
        
        return result
            
    except Exception as e:
        print("获取最新数据错误:", str(e))
        # 发生错误时返回默认值
        return {
            'sensor_data': {
                'temperature': 20.0,
                'humidity': 25.0,
                'smoke_concentration': 45.0,
                'timestamp': None
            },
            'rooms': []
        }

# ==================== 优化的A*路径规划算法模块 ====================

# 节点坐标系统（用于启发式计算）- 根据实际建筑平面图设置
NODE_COORDINATES = {
    # 一楼房间 (x, y, floor)
    '101': (10, 10, 1), '102': (30, 10, 1), '103': (50, 10, 1),
    '104': (10, 30, 1), '105': (30, 30, 1), '106': (50, 30, 1),
    
    # 二楼房间
    '201': (10, 10, 2), '202': (30, 10, 2), '203': (50, 10, 2),
    '204': (10, 30, 2), '205': (30, 30, 2), '206': (50, 30, 2),
    
    # 走廊
    'corridor1_1F': (20, 5, 1), 'corridor2_1F': (40, 5, 1),
    'corridor3_1F': (20, 25, 1), 'corridor4_1F': (40, 25, 1),
    'corridor1_2F': (20, 5, 2), 'corridor2_2F': (40, 5, 2),
    'corridor3_2F': (20, 25, 2), 'corridor4_2F': (40, 25, 2),
    
    # 楼梯 (连接楼层)
    'P2': (15, 20, 1), 'P3': (35, 20, 1), 'P4': (55, 20, 1),
    'P7': (15, 20, 2), 'P8': (35, 20, 2), 'P9': (55, 20, 2),
    
    # 出口
    'P1': (30, 0, 1),   # 正门
    'P5': (0, 20, 1),   # 左侧门
    'P6': (60, 20, 1),  # 右侧门
}

def build_graph():
    """
    构建优化的建筑拓扑图（双向连接，更符合实际）
    返回: {节点: {邻接节点: 基础距离, ...}, ...}
    """
    graph = {
        # ===== 一楼房间到走廊的连接 =====
        '101': {'corridor1_1F': 3.0},
        '102': {'corridor1_1F': 2.0, 'corridor2_1F': 2.0},
        '103': {'corridor2_1F': 3.0},
        '104': {'corridor3_1F': 3.0},
        '105': {'corridor3_1F': 2.0, 'corridor4_1F': 2.0},
        '106': {'corridor4_1F': 3.0},
        
        # ===== 一楼走廊之间的连接 =====
        'corridor1_1F': {'101': 3.0, '102': 2.0, 'P2': 4.0, 'P1': 5.0, 'corridor2_1F': 4.0},
        'corridor2_1F': {'102': 2.0, '103': 3.0, 'P3': 4.0, 'P1': 3.0, 'corridor1_1F': 4.0},
        'corridor3_1F': {'104': 3.0, '105': 2.0, 'P2': 3.0, 'P5': 5.0, 'corridor4_1F': 4.0},
        'corridor4_1F': {'105': 2.0, '106': 3.0, 'P4': 3.0, 'P6': 5.0, 'corridor3_1F': 4.0},
        
        # ===== 二楼房间到走廊的连接 =====
        '201': {'corridor1_2F': 3.0},
        '202': {'corridor1_2F': 2.0, 'corridor2_2F': 2.0},
        '203': {'corridor2_2F': 3.0},
        '204': {'corridor3_2F': 3.0},
        '205': {'corridor3_2F': 2.0, 'corridor4_2F': 2.0},
        '206': {'corridor4_2F': 3.0},
        
        # ===== 二楼走廊之间的连接 =====
        'corridor1_2F': {'201': 3.0, '202': 2.0, 'P7': 4.0, 'corridor2_2F': 4.0},
        'corridor2_2F': {'202': 2.0, '203': 3.0, 'P8': 4.0, 'corridor1_2F': 4.0},
        'corridor3_2F': {'204': 3.0, '205': 2.0, 'P7': 3.0, 'corridor4_2F': 4.0},
        'corridor4_2F': {'205': 2.0, '206': 3.0, 'P9': 3.0, 'corridor3_2F': 4.0},
        
        # ===== 楼梯连接（一楼到二楼） =====
        'P2': {'corridor1_1F': 4.0, 'corridor3_1F': 3.0, 'P7': 5.0, 'P5': 6.0},
        'P3': {'corridor2_1F': 4.0, 'P8': 5.0, 'P1': 4.0},
        'P4': {'corridor4_1F': 3.0, 'P9': 5.0, 'P6': 4.0},
        
        'P7': {'corridor1_2F': 4.0, 'corridor3_2F': 3.0, 'P2': 5.0},
        'P8': {'corridor2_2F': 4.0, 'P3': 5.0},
        'P9': {'corridor4_2F': 3.0, 'P4': 5.0},
        
        # ===== 出口节点 =====
        'P1': {'corridor1_1F': 5.0, 'corridor2_1F': 3.0, 'P3': 4.0},
        'P5': {'corridor3_1F': 5.0, 'P2': 6.0},
        'P6': {'corridor4_1F': 5.0, 'P4': 4.0},
    }
    return graph

def calculate_euclidean_distance(node1, node2):
    """
    计算两个节点的欧几里得距离（考虑楼层）
    """
    if node1 not in NODE_COORDINATES or node2 not in NODE_COORDINATES:
        return 0
    
    x1, y1, f1 = NODE_COORDINATES[node1]
    x2, y2, f2 = NODE_COORDINATES[node2]
    
    # 平面距离
    planar_dist = ((x2 - x1)**2 + (y2 - y1)**2)**0.5
    
    # 楼层差异惩罚（换楼层需要额外时间）
    floor_penalty = abs(f2 - f1) * 10.0
    
    return planar_dist + floor_penalty

def risk_to_cost(risk_level, temperature=None, humidity=None, smoke=None):
    """
    优化的风险映射函数 - 根据具体数值动态计算代价
    """
    if risk_level == 'danger':
        # 高危区域基础代价
        base_cost = 500.0
        
        # 根据具体数值细化代价
        if temperature and temperature > 50:
            base_cost += (temperature - 50) * 10.0  # 温度越高代价越大
        if smoke and smoke > 2.0:
            base_cost += (smoke - 2.0) * 100.0  # 烟雾浓度越高代价越大
        if humidity and humidity < 15:
            base_cost += (20 - humidity) * 5.0  # 湿度过低代价增加
            
        return base_cost
        
    elif risk_level == 'warning':
        # 中危区域
        base_cost = 20.0
        
        if temperature and temperature > 40:
            base_cost += (temperature - 40) * 2.0
        if smoke and smoke > 1.0:
            base_cost += (smoke - 1.0) * 10.0
            
        return base_cost
    
    # 正常区域
    return 1.0

def annotate_graph_with_risks(graph, room_risks, sensor_data=None):
    """
    优化的风险图构建 - 考虑传感器实际数值
    
    参数:
        graph: 原始拓扑图
        room_risks: {节点: 风险等级}
        sensor_data: {节点: {'temperature': x, 'humidity': y, 'smoke': z}}
    """
    weighted_graph = {}
    
    for node, neighbors in graph.items():
        weighted_graph[node] = {}
        
        # 获取当前节点风险
        node_risk = room_risks.get(str(node), 'normal')
        node_sensor = sensor_data.get(str(node), {}) if sensor_data else {}
        
        # 计算节点风险代价
        base_node_cost = risk_to_cost(
            node_risk,
            node_sensor.get('temperature'),
            node_sensor.get('humidity'),
            node_sensor.get('smoke')
        )
        
        for nbr, base_dist in neighbors.items():
            # 获取邻居节点风险
            nbr_risk = room_risks.get(str(nbr), 'normal')
            nbr_sensor = sensor_data.get(str(nbr), {}) if sensor_data else {}
            
            base_nbr_cost = risk_to_cost(
                nbr_risk,
                nbr_sensor.get('temperature'),
                nbr_sensor.get('humidity'),
                nbr_sensor.get('smoke')
            )
            
            # 边的总代价 = 基础距离 * (1 + 风险因子)
            # 使用最大风险来计算，确保避开危险区域
            max_risk_cost = max(base_node_cost, base_nbr_cost)
            
            # 如果是高危区域，几乎不可通行
            if max_risk_cost > 100:
                edge_cost = base_dist * max_risk_cost
            else:
                edge_cost = base_dist * (1.0 + max_risk_cost * 0.5)
            
            weighted_graph[node][nbr] = edge_cost
    
    return weighted_graph

def optimized_a_star_search(weighted_graph, start, goals):
    """
    优化的A*搜索算法 - 使用欧几里得距离作为启发式函数
    
    返回: (路径, 总代价) 或 (None, None)
    """
    def heuristic(node, goal_set):
        """改进的启发式函数 - 返回到最近目标的欧几里得距离"""
        min_dist = float('inf')
        for goal in goal_set:
            dist = calculate_euclidean_distance(node, goal)
            min_dist = min(min_dist, dist)
        return min_dist * 0.8  # 乘以系数使其可采纳

    open_heap = []
    goal_set = set(goals)
    
    # (f值, g值, 节点, 路径)
    h_start = heuristic(start, goal_set)
    heapq.heappush(open_heap, (h_start, 0, start, [start]))
    
    # 记录每个节点的最小g值
    g_scores = {start: 0}
    
    # 记录已访问节点
    closed_set = set()

    while open_heap:
        f, g, current, path = heapq.heappop(open_heap)
        
        # 找到目标
        if current in goal_set:
            return path, g
        
        # 已访问过且代价更高，跳过
        if current in closed_set:
            continue
            
        closed_set.add(current)
        
        # 遍历邻居
        for neighbor, cost in weighted_graph.get(current, {}).items():
            # 跳过已完全探索的节点
            if neighbor in closed_set:
                continue
            
            # 计算新的g值
            tentative_g = g + cost
            
            # 如果找到更优路径
            if neighbor not in g_scores or tentative_g < g_scores[neighbor]:
                g_scores[neighbor] = tentative_g
                h = heuristic(neighbor, goal_set)
                f_new = tentative_g + h
                
                new_path = path + [neighbor]
                heapq.heappush(open_heap, (f_new, tentative_g, neighbor, new_path))
    
    return None, None

def find_multiple_paths(weighted_graph, start, goals, num_paths=3):
    """
    寻找多条备选路径 - 提供主路径和备用路径
    
    返回: [(路径1, 代价1), (路径2, 代价2), ...]
    """
    paths = []
    modified_graph = {k: v.copy() for k, v in weighted_graph.items()}
    
    for i in range(num_paths):
        path, cost = optimized_a_star_search(modified_graph, start, goals)
        
        if path is None:
            break
            
        paths.append((path, cost))
        
        # 增加已使用路径的代价，以寻找不同的路径
        if i < num_paths - 1:
            for j in range(len(path) - 1):
                node = path[j]
                next_node = path[j + 1]
                if node in modified_graph and next_node in modified_graph[node]:
                    # 增加这条边的代价，但不完全封闭
                    modified_graph[node][next_node] *= 2.5
    
    return paths

# ---------- end optimized path planner ----------

def chat(message):
    url = "https://api.siliconflow.cn/v1/chat/completions"  # DeepSeek API 地址
    headers = {
        "Authorization": "Bearer sk-amyaoqpswukhpsoysxtztfcegplidubhqrjodijgdcnyvyyh",  # 你的 DeepSeek API Key
        "Content-Type": "application/json"
    }
    payload = {
        "model": "deepseek-ai/DeepSeek-V3",  # 选择 DeepSeek 模型
        "messages": [{"role": "system", "content": message}],  # 消息内容
        "temperature": 0.7  # 控制随机性
    }

    response = requests.post(url, headers=headers, json=payload)

    if response.status_code == 200:
        return response.json()["choices"][0]["message"]["content"]
    else:
        return f"Error: {response.status_code}, {response.text}"

# ==================== AI + 算法融合模块 ====================

def ai_assisted_analysis(analysis_data, astar_results):
    """
    DeepSeek AI 智能分析 + A*算法精确路径 = 双重保障
    
    职责分工：
    - DeepSeek AI: 语义推理、场景分析、风险判断、疏散策略
    - A*算法: 精确路线计算、距离优化、避障规划
    
    参数:
        analysis_data: 传感器数据 {房间号: {'temperature': x, 'humidity': y, 'smoke': z}}
        astar_results: A*算法计算的路径结果列表
    
    返回:
        整合后的智能分析结果（HTML格式）
    """
    try:
        # 1. 提取关键信息供AI分析
        danger_rooms = []
        warning_rooms = []
        normal_rooms = []
        
        for item in astar_results:
            room_id = item['room']
            risk = item['risk']
            temp = analysis_data[str(room_id)]['temperature']
            humidity = analysis_data[str(room_id)]['humidity']
            smoke = analysis_data[str(room_id)]['smoke']
            
            if risk == 'danger':
                danger_rooms.append(f"{room_id}(温度{temp:.1f}°C, 烟雾{smoke:.1f}ppm)")
            elif risk == 'warning':
                warning_rooms.append(f"{room_id}(温度{temp:.1f}°C, 烟雾{smoke:.1f}ppm)")
            else:
                normal_rooms.append(room_id)
        
        # 2. 构建AI提示词 - 让DeepSeek做"智能决策与验证"
        # 防御性处理，避免 join(None) 或 join(非列表) 导致刷新失败
        if not isinstance(danger_rooms, list):
            danger_rooms = []
        if not isinstance(warning_rooms, list):
            warning_rooms = []
        if not isinstance(normal_rooms, list):
            normal_rooms = []

        ai_prompt = f"""
你是一位专业的消防应急指挥官，需要对AI算法规划的逃生路线进行智能验证和决策指导。

### 【系统状态】
- 🔥 高危区域：{safe_join(danger_rooms, ', ', '无')}
- ⚠️ 中危区域：{safe_join(warning_rooms, ', ', '无')}
- ✅ 安全区域：{len(normal_rooms)}个区域

### 【算法规划的路径（需要你验证）】
{chr(10).join([f"• {item['room']}: 主路线{item['path']}" for item in astar_results[:8]])}
{'...等' + str(len(astar_results) - 8) + '个区域' if len(astar_results) > 8 else ''}

### 【你的任务】
作为专家，你需要：

1. **验证算法路径**（20字以内）：算法规划的路径是否合理？，有无明显问题？

2. **疏散决策**（50字以内）：
   - 立即疏散：哪些区域必须马上撤离？
   - 准备撤离：哪些区域需要待命？
   - 就地观察：哪些区域暂时安全？

3. **关键指令**（3条，每条15字以内）：
   - 给所有人的核心安全指令
   - 简短、可执行、易记

### 【输出格式（严格遵守）】
路径验证：[你的验证结论]

疏散决策：
- 立即疏散：[区域列表]
- 准备撤离：[区域列表]  
- 就地观察：[区域列表]

关键指令：
1. [指令1]
2. [指令2]
3. [指令3]

注意：严格控制字数，输出简洁专业的决策指令。
"""

        # 3. 调用DeepSeek AI获取智能分析
        print("[AI分析] 正在请求DeepSeek进行智能决策...")
        ai_analysis = chat(ai_prompt)
        print("[AI分析] DeepSeek分析完成")
        
        # 4. 整合AI分析和A*路径，生成融合HTML - 重新设计为一体化界面
        html = '<div class="unified-emergency-system">'
        
        # === 系统标题 ===
        html += '<div class="system-header">'
        html += '<h2 class="system-title">🚨 智能火灾应急指挥系统</h2>'
        html += '<p class="system-subtitle">AI智能决策 + 算法精确规划 = 双重保障</p>'
        html += '</div>'
        
        # === 第一部分：AI决策指挥 ===
        html += '<div class="command-center">'
        html += '<div class="section-header">'
        html += '<span class="header-icon">🧠</span>'
        html += '<span class="header-title">AI智能指挥</span>'
        html += '<span class="header-badge">DeepSeek决策验证</span>'
        html += '</div>'
        print("ai_analysis=", repr(ai_analysis))
        
        # 解析AI返回的文本
        html += '<div class="command-content">'
        lines = ai_analysis.strip().split('\n')
        current_section = None
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            if '路径验证：' in line or '路径验证:' in line:
                current_section = 'verify'
                html += '<div class="verify-box">'
                html += '<div class="verify-title">✓ 路径验证</div>'
                content = line.split('：')[-1].split(':')[-1].strip()
                html += f'<div class="verify-content">{content}</div>'
                print({content})
                html += '</div>'
            elif '疏散决策：' in line or '疏散决策:' in line:
                current_section = 'decision'
                html += '<div class="decision-box">'
                html += '<div class="decision-title">📋 疏散决策</div>'
            elif '关键指令：' in line or '关键指令:' in line:
                if current_section == 'decision':
                    html += '</div>'  # close decision-box
                current_section = 'command'
                html += '<div class="command-box">'
                html += '<div class="command-title">⚡ 关键指令</div>'
                html += '<ul class="command-list">'
            elif line.startswith('-') or line.startswith('•'):
                if current_section == 'decision':
                    content = line[1:].strip()
                    if '立即疏散' in content:
                        html += f'<div class="decision-item urgent">🔴 {content}</div>'
                    elif '准备撤离' in content:
                        html += f'<div class="decision-item warning">🟡 {content}</div>'
                    elif '就地观察' in content:
                        html += f'<div class="decision-item safe">🟢 {content}</div>'
                    else:
                        html += f'<div class="decision-item">{content}</div>'
            elif line[0].isdigit() and line[1] in '.、':
                if current_section == 'command':
                    content = line[2:].strip()
                    html += f'<li class="command-item">⚡ {content}</li>'
        
        if current_section == 'command':
            html += '</ul></div>'
        elif current_section == 'decision':
            html += '</div>'
            
        html += '</div></div>'  # end command-content, command-center
        
        # === 第二部分：详细逃生路线（列表式，更直观）===
        html += '<div class="route-execution">'
        html += '<div class="section-header">'
        html += '<span class="header-icon">🧭</span>'
        html += '<span class="header-title">详细逃生路线规划</span>'
        html += '<span class="header-badge">A*算法精确计算</span>'
        html += '</div>'
        
        # 显示所有房间的路径（危险区域优先）
        sorted_results = sorted(astar_results, key=lambda x: (
            0 if x['risk'] == 'danger' else (1 if x['risk'] == 'warning' else 2)
        ))
        
        html += '<div class="route-hint-box">'
        html += '💡 以下路线已综合考虑：距离优化、楼层差异、温度风险、烟雾浓度等因素'
        html += '</div>'
        
        html += '<ol class="escape-list-detailed">'
        
        for item in sorted_results:
            room_id = item['room']
            risk = item['risk']
            risk_class = 'danger' if risk == 'danger' else ('warning' if risk == 'warning' else 'normal')
            
            # 获取传感器数据
            temp = analysis_data[str(room_id)]['temperature']
            humidity = analysis_data[str(room_id)]['humidity']
            smoke = analysis_data[str(room_id)]['smoke']
            
            # 风险标签
            if risk == 'danger':
                risk_label = '<span class="risk-badge-danger">🔴 高危</span>'
                priority_text = '<span class="priority-urgent">立即疏散</span>'
            elif risk == 'warning':
                risk_label = '<span class="risk-badge-warning">🟡 警戒</span>'
                priority_text = '<span class="priority-warning">准备撤离</span>'
            else:
                risk_label = '<span class="risk-badge-normal">🟢 安全</span>'
                priority_text = '<span class="priority-normal">常规路线</span>'
            
            html += f'<li class="escape-item-detailed {risk_class}">'
            html += f'<div class="item-header">'
            html += f'<div class="room-info">'
            
            room_str = str(room_id)
            
            if room_str.isdigit():
                text = f"房间 {room_str}"
            elif room_str.startswith("P") and room_str[1:].isdigit():
                p_num = int(room_str[1:])
                if 1 <= p_num <= 3:
                    text = f"楼梯间 {room_str}"
                elif 4 <= p_num <= 6:
                    text = f"出口 {room_str}"
                else:
                    text = room_str
            else:
                text = room_str
            
            html += f'<span class="room-number">{text}</span>'
            html += f'{risk_label}'
            html += f'{priority_text}'
            html += f'</div>'
            html += f'<div class="sensor-info">'
            html += f'<span class="sensor-temp">🌡️ {temp:.1f}°C</span>'
            html += f'<span class="sensor-humidity">💧 {humidity:.0f}%</span>'
            html += f'<span class="sensor-smoke">☁️ {smoke:.2f}ppm</span>'
            html += f'</div>'
            html += f'</div>'
            
            html += f'<div class="route-details">'
            html += f'<div class="main-route-box">'
            html += f'<span class="route-label">🚪 主要路线</span>'
            html += f'<span class="route-path">{item["path"]}</span>'
            html += f'</div>'
            html += f'<div class="backup-route-box">'
            html += f'<span class="route-label">🔄 备用路线</span>'
            html += f'<span class="route-path">{item["backup_path"]}</span>'
            html += f'</div>'
            html += f'</div>'
            html += f'</li>'
        
        html += '</ol>'
        html += '</div>'  # end route-execution
        
        html += '</div>'  # end unified-emergency-system
        
        return html
        
    except Exception as e:
        print(f"[AI融合] 错误: {e}")
        import traceback
        traceback.print_exc()
        # 如果AI调用失败，回退到纯A*算法结果
        return generate_ai_analysis_fallback(analysis_data, astar_results)

def generate_ai_analysis_fallback(analysis_data, astar_results):
    """
    当AI调用失败时的回退方案，只使用A*算法结果
    """
    html = '<div class="ai-analysis-container">'
    html += '<p style="color: #ff9800;">⚠️ AI智能分析暂时不可用，以下为算法计算结果</p>'
    
    # 只显示基本的风险分析和路径
    html += '<h3 class="section-title">🔥 火灾风险分析</h3>'
    danger_list = [item['room'] for item in astar_results if item['risk'] == 'danger']
    if danger_list:
        html += f'<p><span class="risk-badge danger">⚠️ 高危区域</span>: {safe_join(danger_list, ", ", "")}</p>'
    else:
        html += f'<p><span class="risk-badge normal">✅ 无高危区域</span></p>'
    
    html += '<h3 class="section-title">🚪 逃生路线规划</h3>'
    html += '<ol class="escape-list">'
    for item in astar_results:
        html += f'<li class="escape-item {item["risk"]}">'
        html += f'<div class="room-id">房间 {item["room"]}</div>'
        html += f'<div class="route-info">'
        html += f'<div class="main-route">🚪 主要路线：{item["path"]}</div>'
        html += f'<div class="backup-route">🔄 备用路线：{item["backup_path"]}</div>'
        html += f'</div></li>'
    html += '</ol></div>'
    
    return html


def create_app(config_type):  # 封装web应用的创建过程
    # 根据类型取出对应的配置子类
    config_class = config_dict[config_type]
    app = Flask(__name__)
    app.config.from_object(config_class)

    # 注册蓝图对象  如果内容只在文件中使用一次, 最好在使用前才导入, 可以有效避免导入错误
    from models.home import home_blu
    app.register_blueprint(home_blu)
    from models.user import user_blu
    app.register_blueprint(user_blu)
    return app
# 创建APP对象
app = create_app('dev')

# 导入所需的包
from yolov5 import Darknet  # 引入 YOLOv5 的 Darknet 类，用于加载模型和进行目标检测
from camera import LoadStreams, LoadImages  # 导入用于加载视频流和图片的模块
from utils.general import non_max_suppression, scale_coords, check_imshow  # 导入一些实用工具函数
from flask import Response, Flask, render_template, jsonify, request  # 导入Flask框架及其所需的模块
import time  # 用于处理时间相关的操作
import torch  # 用于处理深度学习模型的库
import json  # 用于处理JSON格式的数据
import cv2  # 用于图像处理的OpenCV库
import os  # 操作系统相关操作
import requests  # 用于发送HTTP请求

#视频监控
# 设置检测冷却时间（单位：秒）
cooldown_period = 1  
last_detection_time = 0  # 记录上一次检测到人的时间
person_detected = False  # 初始化是否检测到人的状态

# 设置图片保存的冷却时间（单位：秒）
last_save_time = 0
save_interval = 1  # 设置保存间隔为5秒
save_path = './saved_images'  # 设置图片保存路径

# 读取YOLOv5的配置文件，初始化检测模型
with open('yolov5_config.json', 'r', encoding='utf8') as fp:
    opt = json.load(fp)  # 加载YOLOv5配置文件
    print('[INFO] YOLOv5 Config:', opt)

# 初始化Darknet类，加载模型和配置
opt["source"] = "static\\video\\111.mp4"  # 指定视频文件
darknet = Darknet(opt)

if darknet.webcam:
    dataset = LoadStreams(darknet.source, img_size=opt["imgsz"], stride=darknet.stride)
else:
    dataset = LoadImages(opt["source"], img_size=opt["imgsz"], stride=darknet.stride)  # 直接使用 opt["source"]


@app.route("/")
@app.route("/index")
def index():
    try:
        # 获取最新的环境数据
        latest_data = get_latest_single()
        if latest_data:
            temperature, humidity, smoke_concentration, _ = latest_data
        else:
            # 如果没有数据，使用默认值
            temperature = 20.0
            humidity = 25.0
            smoke_concentration = 45.0
        
        # 确保数据是浮点数类型
        temperature = float(temperature) if temperature is not None else 20.0
        humidity = float(humidity) if humidity is not None else 25.0
        smoke_concentration = float(smoke_concentration) if smoke_concentration is not None else 45.0
        
        # 返回网页模板，并传递数据
        return render_template("index.html", 
                             temperature=temperature,
                             humidity=humidity,
                             smoke_concentration=smoke_concentration,
                             person_detected=person_detected)
    except Exception as e:
        print(f"渲染主页时出错: {e}")
        # 发生错误时使用默认值
        return render_template("index.html", 
                             temperature=20.0,
                             humidity=25.0,
                             smoke_concentration=45.0,
                             person_detected=False)

# 生成器函数，用于处理视频流中的图像检测
def detect_gen(dataset, feed_type):
    global person_detected, last_detection_time, last_save_time  # 引入last_save_time
    view_img = check_imshow()  # 检查是否可以显示图像
    t0 = time.time()  # 记录开始时间
    
    # 遍历数据集中的每一帧图像
    for path, img, img0s, vid_cap in dataset:
        current_time = time.time()  # 记录当前时间
        
        # 如果冷却期已结束，重置检测状态
        if current_time - last_detection_time >= cooldown_period:
            person_detected = False

        img = darknet.preprocess(img)  # 预处理图像，调整为模型输入格式
        t1 = time.time()  # 记录处理时间
        pred = darknet.model(img, augment=darknet.opt["augment"])[0]  # 进行预测，得到检测结果
        pred = non_max_suppression(pred, darknet.opt["conf_thres"], darknet.opt["iou_thres"])  # 进行非极大值抑制，筛选有效检测结果
        t2 = time.time()  # 记录预测完成时间

        # 遍历每一个检测结果
        for i, det in enumerate(pred):
            if darknet.webcam:
                feed_type_curr, p, s, im0, frame = "Camera_%s" % str(i), path[i], '%g: ' % i, img0s[i].copy(), dataset.count  # 处理摄像头的多流情况
            else:
                feed_type_curr, p, s, im0, frame = "Camera", path, '', img0s, getattr(dataset, 'frame', 0)  # 处理单一图像或视频情况

            # 如果检测结果不为空，说明检测到了目标
            if det is not None and len(det):
                det[:, :4] = scale_coords(img.shape[2:], det[:, :4], im0.shape).round()  # 将检测框的坐标映射回原图尺寸

                # 遍历每一个检测框
                for *xyxy, conf, cls_id in det:
                    lbl = darknet.names[int(cls_id)]  # 获取检测目标的类别名称
                    print(lbl)
                    # 如果检测到的是"person"并且冷却期已结束，则更新检测状态
                    if lbl == 'person' and (current_time - last_detection_time >= cooldown_period):
                        person_detected = True
                        last_detection_time = current_time  # 更新最后检测到人的时间
                        print("检测到入侵者！冷却期重新开始...")
                        
                        # 检查是否满足保存图片的间隔
                        if current_time - last_save_time >= save_interval:
                            # 保存检测到的图片
                            timestamp = time.strftime("%Y%m%d_%H%M%S")
                            image_save_path = os.path.join(save_path, f'detected_{timestamp}.jpg')
                            cv2.imwrite(image_save_path, im0)  # 保存当前帧到指定路径
                            last_save_time = current_time  # 更新最后保存图片的时间
                            print(f"检测到的图片已保存到: {image_save_path}")
                        else:
                            print("保存间隔不足，跳过图片保存。")

                    # 如果需要显示图像，绘制检测框
                    if view_img:
                        darknet.plot_one_box(xyxy, im0, color=(255, 0, 0), label=f"{lbl}: {conf:.2f}")

            # 输出检测信息和时间
            print(f'{s}Done. ({t2 - t1:.3f}s)')
            if feed_type_curr == feed_type:
                frame = cv2.imencode('.jpg', im0)[1].tobytes()  # 将图像编码为JPEG格式
                yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')  # 生成视频流的输出

# 定义路由，用于视频流展示
@app.route('/video_feed/<feed_type>')
def video_feed(feed_type):
    # 返回视频流响应
    return Response(detect_gen(dataset=dataset, feed_type=feed_type),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# 更新检测状态的API接口
@app.route('/update_detection', methods=['POST'])
def update_detection():
    global person_detected, last_detection_time
    detection = request.json.get('person_detected', False)  # 从请求中获取是否检测到人的状态

    if detection:
        person_detected = True
        last_detection_time = time.time()  # 更新最后检测时间为当前时间
    else:
        # 如果没有检测到人，更新状态并计算冷却剩余时间
        if person_detected:
            last_detection_time = time.time()

    return jsonify({"status": "ok"})  # 返回成功状态

# 获取当前检测状态的API接口
@app.route('/get_detection_status')
def get_detection_status():
    global person_detected
    current_time = time.time()

    # 计算冷却期剩余秒数
    cooldown_remaining = max(0, cooldown_period - (current_time - last_detection_time))
    
    # 如果冷却期结束且未检测到人，则更新状态为无人
    if cooldown_remaining <= 0 and not person_detected:
        person_detected = False
    elif cooldown_remaining > 0:
        person_detected = True  # 冷却期内保持为有人

    # 返回当前的检测状态和冷却剩余时间
    return jsonify({
        "person_detected": person_detected
    })

@app.route('/ai')
def home():
    try:
        # 连接数据库
        conn = sqlite3.connect('static\\database\\sensor_data.db')
        cursor = conn.cursor()
        
        # 获取房间和传感器数据
        cursor.execute('''
            SELECT r.roomid, r.fid, r.区域名称, r.距离P1, r.距离P2, r.距离P3, r.距离P4, r.距离P5, r.距离P6,
                   w.tamper, w.shidu, w.yanwu
            FROM room r
            LEFT JOIN wsd w ON r.roomid = w.roomid
            WHERE w.tamper IS NOT NULL 
            AND w.shidu IS NOT NULL 
            AND w.yanwu IS NOT NULL
        ''')
        data = cursor.fetchall()
        
        # 构建分析数据
        analysis_data = []
        for row in data:
            room_info = {
                '房间号': row[0],
                '楼层': row[1],
                '区域名称': row[2],
                '距离P1': row[3],
                '距离P2': row[4],
                '距离P3': row[5],
                '距离P4': row[6],
                '距离P5': row[7],
                '距离P6': row[8],
                '温度': float(row[9]),
                '湿度': float(row[10]),
                '烟雾浓度': float(row[11])
            }
            analysis_data.append(room_info)
        
        # 构建AI分析提示 - 优化版，确保格式稳定
        ai_prompt = f"""你是火灾安全分析专家。根据传感器数据，按以下HTML格式输出（严格遵守格式，不要添加markdown符号）：

实时数据：
{json.dumps(analysis_data, ensure_ascii=False, indent=2)}

风险判定标准：
- 高危：温度>45℃ 或 湿度<20% 或 烟雾>2.0ppm
- 中危：温度>38℃ 或 湿度<35% 或 烟雾>1.0ppm

输出格式（必须严格遵守）：

<div class="risk-analysis">
<h3>🔥 火灾风险分析</h3>
<p><span class="danger">高危区域</span>：房间号列表（温度、烟雾数据）</p>
<p><span class="warning">中危区域</span>：房间号列表（温度、烟雾数据）</p>
<p><span class="status-normal">安全区域</span>：房间号列表</p>
</div>

<div class="escape-planning">
<h3>🚪 逃生路线规划</h3>
<ol class="escape-list">
<li>
<div class="room-id">房间XXX</div>
<div class="main-route">主要路线：<span class="escape-route">→路径</span></div>
<div class="backup-route">备用路线：→备用路径</div>
</li>
</ol>
</div>

<div class="emergency-actions">
<h3>⚠️ 紧急措施</h3>
<ul>
<li>措施1</li>
<li>措施2</li>
<li>措施3</li>
</ul>
</div>

要求：
1. 必须输出HTML标签，不要用markdown
2. 路线简洁：如"→P1出口"、"→P7楼梯→P2楼梯→P1出口"
3. 高危房间排在前面
4. 每个房间都要有主要和备用路线
"""
        
        # 获取AI分析结果（已废弃，现在不再使用DeepSeek）
        # ai_result = chat(ai_prompt)
        # 现在使用 generate_ai_analysis 直接生成标准化HTML
        
        # 提取关键指标信息用于显示
        if analysis_data:
            max_temp_data = max(analysis_data, key=lambda x: x['温度'])
            min_humid_data = min(analysis_data, key=lambda x: x['湿度'])
            max_smoke_data = max(analysis_data, key=lambda x: x['烟雾浓度'])
            
            print(f"[数据加载] 找到 {len(analysis_data)} 个房间的数据")
            print(f"[数据加载] 最高温度: {max_temp_data['温度']:.1f}°C (房间{max_temp_data['房间号']})")
            print(f"[数据加载] 最低湿度: {min_humid_data['湿度']:.0f}% (房间{min_humid_data['房间号']})")
            print(f"[数据加载] 最高烟雾: {max_smoke_data['烟雾浓度']:.2f}ppm (房间{max_smoke_data['房间号']})")
            
            # 返回模板
            return render_template('chat.html', 
                                max_temp=f"{max_temp_data['温度']:.1f}",
                                min_humid=f"{min_humid_data['湿度']:.0f}",
                                max_smoke=f"{max_smoke_data['烟雾浓度']:.2f}",
                                max_temp_room=str(max_temp_data['房间号']),
                                min_humid_room=str(min_humid_data['房间号']),
                                max_smoke_room=str(max_smoke_data['房间号']))
        else:
            return render_template('chat.html',
                                max_temp="0.0",
                                min_humid="0",
                                max_smoke="0.00",
                                max_temp_room="--",
                                min_humid_room="--",
                                max_smoke_room="--",
                                ai_result="暂无数据可分析")
                                
    except Exception as e:
        print(f"分析数据错误: {str(e)}")
        return render_template('chat.html',
                            max_temp="0.0",
                            min_humid="0",
                            max_smoke="0.00",
                            max_temp_room="--",
                            min_humid_room="--",
                            max_smoke_room="--",
                            ai_result="系统错误，请稍后重试")

@app.route('/reanalyze', methods=['POST'])
def reanalyze():
    try:
        # 1️⃣ 获取传感器数据
        conn = sqlite3.connect('static\\database\\sensor_data.db')
        cursor = conn.cursor()
        cursor.execute("""
            SELECT roomid, tamper, shidu, yanwu 
            FROM wsd 
            WHERE tamper IS NOT NULL 
              AND shidu IS NOT NULL 
              AND yanwu IS NOT NULL
        """)
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return jsonify({'error': '无法获取传感器数据'})

        # 2️⃣ 组织分析数据
        analysis_data = {}
        max_temp = float('-inf')
        min_humid = float('inf')
        max_smoke = float('-inf')
        max_temp_room = ''
        min_humid_room = ''
        max_smoke_room = ''

        for row in rows:
            room_id, temp, humid, smoke = row
            # 统一转为 float，避免 DB 返回字符串导致比较异常
            try:
                temp = float(temp) if temp is not None else 0.0
                humid = float(humid) if humid is not None else 50.0
                smoke = float(smoke) if smoke is not None else 0.0
            except (TypeError, ValueError):
                temp, humid, smoke = 0.0, 50.0, 0.0
            analysis_data[str(room_id)] = {
                'temperature': temp,
                'humidity': humid,
                'smoke': smoke
            }

            # 指标统计
            if temp > max_temp:
                max_temp = temp
                max_temp_room = room_id
            if humid < min_humid:
                min_humid = humid
                min_humid_room = room_id
            if smoke > max_smoke:
                max_smoke = smoke
                max_smoke_room = room_id

        # ✅ 提前判断是否达到“着火温度阈值”
        # 如果所有房间温度都未超过 45℃，认为当前无实际火情：
        # - 不再进行逃生路线计算和AI深度分析
        # - 只返回基础指标和“无火灾”提示，避免无意义的路径展示
        FIRE_TEMP_THRESHOLD = 45.0
        if max_temp == float('-inf') or max_temp <= FIRE_TEMP_THRESHOLD:
            # 重置上一次的高危计数，避免之后趋势判断异常
            session['previous_danger_count'] = 0

            safe_message = (
                '<div class="ai-analysis-container">'
                '<div class="risk-analysis normal-section">'
                '<h3 class="section-title">🔥 火灾风险分析</h3>'
                '<p><span class="risk-badge normal">✅ 当前所有房间温度均低于着火阈值（45℃），'
                '系统未检测到实际火情，暂不生成逃生路线。</span></p>'
                '</div>'
                '</div>'
            )

            return jsonify({
                'indicators': {
                    'max_temp': f"{max_temp:.1f}",
                    'min_humid': f"{min_humid:.1f}",
                    'max_smoke': f"{max_smoke:.1f}",
                    'max_temp_room': str(max_temp_room),
                    'min_humid_room': str(min_humid_room),
                    'max_smoke_room': str(max_smoke_room)
                },
                'ai_result': safe_message,
                'escape_routes': [],
                'path_details': {},
                'voice_script': [],
                # 正常监测场景下使用最长刷新间隔，减少资源消耗
                'refresh_interval': 30,
                'sprinkler_zones': [],
                'fire_status': {
                    'danger_count': 0,
                    'warning_count': 0,
                    'normal_count': len(analysis_data),
                    'trend': '稳定',
                    'severity_level': '正常'
                }
            })

        # 3️⃣ 风险评估 + 调用优化的A*路径规划算法（仅在温度超过阈值时才执行）
        room_risks = []
        all_path_details = {}  # 保存所有房间的详细路径信息
        
        for room_id, data in analysis_data.items():
            t, h, s = data['temperature'], data['humidity'], data['smoke']

            # 风险判定
            if t > 60 or h < 20 or s > 100.0:
                risk_level = 'danger'
            elif t > 45 or h < 35 or s > 50.0:
                risk_level = 'warning'
            else:
                risk_level = 'normal'

            # 🧭 调用优化的A*路径算法（返回主路径、备用路径和详情）
            main_route, backup_route, path_details = calculate_escape_route(
                room_id, risk_level, analysis_data
            )
            
            # 保存路径详情
            all_path_details[room_id] = path_details

            room_risks.append({
                'room': room_id,
                'risk': risk_level,
                'path': main_route,
                'backup_path': backup_route,
                'main_cost': path_details['main']['cost'],
                'backup_cost': path_details['backup']['cost']
            })

        # 4️⃣ 分类房间（用于语音播报和刷新间隔计算）
        danger_rooms = []
        warning_rooms = []
        normal_rooms = []
        
        for item in room_risks:
            room_id = item['room']
            risk = item['risk']
            room_info = {
                'id': room_id,
                'temp': analysis_data[str(room_id)]['temperature'],
                'humidity': analysis_data[str(room_id)]['humidity'],
                'smoke': analysis_data[str(room_id)]['smoke'],
                'main_path': item['path'],
                'backup_path': item['backup_path']
            }
            
            if risk == 'danger':
                danger_rooms.append(room_info)
            elif risk == 'warning':
                warning_rooms.append(room_info)
            else:
                normal_rooms.append(room_info)
        
        # 5️⃣ 生成AI分析结果 - 使用 AI + 算法融合模式
        print("[系统] 启动 DeepSeek AI + A*算法双重保障模式")
        ai_result = ai_assisted_analysis(analysis_data, room_risks)

        # 6️⃣ 生成语音播报脚本
        voice_script = generate_voice_script(room_risks, danger_rooms, warning_rooms)
        
        # 🔊 自动发送语音到串口（COM4，可在代码中修改）
        # 暂时禁用，等连接STM32后再启用
        # if voice_script:  # 仅在有危险时发送
        #     try:
        #         send_voice_to_serial(voice_script, port='COM4', baudrate=115200)
        #     except Exception as e:
        #         print(f"[语音串口] 自动发送失败（可忽略）: {e}")
        #         # 串口发送失败不影响主流程
        
        # 7️⃣ 计算智能刷新间隔
        # 从session获取上次的高危区域数量（用于检测蔓延趋势）
        previous_danger_count = session.get('previous_danger_count', 0)
        refresh_interval = calculate_refresh_interval(danger_rooms, warning_rooms, previous_danger_count)
        session['previous_danger_count'] = len(danger_rooms)
        
        # 8️⃣ 检测洒水装置启动区域
        sprinkler_zones = detect_sprinkler_activation(analysis_data)
        
        # 9️⃣ 检测火势变化趋势
        fire_trend = "稳定"
        if len(danger_rooms) > previous_danger_count:
            fire_trend = "蔓延"
        elif len(danger_rooms) < previous_danger_count:
            fire_trend = "减弱"

        # 🔟 返回增强的JSON响应
        return jsonify({
            'indicators': {
                'max_temp': f"{max_temp:.1f}",
                'min_humid': f"{min_humid:.1f}",
                'max_smoke': f"{max_smoke:.1f}",
                'max_temp_room': str(max_temp_room),
                'min_humid_room': str(min_humid_room),
                'max_smoke_room': str(max_smoke_room)
            },
            'ai_result': ai_result,
            'escape_routes': room_risks,
            'path_details': all_path_details,
            # 新增功能
            'voice_script': voice_script,  # 语音播报脚本
            'refresh_interval': refresh_interval,  # 智能刷新间隔（秒）
            'sprinkler_zones': sprinkler_zones,  # 需要启动洒水的区域
            'fire_status': {
                'danger_count': len(danger_rooms),
                'warning_count': len(warning_rooms),
                'normal_count': len(normal_rooms),
                'trend': fire_trend,  # 火势趋势：蔓延/稳定/减弱
                'severity_level': '极危' if len(danger_rooms) > 5 else ('严重' if len(danger_rooms) > 2 else ('警戒' if len(danger_rooms) > 0 else '正常'))
            }
        })

    except Exception as e:
        print(f"[ERROR] reanalyze 错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)})


def calculate_escape_route(room_id, risk_level, analysis_data):
    """
    使用 room 表的距离数据计算最优逃生路径
    - 一楼：直接选最近出口（P4/P5/P6）
    - 二楼：先选最近楼梯间（P1/P2/P3），再从该楼梯间选最近出口（P4/P5/P6）
    - 若楼梯间/出口着火（高危）则自动避开，选择次优可行路径
    """
    def parse_distance(value):
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        v = str(value).strip()
        if v == '/' or v == '':
            return None
        try:
            return float(v)
        except ValueError:
            return None

    def default_result():
        return "→P1出口", "→P1出口", {
            'main': {'route': '→P1出口', 'cost': 0, 'nodes': []},
            'backup': {'route': '→P1出口', 'cost': 0, 'nodes': []}
        }

    def get_room_row(rid):
        conn = sqlite3.connect('static\\database\\sensor_data.db')
        cur = conn.cursor()
        cur.execute("""
            SELECT roomid, fid, "距离P1", "距离P2", "距离P3", "距离P4", "距离P5", "距离P6"
            FROM room
            WHERE roomid = ?
        """, (str(rid),))
        row = cur.fetchone()
        conn.close()
        return row

    def distances_from_row(row):
        if not row:
            return {}
        return {
            'P1': parse_distance(row[2]),
            'P2': parse_distance(row[3]),
            'P3': parse_distance(row[4]),
            'P4': parse_distance(row[5]),
            'P5': parse_distance(row[6]),
            'P6': parse_distance(row[7]),
        }

    def rank_candidates(dist_map, candidates, excluded=None):
        excluded = excluded or set()
        valid = [
            (p, dist_map.get(p))
            for p in candidates
            if dist_map.get(p) is not None and p not in excluded
        ]
        valid.sort(key=lambda x: x[1])
        return valid

    def pick_best(dist_map, candidates, excluded=None):
        ranked = rank_candidates(dist_map, candidates, excluded)
        main = ranked[0] if ranked else None
        backup = ranked[1] if len(ranked) > 1 else None
        return main, backup

    def format_path(nodes):
        labels = []
        for n in nodes:
            if n in ['P1', 'P2', 'P3']:
                labels.append(f"楼梯间{n}")
            elif n in ['P4', 'P5', 'P6']:
                labels.append(f"出口{n}")
            else:
                labels.append(str(n))
        return "→" + "→".join(labels) if labels else "→P1出口"

    def build_result(main_nodes, main_cost, backup_nodes, backup_cost):
        main_route = format_path(main_nodes)
        backup_route = format_path(backup_nodes)
        return main_route, backup_route, {
            'main': {'route': main_route, 'cost': round(main_cost, 2), 'nodes': main_nodes},
            'backup': {'route': backup_route, 'cost': round(backup_cost, 2), 'nodes': backup_nodes}
        }

    def build_floor2_candidate(stair_pair, excluded_nodes=None):
        if not stair_pair:
            return None
        excluded_nodes = excluded_nodes or set()
        stair_id, stair_cost = stair_pair
        if stair_id in excluded_nodes:
            return None
        stair_row = get_room_row(stair_id)
        stair_dist_map = distances_from_row(stair_row)
        exit_main, exit_backup = pick_best(stair_dist_map, ['P4', 'P5', 'P6'], excluded_nodes)
        if not exit_main:
            return None
        exit_id, exit_cost = exit_main
        return {
            'nodes': [stair_id, exit_id],
            'cost': float(stair_cost) + float(exit_cost),
            'second_exit': exit_backup
        }

    row = get_room_row(room_id)
    if not row:
        return default_result()

    fid = row[1]
    dist_map = distances_from_row(row)

    def to_float(v, default):
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    def is_node_on_fire(node_id):
        # 节点高危即判定为“不可优先通行”
        d = analysis_data.get(str(node_id), {})
        if not isinstance(d, dict):
            return False
        t = to_float(d.get('temperature', 0), 0.0)
        h = to_float(d.get('humidity', 100), 100.0)
        s = to_float(d.get('smoke', 0), 0.0)
        return t > 60 or h < 20 or s > 100.0

    blocked_nodes = {n for n in ['P1', 'P2', 'P3', 'P4', 'P5', 'P6'] if is_node_on_fire(n)}

    try:
        floor_no = int(fid)
    except (TypeError, ValueError):
        floor_no = 1

    # 一楼：直接选出口
    if floor_no == 1:
        # 优先避开着火出口；若全部不可用则再退化为“就近”
        main, backup = pick_best(dist_map, ['P4', 'P5', 'P6'], blocked_nodes)
        if not main:
            main, backup = pick_best(dist_map, ['P4', 'P5', 'P6'])
        if not main:
            return default_result()
        main_path = [main[0]]
        backup_path = [backup[0]] if backup else main_path
        main_cost = float(main[1])
        backup_cost = float(backup[1]) if backup else main_cost
        return build_result(main_path, main_cost, backup_path, backup_cost)

    # 二楼：先楼梯间，再出口
    stair_candidates = rank_candidates(dist_map, ['P1', 'P2', 'P3'], blocked_nodes)
    if not stair_candidates:
        # 全部楼梯高危时，退化为距离最短
        stair_candidates = rank_candidates(dist_map, ['P1', 'P2', 'P3'])
    if not stair_candidates:
        return default_result()

    main_plan = None
    main_stair_id = None
    for stair_pair in stair_candidates:
        main_plan = build_floor2_candidate(stair_pair, blocked_nodes)
        if main_plan:
            main_stair_id = stair_pair[0]
            break

    if not main_plan:
        # 所有楼梯对应的出口都高危时，退化为距离最短
        for stair_pair in stair_candidates:
            main_plan = build_floor2_candidate(stair_pair, set())
            if main_plan:
                main_stair_id = stair_pair[0]
                break

    if not main_plan:
        return default_result()

    backup_plan = None
    for stair_pair in stair_candidates:
        if stair_pair[0] == main_stair_id:
            continue
        backup_plan = build_floor2_candidate(stair_pair, blocked_nodes)
        if backup_plan:
            break

    if not backup_plan and main_plan['second_exit'] is not None:
        backup_exit_id, backup_exit_cost = main_plan['second_exit']
        main_stair_dist = next((d for s, d in stair_candidates if s == main_stair_id), None)
        backup_plan = {
            'nodes': [main_stair_id, backup_exit_id],
            'cost': float(main_stair_dist) + float(backup_exit_cost) if main_stair_dist is not None else float(main_plan['cost'])
        }

    if not backup_plan:
        backup_plan = {'nodes': main_plan['nodes'], 'cost': main_plan['cost']}

    return build_result(
        main_plan['nodes'],
        main_plan['cost'],
        backup_plan['nodes'],
        backup_plan['cost']
    )

def generate_voice_script(room_risks, danger_rooms, warning_rooms, danger_list=None):
    """
    生成适合语音播报的脚本（优化版）
    - 仅在有危险时播报
    - 高危区域详细播报路线（限制5-8个）
    - 中危区域仅概述
    - 正常区域不播报
    """
    voice_script = []
    
    # 仅在有危险时播报
    if not danger_rooms and not warning_rooms:
        return []  # 正常情况不播报
    
    # 紧急警报
    if danger_rooms:
        voice_script.append("【紧急警报】检测到火灾！请立即有序撤离！")
        
        # 高危区域概述（最多列举5个）
        danger_list = [str(r['id']) for r in danger_rooms[:5]]
        if len(danger_rooms) > 5:
            voice_script.append(f"高危区域：{safe_join(danger_list, ', ', '')} 等{len(danger_rooms)}个区域。")
    else:
            voice_script.append(f"高危区域：{safe_join(danger_list, ', ', '')}。")
    
    # 高危区域逃生指令（限制数量，避免播报时间过长）
    max_voice_rooms = 5 if len(danger_rooms) > 10 else 8
    for room in danger_rooms[:max_voice_rooms]:
        room_id = room['id']
        main_path = room['main_path']
        # 简化路径描述，去掉箭头符号
        simple_path = main_path.replace('→', '，经过 ').strip('，经过 ')
        voice_script.append(f"{room_id}人员注意：请立即前往{simple_path}撤离。")
    
    # 如果高危区域太多，添加提示
    if len(danger_rooms) > max_voice_rooms:
        voice_script.append(f"其他{len(danger_rooms) - max_voice_rooms}个高危区域请查看显示屏，按指示撤离。")
    
    # 中危区域警告（仅概述，不详细播报路线）
    if warning_rooms:
        warning_list = [str(r['id']) for r in warning_rooms[:5]]
        if len(warning_rooms) > 5:
            voice_script.append(f"警告区域：{safe_join(warning_list, ', ', '')} 等区域。请保持警惕，准备撤离。")
        else:
            voice_script.append(f"警告区域：{safe_join(warning_list, ', ', '')}。请保持警惕，准备撤离。")
    
    # 通用安全指令
    voice_script.append("所有人员请保持冷静，不要拥挤，低姿态前行，用湿毛巾捂住口鼻。")
    voice_script.append("严禁使用电梯，请使用楼梯撤离。")
    
    return voice_script



def calculate_refresh_interval(danger_rooms, warning_rooms, previous_danger_count=0):
    """
    根据火灾态势动态计算刷新间隔
    火势严重或快速蔓延时缩短间隔，稳定或减弱时延长间隔
    """
    danger_count = len(danger_rooms)
    warning_count = len(warning_rooms)
    
    # 基础间隔（秒）
    if danger_count == 0 and warning_count == 0:
        # 无危险，正常监测
        return 30
    elif danger_count == 0 and warning_count <= 3:
        # 仅有少量中危，稍频繁监测
        return 20
    elif danger_count <= 2:
        # 少量高危，频繁监测
        return 10
    elif danger_count <= 5:
        # 中等高危，非常频繁
        return 5
    else:
        # 大量高危，极高频率
        return 3
    
    # 考虑蔓延趋势
    if danger_count > previous_danger_count:
        # 火势蔓延，缩短间隔
        return max(3, calculate_refresh_interval(danger_rooms, warning_rooms) - 2)
    
    return calculate_refresh_interval(danger_rooms, warning_rooms)

def detect_sprinkler_activation(analysis_data):
    """
    检测需要启动洒水装置的区域
    当温度>50°C或烟雾>2.0时启动
    """
    sprinkler_zones = []
    
    for room_id, data in analysis_data.items():
        temp = data['temperature']
        smoke = data['smoke']
        
        if temp > 50 or smoke > 2.0:
            sprinkler_zones.append({
                'room': room_id,
                'temp': temp,
                'smoke': smoke,
                'reason': f"温度{temp:.1f}°C" if temp > 50 else f"烟雾{smoke:.1f}ppm"
            })
    
    return sprinkler_zones

def generate_ai_analysis(analysis_data, room_risks):
    """
    生成统一格式的火灾风险分析和逃生建议HTML
    增强版：支持语音播报、动态刷新、洒水系统联动
    """
    try:
        # 1. 分类房间
        danger_rooms = []
        warning_rooms = []
        normal_rooms = []
        
        for item in room_risks:
            room_id = item['room']
            risk = item['risk']
            temp = analysis_data[str(room_id)]['temperature']
            humidity = analysis_data[str(room_id)]['humidity']
            smoke = analysis_data[str(room_id)]['smoke']
            
            room_info = {
                'id': room_id,
                'temp': temp,
                'humidity': humidity,
                'smoke': smoke,
                'main_path': item['path'],
                'backup_path': item['backup_path'],
                'main_cost': item.get('main_cost', 0),
                'backup_cost': item.get('backup_cost', 0)
            }
            
            if risk == 'danger':
                danger_rooms.append(room_info)
            elif risk == 'warning':
                warning_rooms.append(room_info)
            else:
                normal_rooms.append(room_info)
        
        # 2. 生成统一格式的HTML
        html = '<div class="ai-analysis-container">'
        
        # 🔥 火灾风险分析部分
        html += '<div class="risk-analysis">'
        html += '<h3 class="section-title">🔥 火灾风险分析</h3>'
        
        # 高危区域
        if danger_rooms:
            html += '<div class="risk-section danger-section">'
            html += '<p><span class="risk-badge danger">⚠️ 高危区域</span></p>'
            html += '<ul class="room-list">'
            for room in danger_rooms:
                html += f'<li><strong>{room["id"]}</strong>：'
                html += f'温度<span class="highlight-danger">{room["temp"]:.1f}°C</span>，'
                html += f'湿度{room["humidity"]:.1f}%，'
                html += f'烟雾<span class="highlight-danger">{room["smoke"]:.1f}ppm</span>'
                html += '</li>'
            html += '</ul>'
            html += '</div>'
        else:
            html += '<p><span class="risk-badge normal">无高危区域</span></p>'
        
        # 中危区域
        if warning_rooms:
            html += '<div class="risk-section warning-section">'
            html += '<p><span class="risk-badge warning">⚡ 中危区域</span></p>'
            html += '<ul class="room-list">'
            for room in warning_rooms:
                html += f'<li><strong>{room["id"]}</strong>：'
                html += f'温度<span class="highlight-warning">{room["temp"]:.1f}°C</span>，'
                html += f'湿度{room["humidity"]:.1f}%，'
                html += f'烟雾<span class="highlight-warning">{room["smoke"]:.1f}ppm</span>'
                html += '</li>'
            html += '</ul>'
            html += '</div>'
        else:
            html += '<p><span class="risk-badge normal">无中危区域</span></p>'
        
        # 正常区域（优化显示）
        if normal_rooms:
            # 防御性处理，避免 normal_rooms 被意外覆盖为非列表
            if not isinstance(normal_rooms, list):
                normal_rooms = []
            normal_ids = [str(r['id']) for r in normal_rooms]
            html += '<div class="risk-section normal-section">'
            html += '<p><span class="risk-badge normal">✅ 安全区域</span>：'
            
            # 如果有危险区域，只显示数量统计
            if danger_rooms or warning_rooms:
                html += f'{len(normal_ids)}个区域安全，可使用常规逃生路线'
            else:
                # 无危险时，显示详细列表
                html += safe_join(normal_ids[:15], ', ', '')
                if len(normal_ids) > 15:
                    html += f' 等{len(normal_ids)}个区域'
            html += '</p>'
            html += '</div>'
        
        html += '</div>'  # end risk-analysis
        
        # 🚪 逃生路线规划部分
        html += '<div class="escape-planning">'
        html += '<h3 class="section-title">🚪 逃生路线规划</h3>'
        
        # 显示所有房间的逃生路线：高危 -> 中危 -> 正常
        priority_rooms = danger_rooms + warning_rooms + normal_rooms
        
        if danger_rooms or warning_rooms:
            html += '<p class="route-hint">⚠️ 危险区域疏散路线（优先执行）：</p>'
        else:
            html += '<p class="route-hint">💡 所有区域常规逃生路线：</p>'
        
        html += '<ol class="escape-list">'
        for room in priority_rooms:
            risk_class = 'danger' if room in danger_rooms else ('warning' if room in warning_rooms else 'normal')
            
            html += f'<li class="escape-item {risk_class}">'
            html += f'<div class="room-id">房间 {room["id"]}</div>'
            html += f'<div class="route-info">'
            html += f'<div class="main-route">'
            html += f'<span class="route-icon">🚪</span>'
            html += f'<span class="route-label">主要路线：</span>'
            html += f'<span class="escape-route">{room["main_path"]}</span>'
            html += f'</div>'
            html += f'<div class="backup-route">'
            html += f'<span class="route-icon">🔄</span>'
            html += f'<span class="route-label">备用路线：</span>'
            html += f'<span class="escape-route">{room["backup_path"]}</span>'
            html += f'</div>'
            html += f'</div>'
            html += f'</li>'
        
        html += '</ol>'
        html += '</div>'  # end escape-planning
        
        # ⚠️ 紧急措施部分
        html += '<div class="emergency-actions">'
        html += '<h3 class="section-title">⚠️ 紧急疏散措施</h3>'
        html += '<ul class="action-list">'
        
        if danger_rooms:
            html += '<li><strong>立即疏散高危区域</strong>：优先撤离'
            for room in danger_rooms[:3]:
                html += f' {room["id"]}'
            if len(danger_rooms) > 3:
                html += f' 等{len(danger_rooms)}个区域'
            html += '，人员需立即按主要路线撤离。</li>'
            html += '<li><strong>烟雾防护</strong>：使用湿毛巾捂住口鼻，采用低姿态前行，避免吸入有毒烟雾。</li>'
        else:
            html += '<li><strong>保持警惕</strong>：当前所有区域安全，但需持续监测传感器数据。</li>'
        
        html += '<li><strong>路线切换</strong>：若主要路线受阻（高温/浓烟/火焰），立即切换至备用路线。</li>'
        html += '<li><strong>禁用电梯</strong>：火灾时严禁使用电梯，仅使用楼梯疏散。</li>'
        
        if danger_rooms or warning_rooms:
            html += '<li><strong>动态调整</strong>：根据实时传感器数据调整逃生路线，避开新出现的危险区域。</li>'
        
        html += '</ul>'
        html += '</div>'  # end emergency-actions
        
        html += '</div>'  # end ai-analysis-container
        
        return html

    except Exception as e:
        print(f"[AI分析错误] {e}")
        import traceback
        traceback.print_exc()
        return '<div class="error-message">❌ 分析模块出现异常，请稍后重试。</div>'

def is_path_safe(room_id, exit_point, analysis_data):
    """检查路径是否安全"""
    return True  # 简化版本总是返回True

@app.route('/sensor')
def sensor():
    return render_template('sensor.html')

@app.route('/get_latest_data')
def get_data():
    data = get_latest_data()
    # 返回JSON格式的数据
    return jsonify(data)

@app.route('/api/weather')
def get_weather():
    try:
        url = 'http://t.weather.itboy.net/api/weather/city/101270101'

        proxies = {"http": None, "https": None}
        response = requests.get(
            url,
            proxies=proxies,
            timeout=10  # 设置10秒超时，防止无限等待
        )
        
        # 检查HTTP状态码（比如404/500等也会抛出异常）
        response.raise_for_status()
        
        # 返回JSON数据
        return response.json()
    
    # 捕获代理连接错误（最核心的错误）
    except requests.exceptions.ProxyError:
        error_msg = "代理连接失败：请检查代理服务是否启动，或禁用代理后重试"
        return {'error': error_msg}, 500
    
    # 捕获HTTP请求错误（比如API返回4xx/5xx）
    except requests.exceptions.HTTPError as e:
        return {'error': f"API请求失败，状态码：{e.response.status_code}"}, 500
    
    # 捕获超时错误
    except requests.exceptions.Timeout:
        return {'error': "请求超时：天气API响应过慢"}, 500
    
    # 捕获其他所有异常
    except Exception as e:
        return {'error': f"未知错误：{str(e)}"}, 500

@app.route('/get_wsd_data')
def get_wsd_data():
    try:
        conn = sqlite3.connect('static\\database\\sensor_data.db')
        cursor = conn.cursor()
        
        # 获取所有房间的温度、湿度、烟雾数据和房间ID
        cursor.execute('''
            SELECT tamper, shidu, yanwu, roomid
            FROM wsd
            WHERE tamper IS NOT NULL 
            AND shidu IS NOT NULL 
            AND yanwu IS NOT NULL
            ORDER BY roomid ASC
        ''')
        data = cursor.fetchall()
        conn.close()
        
        # 如果没有数据，返回默认格式的空数据
        if not data:
            return jsonify({
                'temperatures': [],
                'humidities': [],
                'smoke_levels': [],
                'room_ids': []
            })
        
        # 将数据转换为前端需要的格式
        temperatures = [row[0] for row in data]
        humidities = [row[1] for row in data]
        smoke_levels = [row[2] for row in data]
        room_ids = [str(row[3]) for row in data]
        
        return jsonify({
            'temperatures': temperatures,
            'humidities': humidities,
            'smoke_levels': smoke_levels,
            'room_ids': room_ids
        })
    except Exception as e:
        print("获取wsd数据错误:", str(e))
        return jsonify({
            'temperatures': [],
            'humidities': [],
            'smoke_levels': [],
            'room_ids': []
        })

# 启动串口读取线程

if __name__ == '__main__':
    read_thread = threading.Thread(target=start_serial_service)
    read_thread.start()
    app.run(threaded=True, host="0.0.0.0")
