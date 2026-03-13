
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
camera_cap = None
raw_frame = None
shared_detections = []
frame_lock = threading.Lock()
det_lock = threading.Lock()
camera_ready = threading.Event()

# Bunking logic state
current_class_info = None
last_class_check_time = 0
seen_this_class = {} 
alerted_students = set() 

def init_camera():
    """Initialize camera with optimal settings"""
    global camera_cap
    print("[INFO] Initializing camera...")
    
    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    
    if not cap.isOpened():
        print("[ERROR] Cannot open camera")
        return None
    
    # Set properties
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    
    # Enable auto exposure and set brightness
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
    cap.set(cv2.CAP_PROP_BRIGHTNESS, 128)
    cap.set(cv2.CAP_PROP_CONTRAST, 128)
    
    # Warm up camera - wait for proper exposure
    print("[INFO] Warming up camera (waiting for exposure adjustment)...")
    warmup_start = time.time()
    for i in range(100):
        ret, frame = cap.read()
        if ret and frame is not None:
            mean_brightness = frame.mean()
            if i % 20 == 0:
                print(f"[INFO] Warmup frame {i}, brightness: {mean_brightness:.1f}")
            # Wait until camera has adjusted (brightness > 20)
            if mean_brightness > 20 and i > 30:
                print(f"[INFO] Camera ready after {time.time()-warmup_start:.1f}s")
                break
        time.sleep(0.05)
    
    print("[INFO] Camera initialized successfully")
    return cap

def video_capture_thread():
    global raw_frame, frame_lock, camera_cap
    print("[INFO] Capture thread started.")
    
    camera_cap = init_camera()
    if camera_cap is None:
        return
    
    camera_ready.set()
    frame_count = 0
    
    while True:
        try:
            ret, frame = camera_cap.read()
            if ret and frame is not None and frame.size > 0:
                with frame_lock:
                    raw_frame = frame.copy()
                frame_count += 1
            else:
                print(f"[WARN] Failed to read frame")
                time.sleep(0.1)
                
            time.sleep(0.001)  # Minimal sleep
        except Exception as e:
            print(f"[ERROR] Capture: {e}")
            time.sleep(0.1)

def ai_recognition_thread():
    global raw_frame, shared_detections, frame_lock, det_lock
    global current_class_info, last_class_check_time, seen_this_class, alerted_students
    
    print("[INFO] AI logic thread started.")
    
    # Wait for camera to be ready
    camera_ready.wait(timeout=10)
    print("[INFO] Camera ready, starting recognition...")
    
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
                frame_to_process = imutils.resize(frame_to_process, width=600)
                (h, w) = frame_to_process.shape[:2]

                # Face detection blob
                imageBlob = cv2.dnn.blobFromImage(
                    cv2.resize(frame_to_process, (300, 300)),
                    1.0,
                    (300, 300),
                    (104.0, 177.0, 123.0),
                    swapRB=False,
                    crop=False
                )

                detector.setInput(imageBlob)
                detections = detector.forward()
                
                new_dets = []
                current_timestamp = datetime.now()
                
                for i in range(0, detections.shape[2]):
                    confidence = detections[0, 0, i, 2]

                    if confidence > 0.5:
                        box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                        (startX, startY, endX, endY) = box.astype("int")

                        face = frame_to_process[startY:endY, startX:endX]

                        if face.size == 0:
                            continue

                        (fH, fW) = face.shape[:2]
                        if fW < 20 or fH < 20:
                            continue

                        # Face embedding
                        faceBlob = cv2.dnn.blobFromImage(
                            face,
                            1.0 / 255,
                            (96, 96),
                            (0, 0, 0),
                            swapRB=True,
                            crop=False
                        )
                        embedder.setInput(faceBlob)
                        vec = embedder.forward()

                        # Prediction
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
                            pw, ph = w, h
                            px = startX / pw * 100
                            py = startY / ph * 100
                            p_w = (endX - startX) / pw * 100
                            p_h = (endY - startY) / ph * 100

                            det_obj = {
                                "id": f"{name}-{int(current_timestamp.timestamp())}",
                                "name": name, 
                                "status": status, 
                                "location": location,
                                "confidence": f"{proba * 100:.2f}%",
                                "x": px,
                                "y": py,
                                "w": p_w,
                                "h": p_h
                            }
                            
                            new_dets.append({
                                "box": (startX, startY, endX, endY), 
                                "proba": proba,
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
                                "x": 0, "y": 0, "w": 0, "h": 0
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
        # Wait for camera
        camera_ready.wait(timeout=10)
        
        while True:
            try:
                display_frame = None
                with frame_lock:
                    if raw_frame is not None:
                        display_frame = raw_frame.copy()
                
                if display_frame is None:
                    time.sleep(0.033)
                    continue

                # Resize for display
                display_frame = imutils.resize(display_frame, width=600)
                (h, w) = display_frame.shape[:2]

                # Draw detections (same as recognize_video.py)
                with det_lock:
                    for d in shared_detections:
                        (startX, startY, endX, endY) = d["box"]
                        proba = d.get("proba", 0)
                        name = d["name"]
                        
                        # Draw rectangle
                        cv2.rectangle(display_frame, (startX, startY), (endX, endY), (0, 0, 255), 2)
                        
                        # Draw text label
                        text = f"{name}: {proba * 100:.2f}%"
                        y = startY - 10 if startY - 10 > 10 else startY + 10
                        cv2.putText(display_frame, text, (startX, y),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 2)

                # Encode frame
                (flag, encodedImage) = cv2.imencode(".jpg", display_frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
                
                if not flag:
                    continue
                
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + bytearray(encodedImage) + b'\r\n')
                
            except GeneratorExit:
                break
            except Exception as e:
                print(f"[ERROR] Video feed: {e}")
                time.sleep(0.033)
                
    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')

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

@app.route("/api/reports/generate", methods=["POST"])
def generate_report():
    try:
        from excels import generate_attendance_excel
        data = request.json
        report_type = data.get('type', 'daily')
        date_filter = data.get('date', None)
        
        filepath = generate_attendance_excel(report_type, date_filter)
        return jsonify({"success": True, "filepath": filepath, "filename": os.path.basename(filepath)})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})

