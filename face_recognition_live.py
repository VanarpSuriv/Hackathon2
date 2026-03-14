"""
Face Recognition System - Train & Live Recognition
====================================================
Uses OpenCV's YuNet (detection) + SFace (recognition) from the OpenCV Zoo.

Two-step process:
  1. TRAIN:  Scan dataset/ folder, detect faces, extract embeddings, save database
  2. RECOGNIZE: Open webcam, detect faces, match against database, show names

Usage:
    python face_recognition_live.py              # Train + Live recognition
    python face_recognition_live.py --train-only # Only train / rebuild database
    python face_recognition_live.py --live-only  # Only run live (database must exist)
"""

import cv2
import numpy as np
import os
import sys
import time
import pickle
import argparse
from pathlib import Path


# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════════
DATASET_DIR = "dataset"
DATABASE_FILE = "data/face_database.pkl"
DETECTION_MODEL = "models/face_detection_yunet_2023mar.onnx"
RECOGNITION_MODEL = "models/face_recognition_sface_2021dec.onnx"
DETECTION_THRESHOLD = 0.6
RECOGNITION_THRESHOLD = 0.363   # cosine similarity threshold (SFace recommended)
CAMERA_INDEX = 0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480


# ═══════════════════════════════════════════════════════════════════════════════
# TRAINING: Build face embedding database from dataset/
# ═══════════════════════════════════════════════════════════════════════════════
def train(dataset_dir, detection_model_path, recognition_model_path, output_path):
    """
    Scan the dataset directory structure:
        dataset/
            PersonName/
                img1.jpg
                img2.jpg
            AnotherPerson/
                img1.jpg

    For each image:
        - Detect faces with YuNet
        - Extract 128-D embeddings with SFace
        - Store (name, embedding) pairs
    """
    print("=" * 60)
    print("  TRAINING: Building Face Database")
    print("=" * 60)

    if not os.path.isfile(detection_model_path):
        print(f"[ERROR] Detection model not found: {detection_model_path}")
        sys.exit(1)
    if not os.path.isfile(recognition_model_path):
        print(f"[ERROR] Recognition model not found: {recognition_model_path}")
        sys.exit(1)

    # Initialize models
    detector = cv2.FaceDetectorYN.create(
        model=detection_model_path,
        config="",
        input_size=(320, 320),
        score_threshold=DETECTION_THRESHOLD,
        nms_threshold=0.3,
        top_k=5000
    )

    recognizer = cv2.FaceRecognizerSF.create(
        model=recognition_model_path,
        config=""
    )

    database = []  # list of (name, reg_no, embedding)
    stats = {"total_images": 0, "faces_found": 0, "faces_skipped": 0, "persons": set()}

    dataset_path = Path(dataset_dir)
    if not dataset_path.exists():
        print(f"[ERROR] Dataset directory not found: {dataset_dir}")
        sys.exit(1)

    person_dirs = sorted([d for d in dataset_path.iterdir() if d.is_dir()])
    print(f"\n[INFO] Found {len(person_dirs)} person folders\n")

    for person_dir in person_dirs:
        folder_name = person_dir.name

        # Parse "RegNo-Name" format, or just use the folder name
        if "-" in folder_name:
            parts = folder_name.split("-", 1)
            reg_no = parts[0].strip()
            person_name = parts[1].strip()
        else:
            reg_no = ""
            person_name = folder_name

        if person_name.lower() == "unknown":
            print(f"  [SKIP] Skipping 'unknown' folder")
            continue

        image_files = sorted([
            f for f in person_dir.iterdir()
            if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.bmp', '.webp')
        ])

        if not image_files:
            print(f"  [WARN] No images found for {person_name}")
            continue

        person_embeddings = 0
        print(f"  Processing: {person_name} ({len(image_files)} images)...", end=" ", flush=True)

        for img_file in image_files:
            stats["total_images"] += 1

            img = cv2.imread(str(img_file))
            if img is None:
                continue

            h, w = img.shape[:2]
            detector.setInputSize((w, h))
            _, faces = detector.detect(img)

            if faces is None or len(faces) == 0:
                stats["faces_skipped"] += 1
                continue

            # Process the largest face (most likely the subject)
            if len(faces) > 1:
                # Pick the face with the largest area
                areas = [f[2] * f[3] for f in faces]
                best_idx = int(np.argmax(areas))
                face = faces[best_idx]
            else:
                face = faces[0]

            # Align and crop face for recognition
            aligned_face = recognizer.alignCrop(img, face)

            # Extract embedding (128-D feature vector)
            embedding = recognizer.feature(aligned_face)

            database.append({
                "name": person_name,
                "reg_no": reg_no,
                "embedding": embedding.flatten(),
                "source": str(img_file.name)
            })

            person_embeddings += 1
            stats["faces_found"] += 1

        stats["persons"].add(person_name)
        print(f"✓ {person_embeddings} embeddings extracted")

    # Save database
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "wb") as f:
        pickle.dump(database, f)

    print(f"\n{'=' * 60}")
    print(f"  TRAINING COMPLETE")
    print(f"{'=' * 60}")
    print(f"  Persons enrolled : {len(stats['persons'])}")
    print(f"  Total images     : {stats['total_images']}")
    print(f"  Faces extracted  : {stats['faces_found']}")
    print(f"  Images skipped   : {stats['faces_skipped']} (no face detected)")
    print(f"  Database saved   : {output_path}")
    print(f"  Database size    : {os.path.getsize(output_path) / 1024:.1f} KB")
    print(f"{'=' * 60}\n")

    return database


