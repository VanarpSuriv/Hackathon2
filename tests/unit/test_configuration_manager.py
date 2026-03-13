"""
Unit tests for ConfigurationManager

Tests configuration loading, parsing, and validation.
"""

import pytest
import tempfile
import yaml
from pathlib import Path
import os

from src.components.configuration import (
    ConfigurationManager,
    ConfigurationError,
    DetectionConfig,
    EmbeddingConfig,
    LivenessConfig,
    FAISSConfig,
    CameraConfig,
    EncryptionConfig,
    SystemConfig
)


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def valid_config_dict(temp_dir):
    """Create a valid configuration dictionary with temporary model files"""
    # Create dummy model files
    detection_model = temp_dir / "retinaface.onnx"
    detection_model.touch()
    
    embedding_model = temp_dir / "arcface.onnx"
    embedding_model.touch()
    
    liveness_model = temp_dir / "liveness.onnx"
    liveness_model.touch()
    
    # Create encryption key file (32 bytes for AES-256)
    key_file = temp_dir / "encryption.key"
    key_file.write_bytes(b'0' * 32)
    
    return {
        'detection': {
            'model_type': 'retinaface',
            'model_path': str(detection_model),
            'confidence_threshold': 0.7,
            'min_face_size': 20,
            'input_size': [640, 640]
        },
        'embedding': {
            'model_type': 'arcface',
            'model_path': str(embedding_model),
            'embedding_dim': 512,
            'input_size': [112, 112]
        },
        'liveness': {
            'model_path': str(liveness_model),
            'threshold': 0.8
        },
        'faiss': {
            'index_type': 'IndexIVFPQ',
            'n_clusters': 100,
            'pq_m': 64,
            'pq_bits': 8,
            'index_path': str(temp_dir / 'faiss_index')
        },
        'camera': {
            'device_id': 0,
            'width': 640,
            'height': 480,
            'fps': 30,
            'warmup_frames': 100
        },
        'encryption': {
            'algorithm': 'AES-256-GCM',
            'key_path': str(key_file),
            'key_env_var': 'FACE_RECOGNITION_KEY'
        },
        'system': {
            'use_cuda': True,
            'log_level': 'INFO'
        }
    }


@pytest.fixture
def valid_config_file(temp_dir, valid_config_dict):
    """Create a valid configuration YAML file"""
    config_file = temp_dir / "config.yaml"
    with open(config_file, 'w') as f:
        yaml.dump(valid_config_dict, f)
    return config_file


