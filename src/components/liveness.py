"""
Liveness Detection Component for Face Recognition Pipeline

This module provides the LivenessValidator class for detecting presentation attacks
(photo/video spoofing) using passive 3D analysis with GPU acceleration support.
"""

from typing import Optional
import cv2
import numpy as np
import onnxruntime as ort
import logging

from .configuration import LivenessConfig


class LivenessError(Exception):
    """Raised when liveness validation fails"""
    pass


class LivenessValidator:
    """
    Liveness validation component for passive presentation attack detection.
    
    Features:
    - Passive 3D liveness detection (no user interaction required)
    - Liveness score in range [0.0, 1.0]
    - GPU acceleration via ONNX Runtime CUDA provider
    - Texture, depth cues, and motion pattern analysis
    - Configurable threshold for live/spoof classification
    
    Example:
        >>> config = LivenessConfig(...)
        >>> validator = LivenessValidator(config, use_cuda=True)
        >>> score = validator.validate(face_region)
        >>> is_live = validator.is_live(face_region)
        >>> print(f"Liveness score: {score:.3f}, Is live: {is_live}")
    """
    
    def __init__(self, config: LivenessConfig, use_cuda: bool = False):
        """
        Initialize LivenessValidator with configuration.
        
        Args:
            config: Liveness configuration containing model path and threshold
            use_cuda: Whether to use CUDA execution provider for GPU acceleration
            
        Raises:
            LivenessError: If model loading fails
        """
        self.config = config
        self.use_cuda = use_cuda
        self.logger = logging.getLogger(__name__)
        
        # Create ONNX Runtime session
        self.session = self._create_session()
        
        # Get input name for inference
        self.input_name = self.session.get_inputs()[0].name
        
        self.logger.info(
            f"LivenessValidator initialized: model_path={config.model_path}, "
            f"cuda={use_cuda}, threshold={config.threshold}"
        )
    
    def _create_session(self) -> ort.InferenceSession:
        """
        Create ONNX Runtime session with CUDA execution provider if available.
        
        Returns:
            ort.InferenceSession: Configured ONNX Runtime session
            
        Raises:
            LivenessError: If session creation fails
        """
        try:
            # Configure execution providers
            if self.use_cuda:
                providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
                self.logger.info("Attempting to use CUDA execution provider for liveness detection")
            else:
                providers = ['CPUExecutionProvider']
                self.logger.info("Using CPU execution provider for liveness detection")
            
            # Create session with specified providers
            session = ort.InferenceSession(
                str(self.config.model_path),
                providers=providers
            )
            
            # Log active provider
            active_provider = session.get_providers()[0]
            if active_provider == 'CUDAExecutionProvider':
                self.logger.info("CUDA execution provider enabled for liveness detection")
            else:
                if self.use_cuda:
                    self.logger.warning(
                        "CUDA execution provider requested but not available, "
                        "falling back to CPU"
                    )
                self.logger.info("Using CPU execution provider for liveness detection")
            
            return session
            
        except Exception as e:
            raise LivenessError(
                f"Failed to create ONNX Runtime session: {e}\n"
                f"Model path: {self.config.model_path}\n"
                f"Ensure ONNX model file exists and is valid"
            )
    
    def validate(self, face_region: np.ndarray) -> float:
        """
        Return liveness score [0.0, 1.0] using passive 3D analysis.
        
        This method:
        1. Preprocesses face region (resize to 224x224)
        2. Normalizes pixel values to [0, 1]
        3. Converts to CHW format (channels, height, width)
        4. Runs inference through ONNX liveness model
        5. Returns liveness score in range [0.0, 1.0]
        
        The liveness score represents the confidence that the face is from a live person:
        - Score close to 1.0: High confidence of live face
        - Score close to 0.0: High confidence of presentation attack (spoof)
        
        Args:
            face_region: Face image as numpy array (BGR format, HWC layout)
            
        Returns:
            Liveness score in range [0.0, 1.0]
            
        Raises:
            LivenessError: If validation fails
        """
        if face_region is None or face_region.size == 0:
            raise LivenessError("Invalid input face region: empty or None")
        
        try:
            # Preprocess face region
            # Step 1: Resize to standard input size (224x224 for most liveness models)
            face_resized = cv2.resize(face_region, (224, 224))
            
            # Step 2: Normalize pixel values to [0, 1]
            face_normalized = face_resized.astype(np.float32) / 255.0
            
            # Step 3: Convert from HWC (height, width, channels) to CHW (channels, height, width)
            face_blob = np.transpose(face_normalized, (2, 0, 1))
            
            # Step 4: Add batch dimension [1, C, H, W]
            face_blob = np.expand_dims(face_blob, axis=0)
            
            # Run inference
            outputs = self.session.run(None, {self.input_name: face_blob})
            
            # Extract liveness score from model output
            # Assuming model outputs a single score or probability
            liveness_score = float(outputs[0][0])
            
            # Ensure score is in valid range [0.0, 1.0]
            if not 0.0 <= liveness_score <= 1.0:
                self.logger.warning(
                    f"Liveness score out of expected range [0.0, 1.0]: {liveness_score:.6f}. "
                    f"Clamping to valid range."
                )
                liveness_score = max(0.0, min(1.0, liveness_score))
            
            self.logger.debug(f"Liveness score: {liveness_score:.6f}")
            
            return liveness_score
            
        except LivenessError:
            # Re-raise liveness errors as-is
            raise
        except Exception as e:
            raise LivenessError(f"Liveness validation failed: {e}")
    
    def is_live(self, score_or_region) -> bool:
        """
        Check if face passes liveness threshold.
        
        Accepts either a precomputed liveness score (float) or a face region
        (numpy array) which will be validated first.
        
        Args:
            score_or_region: Either a float liveness score or face image numpy array
            
        Returns:
            True if liveness score >= threshold, False otherwise
        """
        if isinstance(score_or_region, (int, float)):
            score = float(score_or_region)
        else:
            score = self.validate(score_or_region)
        is_live = score >= self.config.threshold
        
        self.logger.debug(
            f"Liveness check: score={score:.6f}, threshold={self.config.threshold:.6f}, "
            f"is_live={is_live}"
        )
        
        return is_live
