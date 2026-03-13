"""
Face Detection Component for Face Recognition Pipeline

This module provides the FaceDetector class for localizing face regions in images
using modern detection algorithms (RetinaFace, YOLO-face) with GPU acceleration support.
"""

from dataclasses import dataclass
from typing import List, Optional
import cv2
import numpy as np
import logging

from .configuration import DetectionConfig


class DetectionError(Exception):
    """Raised when face detection fails"""
    pass


@dataclass
class FaceDetection:
    """
    Represents a detected face with bounding box and confidence score.
    
    Attributes:
        bbox: Bounding box as (x, y, width, height) tuple
        confidence: Detection confidence score [0.0, 1.0]
        landmarks: Optional 5-point facial landmarks (left_eye, right_eye, nose, left_mouth, right_mouth)
    """
    bbox: tuple[int, int, int, int]  # (x, y, width, height)
    confidence: float
    landmarks: Optional[np.ndarray] = None


class FaceDetector:
    """
    Face detection component supporting RetinaFace and YOLO-face models.
    
    Features:
    - Multi-scale face detection
    - GPU acceleration via CUDA backend
    - Confidence and size filtering
    - Returns all detected faces (no single-face assumption)
    
    Example:
        >>> config = DetectionConfig(...)
        >>> detector = FaceDetector(config, use_cuda=True)
        >>> detections = detector.detect(image)
        >>> for det in detections:
        ...     x, y, w, h = det.bbox
        ...     print(f"Face at ({x}, {y}) with confidence {det.confidence:.2f}")
    """
    
    def __init__(self, config: DetectionConfig, use_cuda: bool = False):
        """
        Initialize FaceDetector with configuration.
        
        Args:
            config: Detection configuration containing model path, thresholds, etc.
            use_cuda: Whether to use CUDA backend for GPU acceleration
            
        Raises:
            DetectionError: If model loading fails
        """
        self.config = config
        self.use_cuda = use_cuda
        self.logger = logging.getLogger(__name__)
        
        # Load detection model
        self.net = self._load_model()
        
        self.logger.info(
            f"FaceDetector initialized: model={config.model_type}, "
            f"cuda={use_cuda}, threshold={config.confidence_threshold}, "
            f"min_size={config.min_face_size}"
        )
    
    def _load_model(self) -> cv2.dnn.Net:
        """
        Load detection model with CUDA backend if available.
        
        Returns:
            cv2.dnn.Net: Loaded neural network
            
        Raises:
            DetectionError: If model loading fails
        """
        try:
            if self.config.model_type == "retinaface":
                # Load RetinaFace ONNX model
                net = cv2.dnn.readNetFromONNX(str(self.config.model_path))
                self.logger.info(f"Loaded RetinaFace model from {self.config.model_path}")
                
            elif self.config.model_type == "yoloface":
                # Load YOLO-face model (Darknet format)
                cfg_path = self.config.model_path.with_suffix('.cfg')
                weights_path = self.config.model_path
                
                if not cfg_path.exists():
                    raise DetectionError(
                        f"YOLO-face config file not found: {cfg_path}\n"
                        f"Expected .cfg file alongside weights file"
                    )
                
                net = cv2.dnn.readNetFromDarknet(str(cfg_path), str(weights_path))
                self.logger.info(f"Loaded YOLO-face model from {self.config.model_path}")
                
            else:
                raise DetectionError(
                    f"Unknown model type: {self.config.model_type}\n"
                    f"Supported types: 'retinaface', 'yoloface'"
                )
            
            # Configure CUDA backend if requested
            if self.use_cuda:
                try:
                    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_CUDA)
                    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
                    self.logger.info("CUDA backend enabled for face detection")
                except Exception as e:
                    self.logger.warning(
                        f"Failed to enable CUDA backend, falling back to CPU: {e}"
                    )
                    net.setPreferableBackend(cv2.dnn.DNN_BACKEND_DEFAULT)
                    net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
            else:
                net.setPreferableBackend(cv2.dnn.DNN_BACKEND_DEFAULT)
                net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                self.logger.info("Using CPU backend for face detection")
            
            return net
            
        except Exception as e:
            raise DetectionError(f"Failed to load detection model: {e}")
    
    def detect(self, image: np.ndarray) -> List[FaceDetection]:
        """
        Detect all faces in image meeting confidence and size thresholds.
        
        This method:
        1. Preprocesses the image into a blob
        2. Runs forward pass through the network
        3. Filters detections by confidence threshold
        4. Filters detections by minimum face size
        5. Returns all valid detections (no single-face assumption)
        
        Args:
            image: Input image as numpy array (BGR format)
            
        Returns:
            List of FaceDetection objects, sorted by confidence (highest first)
            
        Raises:
            DetectionError: If detection fails
        """
        if image is None or image.size == 0:
            raise DetectionError("Invalid input image: empty or None")
        
        try:
            h, w = image.shape[:2]
            
            # Prepare input blob
            # Note: Different models may require different preprocessing
            blob = cv2.dnn.blobFromImage(
                cv2.resize(image, self.config.input_size),
                scalefactor=1.0,
                size=self.config.input_size,
                mean=(104.0, 177.0, 123.0),  # Standard face detection mean values
                swapRB=False,
                crop=False
            )
            
            # Run forward pass
            self.net.setInput(blob)
            detections = self.net.forward()
            
            # Parse detections
            results = []
            
            # Handle different output formats
            if len(detections.shape) == 4:
                # Format: [1, 1, N, 7] - typical for SSD-based models
                num_detections = detections.shape[2]
                
                for i in range(num_detections):
                    confidence = float(detections[0, 0, i, 2])
                    
                    # Filter by confidence threshold
                    if confidence < self.config.confidence_threshold:
                        continue
                    
                    # Extract bounding box (normalized coordinates)
                    box = detections[0, 0, i, 3:7]
                    x1 = int(box[0] * w)
                    y1 = int(box[1] * h)
                    x2 = int(box[2] * w)
                    y2 = int(box[3] * h)
                    
                    # Convert to (x, y, width, height) format
                    x = max(0, x1)
                    y = max(0, y1)
                    width = max(0, x2 - x1)
                    height = max(0, y2 - y1)
                    
                    # Filter by minimum face size
                    if width < self.config.min_face_size or height < self.config.min_face_size:
                        continue
                    
                    results.append(FaceDetection(
                        bbox=(x, y, width, height),
                        confidence=confidence
                    ))
            
            elif len(detections.shape) == 3:
                # Format: [N, 15] - typical for RetinaFace with landmarks
                for detection in detections:
                    confidence = float(detection[4])
                    
                    # Filter by confidence threshold
                    if confidence < self.config.confidence_threshold:
                        continue
                    
                    # Extract bounding box
                    x1 = int(detection[0])
                    y1 = int(detection[1])
                    x2 = int(detection[2])
                    y2 = int(detection[3])
                    
                    # Convert to (x, y, width, height) format
                    x = max(0, x1)
                    y = max(0, y1)
                    width = max(0, x2 - x1)
                    height = max(0, y2 - y1)
                    
                    # Filter by minimum face size
                    if width < self.config.min_face_size or height < self.config.min_face_size:
                        continue
                    
                    # Extract landmarks if available (5 points: 2 eyes, nose, 2 mouth corners)
                    landmarks = None
                    if len(detection) >= 15:
                        landmarks = detection[5:15].reshape(5, 2)
                    
                    results.append(FaceDetection(
                        bbox=(x, y, width, height),
                        confidence=confidence,
                        landmarks=landmarks
                    ))
            
            else:
                self.logger.warning(
                    f"Unexpected detection output shape: {detections.shape}\n"
                    f"Expected [1, 1, N, 7] or [N, 15]"
                )
            
            # Sort by confidence (highest first)
            results.sort(key=lambda d: d.confidence, reverse=True)
            
            self.logger.debug(f"Detected {len(results)} faces in image")
            
            return results
            
        except Exception as e:
            raise DetectionError(f"Face detection failed: {e}")
