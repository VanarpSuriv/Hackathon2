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
    
    # 1. Faculty Advisors
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS faculty_advisors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 2. Students (with FaceEmbedding storage - BLOB or JSON)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            registration_number TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            faculty_advisor_id INTEGER,
            face_embedding BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (faculty_advisor_id) REFERENCES faculty_advisors(id)
        )
    ''')
    
    # 3. Courses
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            faculty_id INTEGER,
            FOREIGN KEY (faculty_id) REFERENCES faculty_advisors(id)
        )
    ''')
    
    # 4. Schedules
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS schedules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id INTEGER,
            day_of_week TEXT, -- Monday, Tuesday, etc.
            start_time TEXT,  -- HH:MM
            end_time TEXT,    -- HH:MM
            room_id TEXT,
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    ''')
    
    # 5. Enrollments
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS enrollments (
            student_id INTEGER,
            course_id INTEGER,
            PRIMARY KEY (student_id, course_id),
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    ''')
    
    # 6. Attendance Logs
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            course_id INTEGER,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT, -- Present, Absent, Bunking
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (course_id) REFERENCES courses(id)
        )
    ''')
    
    # 7. Exemptions (Legacy support)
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

    # Seed Mock Data for 3 Classes
    cursor.execute("SELECT COUNT(*) FROM faculty_advisors")
    if cursor.fetchone()[0] == 0:
        print("[INFO] Seeding Mock Data...")
        cursor.execute("INSERT INTO faculty_advisors (name, email) VALUES (?, ?)", ("Dr. Smith", "smith@university.edu"))
        cursor.execute("INSERT INTO faculty_advisors (name, email) VALUES (?, ?)", ("Dr. Jones", "jones@university.edu"))
        fa_smith = 1
        fa_jones = 2

        cursor.execute("INSERT INTO courses (name, faculty_id) VALUES (?, ?)", ("CS101: Introduction to AI", fa_smith))
        cursor.execute("INSERT INTO courses (name, faculty_id) VALUES (?, ?)", ("EE207: Digital Electronics", fa_jones))
        cursor.execute("INSERT INTO courses (name, faculty_id) VALUES (?, ?)", ("MA110: Calculus III", fa_smith))
        c1, c2, c3 = 1, 2, 3

        # Schedule for "Today" so it shows up in testing
        day_now = datetime.now().strftime("%A")
        cursor.execute("INSERT INTO schedules (course_id, day_of_week, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)", 
                       (c1, day_now, "00:00", "23:59", "Lab 101"))
        cursor.execute("INSERT INTO schedules (course_id, day_of_week, start_time, end_time, room_id) VALUES (?, ?, ?, ?, ?)", 
                       (c2, day_now, "08:00", "10:00", "Hall A"))
        
        # Add some mock students and enroll them
        cursor.execute("INSERT INTO students (registration_number, name, faculty_advisor_id) VALUES (?, ?, ?)", 
                       ("REG001", "Alice", fa_smith))
        cursor.execute("INSERT INTO students (registration_number, name, faculty_advisor_id) VALUES (?, ?, ?)", 
                       ("REG002", "Bob", fa_smith))
        
        cursor.execute("INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)", (1, c1))
        cursor.execute("INSERT INTO enrollments (student_id, course_id) VALUES (?, ?)", (2, c1))

    conn.commit()
    conn.close()
    print("[INFO] Database initialized & Mock data seeded.")

# --- CORE LOGIC FUNCTIONS ---

def get_current_class():
    """Returns the course details for the class happening right now."""
    conn = get_db()
    cursor = conn.cursor()
    now = datetime.now()
    day = now.strftime("%A")
    time_str = now.strftime("%H:%M")
    
    cursor.execute('''
        SELECT c.*, s.start_time, s.end_time, s.room_id, fa.name as faculty_name, fa.email as faculty_email
        FROM schedules s
        JOIN courses c ON s.course_id = c.id
        JOIN faculty_advisors fa ON c.faculty_id = fa.id
        WHERE s.day_of_week = ? AND ? BETWEEN s.start_time AND s.end_time
    ''', (day, time_str))
    
    result = cursor.fetchone()
    conn.close()
    return dict(result) if result else None

def get_enrolled_students(course_id):
    """Returns list of students enrolled in a course."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT s.* FROM students s
        JOIN enrollments e ON s.id = e.student_id
        WHERE e.course_id = ?
    ''', (course_id,))
    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return results

def log_attendance(student_id, course_id, status):
    """Logs a single instance of attendance/bunking."""
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO attendance_logs (student_id, course_id, status)
        VALUES (?, ?, ?)
    ''', (student_id, course_id, status))
    conn.commit()
    conn.close()

def get_student_by_name(name):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM students WHERE name = ?', (name,))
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

def register_student(reg_num, name, faculty_id, embedding=None):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO students (registration_number, name, faculty_advisor_id, face_embedding)
            VALUES (?, ?, ?, ?)
        ''', (reg_num, name, faculty_id, embedding))
        conn.commit()
        return cursor.lastrowid
    except Exception as e:
        print(f"[DB ERROR] Registration failed: {e}")
        return None
    finally:
        conn.close()
