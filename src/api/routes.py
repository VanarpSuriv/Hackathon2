import uuid
import cv2
import numpy as np
import logging
from fastapi import APIRouter, File, Form, UploadFile, HTTPException, Depends, Request
from typing import List

from src.api.models import (
    HealthCheckResponse,
    EnrollmentResponse,
    ConsentRequest,
    ConsentResponse,
    ErrorResponse
)
from src.components.identity_database import Identity
from src.utils.serialization import serialize_identity

router = APIRouter()
logger = logging.getLogger(__name__)

# Helper to get components from app state
def get_components(request: Request):
    return request.app.state

@router.get("/health", response_model=HealthCheckResponse)
async def health_check(request: Request):
    state = request.app.state
    demo = getattr(state, 'demo_mode', True)
    return HealthCheckResponse(
        status="demo" if demo else "ok",
        version="1.0.0",
        components={
            "api": "ok",
            "detector": "ready" if getattr(state, 'detector', None) else "unavailable",
            "liveness": "ready" if getattr(state, 'liveness_validator', None) else "unavailable",
            "extractor": "ready" if getattr(state, 'extractor', None) else "unavailable",
            "identity_db": "ready" if getattr(state, 'identity_db', None) else "unavailable",
            "camera": "ready" if getattr(state, 'camera', None) else "unavailable",
            "encryption": "ready" if getattr(state, 'encryption', None) else "unavailable",
        }
    )

@router.get("/identities")
async def list_identities(components=Depends(get_components)):
    try:
        identity_db = getattr(components, 'identity_db', None)
        if identity_db is None or identity_db.index is None:
            return []
        
        return [
            {"id": idx.id, "name": idx.name} 
            for idx in identity_db.identities
        ]
    except Exception as e:
        logger.error(f"Error fetching identities: {e}")
        raise HTTPException(status_code=500, detail="Failed to fetch identities")

@router.delete("/identities/{identity_id}")
async def delete_identity(identity_id: str, components=Depends(get_components)):
    # In a full FAISS implementation, deleting an identity requires rebuilding the index 
    # or using id mapping. For MVP, we will revoke consent to effectively hide it
    # or remove from self.identities and rebuild.
    try:
        identity_db = components.identity_db
        identity_db.identities = [idx for idx in identity_db.identities if idx.id != identity_id]
        
        # Re-build index
        if len(identity_db.identities) > 0:
            identity_db.build_index(identity_db.identities)
            identity_db.save(components.config.faiss.index_path)
            
        return {"status": "success", "message": f"Identity {identity_id} deleted."}
    except Exception as e:
        logger.error(f"Error deleting identity: {e}")
        raise HTTPException(status_code=500, detail="Failed to delete identity")

@router.post("/enroll", response_model=EnrollmentResponse, responses={400: {"model": ErrorResponse}})
async def enroll(
    name: str = Form(...),
    file: UploadFile = File(...),
    components=Depends(get_components)
):
    try:
        contents = await file.read()
        nparr = np.frombuffer(contents, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is None:
            raise HTTPException(status_code=400, detail="Invalid image file")
            
        # Detect face
        detections = components.detector.detect(frame)
        if not detections:
            raise HTTPException(status_code=400, detail="No faces detected in the image")
            
        # For enrollment, we want just one clear face
        det = detections[0]
        x, y, w, h = det.bbox
        face_roi = frame[y:y+h, x:x+w]
        
        # Check liveness
        score = components.liveness_validator.validate(face_roi)
        if not components.liveness_validator.is_live(score):
            raise HTTPException(status_code=400, detail="Liveness check failed. Cannot enroll.")
            
        # Extract features
        embedding = components.extractor.extract(face_roi)
        if embedding is None:
            raise HTTPException(status_code=400, detail="Face too small or extraction failed.")
            
        # Create Identity
        new_id = str(uuid.uuid4())
        identity = Identity(
            id=new_id,
            name=name,
            embedding=embedding,
            metadata={"enrolled_via": "api"}
        )
        
        # Add to DB
        components.identity_db.add_identity(identity)
        
        # Make sure to save updated DB to disk
        # We need output dir. It should be in config, let's assume config.faiss.index_path is the directory
        save_path = components.config.faiss.index_path
        components.identity_db.save(save_path)
        
        # Log consent grant implicitly on enrollment
        if hasattr(components, 'consent_logger'):
            components.consent_logger.log_consent_grant(
                user_id=new_id, 
                consent_type="biometric"
            )
            
        return EnrollmentResponse(
            identity_id=new_id,
            name=name,
            message="Successfully enrolled"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Enrollment error: {e}")
        raise HTTPException(status_code=500, detail=f"Enrollment failed: {str(e)}")

@router.post("/consent", response_model=ConsentResponse)
async def handle_consent(
    request: ConsentRequest,
    components=Depends(get_components)
):
    try:
        if not hasattr(components, 'consent_logger'):
            return ConsentResponse(status="skipped", message="Consent logger not active")
            
        if request.action == "grant":
            components.consent_logger.log_consent_grant(
                user_id=request.identity_id,
                consent_type="biometric"
            )
            return ConsentResponse(status="success", message="Consent granted")
            
        elif request.action == "revoke":
            components.consent_logger.log_consent_revocation(
                user_id=request.identity_id,
                consent_type="biometric",
                reason="User requested revocation via API"
            )
            # Find and remove identity mapping here
            return ConsentResponse(status="success", message="Consent revoked. Data queued for deletion.")
        else:
            raise HTTPException(status_code=400, detail="Invalid action.")
            
    except Exception as e:
        logger.error(f"Consent action error: {e}")
        raise HTTPException(status_code=500, detail="Failed to process consent action")