class TestConfigurationManager:
    """Test suite for ConfigurationManager"""
    
    def test_load_valid_config(self, valid_config_file):
        """Test loading a valid configuration file"""
        manager = ConfigurationManager(valid_config_file)
        config = manager.load()
        
        assert isinstance(config, SystemConfig)
        assert config.detection.model_type == 'retinaface'
        assert config.detection.confidence_threshold == 0.7
        assert config.embedding.embedding_dim == 512
        assert config.liveness.threshold == 0.8
        assert config.use_cuda is True
        assert config.log_level == 'INFO'
    
    def test_config_file_not_found(self, temp_dir):
        """Test error when configuration file doesn't exist"""
        non_existent = temp_dir / "nonexistent.yaml"
        manager = ConfigurationManager(non_existent)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Configuration file not found" in str(exc_info.value)
        assert "config.example.yaml" in str(exc_info.value)
    
    def test_invalid_yaml_syntax(self, temp_dir):
        """Test error when YAML syntax is invalid"""
        config_file = temp_dir / "invalid.yaml"
        config_file.write_text("invalid: yaml: syntax: [")
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Failed to parse YAML" in str(exc_info.value)
    
    def test_missing_detection_model(self, temp_dir, valid_config_dict):
        """Test validation error when detection model file doesn't exist"""
        valid_config_dict['detection']['model_path'] = str(temp_dir / "missing.onnx")
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Detection model not found" in str(exc_info.value)
        assert "missing.onnx" in str(exc_info.value)
    
    def test_invalid_confidence_threshold(self, temp_dir, valid_config_dict):
        """Test validation error for out-of-range confidence threshold"""
        valid_config_dict['detection']['confidence_threshold'] = 1.5
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "confidence_threshold must be in [0.0, 1.0]" in str(exc_info.value)
        assert "1.5" in str(exc_info.value)
    
    def test_invalid_min_face_size(self, temp_dir, valid_config_dict):
        """Test validation error for invalid min_face_size"""
        valid_config_dict['detection']['min_face_size'] = 5
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "min_face_size must be >= 10 pixels" in str(exc_info.value)
    
    def test_invalid_model_type(self, temp_dir, valid_config_dict):
        """Test validation error for invalid detection model type"""
        valid_config_dict['detection']['model_type'] = 'invalid_model'
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "model_type must be 'retinaface' or 'yoloface'" in str(exc_info.value)
    
    def test_invalid_embedding_format(self, temp_dir, valid_config_dict):
        """Test validation error for non-ONNX embedding model"""
        wrong_format = temp_dir / "model.pth"
        wrong_format.touch()
        valid_config_dict['embedding']['model_path'] = str(wrong_format)
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Embedding model must be ONNX format" in str(exc_info.value)
    
    def test_invalid_embedding_dim(self, temp_dir, valid_config_dict):
        """Test validation error for invalid embedding dimension"""
        valid_config_dict['embedding']['embedding_dim'] = 999
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "embedding_dim must be 128, 256, or 512" in str(exc_info.value)
    
    def test_invalid_liveness_threshold(self, temp_dir, valid_config_dict):
        """Test validation error for out-of-range liveness threshold"""
        valid_config_dict['liveness']['threshold'] = -0.1
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Liveness threshold must be in [0.0, 1.0]" in str(exc_info.value)
    
    def test_invalid_faiss_index_type(self, temp_dir, valid_config_dict):
        """Test validation error for invalid FAISS index type"""
        valid_config_dict['faiss']['index_type'] = 'InvalidIndex'
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "index_type must be 'IndexIVFPQ' or 'IndexFlatL2'" in str(exc_info.value)
    
    def test_invalid_pq_m_divisibility(self, temp_dir, valid_config_dict):
        """Test validation error when pq_m doesn't divide embedding_dim"""
        valid_config_dict['faiss']['pq_m'] = 63  # 512 % 63 != 0
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "pq_m (63) must divide embedding_dim (512) evenly" in str(exc_info.value)
    
    def test_invalid_camera_dimensions(self, temp_dir, valid_config_dict):
        """Test validation error for invalid camera dimensions"""
        valid_config_dict['camera']['width'] = 100  # Too small
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Camera width must be in [320, 3840]" in str(exc_info.value)
    
    def test_invalid_encryption_algorithm(self, temp_dir, valid_config_dict):
        """Test validation error for unsupported encryption algorithm"""
        valid_config_dict['encryption']['algorithm'] = 'AES-128-CBC'
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Encryption algorithm must be 'AES-256-GCM'" in str(exc_info.value)
    
    def test_missing_encryption_key(self, temp_dir, valid_config_dict):
        """Test validation error when encryption key is not available"""
        valid_config_dict['encryption']['key_path'] = str(temp_dir / "missing_key.key")
        valid_config_dict['encryption']['key_env_var'] = 'NONEXISTENT_VAR'
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Encryption key not found" in str(exc_info.value)
    
    def test_invalid_key_size(self, temp_dir, valid_config_dict):
        """Test validation error for incorrect encryption key size"""
        # Create key file with wrong size
        key_file = temp_dir / "wrong_size.key"
        key_file.write_bytes(b'0' * 16)  # 16 bytes instead of 32
        valid_config_dict['encryption']['key_path'] = str(key_file)
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "Encryption key file must be exactly 32 bytes" in str(exc_info.value)
    
    def test_encryption_key_from_environment(self, temp_dir, valid_config_dict):
        """Test loading encryption key from environment variable"""
        # Remove key file
        valid_config_dict['encryption']['key_path'] = ''
        valid_config_dict['encryption']['key_env_var'] = 'TEST_ENCRYPTION_KEY'
        
        # Set environment variable with 64 hex characters (32 bytes)
        os.environ['TEST_ENCRYPTION_KEY'] = '0' * 64
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        try:
            manager = ConfigurationManager(config_file)
            config = manager.load()
            assert config.encryption.key_env_var == 'TEST_ENCRYPTION_KEY'
        finally:
            # Clean up environment variable
            del os.environ['TEST_ENCRYPTION_KEY']
    
    def test_invalid_log_level(self, temp_dir, valid_config_dict):
        """Test validation error for invalid log level"""
        valid_config_dict['system']['log_level'] = 'INVALID'
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        assert "log_level must be one of [DEBUG, INFO, WARNING, ERROR, CRITICAL]" in str(exc_info.value)
    
    def test_multiple_validation_errors(self, temp_dir, valid_config_dict):
        """Test that all validation errors are reported together"""
        # Introduce multiple errors
        valid_config_dict['detection']['confidence_threshold'] = 1.5
        valid_config_dict['liveness']['threshold'] = -0.1
        valid_config_dict['camera']['width'] = 100
        
        config_file = temp_dir / "config.yaml"
        with open(config_file, 'w') as f:
            yaml.dump(valid_config_dict, f)
        
        manager = ConfigurationManager(config_file)
        
        with pytest.raises(ConfigurationError) as exc_info:
            manager.load()
        
        error_msg = str(exc_info.value)
        # Check that all errors are present
        assert "confidence_threshold must be in [0.0, 1.0]" in error_msg
        assert "Liveness threshold must be in [0.0, 1.0]" in error_msg
        assert "Camera width must be in [320, 3840]" in error_msg
        assert "3 error(s)" in error_msg or "error(s)" in error_msg
    
    def test_dataclass_types(self, valid_config_file):
        """Test that configuration is parsed into correct dataclass types"""
        manager = ConfigurationManager(valid_config_file)
        config = manager.load()
        
        assert isinstance(config.detection, DetectionConfig)
        assert isinstance(config.embedding, EmbeddingConfig)
        assert isinstance(config.liveness, LivenessConfig)
        assert isinstance(config.faiss, FAISSConfig)
        assert isinstance(config.camera, CameraConfig)
        assert isinstance(config.encryption, EncryptionConfig)
    
    def test_path_conversion(self, valid_config_file):
        """Test that string paths are converted to Path objects"""
        manager = ConfigurationManager(valid_config_file)
        config = manager.load()
        
        assert isinstance(config.detection.model_path, Path)
        assert isinstance(config.embedding.model_path, Path)
        assert isinstance(config.liveness.model_path, Path)
        assert isinstance(config.faiss.index_path, Path)
        assert isinstance(config.encryption.key_path, Path) or config.encryption.key_path is None
