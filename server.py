
import os
import cv2
import imutils
import time
import joblib
import numpy as np
import threading
import sys
from datetime import datetime
from flask import Flask, render_template, Response, jsonify, request, send_from_directory
from flask_socketio import SocketIO
from flask_cors import CORS
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our modules
from database import (
    init_db, get_db, get_student_by_name, get_faculty_by_student_id,
    is_student_exempt, log_bunking, mark_email_sent, get_bunking_duration
)
from email_service import EmailService

# Initialize Flask
app = Flask(__name__, static_folder='Frontend/frontend-main/dist', static_url_path='/')
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=None)

# Initialize database and email service
init_db()
email_service = EmailService()

# Load Face Recognition Models
try:
    print("[INFO] loading face detector...")
    protoPath = "face_detection_model/deploy.prototxt"
    modelPath = "face_detection_model/res10_300x300_ssd_iter_140000.caffemodel"
    detector = cv2.dnn.readNetFromCaffe(protoPath, modelPath)

    print("[INFO] loading face recognizer...")
    embedder = cv2.dnn.readNetFromTorch("openface_nn4.small2.v1.t7")

    print("[INFO] loading trained model...")
    recognizer = joblib.load("output/recognizer.joblib")
    le = joblib.load("output/le.joblib")
except Exception as e:
    print(f"[ERROR] Loading models failed: {e}")
    sys.exit(1)

# Global state
cap = None
outputFrame = None
lock = threading.Lock()
detection_cache = {}  # Track recent detections to avoid spam

# ==================== API ENDPOINTS ====================

@app.route("/", defaults={'path': ''})
@app.route("/<path:path>")
def index(path):
    # Try to serve from dist
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    
    index_path = os.path.join(app.static_folder, 'index.html')
    if os.path.exists(index_path):
        return send_from_directory(app.static_folder, 'index.html')
    
    # Fallback if frontend is not built
    return """
    <html>
        <body style="background: #050510; color: white; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; font-family: sans-serif;">
            <h1 style="color: #00e6b8;">EcoTrack Backend is Running!</h1>
            <p>The React frontend has not been built yet.</p>
            <p>Please push this code to GitHub or install Node.js locally and run <code>npm run build</code> inside <code>Frontend/frontend-main</code>.</p>
            <div style="margin-top: 20px; padding: 20px; background: rgba(255,255,255,0.05); border-radius: 10px;">
                <p><b>API Status:</b> <span style="color: #00e6b8;">Online</span></p>
                <p><b>Video Feed:</b> <a href="/video_feed" style="color: #00e6b8;">/video_feed</a></p>
            </div>
        </body>
    </html>
    """, 200

# Students API
@app.route("/api/students", methods=["GET"])
def get_students():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT s.*, fa.name as faculty_name, fa.email as faculty_email
        FROM students s
        LEFT JOIN faculty_advisors fa ON s.faculty_advisor_id = fa.id
    ''')
    students = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(students)

@app.route("/api/students", methods=["POST"])
def add_student():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute('''
            INSERT INTO students (registration_number, name, faculty_advisor_id)
            VALUES (?, ?, ?)
        ''', (data['registration_number'], data['name'], data.get('faculty_advisor_id')))
        conn.commit()
        student_id = cursor.lastrowid
        conn.close()
        return jsonify({"id": student_id, "message": "Student added successfully"}), 201
    except Exception as e:
        conn.close()
        return jsonify({"error": str(e)}), 400

@app.route("/api/students/<int:student_id>", methods=["PUT"])
def update_student(student_id):
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE students 
        SET registration_number = ?, name = ?, faculty_advisor_id = ?
        WHERE id = ?
    ''', (data['registration_number'], data['name'], data.get('faculty_advisor_id'), student_id))
    conn.commit()
    conn.close()
    return jsonify({"message": "Student updated successfully"})

@app.route("/api/students/<int:student_id>", methods=["DELETE"])
def delete_student(student_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM students WHERE id = ?', (student_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Student deleted successfully"})

# Faculty API
@app.route("/api/faculty", methods=["GET"])
def get_faculty():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM faculty_advisors')
    faculty = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(faculty)

@app.route("/api/faculty", methods=["POST"])
def add_faculty():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO faculty_advisors (name, email)
        VALUES (?, ?)
    ''', (data['name'], data['email']))
    conn.commit()
    faculty_id = cursor.lastrowid
    conn.close()
    return jsonify({"id": faculty_id, "message": "Faculty advisor added successfully"}), 201

# Exemptions API
@app.route("/api/exemptions", methods=["GET"])
def get_exemptions():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT e.*, s.name as student_name, s.registration_number
        FROM exemptions e
        JOIN students s ON e.student_id = s.id
        WHERE e.end_time IS NULL OR e.end_time > datetime('now')
    ''')
    exemptions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(exemptions)

@app.route("/api/exemptions", methods=["POST"])
def add_exemption():
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO exemptions (student_id, reason, start_time, end_time)
        VALUES (?, ?, ?, ?)
    ''', (data['student_id'], data['reason'], 
          data.get('start_time'), data.get('end_time')))
    conn.commit()
    exemption_id = cursor.lastrowid
    conn.close()
    return jsonify({"id": exemption_id, "message": "Exemption added successfully"}), 201

@app.route("/api/exemptions/<int:exemption_id>", methods=["DELETE"])
def delete_exemption(exemption_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM exemptions WHERE id = ?', (exemption_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Exemption deleted successfully"})

# Bunking Logs API
@app.route("/api/bunking-logs", methods=["GET"])
def get_bunking_logs():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT bl.*, s.name as student_name, s.registration_number
        FROM bunking_logs bl
        JOIN students s ON bl.student_id = s.id
        ORDER BY bl.detection_time DESC
        LIMIT 100
    ''')
    logs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(logs)

