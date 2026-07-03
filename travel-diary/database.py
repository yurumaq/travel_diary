import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance', 'travel.db')

def get_db_connection():
    """Возвращает соединение с БД и включает поддержку внешних ключей"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # чтобы обращаться к колонкам по имени
    conn.execute('PRAGMA foreign_keys = ON')
    return conn

def init_db():
    """Создаёт таблицы users и trips, если их нет"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Таблица пользователей
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Таблица путешествий
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS trips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            latitude REAL,
            longitude REAL,
            cost REAL,
            image_filename TEXT,
            heritage TEXT,
            places_to_visit TEXT,
            safety_rating INTEGER,
            crowdedness_rating INTEGER,
            vegetation_rating INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')
    
    conn.commit()
    conn.close()
    print("База данных и таблицы созданы (если их не было).")