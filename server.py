
import eventlet
eventlet.monkey_patch()
import os
import cv2
import imutils
import time
import joblib
import numpy as np
import threading
import sys
from datetime import datetime
from flask import Flask, Response, jsonify, request, send_file
from flask_socketio import SocketIO
from flask_cors import CORS
from dotenv import load_dotenv
from imutils.video import VideoStream

# Load environment variables
load_dotenv()

# Import our modules
try:
    from database import (
        init_db, get_db, get_student_by_name, get_faculty_by_student_id,
        is_student_exempt, log_bunking, mark_email_sent, get_bunking_duration
    )
    from email_service import EmailService
except ImportError:
    print("[ERROR] Missing core modules (database.py or email_service.py)")
    sys.exit(1)

# Initialize Flask & SocketIO
app = Flask(__name__)
CORS(app)
# Auto-detect async_mode for production compatibility
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=None)

# Global State
engine = {
    "detector": None,
    "embedder": None,
    "recognizer": None,
    "le": None,
    "vs": None,
    "outputFrame": None,
    "ready": False,
    "monitoring": True,
    "error": None
}
lock = threading.Lock()

def init_engine():
    global engine
    print("[INFO] Engine initialization started...")
    try:
        # 1. Database
        init_db()
        email_service = EmailService()
        
        # 2. AI Models
        print("[INFO] Loading AI models...")
        protoPath = "face_detection_model/deploy.prototxt"
        modelPath = "face_detection_model/res10_300x300_ssd_iter_140000.caffemodel"
        engine["detector"] = cv2.dnn.readNetFromCaffe(protoPath, modelPath)
        engine["embedder"] = cv2.dnn.readNetFromTorch("openface_nn4.small2.v1.t7")
        engine["recognizer"] = joblib.load("output/recognizer.joblib")
        engine["le"] = joblib.load("output/le.joblib")
        print("[SUCCESS] AI Models loaded.")

        # 3. Camera (Using imutils.VideoStream for better performance)
        print("[INFO] Starting camera thread...")
        engine["vs"] = VideoStream(src=0).start()
        time.sleep(2.0) # Warm up
        engine["ready"] = True
        print("[SUCCESS] Engine ready.")

        # 4. Start Detection Loop
        detect_faces(email_service)
        
    except Exception as e:
        engine["error"] = str(e)
        print(f"[ERROR] Engine init failed: {e}")

def detect_faces(email_service):
    global engine, lock
    print("[INFO] Monitoring engine active.")
    last_email_time = {}
    
    while True:
        try:
            if engine["vs"] is None:
                time.sleep(0.5)
                continue

            frame = engine["vs"].read()
            if frame is None:
                continue
                
            frame = imutils.resize(frame, width=640)
            (h, w) = frame.shape[:2]

            # Only do detection if monitoring is active
            if engine["monitoring"] and engine["ready"]:
                imageBlob = cv2.dnn.blobFromImage(
                    cv2.resize(frame, (300, 300)), 1.0, (300, 300),
                    (104.0, 177.0, 123.0), swapRB=False, crop=False)

                engine["detector"].setInput(imageBlob)
                detections = engine["detector"].forward()

                logs_to_emit = []
                
                for i in range(0, detections.shape[2]):
                    confidence = detections[0, 0, i, 2]
                    if confidence > 0.6: # Increase confidence threshold for stability
                        box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                        (startX, startY, endX, endY) = box.astype("int")
                        startX, startY, endX, endY = max(0, startX), max(0, startY), min(w, endX), min(h, endY)

                        face = frame[startY:endY, startX:endX]
                        if face.size == 0: continue

                        faceBlob = cv2.dnn.blobFromImage(face, 1.0 / 255, (96, 96), (0, 0, 0), swapRB=True, crop=False)
                        engine["embedder"].setInput(faceBlob)
                        vec = engine["embedder"].forward()

                        preds = engine["recognizer"].predict_proba(vec)[0]
                        j = np.argmax(preds)
                        proba = preds[j]
                        name = engine["le"].classes_[j]
                        
                        color = (0, 255, 0) # Green for authorized
                        status = "Unknown"
                        
                        if proba >= 0.45:
                            student = get_student_by_name(name)
                            if student:
                                status = "Authorized" if is_student_exempt(student['id']) else "Bunking"
                                if status == "Bunking":
                                    color = (0, 0, 255) # Red for bunking
                                    now = time.time()
                                    if student['id'] not in last_email_time or (now - last_email_time[student['id']]) > 300:
                                        log_id = log_bunking(student['id'], "Main Corridor")
                                        faculty = get_faculty_by_student_id(student['id'])
                                        if faculty:
                                            duration = get_bunking_duration(student['id'], datetime.now().replace(hour=0, minute=0, second=0))
                                            email_service.send_bunking_alert(faculty['name'], faculty['email'], student['name'], student['registration_number'], "Main Corridor", duration)
                                            mark_email_sent(log_id)
                                        last_email_time[student['id']] = now
                                        logs_to_emit.append({"name": name, "status": status, "timestamp": datetime.now().strftime("%H:%M:%S")})
                            else:
                                status = "Not Registered"
                                color = (255, 255, 255)

                        # Draw Box on Frame (Baked-in UI)
                        cv2.rectangle(frame, (startX, startY), (endX, endY), color, 2)
                        text = f"{name} ({status})"
                        cv2.putText(frame, text, (startX, startY - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)

                if logs_to_emit:
                    socketio.emit('logs_update', {'logs': logs_to_emit})

            with lock:
                engine["outputFrame"] = frame.copy()
                
        except Exception as e:
            print(f"[RECOVERABLE ERROR] {e}")
            time.sleep(0.1)
            
        time.sleep(0.01)

# Routes
@app.route("/")
def index():
    return send_file('index.html')

@app.route("/video_feed")
def video_feed():
    def generate():
        while True:
            with lock:
                if engine["outputFrame"] is None:
                    time.sleep(0.1)
                    continue
                (flag, encodedImage) = cv2.imencode(".jpg", engine["outputFrame"])
                if not flag:
                    continue
            yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encodedImage) + b'\r\n')
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/api/system/status")
def status():
    return jsonify({
        "ready": engine["ready"],
        "monitoring": engine["monitoring"],
        "error": engine["error"]
    })

@app.route("/api/students")
def get_students():
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT s.*, fa.name as faculty_name FROM students s LEFT JOIN faculty_advisors fa ON s.faculty_advisor_id = fa.id')
        students = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return jsonify(students)
    except:
        return jsonify([])

if __name__ == '__main__':
    # Start engine in background
    threading.Thread(target=init_engine, daemon=True).start()
    
    # Use PORT from environment for cloud deployment
    port = int(os.environ.get("PORT", 5001))
    print(f"\n[INFO] Starting High-Speed Web Server on http://localhost:{port}")
    socketio.run(app, host="0.0.0.0", port=port, debug=False, allow_unsafe_werkzeug=True)
