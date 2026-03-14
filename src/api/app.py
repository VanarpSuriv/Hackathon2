"""
FastAPI Application for Face Recognition Pipeline

Supports two modes:
- FULL mode: when real .onnx model weights are present in models/
- DEMO mode: when model weights are missing, serves API with mock components
"""

import os
import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.components.configuration import ConfigurationManager, ConfigurationError
from src.components.encryption import EncryptionService
from src.components.identity_database import IdentityDatabase
from src.components.consent import ConsentLogger

from src.api.routes import router as api_router

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

config_path = Path(os.getenv("CONFIG_PATH", "config.yaml"))

# Track whether we are running in demo mode
DEMO_MODE = False

@asynccontextmanager
async def lifespan(app: FastAPI):
    global DEMO_MODE
    logger.info("Initializing Face Recognition Pipeline Application")
    
    # 1. Load config (skip model validation for demo mode)
    try:
        config_manager = ConfigurationManager(config_path)
        config = config_manager.load()
        app.state.config = config
        DEMO_MODE = False
    except (ConfigurationError, Exception) as e:
        logger.warning(f"Full config validation failed: {e}")
        logger.info("Starting in DEMO mode — API endpoints will be available but recognition disabled.")
        DEMO_MODE = True
        app.state.config = None
    
    # 2. Setup encryption
    key = None
    key_path = Path("keys/master.key")
    if key_path.exists():
        with open(key_path, "rb") as f:
            key = f.read()
    elif "FACE_RECOGNITION_KEY" in os.environ:
        key = bytes.fromhex(os.environ["FACE_RECOGNITION_KEY"])
    
    encryption = None
    if key and len(key) == 32:
        try:
            encryption = EncryptionService(key)
            logger.info("Encryption service initialized successfully")
        except Exception as e:
            logger.warning(f"Could not initialize encryption: {e}")
    else:
        logger.warning("No valid encryption key found. Encryption disabled.")
    
    app.state.encryption = encryption
    
    # 3. Identity DB (works without models)
    if not DEMO_MODE and encryption:
        from src.components.identity_database import IdentityDatabase
        identity_db = IdentityDatabase(config.faiss, encryption)
        if Path(config.faiss.index_path).exists():
            try:
                identity_db.load(config.faiss.index_path)
                logger.info("Loaded existing FAISS index")
            except Exception as e:
                logger.warning(f"Could not load existing index: {e}")
        app.state.identity_db = identity_db
    else:
        app.state.identity_db = None
    
    # 4. Consent logger
    if encryption:
        consent_logger = ConsentLogger("logs/consent_events", encryption)
        app.state.consent_logger = consent_logger
    else:
        app.state.consent_logger = None
    
    # 5. Pipeline Components (only in full mode)
    app.state.detector = None
    app.state.liveness_validator = None
    app.state.extractor = None
    app.state.engine = None
    app.state.camera = None
    
    if not DEMO_MODE:
        try:
            from src.components.face_detector import FaceDetector
            detector = FaceDetector(config.detection, use_cuda=config.use_cuda)
            app.state.detector = detector
            logger.info("Face detector initialized")
        except Exception as e:
            logger.warning(f"Face detector unavailable: {e}")
        
        try:
            from src.components.liveness import LivenessValidator
            liveness_validator = LivenessValidator(config.liveness)
            app.state.liveness_validator = liveness_validator
            logger.info("Liveness validator initialized")
        except Exception as e:
            logger.warning(f"Liveness validator unavailable: {e}")

        try:
            from src.components.feature_extractor import FeatureExtractor
            feature_extractor = FeatureExtractor(config.embedding)
            app.state.extractor = feature_extractor
            logger.info("Feature extractor initialized")
        except Exception as e:
            logger.warning(f"Feature extractor unavailable: {e}")
        
        # Build engine only if all components available
        if app.state.detector and app.state.liveness_validator and app.state.extractor and app.state.identity_db:
            from src.components.engine import RecognitionEngine
            engine = RecognitionEngine(app.state.detector, app.state.liveness_validator, app.state.extractor, app.state.identity_db)
            app.state.engine = engine
            logger.info("Recognition engine initialized")
        
        # Camera (best-effort)
        try:
            from src.components.camera import CameraManager
            camera_manager = CameraManager(config.camera)
            camera_manager.start()
            app.state.camera = camera_manager
            logger.info("Camera manager started")
        except Exception as e:
            logger.warning(f"Camera unavailable (this is normal without a webcam): {e}")
    
    app.state.demo_mode = DEMO_MODE
    
    mode_str = "DEMO" if DEMO_MODE else "FULL"
    logger.info(f"✅ Face Recognition Pipeline started in {mode_str} mode")
    logger.info(f"📋 API docs available at http://localhost:8000/docs")
    
    yield
    
    # --- Shutdown ---
    logger.info("Shutting down Face Recognition Pipeline")
    if app.state.camera:
        app.state.camera.stop()

app = FastAPI(
    lifespan=lifespan, 
    title="Face Recognition Pipeline API",
    description="Modern, secure face recognition system with FAISS, WebRTC, and AES-256 encryption.",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root endpoint
@app.get("/")
async def root():
    return {
        "service": "Face Recognition Pipeline",
        "version": "1.0.0",
        "demo_mode": DEMO_MODE,
        "docs": "/docs",
        "health": "/api/health"
    }

# Include API router
app.include_router(api_router, prefix="/api", tags=["API"])

# WebRTC router (only include if aiortc is available)
try:
    from src.api.webrtc import router as webrtc_router
    app.include_router(webrtc_router, tags=["WebRTC"])
except ImportError:
    logger.warning("aiortc not installed — WebRTC endpoints disabled")
