from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import mysql.connector
from datetime import datetime, timedelta
import urllib.request
import json

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': 'root',
    'database': 'todo_app',
    'charset': 'utf8mb4'
}

DEEPSEEK_API_KEY = 'sk-569625616e934134a627ea8bd50b713f'
DEEPSEEK_API_URL = 'https://api.deepseek.com/chat/completions'

def get_conn():
    return mysql.connector.connect(**DB_CONFIG)

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/todos', methods=['GET'])
def get_todos():
    conn = get_conn()
    cursor = conn.cursor(dictionary=True)
    cursor.execute('SELECT id, text, completed, week_day, completed_at, hidden, status, started_at, priority FROM todos ORDER BY priority ASC, created_at ASC')
    todos = cursor.fetchall()

    cursor.execute('SELECT id, todo_id, content, created_at FROM progress_logs ORDER BY created_at ASC')
    logs = cursor.fetchall()
    logs_by_todo = {}
    for log in logs:
        tid = log['todo_id']
        if tid not in logs_by_todo:
            logs_by_todo[tid] = []
        log['created_at'] = log['created_at'].strftime('%Y-%m-%d %H:%M:%S')
        logs_by_todo[tid].append(log)

    for t in todos:
        t['completed'] = bool(t['completed'])
        t['hidden'] = bool(t['hidden'])
        if t['completed_at']:
            t['completed_at'] = t['completed_at'].strftime('%Y-%m-%d %H:%M:%S')
        if t['started_at']:
            t['started_at'] = t['started_at'].strftime('%Y-%m-%d %H:%M:%S')
        t['progress_logs'] = logs_by_todo.get(t['id'], [])
    conn.close()
    return jsonify(todos)

@app.route('/todos', methods=['POST'])
def add_todo():
    data = request.get_json()
    text = data.get('text', '').strip()
    if not text:
        return jsonify({'error': '任务内容不能为空'}), 400
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO todos (text, status) VALUES (%s, %s)', (text, 'pending'))
    conn.commit()
    todo_id = cursor.lastrowid
    conn.close()
    return jsonify({'id': todo_id, 'text': text, 'completed': False, 'week_day': None,
                    'completed_at': None, 'hidden': False, 'status': 'pending',
                    'started_at': None, 'progress_logs': [], 'priority': 1}), 201

@app.route('/todos/<int:todo_id>', methods=['PUT'])
def update_todo(todo_id):
    data = request.get_json()
    conn = get_conn()
    cursor = conn.cursor()

    fields = []
    values = []

    if 'completed' in data:
        fields.append('completed = %s')
        values.append(int(data['completed']))
        if data['completed']:
            fields.append('completed_at = NOW()')
        else:
            fields.append('completed_at = NULL')

    if 'week_day' in data:
        fields.append('week_day = %s')
        values.append(data['week_day'])

    if 'hidden' in data:
        fields.append('hidden = %s')
        values.append(int(data['hidden']))

    if 'text' in data:
        text = data['text'].strip()
        if text:
            fields.append('text = %s')
            values.append(text)

    if 'status' in data:
        fields.append('status = %s')
        values.append(data['status'])
        if data['status'] == 'active':
            fields.append('started_at = COALESCE(started_at, NOW())')

    if 'priority' in data:
        fields.append('priority = %s')
        values.append(int(data['priority']))

    if fields:
        values.append(todo_id)
        cursor.execute('UPDATE todos SET ' + ', '.join(fields) + ' WHERE id = %s', values)
        conn.commit()

    conn.close()
    return jsonify({'success': True})

@app.route('/todos/<int:todo_id>/progress', methods=['POST'])
def add_progress(todo_id):
    data = request.get_json()
    content = data.get('content', '').strip()
    if not content:
        return jsonify({'error': '内容不能为空'}), 400
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO progress_logs (todo_id, content) VALUES (%s, %s)', (todo_id, content))
    conn.commit()
    log_id = cursor.lastrowid
    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    conn.close()
    return jsonify({'id': log_id, 'content': content, 'created_at': now_str}), 201

