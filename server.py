from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room, leave_room
from datetime import datetime
import json
import os
import socket as sock

app = Flask(__name__)
app.config['SECRET_KEY'] = 'messenger-secret-key-123'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

users = {}
messages = {}
calls = {}
registered_users = {}
users_file = 'users.json'

def load_users():
    global registered_users
    if os.path.exists(users_file):
        with open(users_file, 'r', encoding='utf-8') as f:
            registered_users = json.load(f)
    else:
        registered_users = {}

def save_users():
    with open(users_file, 'w', encoding='utf-8') as f:
        json.dump(registered_users, f, ensure_ascii=False)

load_users()

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def handle_connect():
    print(f"Пользователь подключен: {request.sid}")
    emit('connection_response', {'data': 'Подключено'})

@socketio.on('register')
def handle_register(data):
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    
    if not username or not password:
        emit('register_response', {'success': False, 'message': 'Заполните все поля'})
        return
    
    if username in registered_users:
        emit('register_response', {'success': False, 'message': 'Пользователь уже существует'})
        return
    
    registered_users[username] = {'password': password, 'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
    save_users()
    emit('register_response', {'success': True, 'message': 'Регистрация успешна!'})
    print(f"Новый пользователь зарегистрирован: {username}")

@socketio.on('login')
def handle_login(data):
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    
    if username not in registered_users:
        emit('login_response', {'success': False, 'message': 'Пользователь не найден'})
        return
    
    if registered_users[username]['password'] != password:
        emit('login_response', {'success': False, 'message': 'Неверный пароль'})
        return
    
    users[request.sid] = {'username': username, 'room': None, 'sid': request.sid}
    emit('login_response', {'success': True, 'message': 'Вы вошли!', 'username': username})
    print(f"Пользователь вошел: {username}")

@socketio.on('join')
def on_join(data):
    username = data.get('username')
    room = data.get('room', 'general')
    
    if request.sid in users:
        users[request.sid]['room'] = room
    else:
        users[request.sid] = {'username': username, 'room': room, 'sid': request.sid}
    
    join_room(room)
    
    if room not in messages:
        messages[room] = []
    
    emit('message', {
        'username': 'Система',
        'text': f'{username} присоединился к чату',
        'time': datetime.now().strftime('%H:%M:%S'),
        'type': 'text',
        'room': room
    }, room=room)
    
    print(f"{username} присоединился к {room}")

@socketio.on('send_message')
def handle_message(data):
    user_info = users.get(request.sid, {})
    username = user_info.get('username', 'Неизвестный')
    room = data.get('room', 'general')
    text = data.get('text', '')
    msg_type = data.get('type', 'text')
    
    message = {
        'username': username,
        'text': text,
        'time': datetime.now().strftime('%H:%M:%S'),
        'room': room,
        'type': msg_type
    }
    
    if room not in messages:
        messages[room] = []
    messages[room].append(message)
    
    emit('message', message, room=room)
    print(f"Сообщение ({msg_type}) от {username} в {room}")

@socketio.on('get_messages')
def handle_get_messages(data):
    room = data.get('room', 'general')
    if room in messages:
        emit('load_messages', {'messages': messages[room]})

@socketio.on('call')
def handle_call(data):
    from_user = users.get(request.sid, {})
    to_room = data.get('to')
    call_type = data.get('type', 'voice')
    
    calls[to_room] = {
        'from': from_user.get('username', 'Неизвестный'),
        'from_sid': request.sid,
        'type': call_type
    }
    
    emit('incoming_call', {
        'from': from_user.get('username', 'Неизвестный'),
        'type': call_type,
        'room': to_room
    }, room=to_room)
    
    print(f"Входящий звонок от {from_user.get('username')} в {to_room}")

@socketio.on('answer_call')
def handle_answer_call(data):
    room = data.get('room')
    if room in calls:
        call_info = calls[room]
        emit('call_answered', {'room': room, 'type': call_info['type']}, to=call_info['from_sid'])

@socketio.on('end_call')
def handle_end_call(data):
    room = data.get('room')
    if room in calls:
        call_info = calls[room]
        emit('call_ended', {'room': room}, to=call_info['from_sid'])
        del calls[room]

@socketio.on('reject_call')
def handle_reject_call(data):
    room = data.get('room')
    if room in calls:
        call_info = calls[room]
        emit('call_rejected', {'room': room}, to=call_info['from_sid'])
        del calls[room]

@socketio.on('disconnect')
def handle_disconnect():
    user_info = users.pop(request.sid, {})
    username = user_info.get('username', 'Неизвестный')
    print(f"{username} отключился")

if __name__ == '__main__':
    hostname = sock.gethostname()
    try:
        ip_address = sock.gethostbyname(hostname)
    except:
        ip_address = 'localhost'
    
    print(f"\n{'='*60}")
    print(f"🚀 TELEGRAM MESSENGER запущен!")
    print(f"{'='*60}")
    print(f"💻 Компьютер:  http://localhost:5000")
    print(f"📱 Телефон:    http://{ip_address}:5000")
    print(f"{'='*60}")
    print(f"⚠️  Убедитесь, что телефон в одной Wi-Fi сети!")
    print(f"{'='*60}\n")
    
    socketio.run(app, debug=True, host='0.0.0.0', port=5000, allow_unsafe_werkzeug=True)
