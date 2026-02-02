
import os
import cv2
import imutils
import time
import joblib
import numpy as np
import threading
import sys
from datetime import datetime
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
    
    # Load Models
    detector = cv2.dnn.readNetFromCaffe("face_detection_model/deploy.prototxt", "face_detection_model/res10_300x300_ssd_iter_140000.caffemodel")
    embedder = cv2.dnn.readNetFromTorch("openface_nn4.small2.v1.t7")
    recognizer = joblib.load("output/recognizer.joblib")
    le = joblib.load("output/le.joblib")
    print("[SUCCESS] AI Models Loaded.")
except Exception as e:
    print(f"[CRITICAL] Startup failed: {e}")
    sys.exit(1)

# 2. CONFIG
app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# 3. HIGH-SPEED SHARED STATE
vs = VideoStream(src=0).start()
print("[INFO] Warming up camera...")
time.sleep(2.0) 

raw_frame = None
shared_detections = []
frame_lock = threading.Lock()
det_lock = threading.Lock()

# Bunking logic state
current_class_info = None
last_class_check_time = 0
seen_this_class = {} 
alerted_students = set() 

def video_capture_thread():
    global raw_frame, frame_lock
    print("[INFO] Capture thread started.")
    while True:
        try:
            frame = vs.read()
            if frame is not None:
                frame = imutils.resize(frame, width=640)
                with frame_lock:
                    raw_frame = frame.copy()
            else:
                time.sleep(0.1)
                continue
        except Exception as e:
            time.sleep(0.1)
        time.sleep(0.01)

def ai_recognition_thread():
    global raw_frame, shared_detections, frame_lock, det_lock
    global current_class_info, last_class_check_time, seen_this_class, alerted_students
    
    print("[INFO] AI logic thread started.")
    
    while True:
        try:
            socket_updates = []
            now_ts = time.time()
            
            # Update Schedule Every 10s
            if now_ts - last_class_check_time > 10:
                new_class = get_current_class()
                if not current_class_info or (new_class and new_class['id'] != current_class_info['id']):
                    current_class_info = new_class
                    seen_this_class = {}
                    alerted_students = set()
                elif not new_class:
                    current_class_info = None
                last_class_check_time = now_ts

            # Process Frame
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
                        location = "Main Corridor"
                        if proba > 0.45:
                            student = get_student_by_name(name)
                            if student:
                                student_id = student['id']
                                seen_this_class[student_id] = current_timestamp
                                status = "Authorized" if is_student_exempt(student_id) else "In Class"
                                if current_class_info:
                                    log_attendance(student_id, current_class_info['id'], "Present")
                            else:
                                status = "Not Registered"

                            # Calculate percentages for frontend
                            pw, ph = w, h # Frame dimensions
                            px = startX / pw * 100
                            py = startY / ph * 100
                            p_w = (endX - startX) / pw * 100
                            p_h = (endY - startY) / ph * 100

                            det_obj = {
                                "id": f"{name}-{int(current_timestamp.timestamp())}",
                                "name": name, 
                                "status": status, 
                                "location": location,
                                "x": px,
                                "y": py,
                                "w": p_w,
                                "h": p_h
                            }
                            
                            new_dets.append({
                                "box": (startX, startY, endX, endY), 
                                **det_obj
                            })
                            socket_updates.append(det_obj)

                # Bunking Detection
                if current_class_info:
                    enrolled = get_enrolled_students(current_class_info['id'])
                    class_start_str = current_class_info['start_time']
                    class_start = datetime.combine(datetime.today(), datetime.strptime(class_start_str, "%H:%M").time())
                    
                    for s in enrolled:
                        s_id = s['id']
                        last_seen = seen_this_class.get(s_id, class_start)
                        if (current_timestamp - last_seen).total_seconds() > 600:
                            socket_updates.append({
                                "id": f"{s['name']}-bunking",
                                "name": s['name'], 
                                "status": "Bunking", 
                                "location": "Unknown Area",
                                "x": 0, "y": 0, "w": 0, "h": 0 # No visual box for bunking if not seen
                            })
                            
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
                    shared_detections = new_dets
                
                socketio.emit('detections_update', {
                    'detections': socket_updates,
                    'class': current_class_info['name'] if current_class_info else "No Active Class"
                })
        except Exception as e:
            print(f"[ERROR] AI Thread: {e}")
            import traceback
            traceback.print_exc()
        time.sleep(0.05)

# 4. API & ROUTING
@app.route("/")
def index():
    return send_file('index.html')

@app.route("/video_feed")
def video_feed():
    def generate():
        while True:
            try:
                display_frame = None
                with frame_lock:
                    if raw_frame is not None:
                        display_frame = raw_frame.copy()
                
                if display_frame is None:
                    time.sleep(0.1)
                    continue

                # Disable server-side drawing since frontend handles it
                # with det_lock:
                #     for d in shared_detections:
                #         (sX, sY, eX, eY) = d["box"]
                #         color = (0, 230, 184) if d["status"] != "Bunking" else (0, 0, 255)
                #         cv2.rectangle(display_frame, (sX, sY), (eX, eY), color, 2)
                #         label = f"{d['name']} ({d['status']}) @ {d['location']}"
                #         cv2.putText(display_frame, label, (sX, sY-10), cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)

                (flag, encodedImage) = cv2.imencode(".jpg", display_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if not flag: continue
                yield(b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encodedImage) + b'\r\n')
            except Exception as e:
                time.sleep(0.1)
    return Response(generate(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.route("/api/occupancy")
def get_occupancy():
    import random
    locations = [
        {"name": "Library", "count": random.randint(40, 60), "capacity": 100},
        {"name": "MPH", "count": random.randint(70, 90), "capacity": 150},
        {"name": "Cafeteria", "count": random.randint(20, 40), "capacity": 200},
        {"name": "Block 1", "count": random.randint(110, 140), "capacity": 200}
    ]
    return jsonify(locations)

@app.route("/api/register", methods=["POST"])
def register():
    try:
        data = request.json
        res = register_student(data['reg_num'], data['name'], data['faculty_id'])
        return jsonify({"success": bool(res), "id": res})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

if __name__ == "__main__":
    t1 = threading.Thread(target=video_capture_thread, daemon=True)
    t2 = threading.Thread(target=ai_recognition_thread, daemon=True)
    t1.start()
    t2.start()
    port = int(os.environ.get("PORT", 5001))
    print(f"\n[ENGINE ONLINE] -> http://localhost:{port}")
    socketio.run(app, host="0.0.0.0", port=port, debug=False, allow_unsafe_werkzeug=True)
