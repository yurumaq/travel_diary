from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from database import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = 'ваш_секретный_ключ_замените_на_случайный'  # обязательно смените!

# Настройки загрузки изображений
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 МБ

# Создаём папку для загрузок, если её нет
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --- Вспомогательные функции для авторизации ---
@app.before_request
def load_logged_in_user():
    user_id = session.get('user_id')
    if user_id is None:
        g.user = None
    else:
        conn = get_db_connection()
        g.user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        conn.close()

def login_required(view):
    from functools import wraps
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash('Пожалуйста, войдите в систему.', 'warning')
            return redirect(url_for('login'))
        return view(**kwargs)
    return wrapped_view

# --- Главная страница ---
@app.route('/')
def index():
    return render_template('index.html')

# --- Регистрация ---
@app.route('/register', methods=('GET', 'POST'))
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        confirm = request.form['confirm_password']
        
        if not username:
            flash('Имя пользователя обязательно.', 'danger')
        elif not password:
            flash('Пароль обязателен.', 'danger')
        elif password != confirm:
            flash('Пароли не совпадают.', 'danger')
        else:
            conn = get_db_connection()
            # Проверяем, не занят ли логин
            existing = conn.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
            if existing:
                flash('Пользователь с таким именем уже существует.', 'danger')
            else:
                hashed = generate_password_hash(password)
                conn.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)',
                             (username, hashed))
                conn.commit()
                conn.close()
                flash('Регистрация успешна! Теперь войдите.', 'success')
                return redirect(url_for('login'))
            conn.close()
    return render_template('register.html')

# --- Вход ---
@app.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if user is None or not check_password_hash(user['password_hash'], password):
            flash('Неверное имя пользователя или пароль.', 'danger')
        else:
            session.clear()
            session['user_id'] = user['id']
            flash(f'Добро пожаловать, {user["username"]}!', 'success')
            return redirect(url_for('index'))
    return render_template('login.html')

# --- Выход ---
@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('index'))

# --- Добавление путешествия ---
@app.route('/add_trip', methods=('GET', 'POST'))
@login_required
def add_trip():
    if request.method == 'POST':
        title = request.form['title'].strip()
        description = request.form['description'].strip()
        latitude = request.form.get('latitude', type=float)
        longitude = request.form.get('longitude', type=float)
        cost = request.form.get('cost', type=float)
        heritage = request.form['heritage'].strip()
        places_to_visit = request.form['places_to_visit'].strip()
        safety = request.form.get('safety', type=int)
        crowdedness = request.form.get('crowdedness', type=int)
        vegetation = request.form.get('vegetation', type=int)
        
        # Обработка изображения
        image_filename = None
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Добавляем префикс с временем, чтобы избежать дублирования
                import time
                unique_name = f"{int(time.time())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                image_filename = unique_name
        
        if not title:
            flash('Название путешествия обязательно.', 'danger')
        else:
            conn = get_db_connection()
            conn.execute('''
                INSERT INTO trips (
                    user_id, title, description, latitude, longitude, cost,
                    image_filename, heritage, places_to_visit,
                    safety_rating, crowdedness_rating, vegetation_rating
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (g.user['id'], title, description, latitude, longitude, cost,
                  image_filename, heritage, places_to_visit,
                  safety, crowdedness, vegetation))
            conn.commit()
            conn.close()
            flash('Путешествие успешно добавлено!', 'success')
            return redirect(url_for('trips'))
    return render_template('add_trip.html')

# --- Просмотр всех путешествий (своих и чужих) ---
@app.route('/trips')
def trips():
    conn = get_db_connection()
    # Выбираем все путешествия вместе с именами авторов, сортируем по дате
    all_trips = conn.execute('''
        SELECT trips.*, users.username 
        FROM trips 
        JOIN users ON trips.user_id = users.id 
        ORDER BY trips.created_at DESC
    ''').fetchall()
    conn.close()
    return render_template('trips.html', trips=all_trips)

# --- Редактирование путешествия (только для автора) ---
@app.route('/edit_trip/<int:trip_id>', methods=('GET', 'POST'))
@login_required
def edit_trip(trip_id):
    conn = get_db_connection()
    trip = conn.execute('SELECT * FROM trips WHERE id = ?', (trip_id,)).fetchone()
    if trip is None:
        flash('Путешествие не найдено.', 'danger')
        return redirect(url_for('trips'))
    if trip['user_id'] != g.user['id']:
        flash('Вы не можете редактировать чужое путешествие.', 'danger')
        return redirect(url_for('trips'))
    
    if request.method == 'POST':
        title = request.form['title'].strip()
        description = request.form['description'].strip()
        latitude = request.form.get('latitude', type=float)
        longitude = request.form.get('longitude', type=float)
        cost = request.form.get('cost', type=float)
        heritage = request.form['heritage'].strip()
        places_to_visit = request.form['places_to_visit'].strip()
        safety = request.form.get('safety', type=int)
        crowdedness = request.form.get('crowdedness', type=int)
        vegetation = request.form.get('vegetation', type=int)
        
        # Обновление изображения (если загружено новое)
        image_filename = trip['image_filename']
        if 'image' in request.files:
            file = request.files['image']
            if file and allowed_file(file.filename):
                # Удаляем старое изображение, если оно есть
                if image_filename:
                    old_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
                    if os.path.exists(old_path):
                        os.remove(old_path)
                # Сохраняем новое
                filename = secure_filename(file.filename)
                import time
                unique_name = f"{int(time.time())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_name))
                image_filename = unique_name
        
        if not title:
            flash('Название обязательно.', 'danger')
        else:
            conn.execute('''
                UPDATE trips SET
                    title = ?, description = ?, latitude = ?, longitude = ?,
                    cost = ?, image_filename = ?, heritage = ?, places_to_visit = ?,
                    safety_rating = ?, crowdedness_rating = ?, vegetation_rating = ?
                WHERE id = ?
            ''', (title, description, latitude, longitude, cost,
                  image_filename, heritage, places_to_visit,
                  safety, crowdedness, vegetation, trip_id))
            conn.commit()
            conn.close()
            flash('Путешествие обновлено!', 'success')
            return redirect(url_for('trips'))
    conn.close()
    return render_template('edit_trip.html', trip=trip)

# --- Удаление путешествия ---
@app.route('/delete_trip/<int:trip_id>', methods=('POST',))
@login_required
def delete_trip(trip_id):
    conn = get_db_connection()
    trip = conn.execute('SELECT * FROM trips WHERE id = ?', (trip_id,)).fetchone()
    if trip is None:
        flash('Путешествие не найдено.', 'danger')
        return redirect(url_for('trips'))
    if trip['user_id'] != g.user['id']:
        flash('Вы не можете удалить чужое путешествие.', 'danger')
        return redirect(url_for('trips'))
    
    # Удаляем файл изображения, если он есть
    if trip['image_filename']:
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], trip['image_filename'])
        if os.path.exists(file_path):
            os.remove(file_path)
    
    conn.execute('DELETE FROM trips WHERE id = ?', (trip_id,))
    conn.commit()
    conn.close()
    flash('Путешествие удалено.', 'success')
    return redirect(url_for('trips'))

# --- Инициализация БД при старте ---
with app.app_context():
    init_db()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)