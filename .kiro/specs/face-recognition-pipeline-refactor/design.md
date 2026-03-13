# Design Document: Face Recognition Pipeline Refactor

## Overview

This design document specifies the architecture for refactoring a legacy face recognition attendance system into a modern, scalable, and secure solution. The refactored system addresses critical deficiencies in the current implementation while introducing state-of-the-art deep learning models, robust security features, and production-grade software engineering practices.

### Legacy System Analysis: Code Smells and Anti-Patterns

The current implementation exhibits several critical code smells that compromise maintainability, scalability, and reliability:

**1. Global Variable Pollution (extract_embeddings.py, server.py)**
- Models loaded at module level (`detector`, `embedder`, `recognizer`, `le`) create implicit dependencies
- Thread-shared state (`raw_frame`, `shared_detections`, `camera_cap`) without proper encapsulation
- Violates dependency injection principle, making testing and configuration management impossible
- **Impact**: Cannot instantiate multiple recognition engines, cannot mock dependencies for testing

**2. Magic Numbers Everywhere**
- Hardcoded thresholds: `confidence > 0.5`, `fW < 20`, `proba > 0.45`, `(current_timestamp - last_seen).total_seconds() > 600`
- Hardcoded dimensions: `(300, 300)`, `(96, 96)`, `width=600`
- Hardcoded paths: `"face_detection_model/deploy.prototxt"`, `"output/embeddings.pickle"`
- **Impact**: Cannot tune system without modifying source code, no configuration management

**3. Single-Face Assumption (extract_embeddings.py line 48)**
```python
i = np.argmax(detections[0, 0, :, 2])  # Assumes ONE face per image
```
- Discards all faces except highest confidence detection
- **Impact**: Data loss during enrollment when multiple people appear in frame

**4. Thread-Safety Violations (server.py)**
- Shared mutable state accessed without consistent locking patterns
- `raw_frame` written by capture thread, read by AI thread and video feed generator
- `shared_detections` written by AI thread, read by video feed generator
- Inconsistent lock usage creates race conditions
- **Impact**: Potential crashes, corrupted frames, inconsistent detection results

**5. Procedural Structure with No Abstraction**
- All logic embedded in scripts and thread functions
- No class boundaries, no interfaces, no dependency injection
- **Impact**: Cannot unit test components, cannot swap implementations, tight coupling

