# Architecture Overview
    
## Face Recognition Pipeline
The new system is built primarily on Python 3.10 and FastAPI. It introduces:
1. **Camera Manager**: Thread safe `queue.Queue` background capture.
2. **Recognition Engine**:
   - `FaceDetection` (RetinaFace/YOLO)
   - `LivenessValidator` (Anti-spoofing)
   - `FeatureExtractor` (ArcFace 512-D)
   - `IdentityDatabase` (FAISS IVF-PQ)
3. **HTTP / WebRTC**:
   - WebRTC via `aiortc` for real-time video overlay and spoof detection.
   - Pydantic models handling standard `/enroll` and `/consent` actions.

## Security
We enforce AES-256-GCM encryption on the FAISS Index (`index.enc`) and the serialized Embeddings files using `crypto.fernet`.
