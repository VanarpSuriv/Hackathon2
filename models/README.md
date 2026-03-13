# Models Directory

This directory stores the deep learning models used by the face recognition pipeline.

## Required Models

### Face Detection
- **RetinaFace** (recommended): `retinaface.onnx`
- **YOLO-face** (alternative): `yoloface.onnx`

### Feature Extraction
- **ArcFace** (recommended): `arcface_r100.onnx`
- **AdaFace** (alternative): `adaface.onnx`

### Liveness Detection
- **Liveness Detector**: `liveness_detector.onnx`

## Model Sources

Download pre-trained ONNX models from:
- RetinaFace: [ONNX Model Zoo](https://github.com/onnx/models)
- ArcFace: [InsightFace](https://github.com/deepinsight/insightface)
- Liveness: [Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing)

## Model Format

All models must be in ONNX format for compatibility with ONNX Runtime.

## Security Note

Model files are excluded from version control (.gitignore).
Store models securely and verify checksums after download.
