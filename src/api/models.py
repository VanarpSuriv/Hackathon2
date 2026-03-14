from pydantic import BaseModel, Field
from typing import List, Optional, Dict

class HealthCheckResponse(BaseModel):
    status: str
    version: str
    components: dict

class BoundingBox(BaseModel):
    x: int
    y: int
    width: int
    height: int

class RecognitionResultResponse(BaseModel):
    bbox: BoundingBox
    identity_name: str
    confidence: float
    liveness_score: float
    is_live: bool
    identity_id: Optional[str] = None
    distance: Optional[float] = None

class FrameRecognitionResponse(BaseModel):
    timestamp: float
    faces: List[RecognitionResultResponse]

class EnrollmentResponse(BaseModel):
    identity_id: str
    name: str
    message: str

class ConsentRequest(BaseModel):
    identity_id: str
    action: str = Field(..., description="Must be 'grant' or 'revoke'")

class ConsentResponse(BaseModel):
    status: str
    message: str
    
class ErrorResponse(BaseModel):
    detail: str
