"""
Recognition Engine Component for Face Recognition Pipeline

This module provides the RecognitionEngine orchestrator which ties together detection,
liveness validation, feature extraction, and identity lookup.
"""

from dataclasses import dataclass
from typing import List, Optional
import numpy as np
import logging

from src.components.face_detector import FaceDetector, FaceDetection
from src.components.liveness import LivenessValidator
from src.components.feature_extractor import FeatureExtractor
from src.components.identity_database import IdentityDatabase
from src.exceptions import EngineError

logger = logging.getLogger(__name__)

@dataclass
class RecognitionResult:
    """
    Result of a complete face recognition pipeline execution for a single face.
    """
    bbox: tuple[int, int, int, int]
    identity_name: str
    confidence: float
    liveness_score: float
    is_live: bool
    identity_id: Optional[str] = None
    distance: Optional[float] = None


class RecognitionEngine:
    """
    Orchestrates the execution of the face recognition pipeline stages.
    
    1. Detection
    2. Liveness Validation
    3. Feature Extraction
    4. Identity Search
    """
    
    def __init__(
        self,
        detector: FaceDetector,
        liveness_validator: LivenessValidator,
        feature_extractor: FeatureExtractor,
        identity_db: IdentityDatabase
    ):
        """
        Initialize the recognition engine with its dependency components.
        """
        self.detector = detector
        self.liveness_validator = liveness_validator
        self.extractor = feature_extractor
        self.identity_db = identity_db
        
    def process_frame(self, frame: np.ndarray) -> List[RecognitionResult]:
        """
        Process a full image frame, detecting all faces and running the recognition pipeline on each.
        
        Args:
            frame: Input image (BGR numpy array)
            
        Returns:
            List of RecognitionResult for each detected face.
        """
        if frame is None or frame.size == 0:
            logger.warning("Received empty or None frame for processing.")
            return []
            
        try:
            detections = self.detector.detect(frame)
        except Exception as e:
            logger.error(f"Detection phase failed: {e}")
            raise EngineError("Face detection failed") from e
            
        results = []
        for det in detections:
            res = self._process_face(frame, det)
            if res is not None:
                results.append(res)
                
        return results
        
    def _process_face(self, frame: np.ndarray, det: FaceDetection) -> Optional[RecognitionResult]:
        """
        Process a single detected face through liveness, extraction, and identity lookup.
        
        Args:
            frame: Original full frame
            det: Individual face detection
        """
        x, y, w, h = det.bbox
        face_roi = frame[y:y+h, x:x+w]
        
        # If ROI is empty, skip
        if face_roi.size == 0:
            return None
            
        try:
            # 1. Liveness validation
            liveness_score = self.liveness_validator.validate(face_roi)
            is_live = self.liveness_validator.is_live(liveness_score)
            
            # Identify as 'Unknown' immediately if liveness fails, or if you prefer to skip,
            # we will return an 'Unknown' result with the liveness failure noted.
            # The requirement: label unknown faces as "Unknown" with identity_id=None
            if not is_live:
                return RecognitionResult(
                    bbox=det.bbox,
                    identity_name="Unknown (Spoof)",
                    confidence=det.confidence,
                    liveness_score=liveness_score,
                    is_live=False,
                    identity_id=None,
                    distance=None
                )
                
            # 2. Feature Extraction
            embedding = self.extractor.extract(face_roi)
            if embedding is None:
                # E.g. undersized face rejection
                return RecognitionResult(
                    bbox=det.bbox,
                    identity_name="Unknown (Rejected)",
                    confidence=det.confidence,
                    liveness_score=liveness_score,
                    is_live=True,
                    identity_id=None,
                    distance=None
                )
                
            # 3. Identity Search
            try:
                # search() returns tuple/list of matched items. 
                # According to the spec: "search() returning top-k nearest neighbors with distances"
                # For identification, we need the top 1. Let's assume k=1 is passed or it returns a list of results.
                matches = self.identity_db.search(embedding, k=1)
                if matches and len(matches) > 0:
                    # Let's assume matches list has format (Identity, distance)
                    # We will verify this structure later, but this is typical.
                    best_match, distance = matches[0]
                    
                    return RecognitionResult(
                        bbox=det.bbox,
                        identity_name=best_match.name,
                        confidence=det.confidence,
                        liveness_score=liveness_score,
                        is_live=True,
                        identity_id=best_match.id,
                        distance=distance
                    )
            except Exception as e:
                logger.error(f"Identity database search failed: {e}")
                
            # If no matches or search failed
            return RecognitionResult(
                bbox=det.bbox,
                identity_name="Unknown",
                confidence=det.confidence,
                liveness_score=liveness_score,
                is_live=True,
                identity_id=None,
                distance=None
            )
            
        except Exception as e:
            logger.error(f"Error processing individual face: {e}")
            # Instead of failing the entire frame, return None for this face
            return None
