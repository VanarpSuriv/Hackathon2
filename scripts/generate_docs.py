import os
from pathlib import Path

def setup_docs():
    docs_dir = Path("docs")
    docs_dir.mkdir(exist_ok=True)
    
    arch_doc = """# Architecture Overview
    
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
"""
    
    with open(docs_dir / "architecture.md", "w") as f:
        f.write(arch_doc)

    api_doc = """# API Setup

- Request `/health` to verify the module.
- `POST /enroll` to enroll identities via an image upload and Name string.
- `GET /identities` view list of registered.
- `DELETE /identities/{id}` removes identity.
- Connect to `wss://localhost/ws/webrtc` for real time tracking. 
"""
    with open(docs_dir / "api.md", "w") as f:
        f.write(api_doc)

if __name__ == "__main__":
    setup_docs()
    print("Documentation updated in 'docs/' directory.")
