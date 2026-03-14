"""
Feature Extraction Component for Face Recognition Pipeline

This module provides the FeatureExtractor class for generating high-dimensional
embedding vectors from detected face regions using modern deep learning models
(ArcFace, AdaFace) with GPU acceleration support.
"""

from typing import Optional
import cv2
import numpy as np
import onnxruntime as ort
import logging

from .configuration import EmbeddingConfig


class ExtractionError(Exception):
    """Raised when embedding extraction fails"""
    pass


class FeatureExtractor:
    """
    Feature extraction component supporting ArcFace and AdaFace models.
    
    Features:
    - 512-dimensional embedding generation
    - L2 normalization for unit vectors
    - GPU acceleration via ONNX Runtime CUDA provider
    - Undersized face rejection (< 20x20 pixels)
    - Automatic preprocessing (resize, normalize, CHW format)
    
    Example:
        >>> config = EmbeddingConfig(...)
        >>> extractor = FeatureExtractor(config, use_cuda=True)
        >>> embedding = extractor.extract(face_region)
        >>> if embedding is not None:
        ...     print(f"Embedding shape: {embedding.shape}, L2 norm: {np.linalg.norm(embedding):.6f}")
    """
    
    def __init__(self, config: EmbeddingConfig, use_cuda: bool = False):
        """
        Initialize FeatureExtractor with configuration.
        
        Args:
            config: Embedding configuration containing model path, dimensions, etc.
            use_cuda: Whether to use CUDA execution provider for GPU acceleration
            
        Raises:
            ExtractionError: If model loading fails
        """
        self.config = config
        self.use_cuda = use_cuda
        self.logger = logging.getLogger(__name__)
        
        # Create ONNX Runtime session
        self.session = self._create_session()
        
        # Get input name for inference
        self.input_name = self.session.get_inputs()[0].name
        
        self.logger.info(
            f"FeatureExtractor initialized: model={config.model_type}, "
            f"cuda={use_cuda}, embedding_dim={config.embedding_dim}, "
            f"input_size={config.input_size}"
        )
    
    def _create_session(self) -> ort.InferenceSession:
        """
        Create ONNX Runtime session with CUDA execution provider if available.
        
        Returns:
            ort.InferenceSession: Configured ONNX Runtime session
            
        Raises:
            ExtractionError: If session creation fails
        """
        try:
            # Configure execution providers
            if self.use_cuda:
                providers = ['CUDAExecutionProvider', 'CPUExecutionProvider']
                self.logger.info("Attempting to use CUDA execution provider for feature extraction")
            else:
                providers = ['CPUExecutionProvider']
                self.logger.info("Using CPU execution provider for feature extraction")
            
            # Create session with specified providers
            session = ort.InferenceSession(
                str(self.config.model_path),
                providers=providers
            )
            
            # Log active provider
            active_provider = session.get_providers()[0]
            if active_provider == 'CUDAExecutionProvider':
                self.logger.info("CUDA execution provider enabled for feature extraction")
            else:
                if self.use_cuda:
                    self.logger.warning(
                        "CUDA execution provider requested but not available, "
                        "falling back to CPU"
                    )
                self.logger.info("Using CPU execution provider for feature extraction")
            
            return session
            
        except Exception as e:
            raise ExtractionError(
                f"Failed to create ONNX Runtime session: {e}\n"
                f"Model path: {self.config.model_path}\n"
                f"Ensure ONNX model file exists and is valid"
            )
    
    def extract(self, face_region: 'typing.Union[str, np.ndarray]') -> Optional[np.ndarray]:
        """
        Extract normalized embedding vector from face region or image file.
        
        This method:
        1. Loads image from file if face_region is a string path
        2. Validates face region size (rejects < 20x20 pixels)
        3. Preprocesses: resize to model input size
        4. Normalizes pixel values to [0, 1]
        5. Converts to CHW format (channels, height, width)
        6. Runs inference through ONNX model
        7. Applies L2 normalization to produce unit vector
        
        Args:
            face_region: Face image as numpy array (BGR format, HWC layout) or string path to an image file.
            
        Returns:
            512-dimensional embedding vector with L2 norm = 1.0, or None if face is undersized
            
        Raises:
            ExtractionError: If input path is invalid, image fails to load, or extraction fails.
        """
        import typing
        
        # 1. Handle string path input
        if isinstance(face_region, str):
            import os
            if not os.path.exists(face_region):
                raise ExtractionError(f"File not found: {face_region}")
            
            loaded_img = cv2.imread(face_region)
            if loaded_img is None:
                raise ExtractionError(f"Failed to open image: {face_region}")
            face_region = loaded_img

        if face_region is None or face_region.size == 0:
            raise ExtractionError("Invalid input: empty or None")
        
        try:
            h, w = face_region.shape[:2]
            
            # Reject undersized faces (< 20x20 pixels)
            if w < 20 or h < 20:
                self.logger.debug(
                    f"Rejected undersized face region: {w}x{h} pixels (minimum: 20x20)"
                )
                return None
            
            # Preprocess face region
            # Step 1: Resize to model input size
            face_resized = cv2.resize(face_region, self.config.input_size)
            
            # Step 2: Normalize pixel values to [0, 1]
            face_normalized = face_resized.astype(np.float32) / 255.0
            
            # Step 3: Convert from HWC (height, width, channels) to CHW (channels, height, width)
            face_blob = np.transpose(face_normalized, (2, 0, 1))
            
            # Step 4: Add batch dimension [1, C, H, W]
            face_blob = np.expand_dims(face_blob, axis=0)
            
            # Run inference
            outputs = self.session.run(None, {self.input_name: face_blob})
            embedding = outputs[0].flatten()
            
            # Verify embedding dimension
            if len(embedding) != self.config.embedding_dim:
                raise ExtractionError(
                    f"Model output dimension mismatch: expected {self.config.embedding_dim}, "
                    f"got {len(embedding)}"
                )
            
            # Apply L2 normalization to produce unit vector
            norm = np.linalg.norm(embedding)
            if norm == 0:
                raise ExtractionError("Embedding has zero norm, cannot normalize")
            
            embedding = embedding / norm
            
            # Verify normalization (should be 1.0 within floating-point tolerance)
            final_norm = np.linalg.norm(embedding)
            if not np.isclose(final_norm, 1.0, atol=1e-6):
                self.logger.warning(
                    f"L2 normalization produced unexpected norm: {final_norm:.8f} "
                    f"(expected 1.0)"
                )
            
            self.logger.debug(
                f"Extracted embedding: dim={len(embedding)}, L2 norm={final_norm:.6f}"
            )
            
            return embedding
            
        except ExtractionError:
            # Re-raise extraction errors as-is
            raise
        except Exception as e:
            raise ExtractionError(f"Feature extraction failed: {e}")