@app.route("/api/reports/download/<filename>")
def download_report(filename):
    try:
        return send_from_directory('reports', filename, as_attachment=True)
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route("/api/reports/pdf", methods=["POST"])
def generate_pdf_report():
    try:
        from reportlab.lib.pagesizes import letter, A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.units import inch
        
        data = request.json
        report_type = data.get('type', 'daily')
        date_filter = data.get('date', datetime.now().strftime('%Y-%m-%d'))
        
        # Create reports directory
        os.makedirs('reports', exist_ok=True)
        filename = f"{report_type}_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        filepath = os.path.join('reports', filename)
        
        # Create PDF
        doc = SimpleDocTemplate(filepath, pagesize=A4)
        elements = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1e40af'),
            spaceAfter=30,
            alignment=1
        )
        title = Paragraph(f"{report_type.upper()} ATTENDANCE REPORT", title_style)
        elements.append(title)
        elements.append(Spacer(1, 0.2*inch))
        
        # Date info
        date_para = Paragraph(f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal'])
        elements.append(date_para)
        elements.append(Spacer(1, 0.3*inch))
        
        # Get data from database
        db = get_db()
        if report_type == 'daily':
            query = """
                SELECT s.registration_number, s.name, c.name, a.status, a.timestamp
                FROM attendance a
                JOIN students s ON a.student_id = s.id
                JOIN classes c ON a.class_id = c.id
                WHERE DATE(a.timestamp) = ?
                ORDER BY a.timestamp DESC
            """
            rows = db.execute(query, (date_filter,)).fetchall()
            table_data = [['Reg No', 'Name', 'Class', 'Status', 'Time']]
            for row in rows:
                table_data.append([row[0], row[1], row[2], row[3], row[4][:16]])
        else:
            query = """
                SELECT s.registration_number, s.name, 
                       COUNT(CASE WHEN a.status = 'Present' THEN 1 END) as present,
                       COUNT(CASE WHEN a.status = 'Bunking' THEN 1 END) as bunking
                FROM students s
                LEFT JOIN attendance a ON s.id = a.student_id
                GROUP BY s.id
            """
            rows = db.execute(query).fetchall()
            table_data = [['Reg No', 'Name', 'Present', 'Bunking']]
            for row in rows:
                table_data.append([row[0], row[1], str(row[2]), str(row[3])])
        
        # Create table
        table = Table(table_data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1e40af')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        elements.append(table)
        doc.build(elements)
        
        return jsonify({"success": True, "filepath": filepath, "filename": filename})
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"success": False, "error": str(e)})

@app.route("/api/reports/send-email", methods=["POST"])
def send_report_email_api():
    try:
        from excels import send_report_email
        data = request.json
        filepath = data.get('filepath')
        email = data.get('email')
        
        success = send_report_email(filepath, email)
        return jsonify({"success": success})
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
