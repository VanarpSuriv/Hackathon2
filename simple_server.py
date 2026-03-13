import os
import cv2
import imutils
import time
import joblib
import numpy as np
from flask import Flask, Response
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# Load serialized face detector
print("[INFO] loading face detector...")
protoPath = "face_detection_model/deploy.prototxt"
modelPath = "face_detection_model/res10_300x300_ssd_iter_140000.caffemodel"
detector = cv2.dnn.readNetFromCaffe(protoPath, modelPath)

# Load serialized face embedding model
print("[INFO] loading face recognizer...")
embedder = cv2.dnn.readNetFromTorch("openface_nn4.small2.v1.t7")

# Load the trained face recognition model and label encoder (JOBLIB)
print("[INFO] loading trained model...")
recognizer = joblib.load("output/recognizer.joblib")
le = joblib.load("output/le.joblib")

# Initialize camera
print("[INFO] initializing camera...")
vs = cv2.VideoCapture(0, cv2.CAP_DSHOW)
vs.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
vs.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
vs.set(cv2.CAP_PROP_FPS, 30)
vs.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
vs.set(cv2.CAP_PROP_BRIGHTNESS, 128)

# Warm up camera
print("[INFO] warming up camera...")
for i in range(30):
    vs.read()
time.sleep(2.0)
print("[INFO] camera ready!")

def generate_frames():
    """Generate frames with face recognition - EXACT logic from recognize_video.py"""
    while True:
        ret, frame = vs.read()
        
        if not ret or frame is None:
            continue

        frame = imutils.resize(frame, width=600)
        (h, w) = frame.shape[:2]

        # Face detection blob
        imageBlob = cv2.dnn.blobFromImage(
            cv2.resize(frame, (300, 300)),
            1.0,
            (300, 300),
            (104.0, 177.0, 123.0),
            swapRB=False,
            crop=False
        )

        detector.setInput(imageBlob)
        detections = detector.forward()

        for i in range(0, detections.shape[2]):
            confidence = detections[0, 0, i, 2]

            if confidence > 0.5:
                box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
                (startX, startY, endX, endY) = box.astype("int")

                face = frame[startY:endY, startX:endX]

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

                text = f"{name}: {proba * 100:.2f}%"
                y = startY - 10 if startY - 10 > 10 else startY + 10

                cv2.rectangle(frame, (startX, startY), (endX, endY),
                              (0, 0, 255), 2)
                cv2.putText(frame, text, (startX, y),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 2)

        # Encode frame
        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ret:
            continue
            
        frame_bytes = buffer.tobytes()
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

@app.route('/')
def index():
    return '''
    <html>
    <head><title>Face Recognition</title></head>
    <body style="margin:0; background:#000; display:flex; justify-content:center; align-items:center; height:100vh;">
        <img src="/video_feed" style="max-width:100%; max-height:100%;">
    </body>
    </html>
    '''

@app.route('/video_feed')
def video_feed():
    return Response(generate_frames(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5001))
    print(f"\n[SERVER ONLINE] -> http://localhost:{port}")
    print(f"[VIDEO FEED] -> http://localhost:{port}/video_feed")
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True)
