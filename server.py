
import os
import cv2
import imutils
import time
import joblib
import numpy as np
import threading
import sys
from datetime import datetime
from flask import Flask, render_template, Response, jsonify, request, send_from_directory, send_file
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
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=None)

# Initialize database and email service
init_db()
email_service = EmailService()

# Load Face Recognition Models
# Global AI Models (Loaded in background)
models = {
    "detector": None,
    "embedder": None,
    "recognizer": None,
    "le": None,
    "ready": False
}

def load_models_background():
    global models
    try:
        print("[INFO] Loading AI models in background...")
        protoPath = "face_detection_model/deploy.prototxt"
        modelPath = "face_detection_model/res10_300x300_ssd_iter_140000.caffemodel"
        models["detector"] = cv2.dnn.readNetFromCaffe(protoPath, modelPath)
        models["embedder"] = cv2.dnn.readNetFromTorch("openface_nn4.small2.v1.t7")
        models["recognizer"] = joblib.load("output/recognizer.joblib")
        models["le"] = joblib.load("output/le.joblib")
        models["ready"] = True
        print("[SUCCESS] AI Models Loaded & Ready!")
    except Exception as e:
        print(f"[ERROR] Loading models failed: {e}")

# Global state
cap = None
outputFrame = None
lock = threading.Lock()
detection_cache = {}
monitoring_active = False

@app.route("/api/system/status")
def get_system_status():
    return jsonify({
        "models_ready": models["ready"],
        "monitoring": monitoring_active
    })

@app.route("/api/camera/start", methods=["POST"])
def start_camera():
    global monitoring_active
    if not models["ready"]:
        return jsonify({"error": "AI Models still loading"}), 503
    monitoring_active = True
    return jsonify({"status": "started"})

@app.route("/api/camera/stop", methods=["POST"])
def stop_camera():
    global monitoring_active
    monitoring_active = False
    return jsonify({"status": "stopped"})

# ==================== API ENDPOINTS ====================

@app.route("/")
def index():
    return send_file('index.html')

@app.route("/<path:path>")
def static_proxy(path):
    # Try to serve from dist if exists (Vite build)
    dist_path = os.path.join('Frontend', 'frontend-main', 'dist')
    if os.path.exists(dist_path) and os.path.exists(os.path.join(dist_path, path)):
        return send_from_directory(dist_path, path)
    
    # Otherwise just return index.html for client-side routing
    return send_file('index.html')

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
        if not monitoring_active:
             # Release camera if not monitoring to save resources
            if cap and cap.isOpened():
                cap.release()
            time.sleep(0.5)
            continue

        try:
            if not cap or not cap.isOpened():
                cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
                time.sleep(1.0)

            ret, frame = cap.read()
            if not ret or frame is None:
                continue

            # Skip processing if models aren't ready
            if not models["ready"]:
                time.sleep(0.1)
                continue
                
            frame = imutils.resize(frame, width=640)
            (h, w) = frame.shape[:2]

            imageBlob = cv2.dnn.blobFromImage(
                cv2.resize(frame, (300, 300)), 1.0, (300, 300),
                (104.0, 177.0, 123.0), swapRB=False, crop=False)

            models["detector"].setInput(imageBlob)
            detections = models["detector"].forward()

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

                    if face.size == 0: continue
                    (fH, fW) = face.shape[:2]
                    if fW < 20 or fH < 20: continue

                    faceBlob = cv2.dnn.blobFromImage(face, 1.0 / 255, (96, 96), (0, 0, 0), swapRB=True, crop=False)
                    models["embedder"].setInput(faceBlob)
                    vec = models["embedder"].forward()

                    preds = models["recognizer"].predict_proba(vec)[0]
                    j = np.argmax(preds)
                    proba = preds[j]
                    name = models["le"].classes_[j]
                    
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
    # Start Model Loading in Background
    threading.Thread(target=load_models_background, daemon=True).start()

    # Start detection thread (waits for flag)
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
