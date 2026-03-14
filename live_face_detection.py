"""
Live Face Detection with Modern YuNet Model
=============================================
Runs real-time face detection on your webcam using OpenCV's built-in
FaceDetectorYN API with the YuNet ONNX model from the OpenCV Zoo.

Features:
- Real-time face bounding boxes with confidence scores
- Facial landmark overlay (eyes, nose, mouth corners)
- FPS counter
- Press 'q' to quit

Usage:
    python live_face_detection.py
    python live_face_detection.py --camera 1        # Use camera index 1
    python live_face_detection.py --width 1280 --height 720  # HD resolution
"""

import cv2
import argparse
import time
import sys
import os


def main():
    parser = argparse.ArgumentParser(description="Live Face Detection with YuNet")
    parser.add_argument("--camera", type=int, default=0, help="Camera device index (default: 0)")
    parser.add_argument("--width", type=int, default=640, help="Frame width")
    parser.add_argument("--height", type=int, default=480, help="Frame height")
    parser.add_argument("--confidence", type=float, default=0.7, help="Detection confidence threshold")
    parser.add_argument("--model", type=str, default="models/face_detection_yunet_2023mar.onnx",
                        help="Path to YuNet ONNX model")
    args = parser.parse_args()

    # ── Validate model exists ─────────────────────────────────────────────
    if not os.path.isfile(args.model):
        print(f"[ERROR] Model not found at: {args.model}")
        print("Please run the download first or specify the correct --model path.")
        sys.exit(1)

    # ── Initialize Camera ─────────────────────────────────────────────────
    print(f"[INFO] Opening camera {args.camera}...")
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open camera {args.camera}")
        print("Troubleshooting:")
        print("  - Make sure no other app is using the camera")
        print("  - Try a different camera index: --camera 1")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"[INFO] Camera opened: {actual_w}x{actual_h}")

    # ── Initialize YuNet Face Detector ────────────────────────────────────
    print(f"[INFO] Loading YuNet model from: {args.model}")
    detector = cv2.FaceDetectorYN.create(
        model=args.model,
        config="",
        input_size=(actual_w, actual_h),
        score_threshold=args.confidence,
        nms_threshold=0.3,
        top_k=5000
    )
    print(f"[INFO] YuNet detector initialized (confidence threshold: {args.confidence})")

    # ── Color palette ─────────────────────────────────────────────────────
    BOX_COLOR = (0, 255, 0)         # Green bounding box
    LANDMARK_COLOR = (0, 255, 255)  # Yellow landmarks
    TEXT_BG_COLOR = (0, 0, 0)       # Black text background
    TEXT_COLOR = (255, 255, 255)    # White text
    FPS_COLOR = (0, 200, 255)       # Orange FPS counter

    # ── Main loop ─────────────────────────────────────────────────────────
    print(f"[INFO] Starting live detection... Press 'q' to quit.")
    frame_count = 0
    fps_start = time.time()
    fps = 0.0

    while True:
        ret, frame = cap.read()
        if not ret:
            print("[WARN] Failed to grab frame, retrying...")
            continue

        frame_count += 1

        # Update input size if frame dimensions changed
        h, w = frame.shape[:2]
        detector.setInputSize((w, h))

        # ── Detect faces ──────────────────────────────────────────────
        _, faces = detector.detect(frame)

        num_faces = 0
        if faces is not None:
            num_faces = len(faces)
            for face in faces:
                # YuNet returns: [x, y, w, h, x_re, y_re, x_le, y_le, x_nt, y_nt, x_rcm, y_rcm, x_lcm, y_lcm, score]
                # re=right eye, le=left eye, nt=nose tip, rcm=right corner mouth, lcm=left corner mouth
                x, y, fw, fh = int(face[0]), int(face[1]), int(face[2]), int(face[3])
                confidence = face[14]

                # Draw bounding box
                cv2.rectangle(frame, (x, y), (x + fw, y + fh), BOX_COLOR, 2)

                # Draw confidence label with background
                label = f"Face {confidence:.0%}"
                label_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
                label_y = max(y - 10, label_size[1] + 5)
                cv2.rectangle(frame,
                              (x, label_y - label_size[1] - 5),
                              (x + label_size[0] + 4, label_y + baseline - 2),
                              TEXT_BG_COLOR, cv2.FILLED)
                cv2.putText(frame, label, (x + 2, label_y),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, TEXT_COLOR, 1)

                # Draw facial landmarks (5 points)
                landmarks = [
                    (int(face[4]), int(face[5])),   # Right eye
                    (int(face[6]), int(face[7])),   # Left eye
                    (int(face[8]), int(face[9])),   # Nose tip
                    (int(face[10]), int(face[11])), # Right mouth corner
                    (int(face[12]), int(face[13])), # Left mouth corner
                ]
                for lx, ly in landmarks:
                    cv2.circle(frame, (lx, ly), 3, LANDMARK_COLOR, -1)

        # ── Calculate FPS ─────────────────────────────────────────────
        elapsed = time.time() - fps_start
        if elapsed >= 1.0:
            fps = frame_count / elapsed
            frame_count = 0
            fps_start = time.time()

        # ── Draw HUD overlay ──────────────────────────────────────────
        hud_texts = [
            f"FPS: {fps:.1f}",
            f"Faces: {num_faces}",
            f"Resolution: {w}x{h}"
        ]
        for i, text in enumerate(hud_texts):
            y_pos = 25 + i * 25
            cv2.putText(frame, text, (10, y_pos),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 3)
            cv2.putText(frame, text, (10, y_pos),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, FPS_COLOR, 1)

        # ── Show frame ────────────────────────────────────────────────
        cv2.imshow("Face Recognition Pipeline - Live Detection", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == 27:  # q or ESC
            break

    # ── Cleanup ───────────────────────────────────────────────────────────
    print("[INFO] Shutting down...")
    cap.release()
    cv2.destroyAllWindows()
    print("[INFO] Done.")


if __name__ == "__main__":
    main()
