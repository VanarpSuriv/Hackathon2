import sqlite3
import os
from datetime import datetime

DB_PATH = 'ecotrack.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Students table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            registration_number TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            faculty_advisor_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (faculty_advisor_id) REFERENCES faculty_advisors(id)
        )
    ''')
    
    # Faculty advisors table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS faculty_advisors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Exemptions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS exemptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            reason TEXT NOT NULL,
            start_time TIMESTAMP,
            end_time TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    ''')
    
    # Bunking logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS bunking_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            detection_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            location TEXT,
            email_sent BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id)
        )
    ''')
    
    conn.commit()
    conn.close()
    print("[INFO] Database initialized successfully")

# Helper functions
def get_student_by_name(name):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM students WHERE name = ?', (name,))
    result = cursor.fetchone()
    conn.close()
    return dict(result) if result else None

def get_faculty_by_student_id(student_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT fa.* FROM faculty_advisors fa
        JOIN students s ON s.faculty_advisor_id = fa.id
        WHERE s.id = ?
    ''', (student_id,))
    result = cursor.fetchone()
    conn.close()
    return dict(result) if result else None

def is_student_exempt(student_id):
    conn = get_db()
    cursor = conn.cursor()
    now = datetime.now()
    cursor.execute('''
        SELECT * FROM exemptions 
        WHERE student_id = ? 
        AND (end_time IS NULL OR end_time > ?)
    ''', (student_id, now))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def log_bunking(student_id, location):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO bunking_logs (student_id, location, email_sent)
        VALUES (?, ?, 0)
    ''', (student_id, location))
    log_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return log_id

def mark_email_sent(log_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('UPDATE bunking_logs SET email_sent = 1 WHERE id = ?', (log_id,))
    conn.commit()
    conn.close()

def get_bunking_duration(student_id, start_time):
    """Calculate total bunking time for a student from start_time to now"""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT MIN(detection_time) as first_seen, MAX(detection_time) as last_seen
        FROM bunking_logs
        WHERE student_id = ? AND detection_time >= ?
    ''', (student_id, start_time))
    result = cursor.fetchone()
    conn.close()
    
    if result and result['first_seen'] and result['last_seen']:
        first = datetime.fromisoformat(result['first_seen'])
        last = datetime.fromisoformat(result['last_seen'])
        duration = (last - first).total_seconds() / 60  # minutes
        return duration
    return 0