# ==================== VIDEO FEED ====================

def generate():
    global outputFrame, lock
    while True:
        with lock:
            if outputFrame is None:
                continue
            (flag, encodedImage) = cv2.imencode(".jpg", outputFrame)
            if not flag:
                continue
        yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + 
            bytearray(encodedImage) + b'\r\n')

def detect_faces():
    global cap, outputFrame, lock, detection_cache
    print("[INFO] starting video stream (DSHOW)...")
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print("[ERROR] Could not open webcam.")
        return
        
    time.sleep(1.0)
    
    CAMERA_LOCATION = "Main Corridor"
    last_email_time = {}  # Track last email sent time per student
    
    while True:
        try:
            ret, frame = cap.read()
            if not ret or frame is None:
                continue
                
            frame = imutils.resize(frame, width=640)
            (h, w) = frame.shape[:2]

            imageBlob = cv2.dnn.blobFromImage(
                cv2.resize(frame, (300, 300)), 1.0, (300, 300),
                (104.0, 177.0, 123.0), swapRB=False, crop=False)

            detector.setInput(imageBlob)
            detections = detector.forward()

            new_detections = []
            
            for i in range(0, detections.shape[2]):
                confidence = detections[0, 0, i, 2]

                if confidence > 0.5:
                    box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                    (startX, startY, endX, endY) = box.astype("int")
                    startX, startY = max(0, startX), max(0, startY)
                    endX, endY = min(w, endX), min(h, endY)

                    face = frame[startY:endY, startX:endX]
                    if face.size == 0: continue
                    (fH, fW) = face.shape[:2]
                    if fW < 20 or fH < 20: continue

                    faceBlob = cv2.dnn.blobFromImage(face, 1.0 / 255, (96, 96), (0, 0, 0), swapRB=True, crop=False)
                    embedder.setInput(faceBlob)
                    vec = embedder.forward()

                    preds = recognizer.predict_proba(vec)[0]
                    j = np.argmax(preds)
                    proba = preds[j]
                    name = le.classes_[j]
                    
                    if proba < 0.4: 
                        name = "Unknown"
                        status = "Unknown"
                    else:
                        # Check if student exists in database
                        student = get_student_by_name(name)
                        
                        if student:
                            student_id = student['id']
                            
                            # Check exemption status
                            if is_student_exempt(student_id):
                                status = "Authorized"
                            else:
                                status = "Bunking"
                                
                                # Log bunking and send email (rate limited)
                                now = time.time()
                                if student_id not in last_email_time or (now - last_email_time[student_id]) > 300:  # 5 min cooldown
                                    log_id = log_bunking(student_id, CAMERA_LOCATION)
                                    
                                    # Get faculty info and send email
                                    faculty = get_faculty_by_student_id(student_id)
                                    if faculty:
                                        duration = get_bunking_duration(student_id, datetime.now().replace(hour=0, minute=0, second=0))
                                        email_sent = email_service.send_bunking_alert(
                                            faculty['name'],
                                            faculty['email'],
                                            student['name'],
                                            student['registration_number'],
                                            CAMERA_LOCATION,
                                            duration
                                        )
                                        if email_sent:
                                            mark_email_sent(log_id)
                                        
                                    last_email_time[student_id] = now
                        else:
                            status = "Not Registered"

                    per_x = (startX / w) * 100
                    per_y = (startY / h) * 100
                    per_w = ((endX - startX) / w) * 100
                    per_h = ((endY - startY) / h) * 100
                    
                    det = {
                        "id": str(time.time()) + name,
                        "name": name,
                        "status": status, 
                        "location": CAMERA_LOCATION,
                        "x": per_x,
                        "y": per_y,
                        "w": per_w,
                        "h": per_h,
                        "proba": float(proba)
                    }
                    new_detections.append(det)

            if new_detections:
                socketio.emit('detections_update', {'detections': new_detections})

            with lock:
                outputFrame = frame.copy()
        except Exception as e:
            print(f"[ERROR] Detection loop error: {e}")
            
        time.sleep(0.01)

@app.route("/video_feed")
def video_feed():
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

# ==================== START SERVER ====================

if __name__ == '__main__':
    # Start detection thread
    t = threading.Thread(target=detect_faces)
    t.daemon = True
    t.start()
    
    port = 5001
    print(f"\n{'='*60}")
    print(f"[SUCCESS] EcoTrack Backend Server Starting")
    print(f"[INFO] API Server: http://localhost:{port}")
    print(f"[INFO] Video Feed: http://localhost:{port}/video_feed")
    print(f"[INFO] Email Notifications: {'Enabled' if email_service.enabled else 'Disabled'}")
    print(f"{'='*60}\n")
    
    try:
        socketio.run(app, host="0.0.0.0", port=port, debug=False, allow_unsafe_werkzeug=True)
    except Exception as e:
        print(f"[ERROR] Server failed to start: {e}")