@app.route('/todos/<int:todo_id>', methods=['DELETE'])
def delete_todo(todo_id):
    conn = get_conn()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM todos WHERE id = %s', (todo_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/todos/reorder', methods=['POST'])
def reorder_todos():
    data = request.get_json()
    conn = get_conn()
    cursor = conn.cursor()
    for item in data:
        cursor.execute('UPDATE todos SET priority = %s WHERE id = %s', (item['priority'], item['id']))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

@app.route('/weekly-report', methods=['GET'])
def weekly_report():
    today = datetime.now().date()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    conn = get_conn()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT id, text, week_day, started_at FROM todos WHERE status='active' AND completed=0")
    active_todos = cursor.fetchall()

    cursor.execute(
        "SELECT id, text, week_day, started_at, completed_at FROM todos WHERE completed=1 AND DATE(completed_at) BETWEEN %s AND %s",
        (week_start, week_end)
    )
    completed_todos = cursor.fetchall()

    all_ids = [t['id'] for t in active_todos + completed_todos]
    logs_by_todo = {}
    if all_ids:
        fmt = ','.join(['%s'] * len(all_ids))
        cursor.execute(
            "SELECT todo_id, content, created_at FROM progress_logs WHERE todo_id IN (" + fmt + ") ORDER BY created_at DESC",
            all_ids
        )
        for log in cursor.fetchall():
            tid = log['todo_id']
            if tid not in logs_by_todo:
                logs_by_todo[tid] = []
            logs_by_todo[tid].append({
                'content': log['content'],
                'created_at': log['created_at'].strftime('%Y-%m-%d %H:%M:%S')
            })

    conn.close()

    WEEK_DAYS = ['', '周一', '周二', '周三', '周四', '周五', '周六', '周日']

    for t in active_todos:
        t['progress_logs'] = logs_by_todo.get(t['id'], [])
        t['week_day_label'] = WEEK_DAYS[t['week_day']] if t['week_day'] else '未分配'
        if t['started_at']:
            t['started_at'] = t['started_at'].strftime('%Y-%m-%d %H:%M:%S')

    for t in completed_todos:
        t['progress_logs'] = logs_by_todo.get(t['id'], [])
        t['week_day_label'] = WEEK_DAYS[t['week_day']] if t['week_day'] else '未分配'
        if t['started_at']:
            t['started_at'] = t['started_at'].strftime('%Y-%m-%d %H:%M:%S')
        if t['completed_at']:
            t['completed_at'] = t['completed_at'].strftime('%Y-%m-%d %H:%M:%S')

    return jsonify({
        'week_start': str(week_start),
        'week_end': str(week_end),
        'active': active_todos,
        'completed': completed_todos
    })

@app.route('/weekly-summary', methods=['POST'])
def weekly_summary():
    data = request.get_json()
    report_text = data.get('report_text', '')
    if not report_text:
        return jsonify({'error': '报告内容为空'}), 400

    prompt = f"""以下是本周的工作任务情况，请帮我生成一份专业的周工作总结报告。

要求：
1. 语言简洁专业，使用中文
2. 分"已完成工作"和"进行中工作"两个部分
3. 对每项工作的完成情况做简要概括
4. 最后给出本周工作总体评价和下周建议

工作数据如下：
{report_text}"""

    payload = json.dumps({
        'model': 'deepseek-chat',
        'messages': [{'role': 'user', 'content': prompt}],
        'temperature': 0.7,
        'max_tokens': 2000
    }).encode('utf-8')

    req = urllib.request.Request(
        DEEPSEEK_API_URL,
        data=payload,
        headers={
            'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + DEEPSEEK_API_KEY
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            summary = result['choices'][0]['message']['content']
            return jsonify({'summary': summary})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(port=5000, debug=True)
