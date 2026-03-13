"""
Configuration Management System for Face Recognition Pipeline

This module provides dataclasses and a ConfigurationManager for loading,
validating, and managing system configuration from YAML files.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Dict, Any
import yaml
import os


class ConfigurationError(Exception):
    """Raised when configuration is invalid or missing"""
    pass


@dataclass
class DetectionConfig:
    """Face detection configuration"""
    model_type: str  # "retinaface" or "yoloface"
    model_path: Path
    confidence_threshold: float
    min_face_size: int
    input_size: tuple[int, int]


@dataclass
class EmbeddingConfig:
    """Feature extraction configuration"""
    model_type: str  # "arcface" or "adaface"
    model_path: Path
    embedding_dim: int
    input_size: tuple[int, int]


@dataclass
class LivenessConfig:
    """Liveness detection configuration"""
    model_path: Path
    threshold: float


@dataclass
class FAISSConfig:
    """FAISS vector database configuration"""
    index_type: str  # "IndexIVFPQ" or "IndexFlatL2"
    n_clusters: int
    pq_m: int  # Product quantization subvectors
    pq_bits: int  # Bits per subvector
    index_path: Path


@dataclass
class CameraConfig:
    """Camera hardware configuration"""
    device_id: int
    width: int
    height: int
    fps: int
    warmup_frames: int


@dataclass
class EncryptionConfig:
    """Encryption service configuration"""
    algorithm: str  # "AES-256-GCM"
    key_path: Optional[Path]
    key_env_var: str


@dataclass
class SystemConfig:
    """System-wide configuration"""
    detection: DetectionConfig
    embedding: EmbeddingConfig
    liveness: LivenessConfig
    faiss: FAISSConfig
    camera: CameraConfig
    encryption: EncryptionConfig
    use_cuda: bool
    log_level: str


class ConfigurationManager:
    """
    Manages loading and validation of system configuration from YAML files.
    
    Validates:
    - File paths exist and are accessible
    - Numeric parameters are within valid ranges
    - Model file formats match expected types
    - Encryption keys meet minimum requirements
    """
    
    def __init__(self, config_path: Path):
        """
        Initialize ConfigurationManager.
        
        Args:
            config_path: Path to the YAML configuration file
        """
        self.config_path = Path(config_path)
        self.config: Optional[SystemConfig] = None
    
    def load(self) -> SystemConfig:
        """
        Load and validate configuration from YAML file.
        
        Returns:
            SystemConfig: Validated configuration object
            
        Raises:
            ConfigurationError: If configuration is invalid or missing
        """
        # Check if config file exists
        if not self.config_path.exists():
            raise ConfigurationError(
                f"Configuration file not found: {self.config_path}\n"
                f"Please create a config.yaml file. See config.example.yaml for reference."
            )
        
        # Load YAML file
        try:
            with open(self.config_path, 'r') as f:
                raw_config = yaml.safe_load(f)
        except yaml.YAMLError as e:
            raise ConfigurationError(
                f"Failed to parse YAML configuration: {e}\n"
                f"Please check the syntax of {self.config_path}"
            )
        except Exception as e:
            raise ConfigurationError(
                f"Failed to read configuration file: {e}"
            )
        
        # Parse configuration
        self.config = self._parse_config(raw_config)
        
        # Validate configuration
        self._validate_config(self.config)
        
        return self.config
    
    def _parse_config(self, raw: dict) -> SystemConfig:
        """
        Parse raw YAML dictionary into typed configuration objects.
        
        Args:
            raw: Raw configuration dictionary from YAML
            
        Returns:
            SystemConfig: Parsed configuration object
            
        Raises:
            ConfigurationError: If required parameters are missing
        """
        errors = []
        
        # Parse detection config
        try:
            detection_raw = raw.get('detection', {})
            detection = DetectionConfig(
                model_type=detection_raw.get('model_type', ''),
                model_path=Path(detection_raw.get('model_path', '')),
                confidence_threshold=float(detection_raw.get('confidence_threshold', 0.0)),
                min_face_size=int(detection_raw.get('min_face_size', 0)),
                input_size=tuple(detection_raw.get('input_size', [0, 0]))
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"detection: {e}")
            detection = None
        
        # Parse embedding config
        try:
            embedding_raw = raw.get('embedding', {})
            embedding = EmbeddingConfig(
                model_type=embedding_raw.get('model_type', ''),
                model_path=Path(embedding_raw.get('model_path', '')),
                embedding_dim=int(embedding_raw.get('embedding_dim', 0)),
                input_size=tuple(embedding_raw.get('input_size', [0, 0]))
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"embedding: {e}")
            embedding = None
        
        # Parse liveness config
        try:
            liveness_raw = raw.get('liveness', {})
            liveness = LivenessConfig(
                model_path=Path(liveness_raw.get('model_path', '')),
                threshold=float(liveness_raw.get('threshold', 0.0))
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"liveness: {e}")
            liveness = None
        
        # Parse FAISS config
        try:
            faiss_raw = raw.get('faiss', {})
            faiss = FAISSConfig(
                index_type=faiss_raw.get('index_type', ''),
                n_clusters=int(faiss_raw.get('n_clusters', 0)),
                pq_m=int(faiss_raw.get('pq_m', 0)),
                pq_bits=int(faiss_raw.get('pq_bits', 0)),
                index_path=Path(faiss_raw.get('index_path', ''))
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"faiss: {e}")
            faiss = None
        
        # Parse camera config
        try:
            camera_raw = raw.get('camera', {})
            camera = CameraConfig(
                device_id=int(camera_raw.get('device_id', 0)),
                width=int(camera_raw.get('width', 0)),
                height=int(camera_raw.get('height', 0)),
                fps=int(camera_raw.get('fps', 0)),
                warmup_frames=int(camera_raw.get('warmup_frames', 0))
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"camera: {e}")
            camera = None
        
        # Parse encryption config
        try:
            encryption_raw = raw.get('encryption', {})
            key_path_str = encryption_raw.get('key_path', '')
            encryption = EncryptionConfig(
                algorithm=encryption_raw.get('algorithm', ''),
                key_path=Path(key_path_str) if key_path_str else None,
                key_env_var=encryption_raw.get('key_env_var', '')
            )
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"encryption: {e}")
            encryption = None
        
        # Parse system config
        try:
            system_raw = raw.get('system', {})
            use_cuda = bool(system_raw.get('use_cuda', False))
            log_level = system_raw.get('log_level', 'INFO')
        except (KeyError, ValueError, TypeError) as e:
            errors.append(f"system: {e}")
            use_cuda = False
            log_level = 'INFO'
        
        # Check for parsing errors
        if errors:
            raise ConfigurationError(
                f"Failed to parse configuration:\n" + "\n".join(f"  - {err}" for err in errors)
            )
        
        # Create SystemConfig
        return SystemConfig(
            detection=detection,
            embedding=embedding,
            liveness=liveness,
            faiss=faiss,
            camera=camera,
            encryption=encryption,
            use_cuda=use_cuda,
            log_level=log_level
        )
    
    def _validate_config(self, config: SystemConfig) -> None:
        """
        Validate configuration parameters.
        
        Args:
            config: Configuration object to validate
            
        Raises:
            ConfigurationError: If validation fails with all errors listed
        """
        errors = []
        
        # Validate detection config
        if not config.detection.model_path.exists():
            errors.append(
                f"Detection model not found: {config.detection.model_path}\n"
                f"  Please download the model or update the path in config.yaml"
            )
        
        if not 0.0 <= config.detection.confidence_threshold <= 1.0:
            errors.append(
                f"Detection confidence_threshold must be in [0.0, 1.0], got: {config.detection.confidence_threshold}"
            )
        
        if config.detection.min_face_size < 10:
            errors.append(
                f"Detection min_face_size must be >= 10 pixels, got: {config.detection.min_face_size}"
            )
        
        if config.detection.model_type not in ['retinaface', 'yoloface']:
            errors.append(
                f"Detection model_type must be 'retinaface' or 'yoloface', got: {config.detection.model_type}"
            )
        
        # Validate embedding config
        if not config.embedding.model_path.exists():
            errors.append(
                f"Embedding model not found: {config.embedding.model_path}\n"
                f"  Please download the model or update the path in config.yaml"
            )
        
        if config.embedding.model_path.suffix != '.onnx':
            errors.append(
                f"Embedding model must be ONNX format (.onnx), got: {config.embedding.model_path.suffix}"
            )
        
        if config.embedding.embedding_dim not in [128, 256, 512]:
            errors.append(
                f"Embedding embedding_dim must be 128, 256, or 512, got: {config.embedding.embedding_dim}"
            )
        
        if config.embedding.model_type not in ['arcface', 'adaface']:
            errors.append(
                f"Embedding model_type must be 'arcface' or 'adaface', got: {config.embedding.model_type}"
            )
        
        # Validate liveness config
        if not config.liveness.model_path.exists():
            errors.append(
                f"Liveness model not found: {config.liveness.model_path}\n"
                f"  Please download the model or update the path in config.yaml"
            )
        
        if not 0.0 <= config.liveness.threshold <= 1.0:
            errors.append(
                f"Liveness threshold must be in [0.0, 1.0], got: {config.liveness.threshold}"
            )
        
        # Validate FAISS config
        if config.faiss.index_type not in ['IndexIVFPQ', 'IndexFlatL2']:
            errors.append(
                f"FAISS index_type must be 'IndexIVFPQ' or 'IndexFlatL2', got: {config.faiss.index_type}"
            )
        
        if config.faiss.n_clusters < 1:
            errors.append(
                f"FAISS n_clusters must be >= 1, got: {config.faiss.n_clusters}"
            )
        
        if config.faiss.pq_m < 1:
            errors.append(
                f"FAISS pq_m must be >= 1, got: {config.faiss.pq_m}"
            )
        
        if config.embedding.embedding_dim % config.faiss.pq_m != 0:
            errors.append(
                f"FAISS pq_m ({config.faiss.pq_m}) must divide embedding_dim ({config.embedding.embedding_dim}) evenly"
            )
        
        if config.faiss.pq_bits not in [4, 8, 16]:
            errors.append(
                f"FAISS pq_bits must be 4, 8, or 16, got: {config.faiss.pq_bits}"
            )
        
        # Validate camera config
        if config.camera.device_id < 0:
            errors.append(
                f"Camera device_id must be >= 0, got: {config.camera.device_id}"
            )
        
        if config.camera.width < 320 or config.camera.width > 3840:
            errors.append(
                f"Camera width must be in [320, 3840], got: {config.camera.width}"
            )
        
        if config.camera.height < 240 or config.camera.height > 2160:
            errors.append(
                f"Camera height must be in [240, 2160], got: {config.camera.height}"
            )
        
        if config.camera.fps < 1 or config.camera.fps > 120:
            errors.append(
                f"Camera fps must be in [1, 120], got: {config.camera.fps}"
            )
        
        if config.camera.warmup_frames < 0:
            errors.append(
                f"Camera warmup_frames must be >= 0, got: {config.camera.warmup_frames}"
            )
        
        # Validate encryption config
        if config.encryption.algorithm != 'AES-256-GCM':
            errors.append(
                f"Encryption algorithm must be 'AES-256-GCM', got: {config.encryption.algorithm}"
            )
        
        # Check encryption key availability
        key_available = False
        if config.encryption.key_path and config.encryption.key_path.exists():
            key_available = True
            # Validate key file size (32 bytes for AES-256)
            key_size = config.encryption.key_path.stat().st_size
            if key_size != 32:
                errors.append(
                    f"Encryption key file must be exactly 32 bytes for AES-256, got: {key_size} bytes\n"
                    f"  Key file: {config.encryption.key_path}"
                )
        elif config.encryption.key_env_var in os.environ:
            key_available = True
            # Validate key from environment (should be 64 hex characters for 32 bytes)
            key_hex = os.environ[config.encryption.key_env_var]
            if len(key_hex) != 64:
                errors.append(
                    f"Encryption key from environment variable must be 64 hex characters (32 bytes), got: {len(key_hex)} characters\n"
                    f"  Environment variable: {config.encryption.key_env_var}"
                )
        
        if not key_available:
            errors.append(
                f"Encryption key not found. Please provide either:\n"
                f"  - Key file at: {config.encryption.key_path}\n"
                f"  - Environment variable: {config.encryption.key_env_var}"
            )
        
        # Validate system config
        if config.log_level not in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
            errors.append(
                f"System log_level must be one of [DEBUG, INFO, WARNING, ERROR, CRITICAL], got: {config.log_level}"
            )
        
        # Raise all validation errors together
        if errors:
            raise ConfigurationError(
                f"Configuration validation failed with {len(errors)} error(s):\n" +
                "\n".join(f"  {i+1}. {err}" for i, err in enumerate(errors))
            )