# ═══════════════════════════════════════════════════════════════════════════════
# RECOGNITION: Live webcam face recognition
# ═══════════════════════════════════════════════════════════════════════════════
def recognize_live(database, detection_model_path, recognition_model_path):
    """
    Open webcam, detect faces, compare embeddings against database,
    and display person name + confidence on screen.
    """
    print("=" * 60)
    print("  LIVE FACE RECOGNITION")
    print("=" * 60)

    if not database:
        print("[ERROR] Database is empty. Train first.")
        sys.exit(1)

    # Extract all embeddings and names for fast matching
    db_names = [entry["name"] for entry in database]
    db_reg_nos = [entry["reg_no"] for entry in database]
    db_embeddings = np.array([entry["embedding"] for entry in database])

    unique_persons = list(set(db_names))
    print(f"[INFO] Loaded {len(database)} embeddings for {len(unique_persons)} persons:")
    for p in sorted(unique_persons):
        count = db_names.count(p)
        print(f"       - {p}: {count} embeddings")

    # Initialize models
    detector = cv2.FaceDetectorYN.create(
        model=detection_model_path,
        config="",
        input_size=(FRAME_WIDTH, FRAME_HEIGHT),
        score_threshold=DETECTION_THRESHOLD,
        nms_threshold=0.3,
        top_k=5000
    )

    recognizer = cv2.FaceRecognizerSF.create(
        model=recognition_model_path,
        config=""
    )

    # Open camera
    print(f"\n[INFO] Opening camera {CAMERA_INDEX}...")
    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        print(f"[ERROR] Cannot open camera {CAMERA_INDEX}")
        sys.exit(1)

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)

    actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    print(f"[INFO] Camera opened: {actual_w}x{actual_h}")
    print(f"[INFO] Recognition threshold: {RECOGNITION_THRESHOLD}")
    print(f"\n[INFO] Press 'q' to quit\n")

    # Color palette for different persons
    COLORS = [
        (0, 255, 0),    # Green
        (255, 128, 0),   # Blue-ish
        (0, 255, 255),  # Yellow
        (255, 0, 255),  # Magenta
        (255, 255, 0),  # Cyan
        (128, 255, 0),  # Light green
        (0, 128, 255),  # Orange
        (255, 0, 128),  # Pink
    ]
    person_colors = {}
    for i, p in enumerate(sorted(unique_persons)):
        person_colors[p] = COLORS[i % len(COLORS)]

    UNKNOWN_COLOR = (0, 0, 255)  # Red for unknown
    TEXT_BG = (0, 0, 0)

    frame_count = 0
    fps_start = time.time()
    fps = 0.0

    while True:
        ret, frame = cap.read()
        if not ret:
            continue

        frame_count += 1
        h, w = frame.shape[:2]
        detector.setInputSize((w, h))

        # Detect faces
        _, faces = detector.detect(frame)

        recognized_faces = []

        if faces is not None:
            for face in faces:
                x, y, fw, fh = int(face[0]), int(face[1]), int(face[2]), int(face[3])
                det_confidence = face[14]

                # Align and extract embedding
                try:
                    aligned = recognizer.alignCrop(frame, face)
                    query_embedding = recognizer.feature(aligned).flatten()
                except Exception:
                    continue

                # Compare against all database embeddings using cosine similarity
                best_score = -1.0
                best_name = "Unknown"
                best_reg = ""

                for i in range(len(db_embeddings)):
                    score = recognizer.match(
                        query_embedding.reshape(1, -1),
                        db_embeddings[i].reshape(1, -1),
                        cv2.FaceRecognizerSF_FR_COSINE
                    )
                    if score > best_score:
                        best_score = score
                        best_name = db_names[i]
                        best_reg = db_reg_nos[i]

                # Determine if recognized or unknown
                if best_score < RECOGNITION_THRESHOLD:
                    display_name = "Unknown"
                    color = UNKNOWN_COLOR
                    match_pct = 0.0
                else:
                    display_name = best_name
                    color = person_colors.get(best_name, (0, 255, 0))
                    match_pct = best_score * 100

                recognized_faces.append(display_name)

                # ── Draw bounding box ──────────────────────────────────
                cv2.rectangle(frame, (x, y), (x + fw, y + fh), color, 2)

                # Draw corner accents for style
                corner_len = min(fw, fh) // 5
                thick = 3
                # Top-left
                cv2.line(frame, (x, y), (x + corner_len, y), color, thick)
                cv2.line(frame, (x, y), (x, y + corner_len), color, thick)
                # Top-right
                cv2.line(frame, (x + fw, y), (x + fw - corner_len, y), color, thick)
                cv2.line(frame, (x + fw, y), (x + fw, y + corner_len), color, thick)
                # Bottom-left
                cv2.line(frame, (x, y + fh), (x + corner_len, y + fh), color, thick)
                cv2.line(frame, (x, y + fh), (x, y + fh - corner_len), color, thick)
                # Bottom-right
                cv2.line(frame, (x + fw, y + fh), (x + fw - corner_len, y + fh), color, thick)
                cv2.line(frame, (x + fw, y + fh), (x + fw, y + fh - corner_len), color, thick)

                # ── Draw name label ────────────────────────────────────
                if display_name != "Unknown":
                    label = f"{display_name} ({match_pct:.0f}%)"
                else:
                    label = "Unknown"

                label_size, baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                label_y = max(y - 12, label_size[1] + 8)

                # Background rectangle for text
                cv2.rectangle(frame,
                              (x, label_y - label_size[1] - 8),
                              (x + label_size[0] + 8, label_y + baseline),
                              color, cv2.FILLED)
                cv2.putText(frame, label, (x + 4, label_y - 2),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

                # ── Draw registration number below box ─────────────────
                if best_reg and display_name != "Unknown":
                    reg_label = f"Reg: {best_reg}"
                    cv2.putText(frame, reg_label, (x, y + fh + 18),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1)

                # ── Draw facial landmarks ──────────────────────────────
                for k in range(5):
                    lx, ly = int(face[4 + k * 2]), int(face[5 + k * 2])
                    cv2.circle(frame, (lx, ly), 2, (0, 255, 255), -1)

        # ── FPS calculation ───────────────────────────────────────────
        elapsed = time.time() - fps_start
        if elapsed >= 1.0:
            fps = frame_count / elapsed
            frame_count = 0
            fps_start = time.time()

        # ── HUD Overlay ───────────────────────────────────────────────
        num_faces = len(recognized_faces) if faces is not None else 0

        hud_lines = [
            f"FPS: {fps:.1f}",
            f"Faces: {num_faces}",
        ]

        # Draw semi-transparent HUD background
        overlay = frame.copy()
        cv2.rectangle(overlay, (5, 5), (200, 60), (0, 0, 0), cv2.FILLED)
        cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

        for i, line in enumerate(hud_lines):
            cv2.putText(frame, line, (12, 25 + i * 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 200), 1)

        # ── Display ───────────────────────────────────────────────────
        cv2.imshow("Face Recognition - Live", frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or key == 27:
            break

    cap.release()
    cv2.destroyAllWindows()
    print("[INFO] Recognition stopped.")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(description="Face Recognition: Train + Live")
    parser.add_argument("--train-only", action="store_true", help="Only train, don't start live")
    parser.add_argument("--live-only", action="store_true", help="Only run live (database must exist)")
    parser.add_argument("--dataset", type=str, default=DATASET_DIR, help="Dataset directory path")
    parser.add_argument("--camera", type=int, default=CAMERA_INDEX, help="Camera index")
    parser.add_argument("--threshold", type=float, default=RECOGNITION_THRESHOLD,
                        help="Recognition cosine similarity threshold")
    args = parser.parse_args()

    camera_idx = args.camera
    rec_threshold = args.threshold

    database = None

    # ── TRAIN ─────────────────────────────────────────────────────────
    if not args.live_only:
        database = train(
            dataset_dir=args.dataset,
            detection_model_path=DETECTION_MODEL,
            recognition_model_path=RECOGNITION_MODEL,
            output_path=DATABASE_FILE
        )

    # ── LOAD if live-only ─────────────────────────────────────────────
    if args.live_only or args.train_only:
        if args.train_only:
            print("[INFO] Training complete. Run with --live-only to start recognition.")
            return

        if not os.path.isfile(DATABASE_FILE):
            print(f"[ERROR] Database file not found: {DATABASE_FILE}")
            print("Run without --live-only to train first.")
            sys.exit(1)

        with open(DATABASE_FILE, "rb") as f:
            database = pickle.load(f)

    # ── LIVE RECOGNITION ──────────────────────────────────────────────
    if database is not None:
        recognize_live(
            database=database,
            detection_model_path=DETECTION_MODEL,
            recognition_model_path=RECOGNITION_MODEL
        )


if __name__ == "__main__":
    main()
