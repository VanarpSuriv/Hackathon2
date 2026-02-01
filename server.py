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
from datetime import datetime, timedelta
from flask import Flask, Response, jsonify, request, send_from_directory, send_file
from flask_socketio import SocketIO
from flask_cors import CORS
from imutils.video import VideoStream
from dotenv import load_dotenv

load_dotenv()

# 1. BRAIN ENGINE (Always-On)
print("[INFO] Igniting AI Core...")
try:
    from database import (
        init_db, get_db, get_student_by_name, 
        is_student_exempt, get_current_class, get_enrolled_students, 
        log_attendance, register_student
    )
    from email_service import EmailService
    
    init_db()
    email_params = EmailService()
    
    detector = cv2.dnn.readNetFromCaffe("face_detection_model/deploy.prototxt", "face_detection_model/res10_300x300_ssd_iter_140000.caffemodel")
    embedder = cv2.dnn.readNetFromTorch("openface_nn4.small2.v1.t7")
    recognizer = joblib.load("output/recognizer.joblib")
    le = joblib.load("output/le.joblib")
    print("[SUCCESS] Engine Ready.")
except Exception as e:
    print(f"[CRITICAL] Startup failed: {e}")
    sys.exit(1)

# 2. CONFIG
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode=None)

# 3. HIGH-SPEED SHARED STATE
vs = VideoStream(src=0).start()
time.sleep(1.0) 

raw_frame = None
shared_detections = []
frame_lock = threading.Lock()
det_lock = threading.Lock()

# Bunking logic state
current_class_info = None
last_class_check_time = 0
seen_this_class = {} # student_id -> last_seen_time
alerted_students = set() # student_id-class_id

def video_capture_thread():
    global raw_frame, frame_lock
    while True:
        frame = vs.read()
        if frame is not None:
            frame = imutils.resize(frame, width=640)
            with frame_lock:
                raw_frame = frame.copy()
        time.sleep(0.01)

def ai_recognition_thread():
    global raw_frame, shared_detections, frame_lock, det_lock
    global current_class_info, last_class_check_time, seen_this_class, alerted_students
    
    print("[INFO] Neural Link established. Syncing with Schedule...")
    
    while True:
        # Step A: Update Schedule Context (every 10 seconds)
        now = time.time()
        if now - last_class_check_time > 10:
            new_class = get_current_class()
            if not current_class_info or (new_class and new_class['id'] != current_class_info['id']):
                # Reset tracking for new class
                current_class_info = new_class
                seen_this_class = {}
                alerted_students = set()
            elif not new_class:
                current_class_info = None
            last_class_check_time = now

        # Step B: Pick up frame
        frame_to_process = None
        with frame_lock:
            if raw_frame is not None:
                frame_to_process = raw_frame.copy()
        
        if frame_to_process is not None:
            (h, w) = frame_to_process.shape[:2]
            blob = cv2.dnn.blobFromImage(cv2.resize(frame_to_process, (300, 300)), 1.0, (300, 300), (104.0, 177.0, 123.0))
            detector.setInput(blob)
            detections = detector.forward()
            
            new_dets = []
            current_timestamp = datetime.now()
            
            for i in range(0, detections.shape[2]):
                if detections[0, 0, i, 2] > 0.6:
                    box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                    (startX, startY, endX, endY) = box.astype("int")
                    face = frame_to_process[startY:endY, startX:endX]
                    if face.size == 0: continue
                    
                    faceBlob = cv2.dnn.blobFromImage(face, 1.0 / 255, (96, 96), (0, 0, 0), swapRB=True)
                    embedder.setInput(faceBlob)
                    vec = embedder.forward()
                    
                    preds = recognizer.predict_proba(vec)[0]
                    j = np.argmax(preds)
                    proba = preds[j]
                    name = le.classes_[j]
                    
                    status = "Unknown"
                    if proba > 0.45:
                        student = get_student_by_name(name)
                        if student:
                            # Update 'seen' tracking
                            student_id = student['id']
                            seen_this_class[student_id] = current_timestamp
                            
                            if is_student_exempt(student_id):
                                status = "Authorized"
                            else:
                                status = "In Class"
                                # Log present status occasionally
                                if current_class_info:
                                    log_attendance(student_id, current_class_info['id'], "Present")
                        else:
                            status = "Not Registered"

                        new_dets.append({"box": (startX, startY, endX, endY), "name": name, "proba": proba, "status": status})

            # Step C: Bunking Logic (The 10-minute check)
            missing_students = []
            if current_class_info:
                enrolled = get_enrolled_students(current_class_info['id'])
                class_start = datetime.combine(datetime.today(), datetime.strptime(current_class_info['start_time'], "%H:%M").time())
                
                for s in enrolled:
                    s_id = s['id']
                    last_seen = seen_this_class.get(s_id, class_start)
                    
                    # If not seen for 10 minutes
                    if (current_timestamp - last_seen).total_seconds() > 600:
                        missing_students.append({"name": s['name'], "status": "Bunking"})
                        
                        # Trigger Alert
                        alert_key = f"{s_id}-{current_class_info['id']}"
                        if alert_key not in alerted_students:
                            log_attendance(s_id, current_class_info['id'], "Bunking")
                            if email_params.enabled:
                                email_params.send_bunking_alert(
                                    current_class_info['faculty_name'], current_class_info['faculty_email'], 
                                    s['name'], s['registration_number'], current_class_info['name'], 10
                                )
                            alerted_students.add(alert_key)

            with det_lock:
                global shared_detections
                shared_detections = new_dets
            
            # Combine real detections + missing ones for the frontend
            socketio.emit('detections_update', {
                'detections': new_dets + missing_students,
                'class': current_class_info['name'] if current_class_info else "No Active Class"
            })
        
        time.sleep(0.05)

# 4. API & ROUTING
@app.route("/")
def index():
    return send_file('index.html')

@app.route("/video_feed")
def video_feed():
    def generate():
        while True:
            display_frame = None
            with frame_lock:
                if raw_frame is not None:
                    display_frame = raw_frame.copy()
            if display_frame is None:
                time.sleep(0.05)
                continue
            with det_lock:
                for d in shared_detections:
                    (sX, sY, eX, eY) = d["box"]
                    color = (0, 230, 184) if d["status"] != "Bunking" else (0, 0, 255)
                    cv2.rectangle(display_frame, (sX, sY), (eX, eY), color, 2)
                    cv2.putText(display_frame, f"{d['name']} ({d['status']})", (sX, sY-10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)
            (flag, encodedImage) = cv2.imencode(".jpg", display_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encodedImage) + b'\r\n')
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/api/register", methods=["POST"])
def register():
    data = request.json
    res = register_student(data['reg_num'], data['name'], data['faculty_id'])
    return jsonify({"success": bool(res), "id": res})

@app.route("/api/schedule", methods=["GET"])
def get_schedule():
    cur = get_current_class()
    return jsonify(cur if cur else {"message": "No active class"})

if __name__ == "__main__":
    threading.Thread(target=video_capture_thread, daemon=True).start()
    threading.Thread(target=ai_recognition_thread, daemon=True).start()
    port = int(os.environ.get("PORT", 5001))
    socketio.run(app, host="0.0.0.0", port=port, debug=False)