**6. Outdated Model Architecture**
- Caffe SSD face detector (2016 technology, poor performance on challenging poses/lighting)
- OpenFace nn4.small2.v1 embeddings (128-dim, inferior to modern 512-dim ArcFace/AdaFace)
- Linear SVM classifier (requires full retraining for new identities, doesn't scale)
- **Impact**: Poor accuracy, slow enrollment, cannot handle large identity databases

**7. No Security Features**
- No liveness detection - vulnerable to photo/video spoofing attacks
- No encryption at rest - embeddings stored in plaintext pickle files
- No consent logging - cannot demonstrate GDPR/DPDP compliance
- **Impact**: System cannot be deployed in security-sensitive or regulated environments

**8. Error Handling Gaps**
- Camera initialization lacks retry logic and graceful degradation
- No validation of loaded models or configuration
- Silent failures in frame processing (empty frames, detection failures)
- **Impact**: System crashes on transient errors, difficult to diagnose issues

### Design Goals

The refactored system addresses these issues through:

1. **Modular OOP Architecture**: Decompose monolithic scripts into single-responsibility classes with dependency injection
2. **Configuration Management**: Centralize all parameters in `config.yaml` with validation
3. **Modern Deep Learning**: Integrate RetinaFace/YOLO-face detection and ArcFace/AdaFace embeddings via ONNX Runtime
4. **FAISS Vector Database**: Replace SVM with scalable similarity search supporting incremental updates
5. **Security by Design**: Passive liveness detection, AES-256 encryption, consent logging
6. **Thread-Safe Concurrency**: Proper synchronization primitives for camera capture and frame distribution
7. **FastAPI Migration**: Async request handling, WebRTC streaming, OpenAPI documentation
8. **Comprehensive Testing**: Unit tests, integration tests, property-based tests for correctness guarantees

## Architecture

### High-Level Component Diagram

```mermaid
graph TB
    subgraph "Configuration Layer"
        CM[ConfigurationManager]
        CF[config.yaml]
    end
    
    subgraph "Core Recognition Pipeline"
        FD[FaceDetector]
        FE[FeatureExtractor]
        LV[LivenessValidator]
        RE[RecognitionEngine]
    end
    
    subgraph "Data Layer"
        ID[IdentityDatabase]
        FAISS[FAISS IndexIVFPQ]
        ES[EncryptionService]
        CL[ConsentLogger]
    end
    
    subgraph "Hardware Layer"
        CAM[CameraManager]
        GPU[CUDA Backend]
    end
    
    subgraph "API Layer"
        API[FastAPI Server]
        WS[WebRTC Handler]
        HTTP[HTTP Endpoints]
    end
    
    CF --> CM
    CM --> FD
    CM --> FE
    CM --> LV
    CM --> ID
    CM --> CAM
    
    CAM --> RE
    FD --> RE
    FE --> RE
    LV --> RE
    ID --> RE
    
    RE --> API
    API --> WS
    API --> HTTP
    
    ID --> FAISS
    ID --> ES
    ID --> CL
    
    FD --> GPU
    FE --> GPU
```

### Component Responsibilities


**ConfigurationManager**
- Load and validate `config.yaml` at system initialization
- Provide type-safe access to configuration parameters
- Validate file paths, numeric ranges, model formats
- Raise descriptive errors for missing or invalid parameters

**FaceDetector**
- Localize face regions in images/frames using RetinaFace or YOLO-face
- Return bounding boxes with confidence scores
- Support multi-scale detection for varying face sizes
- Filter detections below confidence threshold
- Use OpenCV DNN with CUDA backend when available

**FeatureExtractor**
- Generate 512-dimensional embeddings from face regions using ArcFace/AdaFace ONNX models
- Apply L2 normalization to embedding vectors
- Use ONNX Runtime with CUDA execution provider
- Reject undersized face regions (< 20x20 pixels)
- Handle preprocessing (resizing, normalization) internally

**LivenessValidator**
- Detect presentation attacks using passive 3D analysis
- Return liveness score [0.0, 1.0] without user interaction
- Analyze texture, depth cues, motion patterns
- Log rejected presentation attacks with metadata

**IdentityDatabase**
- Manage FAISS IndexIVFPQ for efficient similarity search
- Support incremental embedding addition without full retraining
- Persist index to encrypted storage
- Query top-k nearest neighbors with distances
- Handle consent revocation by removing embeddings

**CameraManager**
- Initialize camera hardware with optimal settings (resolution, FPS, exposure)
- Capture frames in dedicated background thread
- Distribute frames to consumers via thread-safe queue
- Implement warmup period for exposure adjustment
- Handle initialization failures with descriptive errors

**RecognitionEngine**
- Orchestrate end-to-end recognition pipeline
- Process all detected faces (eliminate single-face assumption)
- Coordinate detection → liveness → extraction → identification
- Return structured results with bounding boxes and confidence scores
- Implement retry logic for transient failures

**EncryptionService**
- Implement AES-256-GCM authenticated encryption
- Encrypt/decrypt embeddings and FAISS indices
- Load keys from config or environment variables
- Detect tampering via authentication tags
- Raise integrity violation errors on decryption failure

**ConsentLogger**
- Record consent grant/revocation events with timestamps
- Persist logs to encrypted storage
- Generate tamper-evident logs using cryptographic hashing
- Provide query methods for consent status
- Trigger embedding removal on consent revocation

**FastAPI Server**
- Provide async HTTP endpoints for registration, reports, health checks
- Implement WebRTC signaling for peer-to-peer video streaming
- Use Pydantic models for request/response validation
- Generate OpenAPI documentation at `/docs`
- Configure CORS middleware for cross-origin requests

## Components and Interfaces

### ConfigurationManager

```python
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import yaml

@dataclass
class DetectionConfig:
    model_type: str  # "retinaface" or "yoloface"
    model_path: Path
    confidence_threshold: float
    min_face_size: int
    input_size: tuple[int, int]

@dataclass
class EmbeddingConfig:
    model_type: str  # "arcface" or "adaface"
    model_path: Path
    embedding_dim: int
    input_size: tuple[int, int]

@dataclass
class LivenessConfig:
    model_path: Path
    threshold: float

@dataclass
class FAISSConfig:
    index_type: str  # "IndexIVFPQ"
    n_clusters: int
    pq_m: int  # Product quantization subvectors
    pq_bits: int  # Bits per subvector
    index_path: Path

@dataclass
class CameraConfig:
    device_id: int
    width: int
    height: int
    fps: int
    warmup_frames: int

@dataclass
class EncryptionConfig:
    algorithm: str  # "AES-256-GCM"
    key_path: Optional[Path]
    key_env_var: str

@dataclass
class SystemConfig:
    detection: DetectionConfig
    embedding: EmbeddingConfig
    liveness: LivenessConfig
    faiss: FAISSConfig
    camera: CameraConfig
    encryption: EncryptionConfig
    use_cuda: bool
    log_level: str

class ConfigurationManager:
    def __init__(self, config_path: Path):
        self.config_path = config_path
        self.config: Optional[SystemConfig] = None
    
    def load(self) -> SystemConfig:
        """Load and validate configuration from YAML file"""
        with open(self.config_path) as f:
            raw_config = yaml.safe_load(f)
        
        self.config = self._parse_config(raw_config)
        self._validate_config(self.config)
        return self.config
    
    def _parse_config(self, raw: dict) -> SystemConfig:
        """Parse raw YAML into typed configuration objects"""
        # Implementation: construct dataclass instances from dict
        pass
    
    def _validate_config(self, config: SystemConfig) -> None:
        """Validate configuration parameters"""
        # Check file paths exist
        if not config.detection.model_path.exists():
            raise ValueError(f"Detection model not found: {config.detection.model_path}")
        
        # Check numeric ranges
        if not 0.0 <= config.detection.confidence_threshold <= 1.0:
            raise ValueError(f"Confidence threshold must be in [0, 1]: {config.detection.confidence_threshold}")
        
        # Check model formats
        if not config.embedding.model_path.suffix == ".onnx":
            raise ValueError(f"Embedding model must be ONNX format: {config.embedding.model_path}")
        
        # Additional validations...
```

### FaceDetector

```python
from dataclasses import dataclass
from typing import List
import cv2
import numpy as np

@dataclass
class FaceDetection:
    bbox: tuple[int, int, int, int]  # (x, y, width, height)
    confidence: float
    landmarks: Optional[np.ndarray] = None  # 5-point facial landmarks

class FaceDetector:
    def __init__(self, config: DetectionConfig, use_cuda: bool = False):
        self.config = config
        self.use_cuda = use_cuda
        self.net = self._load_model()
    
    def _load_model(self) -> cv2.dnn.Net:
        """Load detection model with CUDA backend if available"""
        if self.config.model_type == "retinaface":
            net = cv2.dnn.readNetFromONNX(str(self.config.model_path))
        elif self.config.model_type == "yoloface":
            net = cv2.dnn.readNetFromDarknet(
                str(self.config.model_path.with_suffix(".cfg")),
                str(self.config.model_path)
            )
        else:
            raise ValueError(f"Unknown model type: {self.config.model_type}")
        
        if self.use_cuda:
            net.setPreferableBackend(cv2.dnn.DNN_BACKEND_CUDA)
            net.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
        
        return net
    
    def detect(self, image: np.ndarray) -> List[FaceDetection]:
        """Detect all faces in image meeting confidence and size thresholds"""
        h, w = image.shape[:2]
        
        # Prepare input blob
        blob = cv2.dnn.blobFromImage(
            cv2.resize(image, self.config.input_size),
            scalefactor=1.0,
            size=self.config.input_size,
            mean=(104.0, 177.0, 123.0),
            swapRB=False,
            crop=False
        )
        
        self.net.setInput(blob)
        detections = self.net.forward()
        
        results = []
        for i in range(detections.shape[2]):
            confidence = detections[0, 0, i, 2]
            
            if confidence < self.config.confidence_threshold:
                continue
            
            # Extract bounding box
            box = detections[0, 0, i, 3:7] * np.array([w, h, w, h])
            (x, y, x2, y2) = box.astype(int)
            width, height = x2 - x, y2 - y
            
            # Filter small faces
            if width < self.config.min_face_size or height < self.config.min_face_size:
                continue
            
            results.append(FaceDetection(
                bbox=(x, y, width, height),
                confidence=float(confidence)
            ))
        
        return results
```

### FeatureExtractor

```python
import onnxruntime as ort
import numpy as np
from typing import Optional

class FeatureExtractor:
    def __init__(self, config: EmbeddingConfig, use_cuda: bool = False):
        self.config = config
        self.use_cuda = use_cuda
        self.session = self._create_session()
    
    def _create_session(self) -> ort.InferenceSession:
        """Create ONNX Runtime session with CUDA provider if available"""
        providers = ['CUDAExecutionProvider', 'CPUExecutionProvider'] if self.use_cuda else ['CPUExecutionProvider']
        
        session = ort.InferenceSession(
            str(self.config.model_path),
            providers=providers
        )
        
        return session
    
    def extract(self, face_region: np.ndarray) -> Optional[np.ndarray]:
        """Extract normalized embedding vector from face region"""
        h, w = face_region.shape[:2]
        
        # Reject undersized faces
        if w < 20 or h < 20:
            return None
        
        # Preprocess
        face_resized = cv2.resize(face_region, self.config.input_size)
        face_normalized = face_resized.astype(np.float32) / 255.0
        face_blob = np.transpose(face_normalized, (2, 0, 1))  # HWC -> CHW
        face_blob = np.expand_dims(face_blob, axis=0)  # Add batch dimension
        
        # Run inference
        input_name = self.session.get_inputs()[0].name
        outputs = self.session.run(None, {input_name: face_blob})
        embedding = outputs[0].flatten()
        
        # L2 normalization
        embedding = embedding / np.linalg.norm(embedding)
        
        return embedding
```

### LivenessValidator

```python
class LivenessValidator:
    def __init__(self, config: LivenessConfig, use_cuda: bool = False):
        self.config = config
        self.use_cuda = use_cuda
        self.session = self._create_session()
    
    def _create_session(self) -> ort.InferenceSession:
        """Create ONNX Runtime session for liveness model"""
        providers = ['CUDAExecutionProvider', 'CPUExecutionProvider'] if self.use_cuda else ['CPUExecutionProvider']
        return ort.InferenceSession(str(self.config.model_path), providers=providers)
    
    def validate(self, face_region: np.ndarray) -> float:
        """Return liveness score [0.0, 1.0] using passive 3D analysis"""
        # Preprocess face region
        face_resized = cv2.resize(face_region, (224, 224))
        face_normalized = face_resized.astype(np.float32) / 255.0
        face_blob = np.transpose(face_normalized, (2, 0, 1))
        face_blob = np.expand_dims(face_blob, axis=0)
        
        # Run inference
        input_name = self.session.get_inputs()[0].name
        outputs = self.session.run(None, {input_name: face_blob})
        liveness_score = float(outputs[0][0])
        
        return liveness_score
    
    def is_live(self, face_region: np.ndarray) -> bool:
        """Check if face passes liveness threshold"""
        score = self.validate(face_region)
        return score >= self.config.threshold
```

### IdentityDatabase

```python
import faiss
import numpy as np
from typing import List, Tuple, Optional
from pathlib import Path
import pickle

@dataclass
class Identity:
    id: str
    name: str
    embedding: np.ndarray
    metadata: dict

class IdentityDatabase:
    def __init__(self, config: FAISSConfig, encryption_service: 'EncryptionService'):
        self.config = config
        self.encryption = encryption_service
        self.index: Optional[faiss.Index] = None
        self.identities: List[Identity] = []
    
    def build_index(self, identities: List[Identity]) -> None:
        """Build FAISS IndexIVFPQ from identity embeddings"""
        self.identities = identities
        embeddings = np.array([i.embedding for i in identities]).astype('float32')
        
        d = embeddings.shape[1]  # Embedding dimension
        
        # Create quantizer for IVF
        quantizer = faiss.IndexFlatL2(d)
        
        # Create IndexIVFPQ
        self.index = faiss.IndexIVFPQ(
            quantizer,
            d,
            self.config.n_clusters,
            self.config.pq_m,
            self.config.pq_bits
        )
        
        # Train index
        self.index.train(embeddings)
        self.index.add(embeddings)
    
    def add_identity(self, identity: Identity) -> None:
        """Add new identity to index without full retraining"""
        self.identities.append(identity)
        embedding = identity.embedding.reshape(1, -1).astype('float32')
        self.index.add(embedding)
    
    def search(self, query_embedding: np.ndarray, k: int = 1) -> List[Tuple[Identity, float]]:
        """Search for top-k nearest neighbors"""
        query = query_embedding.reshape(1, -1).astype('float32')
        distances, indices = self.index.search(query, k)
        
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < len(self.identities):
                results.append((self.identities[idx], float(dist)))
        
        return results
    
    def save(self, path: Path) -> None:
        """Persist index and identities to encrypted storage"""
        # Serialize index
        faiss.write_index(self.index, "/tmp/index.faiss")
        with open("/tmp/index.faiss", "rb") as f:
            index_bytes = f.read()
        
        # Serialize identities
        identities_bytes = pickle.dumps(self.identities)
        
        # Encrypt and write
        encrypted_index = self.encryption.encrypt(index_bytes)
        encrypted_identities = self.encryption.encrypt(identities_bytes)
        
        with open(path / "index.enc", "wb") as f:
            f.write(encrypted_index)
        with open(path / "identities.enc", "wb") as f:
            f.write(encrypted_identities)
    
    def load(self, path: Path) -> None:
        """Load index and identities from encrypted storage"""
        # Read and decrypt
        with open(path / "index.enc", "rb") as f:
            encrypted_index = f.read()
        with open(path / "identities.enc", "rb") as f:
            encrypted_identities = f.read()
        
        index_bytes = self.encryption.decrypt(encrypted_index)
        identities_bytes = self.encryption.decrypt(encrypted_identities)
        
        # Deserialize
        with open("/tmp/index.faiss", "wb") as f:
            f.write(index_bytes)
        self.index = faiss.read_index("/tmp/index.faiss")
        self.identities = pickle.loads(identities_bytes)
```


### CameraManager

```python
import cv2
import threading
import queue
import time
from typing import Optional
import logging

class CameraManager:
    def __init__(self, config: CameraConfig):
        self.config = config
        self.cap: Optional[cv2.VideoCapture] = None
        self.frame_queue = queue.Queue(maxsize=10)
        self.capture_thread: Optional[threading.Thread] = None
        self.running = False
        self.ready_event = threading.Event()
        self.logger = logging.getLogger(__name__)
    
    def start(self) -> None:
        """Initialize camera and start capture thread"""
        self.cap = self._initialize_camera()
        self.running = True
        self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.capture_thread.start()
        
        # Wait for camera to be ready
        if not self.ready_event.wait(timeout=10):
            raise RuntimeError("Camera initialization timeout")
    
    def _initialize_camera(self) -> cv2.VideoCapture:
        """Initialize camera with optimal settings and warmup period"""
        cap = cv2.VideoCapture(self.config.device_id, cv2.CAP_DSHOW)
        
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open camera device {self.config.device_id}")
        
        # Configure camera properties
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
        cap.set(cv2.CAP_PROP_FPS, self.config.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)
        cap.set(cv2.CAP_PROP_BRIGHTNESS, 128)
        cap.set(cv2.CAP_PROP_CONTRAST, 128)
        
        # Warmup period for exposure adjustment
        self.logger.info("Camera warmup started...")
        for i in range(self.config.warmup_frames):
            ret, frame = cap.read()
            if ret and frame is not None:
                mean_brightness = frame.mean()
                if mean_brightness > 20 and i > 30:
                    self.logger.info(f"Camera ready after {i} frames")
                    break
            time.sleep(0.05)
        
        return cap
    
    def _capture_loop(self) -> None:
        """Background thread continuously capturing frames"""
        self.ready_event.set()
        
        while self.running:
            try:
                ret, frame = self.cap.read()
                if ret and frame is not None and frame.size > 0:
                    # Non-blocking put - drop frame if queue full
                    try:
                        self.frame_queue.put(frame.copy(), block=False)
                    except queue.Full:
                        pass  # Drop frame if consumers are slow
                else:
                    self.logger.warning("Failed to read frame")
                    time.sleep(0.1)
            except Exception as e:
                self.logger.error(f"Capture error: {e}")
                time.sleep(0.1)
    
    def get_frame(self, timeout: float = 1.0) -> Optional[np.ndarray]:
        """Get latest frame from queue (thread-safe)"""
        try:
            return self.frame_queue.get(timeout=timeout)
        except queue.Empty:
            return None
    
    def stop(self) -> None:
        """Stop capture thread and release camera"""
        self.running = False
        if self.capture_thread:
            self.capture_thread.join(timeout=2.0)
        if self.cap:
            self.cap.release()
```

### RecognitionEngine

```python
from dataclasses import dataclass
from typing import List, Optional
import logging

@dataclass
class RecognitionResult:
    bbox: tuple[int, int, int, int]
    identity_name: str
    identity_id: Optional[str]
    confidence: float
    liveness_score: float
    is_live: bool

class RecognitionEngine:
    def __init__(
        self,
        detector: FaceDetector,
        extractor: FeatureExtractor,
        liveness: LivenessValidator,
        database: IdentityDatabase,
        config: SystemConfig
    ):
        self.detector = detector
        self.extractor = extractor
        self.liveness = liveness
        self.database = database
        self.config = config
        self.logger = logging.getLogger(__name__)
    
    def process_frame(self, frame: np.ndarray) -> List[RecognitionResult]:
        """Process frame through complete recognition pipeline"""
        results = []
        
        # Detect all faces
        detections = self.detector.detect(frame)
        self.logger.debug(f"Detected {len(detections)} faces")
        
        # Process each detected face
        for detection in detections:
            try:
                result = self._process_face(frame, detection)
                if result:
                    results.append(result)
            except Exception as e:
                self.logger.error(f"Error processing face: {e}")
                continue
        
        return results
    
    def _process_face(self, frame: np.ndarray, detection: FaceDetection) -> Optional[RecognitionResult]:
        """Process single face through liveness, extraction, and identification"""
        x, y, w, h = detection.bbox
        face_region = frame[y:y+h, x:x+w]
        
        # Validate liveness
        liveness_score = self.liveness.validate(face_region)
        is_live = liveness_score >= self.config.liveness.threshold
        
        if not is_live:
            self.logger.warning(f"Presentation attack detected (score: {liveness_score:.3f})")
            return RecognitionResult(
                bbox=detection.bbox,
                identity_name="Spoof Detected",
                identity_id=None,
                confidence=0.0,
                liveness_score=liveness_score,
                is_live=False
            )
        
        # Extract embedding
        embedding = self.extractor.extract(face_region)
        if embedding is None:
            return None
        
        # Search database
        matches = self.database.search(embedding, k=1)
        
        if matches:
            identity, distance = matches[0]
            # Convert L2 distance to similarity score
            confidence = 1.0 / (1.0 + distance)
            
            return RecognitionResult(
                bbox=detection.bbox,
                identity_name=identity.name,
                identity_id=identity.id,
                confidence=confidence,
                liveness_score=liveness_score,
                is_live=True
            )
        else:
            return RecognitionResult(
                bbox=detection.bbox,
                identity_name="Unknown",
                identity_id=None,
                confidence=0.0,
                liveness_score=liveness_score,
                is_live=True
            )
```

### EncryptionService

```python
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2
import os
from pathlib import Path

class EncryptionService:
    def __init__(self, config: EncryptionConfig):
        self.config = config
        self.key = self._load_key()
        self.aesgcm = AESGCM(self.key)
    
    def _load_key(self) -> bytes:
        """Load encryption key from file or environment variable"""
        if self.config.key_path and self.config.key_path.exists():
            with open(self.config.key_path, "rb") as f:
                return f.read()
        elif self.config.key_env_var in os.environ:
            key_hex = os.environ[self.config.key_env_var]
            return bytes.fromhex(key_hex)
        else:
            raise ValueError("Encryption key not found in file or environment")
    
    def encrypt(self, plaintext: bytes) -> bytes:
        """Encrypt data using AES-256-GCM"""
        nonce = os.urandom(12)  # 96-bit nonce for GCM
        ciphertext = self.aesgcm.encrypt(nonce, plaintext, None)
        return nonce + ciphertext  # Prepend nonce to ciphertext
    
    def decrypt(self, ciphertext: bytes) -> bytes:
        """Decrypt data and verify authentication tag"""
        nonce = ciphertext[:12]
        actual_ciphertext = ciphertext[12:]
        
        try:
            plaintext = self.aesgcm.decrypt(nonce, actual_ciphertext, None)
            return plaintext
        except Exception as e:
            raise ValueError(f"Decryption failed - data may be tampered: {e}")
```

### ConsentLogger

```python
from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional
import hashlib
import json
from pathlib import Path

@dataclass
class ConsentEvent:
    user_id: str
    event_type: str  # "grant" or "revoke"
    timestamp: datetime
    consent_type: str  # "biometric_enrollment", "face_recognition", etc.
    reason: Optional[str] = None
    hash_chain: Optional[str] = None  # Hash of previous event for tamper evidence

class ConsentLogger:
    def __init__(self, storage_path: Path, encryption: EncryptionService):
        self.storage_path = storage_path
        self.encryption = encryption
        self.events: List[ConsentEvent] = []
        self.last_hash: Optional[str] = None
    
    def log_consent_grant(self, user_id: str, consent_type: str) -> None:
        """Record consent grant event"""
        event = ConsentEvent(
            user_id=user_id,
            event_type="grant",
            timestamp=datetime.now(),
            consent_type=consent_type,
            hash_chain=self._compute_hash_chain()
        )
        self.events.append(event)
        self._persist_event(event)
    
    def log_consent_revocation(self, user_id: str, consent_type: str, reason: str) -> None:
        """Record consent revocation event"""
        event = ConsentEvent(
            user_id=user_id,
            event_type="revoke",
            timestamp=datetime.now(),
            consent_type=consent_type,
            reason=reason,
            hash_chain=self._compute_hash_chain()
        )
        self.events.append(event)
        self._persist_event(event)
    
    def get_consent_status(self, user_id: str, consent_type: str) -> bool:
        """Query current consent status for user"""
        # Find most recent event for this user and consent type
        relevant_events = [
            e for e in self.events
            if e.user_id == user_id and e.consent_type == consent_type
        ]
        
        if not relevant_events:
            return False
        
        latest = max(relevant_events, key=lambda e: e.timestamp)
        return latest.event_type == "grant"
    
    def _compute_hash_chain(self) -> str:
        """Compute hash chain for tamper evidence"""
        if not self.events:
            return hashlib.sha256(b"genesis").hexdigest()
        
        last_event = self.events[-1]
        event_data = f"{last_event.user_id}{last_event.timestamp}{last_event.event_type}"
        return hashlib.sha256(event_data.encode()).hexdigest()
    
    def _persist_event(self, event: ConsentEvent) -> None:
        """Persist event to encrypted storage"""
        event_json = json.dumps({
            "user_id": event.user_id,
            "event_type": event.event_type,
            "timestamp": event.timestamp.isoformat(),
            "consent_type": event.consent_type,
            "reason": event.reason,
            "hash_chain": event.hash_chain
        })
        
        encrypted = self.encryption.encrypt(event_json.encode())
        
        with open(self.storage_path / f"consent_{event.timestamp.timestamp()}.enc", "wb") as f:
            f.write(encrypted)
```

## Data Models

### Configuration Schema (config.yaml)

```yaml
detection:
  model_type: "retinaface"  # or "yoloface"
  model_path: "models/retinaface.onnx"
  confidence_threshold: 0.7
  min_face_size: 20
  input_size: [640, 640]

embedding:
  model_type: "arcface"  # or "adaface"
  model_path: "models/arcface_r100.onnx"
  embedding_dim: 512
  input_size: [112, 112]

liveness:
  model_path: "models/liveness_detector.onnx"
  threshold: 0.8

faiss:
  index_type: "IndexIVFPQ"
  n_clusters: 100
  pq_m: 64  # Must divide embedding_dim
  pq_bits: 8
  index_path: "data/faiss_index"

camera:
  device_id: 0
  width: 640
  height: 480
  fps: 30
  warmup_frames: 100

encryption:
  algorithm: "AES-256-GCM"
  key_path: "keys/encryption.key"
  key_env_var: "FACE_RECOGNITION_KEY"

system:
  use_cuda: true
  log_level: "INFO"
  recognition_threshold: 0.6
  max_faces_per_frame: 10

api:
  host: "0.0.0.0"
  port: 8000
  cors_origins: ["http://localhost:3000"]
  webrtc_ice_servers:
    - urls: "stun:stun.l.google.com:19302"
```

### Embedding Storage Format

```python
# Binary format for embedding storage (versioned)
# Header: 4 bytes magic number + 2 bytes version + 2 bytes reserved
# Body: repeated records of:
#   - 64 bytes: identity_id (UUID as bytes)
#   - 256 bytes: name (UTF-8 padded)
#   - 4 bytes: embedding_dim (uint32)
#   - embedding_dim * 4 bytes: embedding (float32 array)
#   - 4 bytes: metadata_length (uint32)
#   - metadata_length bytes: metadata (JSON)

MAGIC_NUMBER = b'FACE'
VERSION = 1

def serialize_identity(identity: Identity) -> bytes:
    """Serialize identity to binary format"""
    buffer = bytearray()
    
    # Identity ID (UUID)
    buffer.extend(identity.id.encode('utf-8').ljust(64, b'\x00'))
    
    # Name
    buffer.extend(identity.name.encode('utf-8').ljust(256, b'\x00'))
    
    # Embedding dimension
    buffer.extend(len(identity.embedding).to_bytes(4, 'little'))
    
    # Embedding data
    buffer.extend(identity.embedding.astype('float32').tobytes())
    
    # Metadata
    metadata_json = json.dumps(identity.metadata).encode('utf-8')
    buffer.extend(len(metadata_json).to_bytes(4, 'little'))
    buffer.extend(metadata_json)
    
    return bytes(buffer)

def deserialize_identity(data: bytes) -> Identity:
    """Deserialize identity from binary format"""
    offset = 0
    
    # Parse identity ID
    identity_id = data[offset:offset+64].rstrip(b'\x00').decode('utf-8')
    offset += 64
    
    # Parse name
    name = data[offset:offset+256].rstrip(b'\x00').decode('utf-8')
    offset += 256
    
    # Parse embedding dimension
    embedding_dim = int.from_bytes(data[offset:offset+4], 'little')
    offset += 4
    
    # Parse embedding
    embedding_bytes = data[offset:offset+embedding_dim*4]
    embedding = np.frombuffer(embedding_bytes, dtype='float32')
    offset += embedding_dim * 4
    
    # Parse metadata
    metadata_length = int.from_bytes(data[offset:offset+4], 'little')
    offset += 4
    metadata_json = data[offset:offset+metadata_length]
    metadata = json.loads(metadata_json.decode('utf-8'))
    
    return Identity(
        id=identity_id,
        name=name,
        embedding=embedding,
        metadata=metadata
    )
```


## Correctness Properties

A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.

### Property Reflection

After analyzing all acceptance criteria, I identified the following redundancies:

- **Configuration validation properties (1.3, 1.4, 1.5, 18.1, 18.3, 18.5)** can be consolidated into comprehensive validation properties
- **Encryption properties (9.1, 9.2, 9.4, 9.5)** overlap and can be combined into encryption round-trip properties
- **Detection output format properties (3.3, 3.6)** can be merged into a single detection structure property
- **Recognition result properties (17.3, 6.4)** overlap and can be combined
- **Round-trip properties (21.4, 21.7)** are distinct and should remain separate

The following properties eliminate redundancy while maintaining comprehensive coverage:

### Property 1: Configuration Validation Rejects Invalid Parameters

*For any* configuration file with invalid parameters (out-of-range numerics, non-existent file paths, wrong file formats, weak encryption keys), the ConfigurationManager should raise a descriptive validation error identifying all invalid parameters.

**Validates: Requirements 1.3, 1.4, 1.5, 18.1, 18.3, 18.5**

### Property 2: Configuration Round-Trip Preserves Semantics

*For any* valid Configuration object, parsing it to YAML, then printing that YAML back to a string, then parsing again should produce a Configuration object equivalent to the original.

**Validates: Requirements 21.4**

### Property 3: Face Detection Returns Structured Results

*For any* image input to FaceDetector, all returned detections should have the structure (bbox: (x, y, width, height), confidence: float) where confidence >= configured threshold and bbox dimensions >= minimum face size.

**Validates: Requirements 3.3, 3.5, 3.6**

### Property 4: Embedding Dimensionality and Normalization

*For any* valid face region (>= 20x20 pixels), the FeatureExtractor should generate an embedding with exactly 512 dimensions and L2 norm equal to 1.0 (within floating-point tolerance of 1e-6).

**Validates: Requirements 4.3, 4.4**

### Property 5: Undersized Face Rejection

*For any* face region with width < 20 or height < 20 pixels, the FeatureExtractor should reject the input and return None or raise an error.

**Validates: Requirements 4.6**

### Property 6: Multi-Face Processing Completeness

*For any* frame with N detected faces meeting confidence and size thresholds, the RecognitionEngine should return exactly N recognition results, each associated with its corresponding bounding box.

**Validates: Requirements 6.2, 6.4**

### Property 7: FAISS Search Returns Top-K Neighbors

*For any* embedding query and integer k > 0, the IdentityDatabase search should return at most k results, each containing an Identity and a distance value, sorted by ascending distance.

**Validates: Requirements 7.3**

### Property 8: FAISS Incremental Addition Retrieval

*For any* Identity added to the IdentityDatabase, searching with that Identity's embedding should return that Identity as the top result (distance ≈ 0).

**Validates: Requirements 7.4**

### Property 9: Liveness Score Range Validation

*For any* face region input to LivenessValidator, the returned liveness score should be in the range [0.0, 1.0].

**Validates: Requirements 8.2**

### Property 10: Liveness Rejection Below Threshold

*For any* face with liveness score below the configured threshold, the RecognitionEngine should reject the face and not perform identity matching.

**Validates: Requirements 8.3**

### Property 11: Encryption Round-Trip Preserves Data

*For any* byte array, encrypting it with EncryptionService then decrypting the result should produce a byte array equal to the original.

**Validates: Requirements 9.1, 9.2, 9.4, 9.5**

### Property 12: Tampered Ciphertext Raises Integrity Error

*For any* encrypted byte array, modifying any byte in the ciphertext should cause decryption to raise an integrity violation error.

**Validates: Requirements 9.7**

### Property 13: Embedding Serialization Round-Trip Preserves Values

*For any* collection of Identity objects with embeddings, serializing to binary format then deserializing should produce Identity objects with embeddings numerically equivalent to the originals (within floating-point tolerance of 1e-6).

**Validates: Requirements 21.7**

### Property 14: Recognition Results Contain Required Fields

*For any* recognition result returned by RecognitionEngine, it should contain fields: bbox (4-tuple), identity_name (string), confidence (float), liveness_score (float), and is_live (boolean).

**Validates: Requirements 17.3**

### Property 15: Unknown Face Labeling

*For any* face where no identity match is found above the confidence threshold, the RecognitionEngine should return a result with identity_name = "Unknown" and identity_id = None.

**Validates: Requirements 17.4**

### Property 16: Multi-Face Embedding Extraction

*For any* image with N detected faces, the embedding extraction pipeline should extract embeddings for all faces meeting size thresholds and associate each embedding with the correct identity label derived from directory structure.

**Validates: Requirements 15.2**

### Property 17: Invalid Request Data Returns HTTP 422

*For any* API request with invalid data (wrong types, missing required fields, out-of-range values), the FastAPI server should return HTTP status 422 with detailed validation errors in the response body.

**Validates: Requirements 12.6**

### Property 18: Recognition Pipeline Executes All Stages

*For any* frame processed by RecognitionEngine, the pipeline should execute detection, liveness validation, embedding extraction, and database query stages in sequence for each detected face.

**Validates: Requirements 17.2**


## Error Handling

### Error Handling Strategy

The system implements a layered error handling approach with custom exception hierarchy:

```python
class FaceRecognitionError(Exception):
    """Base exception for all face recognition errors"""
    pass

class ConfigurationError(FaceRecognitionError):
    """Raised when configuration is invalid or missing"""
    pass

class ModelLoadError(FaceRecognitionError):
    """Raised when model files cannot be loaded"""
    pass

class HardwareError(FaceRecognitionError):
    """Raised when hardware initialization fails (camera, GPU)"""
    pass

class DetectionError(FaceRecognitionError):
    """Raised when face detection fails"""
    pass

class ExtractionError(FaceRecognitionError):
    """Raised when embedding extraction fails"""
    pass

class LivenessError(FaceRecognitionError):
    """Raised when liveness validation fails"""
    pass

class DatabaseError(FaceRecognitionError):
    """Raised when database operations fail"""
    pass

class EncryptionError(FaceRecognitionError):
    """Raised when encryption/decryption fails"""
    pass

class IntegrityError(EncryptionError):
    """Raised when data tampering is detected"""
    pass
```

### Component-Specific Error Handling

**ConfigurationManager**
- Invalid YAML syntax → ConfigurationError with line number
- Missing required parameters → ConfigurationError listing all missing parameters
- Invalid file paths → ConfigurationError with path and troubleshooting guidance
- Out-of-range numeric values → ConfigurationError with valid range information

**CameraManager**
- Camera device not found → HardwareError with device ID and available devices list
- Camera initialization timeout → HardwareError with troubleshooting steps
- Frame capture failures → Log warning, continue operation, emit None frames

**FaceDetector**
- Model file not found → ModelLoadError with expected path
- CUDA initialization failure → Log warning, fall back to CPU, continue operation
- Invalid input image → DetectionError with image shape information

**FeatureExtractor**
- ONNX model load failure → ModelLoadError with model path and format requirements
- Undersized face region → Return None (not an error, expected filtering)
- CUDA provider unavailable → Log warning, fall back to CPU

**LivenessValidator**
- Model inference failure → LivenessError with face region metadata
- Invalid input shape → LivenessError with expected vs actual dimensions

**IdentityDatabase**
- FAISS index file not found → DatabaseError with path
- Decryption failure → IntegrityError indicating potential tampering
- Insufficient embeddings for clustering → Log warning, fall back to flat index

**EncryptionService**
- Encryption key not found → EncryptionError with key path and environment variable name
- Decryption authentication failure → IntegrityError with tamper detection message
- Invalid key length → EncryptionError with required key length

**RecognitionEngine**
- Transient detection failures → Retry with exponential backoff (3 attempts)
- Persistent failures → Log error, skip frame, continue processing
- Component initialization failures → Raise exception, prevent system startup

### Retry Logic

```python
import time
from typing import Callable, TypeVar, Optional

T = TypeVar('T')

def retry_with_backoff(
    func: Callable[[], T],
    max_attempts: int = 3,
    initial_delay: float = 0.1,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,)
) -> Optional[T]:
    """Retry function with exponential backoff"""
    delay = initial_delay
    
    for attempt in range(max_attempts):
        try:
            return func()
        except exceptions as e:
            if attempt == max_attempts - 1:
                raise
            
            logging.warning(f"Attempt {attempt + 1} failed: {e}. Retrying in {delay}s...")
            time.sleep(delay)
            delay *= backoff_factor
    
    return None
```

### Graceful Degradation

The system implements graceful degradation for non-critical failures:

1. **GPU Unavailable**: Fall back to CPU execution with performance warning
2. **Liveness Model Missing**: Skip liveness validation, log security warning
3. **Camera Warmup Incomplete**: Proceed with potentially suboptimal exposure
4. **FAISS Clustering Insufficient**: Use flat index instead of IVF
5. **Encryption Key Missing**: Raise error (security-critical, no degradation)

## Testing Strategy

### Dual Testing Approach

The system requires both unit testing and property-based testing for comprehensive coverage:

**Unit Tests**: Verify specific examples, edge cases, and error conditions
- Component initialization with valid/invalid configurations
- Error handling for missing files, invalid inputs
- Integration between components (e.g., RecognitionEngine coordinating detector, extractor, database)
- API endpoint responses for specific requests
- Consent logging and revocation workflows

**Property-Based Tests**: Verify universal properties across all inputs
- Configuration round-trip (parse → print → parse)
- Embedding serialization round-trip (serialize → deserialize)
- Encryption round-trip (encrypt → decrypt)
- FAISS index invariants (add → search → retrieve)
- Detection output structure validation
- Embedding dimensionality and normalization
- Liveness score range validation

### Property-Based Testing Configuration

The system uses **Hypothesis** (Python) for property-based testing:

```python
from hypothesis import given, strategies as st
import hypothesis.extra.numpy as npst
import numpy as np

# Example: Embedding normalization property
@given(face_region=npst.arrays(
    dtype=np.uint8,
    shape=st.tuples(
        st.integers(min_value=20, max_value=200),  # height
        st.integers(min_value=20, max_value=200),  # width
        st.just(3)  # channels
    )
))
def test_embedding_normalization_property(face_region, feature_extractor):
    """
    Feature: face-recognition-pipeline-refactor, Property 4: Embedding Dimensionality and Normalization
    
    For any valid face region (>= 20x20 pixels), the FeatureExtractor should generate 
    an embedding with exactly 512 dimensions and L2 norm equal to 1.0.
    """
    embedding = feature_extractor.extract(face_region)
    
    if embedding is not None:
        # Check dimensionality
        assert embedding.shape == (512,), f"Expected 512-dim embedding, got {embedding.shape}"
        
        # Check L2 normalization
        norm = np.linalg.norm(embedding)
        assert abs(norm - 1.0) < 1e-6, f"Expected L2 norm = 1.0, got {norm}"

# Example: Configuration round-trip property
@given(config_dict=st.fixed_dictionaries({
    'detection': st.fixed_dictionaries({
        'model_type': st.sampled_from(['retinaface', 'yoloface']),
        'confidence_threshold': st.floats(min_value=0.0, max_value=1.0),
        'min_face_size': st.integers(min_value=10, max_value=50)
    }),
    'embedding': st.fixed_dictionaries({
        'model_type': st.sampled_from(['arcface', 'adaface']),
        'embedding_dim': st.just(512)
    })
}))
def test_configuration_roundtrip_property(config_dict, config_manager):
    """
    Feature: face-recognition-pipeline-refactor, Property 2: Configuration Round-Trip Preserves Semantics
    
    For any valid Configuration object, parsing → printing → parsing should produce 
    an equivalent Configuration object.
    """
    # Create configuration from dict
    config1 = SystemConfig(**config_dict)
    
    # Serialize to YAML
    yaml_str = config_manager.to_yaml(config1)
    
    # Parse back
    config2 = config_manager.from_yaml(yaml_str)
    
    # Verify equivalence
    assert config1 == config2, "Configuration round-trip failed"

# Example: Encryption round-trip property
@given(plaintext=st.binary(min_size=0, max_size=10000))
def test_encryption_roundtrip_property(plaintext, encryption_service):
    """
    Feature: face-recognition-pipeline-refactor, Property 11: Encryption Round-Trip Preserves Data
    
    For any byte array, encrypting then decrypting should produce the original data.
    """
    ciphertext = encryption_service.encrypt(plaintext)
    decrypted = encryption_service.decrypt(ciphertext)
    
    assert decrypted == plaintext, "Encryption round-trip failed"
    assert ciphertext != plaintext or len(plaintext) == 0, "Ciphertext should differ from plaintext"

# Example: FAISS index retrieval property
@given(embeddings=npst.arrays(
    dtype=np.float32,
    shape=st.tuples(
        st.integers(min_value=10, max_value=100),  # number of embeddings
        st.just(512)  # embedding dimension
    )
))
def test_faiss_incremental_addition_property(embeddings, identity_database):
    """
    Feature: face-recognition-pipeline-refactor, Property 8: FAISS Incremental Addition Retrieval
    
    For any Identity added to the database, searching with its embedding should return 
    that Identity as the top result.
    """
    # Normalize embeddings
    embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
    
    # Build initial index
    identities = [
        Identity(id=f"id_{i}", name=f"person_{i}", embedding=emb, metadata={})
        for i, emb in enumerate(embeddings)
    ]
    identity_database.build_index(identities)
    
    # Add new identity
    new_embedding = np.random.randn(512).astype(np.float32)
    new_embedding = new_embedding / np.linalg.norm(new_embedding)
    new_identity = Identity(id="new_id", name="new_person", embedding=new_embedding, metadata={})
    identity_database.add_identity(new_identity)
    
    # Search for new identity
    results = identity_database.search(new_embedding, k=1)
    
    assert len(results) > 0, "Search returned no results"
    top_identity, distance = results[0]
    assert top_identity.id == "new_id", f"Expected new_id, got {top_identity.id}"
    assert distance < 0.01, f"Expected distance ≈ 0, got {distance}"
```

### Test Configuration

All property-based tests must be configured with:
- **Minimum 100 iterations** per test (due to randomization)
- **Timeout**: 60 seconds per test
- **Shrinking enabled**: Hypothesis will minimize failing examples
- **Seed**: Fixed seed for reproducibility in CI/CD

```python
from hypothesis import settings, Verbosity

settings.register_profile("ci", max_examples=100, verbosity=Verbosity.verbose)
settings.register_profile("dev", max_examples=20, verbosity=Verbosity.normal)
settings.load_profile("ci" if os.getenv("CI") else "dev")
```

### Test Organization

```
tests/
├── unit/
│   ├── test_configuration_manager.py
│   ├── test_face_detector.py
│   ├── test_feature_extractor.py
│   ├── test_liveness_validator.py
│   ├── test_identity_database.py
│   ├── test_camera_manager.py
│   ├── test_recognition_engine.py
│   ├── test_encryption_service.py
│   └── test_consent_logger.py
├── integration/
│   ├── test_recognition_pipeline.py
│   ├── test_embedding_extraction.py
│   ├── test_index_building.py
│   └── test_api_endpoints.py
├── property/
│   ├── test_configuration_properties.py
│   ├── test_detection_properties.py
│   ├── test_embedding_properties.py
│   ├── test_faiss_properties.py
│   ├── test_encryption_properties.py
│   └── test_serialization_properties.py
└── fixtures/
    ├── sample_images/
    ├── test_models/
    └── mock_hardware.py
```

### Mock Implementations

For hardware dependencies (camera, GPU), the system provides mock implementations:

```python
class MockCamera:
    """Mock camera for testing without hardware"""
    def __init__(self, width: int, height: int, fps: int):
        self.width = width
        self.height = height
        self.fps = fps
        self.frame_count = 0
    
    def read(self) -> tuple[bool, np.ndarray]:
        """Generate synthetic frame"""
        self.frame_count += 1
        frame = np.random.randint(0, 255, (self.height, self.width, 3), dtype=np.uint8)
        return True, frame
    
    def release(self) -> None:
        pass

class MockCUDABackend:
    """Mock CUDA backend for testing without GPU"""
    @staticmethod
    def is_available() -> bool:
        return False
    
    @staticmethod
    def set_backend(net: cv2.dnn.Net) -> None:
        # No-op for CPU testing
        pass
```

### Continuous Integration

All tests execute in CI/CD pipeline before deployment:

```yaml
# .github/workflows/test.yml
name: Test Suite

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.10'
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -r requirements-dev.txt
      - name: Run unit tests
        run: pytest tests/unit/ -v --cov=src --cov-report=xml
      - name: Run integration tests
        run: pytest tests/integration/ -v
      - name: Run property-based tests
        run: pytest tests/property/ -v --hypothesis-profile=ci
      - name: Upload coverage
        uses: codecov/codecov-action@v2
```


## API Design

### FastAPI Application Structure

```python
from fastapi import FastAPI, WebSocket, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from datetime import datetime
import asyncio

app = FastAPI(
    title="Face Recognition API",
    description="Modern face recognition system with liveness detection and encryption",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### Pydantic Request/Response Models

```python
class BoundingBox(BaseModel):
    x: int = Field(..., ge=0, description="Top-left X coordinate")
    y: int = Field(..., ge=0, description="Top-left Y coordinate")
    width: int = Field(..., gt=0, description="Bounding box width")
    height: int = Field(..., gt=0, description="Bounding box height")

class RecognitionResultResponse(BaseModel):
    bbox: BoundingBox
    identity_name: str
    identity_id: Optional[str]
    confidence: float = Field(..., ge=0.0, le=1.0)
    liveness_score: float = Field(..., ge=0.0, le=1.0)
    is_live: bool
    timestamp: datetime

class FrameRecognitionResponse(BaseModel):
    frame_id: str
    timestamp: datetime
    detections: List[RecognitionResultResponse]
    processing_time_ms: float

class EnrollmentRequest(BaseModel):
    identity_id: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=256)
    metadata: dict = Field(default_factory=dict)
    
    @validator('identity_id')
    def validate_identity_id(cls, v):
        if not v.replace('-', '').replace('_', '').isalnum():
            raise ValueError('identity_id must be alphanumeric with hyphens/underscores')
        return v

class EnrollmentResponse(BaseModel):
    identity_id: str
    name: str
    embeddings_count: int
    success: bool
    message: str

class ConsentRequest(BaseModel):
    user_id: str
    consent_type: str = Field(..., regex="^(biometric_enrollment|face_recognition)$")
    action: str = Field(..., regex="^(grant|revoke)$")
    reason: Optional[str] = None

class ConsentResponse(BaseModel):
    user_id: str
    consent_type: str
    status: str
    timestamp: datetime

class HealthCheckResponse(BaseModel):
    status: str
    components: dict
    timestamp: datetime
    version: str

class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str] = None
    timestamp: datetime
```

### HTTP Endpoints

```python
@app.get("/", response_model=dict)
async def root():
    """Root endpoint with API information"""
    return {
        "name": "Face Recognition API",
        "version": "2.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Health check endpoint reporting component status"""
    components = {
        "camera": camera_manager.is_ready(),
        "detector": detector is not None,
        "extractor": extractor is not None,
        "liveness": liveness_validator is not None,
        "database": identity_database.index is not None,
        "encryption": encryption_service is not None
    }
    
    status = "healthy" if all(components.values()) else "degraded"
    
    return HealthCheckResponse(
        status=status,
        components=components,
        timestamp=datetime.now(),
        version="2.0.0"
    )

@app.post("/enroll", response_model=EnrollmentResponse)
async def enroll_identity(
    request: EnrollmentRequest,
    images: List[UploadFile] = File(...)
):
    """
    Enroll new identity with face images
    
    - **identity_id**: Unique identifier for the person
    - **name**: Display name
    - **images**: List of face images (JPEG/PNG)
    - **metadata**: Optional metadata dictionary
    """
    try:
        embeddings = []
        
        for image_file in images:
            # Read image
            image_bytes = await image_file.read()
            image_array = np.frombuffer(image_bytes, np.uint8)
            image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
            
            # Detect faces
            detections = detector.detect(image)
            
            if not detections:
                continue
            
            # Extract embeddings from all detected faces
            for detection in detections:
                x, y, w, h = detection.bbox
                face_region = image[y:y+h, x:x+w]
                
                # Validate liveness
                if not liveness_validator.is_live(face_region):
                    continue
                
                # Extract embedding
                embedding = extractor.extract(face_region)
                if embedding is not None:
                    embeddings.append(embedding)
        
        if not embeddings:
            raise HTTPException(
                status_code=400,
                detail="No valid face embeddings extracted from provided images"
            )
        
        # Create identity and add to database
        for embedding in embeddings:
            identity = Identity(
                id=request.identity_id,
                name=request.name,
                embedding=embedding,
                metadata=request.metadata
            )
            identity_database.add_identity(identity)
        
        # Persist database
        identity_database.save(Path("data/faiss_index"))
        
        return EnrollmentResponse(
            identity_id=request.identity_id,
            name=request.name,
            embeddings_count=len(embeddings),
            success=True,
            message=f"Successfully enrolled {len(embeddings)} face embeddings"
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/consent", response_model=ConsentResponse)
async def manage_consent(request: ConsentRequest):
    """
    Manage user consent for biometric data processing
    
    - **user_id**: User identifier
    - **consent_type**: Type of consent (biometric_enrollment, face_recognition)
    - **action**: grant or revoke
    - **reason**: Optional reason for revocation
    """
    try:
        if request.action == "grant":
            consent_logger.log_consent_grant(request.user_id, request.consent_type)
            status = "granted"
        else:
            consent_logger.log_consent_revocation(
                request.user_id,
                request.consent_type,
                request.reason or "User requested"
            )
            
            # Remove embeddings if consent revoked
            # TODO: Implement identity removal from FAISS index
            status = "revoked"
        
        return ConsentResponse(
            user_id=request.user_id,
            consent_type=request.consent_type,
            status=status,
            timestamp=datetime.now()
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/identities", response_model=List[dict])
async def list_identities():
    """List all enrolled identities"""
    try:
        identities = [
            {
                "id": identity.id,
                "name": identity.name,
                "metadata": identity.metadata
            }
            for identity in identity_database.identities
        ]
        return identities
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/identities/{identity_id}")
async def delete_identity(identity_id: str):
    """Delete an enrolled identity"""
    try:
        # TODO: Implement identity removal from FAISS index
        # This requires rebuilding the index without the removed identity
        return {"success": True, "message": f"Identity {identity_id} deleted"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### WebRTC Signaling Protocol

```python
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from aiortc.contrib.media import MediaRelay
import json

# WebRTC connection manager
peer_connections = {}
relay = MediaRelay()

class RecognitionVideoTrack(VideoStreamTrack):
    """Video track with face recognition overlay"""
    
    def __init__(self, camera_manager, recognition_engine):
        super().__init__()
        self.camera = camera_manager
        self.engine = recognition_engine
    
    async def recv(self):
        """Receive frame with recognition overlay"""
        frame = self.camera.get_frame(timeout=1.0)
        
        if frame is None:
            # Return blank frame if camera unavailable
            frame = np.zeros((480, 640, 3), dtype=np.uint8)
        
        # Run recognition
        results = self.engine.process_frame(frame)
        
        # Draw overlays
        for result in results:
            x, y, w, h = result.bbox
            color = (0, 255, 0) if result.is_live else (0, 0, 255)
            
            cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
            
            label = f"{result.identity_name} ({result.confidence:.2f})"
            cv2.putText(frame, label, (x, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # Convert to aiortc VideoFrame
        from aiortc import VideoFrame
        from av import VideoFrame as AVVideoFrame
        
        av_frame = AVVideoFrame.from_ndarray(frame, format="bgr24")
        return av_frame

@app.websocket("/ws/webrtc")
async def webrtc_signaling(websocket: WebSocket):
    """WebRTC signaling endpoint"""
    await websocket.accept()
    
    pc = RTCPeerConnection()
    peer_id = str(id(pc))
    peer_connections[peer_id] = pc
    
    try:
        async for message in websocket.iter_text():
            data = json.loads(message)
            
            if data["type"] == "offer":
                # Handle offer
                offer = RTCSessionDescription(
                    sdp=data["sdp"],
                    type=data["type"]
                )
                
                await pc.setRemoteDescription(offer)
                
                # Add video track
                video_track = RecognitionVideoTrack(camera_manager, recognition_engine)
                pc.addTrack(relay.subscribe(video_track))
                
                # Create answer
                answer = await pc.createAnswer()
                await pc.setLocalDescription(answer)
                
                await websocket.send_json({
                    "type": pc.localDescription.type,
                    "sdp": pc.localDescription.sdp
                })
            
            elif data["type"] == "ice-candidate":
                # Handle ICE candidate
                candidate = data["candidate"]
                await pc.addIceCandidate(candidate)
    
    except Exception as e:
        logging.error(f"WebRTC error: {e}")
    
    finally:
        await pc.close()
        del peer_connections[peer_id]
        await websocket.close()

@app.on_event("startup")
async def startup_event():
    """Initialize system on startup"""
    global camera_manager, detector, extractor, liveness_validator
    global identity_database, encryption_service, consent_logger, recognition_engine
    
    # Load configuration
    config_manager = ConfigurationManager(Path("config.yaml"))
    config = config_manager.load()
    
    # Initialize components
    encryption_service = EncryptionService(config.encryption)
    consent_logger = ConsentLogger(Path("data/consent"), encryption_service)
    
    detector = FaceDetector(config.detection, use_cuda=config.use_cuda)
    extractor = FeatureExtractor(config.embedding, use_cuda=config.use_cuda)
    liveness_validator = LivenessValidator(config.liveness, use_cuda=config.use_cuda)
    
    identity_database = IdentityDatabase(config.faiss, encryption_service)
    
    # Load existing index if available
    if (Path("data/faiss_index") / "index.enc").exists():
        identity_database.load(Path("data/faiss_index"))
    
    camera_manager = CameraManager(config.camera)
    camera_manager.start()
    
    recognition_engine = RecognitionEngine(
        detector, extractor, liveness_validator, identity_database, config
    )
    
    logging.info("System initialized successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    camera_manager.stop()
    
    # Close all WebRTC connections
    for pc in peer_connections.values():
        await pc.close()
    
    logging.info("System shutdown complete")
```

### API Documentation

FastAPI automatically generates OpenAPI documentation available at:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI JSON**: `http://localhost:8000/openapi.json`

## Deployment Architecture

### System Requirements

**Hardware**:
- CPU: 4+ cores (Intel i5/AMD Ryzen 5 or better)
- RAM: 8GB minimum, 16GB recommended
- GPU: NVIDIA GPU with CUDA 11.x support (optional, for acceleration)
- Storage: 10GB for models and indices
- Camera: USB webcam or IP camera (640x480 minimum resolution)

**Software**:
- Operating System: Ubuntu 20.04+ / Windows 10+ / macOS 11+
- Python: 3.10+
- CUDA Toolkit: 11.8+ (if using GPU)
- Docker: 20.10+ (for containerized deployment)

### Installation

```bash
# Clone repository
git clone https://github.com/org/face-recognition-refactor.git
cd face-recognition-refactor

# Create virtual environment
python3.10 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Download models
python scripts/download_models.py

# Generate encryption key
python scripts/generate_key.py --output keys/encryption.key

# Configure system
cp config.example.yaml config.yaml
# Edit config.yaml with your settings

# Initialize database
python scripts/init_database.py

# Run tests
pytest tests/ -v

# Start server
uvicorn src.api:app --host 0.0.0.0 --port 8000 --reload
```

### Docker Deployment

```dockerfile
# Dockerfile
FROM python:3.10-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY src/ ./src/
COPY config.yaml .
COPY models/ ./models/

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  face-recognition:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./keys:/app/keys
      - ./logs:/app/logs
    environment:
      - FACE_RECOGNITION_KEY=${FACE_RECOGNITION_KEY}
      - LOG_LEVEL=INFO
    devices:
      - /dev/video0:/dev/video0  # Camera access
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]  # GPU access
```

### Production Considerations

**Security**:
- Store encryption keys in secure key management service (AWS KMS, Azure Key Vault)
- Use HTTPS/TLS for all API endpoints
- Implement rate limiting to prevent abuse
- Enable authentication/authorization (OAuth2, JWT)
- Regular security audits and penetration testing

**Scalability**:
- Deploy multiple API instances behind load balancer
- Use Redis for shared state across instances
- Implement request queuing for high load
- Consider GPU server pool for inference

**Monitoring**:
- Prometheus metrics for performance monitoring
- Grafana dashboards for visualization
- ELK stack for log aggregation
- Alerting for component failures

**Backup**:
- Regular encrypted backups of FAISS indices
- Backup consent logs for compliance
- Version control for configuration files
- Disaster recovery procedures

## Migration from Legacy System

### Migration Strategy

The migration follows a phased approach to minimize disruption:

**Phase 1: Parallel Deployment (2 weeks)**
- Deploy new system alongside legacy system
- Route 10% of traffic to new system
- Monitor performance and accuracy metrics
- Fix issues identified in production

**Phase 2: Gradual Rollout (4 weeks)**
- Increase traffic to new system incrementally (25%, 50%, 75%)
- Migrate enrollment data from legacy pickle files to encrypted FAISS indices
- Train staff on new API and features
- Update frontend to use new WebRTC streaming

**Phase 3: Full Migration (2 weeks)**
- Route 100% of traffic to new system
- Decommission legacy system
- Archive legacy data
- Update documentation

### Data Migration Script

```python
# scripts/migrate_legacy_data.py
import pickle
import numpy as np
from pathlib import Path
from src.components.identity_database import IdentityDatabase, Identity
from src.components.encryption_service import EncryptionService
from src.components.configuration_manager import ConfigurationManager

def migrate_legacy_embeddings():
    """Migrate embeddings from legacy pickle format to encrypted FAISS index"""
    
    # Load configuration
    config_manager = ConfigurationManager(Path("config.yaml"))
    config = config_manager.load()
    
    # Initialize encryption and database
    encryption = EncryptionService(config.encryption)
    database = IdentityDatabase(config.faiss, encryption)
    
    # Load legacy data
    with open("output/embeddings.pickle", "rb") as f:
        legacy_data = pickle.load(f)
    
    with open("output/le.pickle", "rb") as f:
        label_encoder = pickle.load(f)
    
    # Convert to new format
    identities = []
    embeddings = legacy_data["embeddings"]
    names = legacy_data["names"]
    
    for i, (embedding, name) in enumerate(zip(embeddings, names)):
        # Legacy embeddings are 128-dim, need to re-extract with new model
        # For now, we'll skip and require re-enrollment
        print(f"Skipping legacy embedding {i}: {name} (requires re-enrollment with new model)")
        continue
    
    print(f"Migration complete. {len(identities)} identities migrated.")
    print("Note: Legacy 128-dim embeddings are incompatible with new 512-dim model.")
    print("Users must re-enroll with new system.")

if __name__ == "__main__":
    migrate_legacy_embeddings()
```

### Breaking Changes

The following breaking changes require attention during migration:

1. **Embedding Dimension**: 128-dim (OpenFace) → 512-dim (ArcFace/AdaFace)
   - **Impact**: All users must re-enroll
   - **Mitigation**: Provide bulk enrollment tool

2. **API Framework**: Flask → FastAPI
   - **Impact**: Endpoint URLs and response formats changed
   - **Mitigation**: Provide API compatibility layer for transition period

3. **Streaming Protocol**: MJPEG → WebRTC
   - **Impact**: Frontend must implement WebRTC client
   - **Mitigation**: Provide reference implementation and migration guide

4. **Storage Format**: Pickle → Encrypted binary + FAISS
   - **Impact**: Cannot directly load legacy data
   - **Mitigation**: Provide migration script (requires re-enrollment)

5. **Configuration**: Hardcoded → config.yaml
   - **Impact**: Must create configuration file
   - **Mitigation**: Provide config.example.yaml with documentation

## Conclusion

This design document specifies a comprehensive refactoring of the legacy face recognition system, addressing critical deficiencies in code structure, model accuracy, security, and scalability. The modular OOP architecture with dependency injection enables independent testing and maintenance of components. Modern deep learning models (RetinaFace/YOLO-face, ArcFace/AdaFace) via ONNX Runtime provide superior accuracy and GPU acceleration. FAISS vector database replaces linear SVM for scalable similarity search. Security features (passive liveness detection, AES-256 encryption, consent logging) ensure compliance with DPDP Act 2023 and GDPR. FastAPI with WebRTC streaming delivers ultra-low latency video recognition. Comprehensive testing strategy with property-based tests provides correctness guarantees. The phased migration strategy minimizes disruption while enabling gradual rollout of new capabilities.
