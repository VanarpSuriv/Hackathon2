"""
Unit tests for EncryptionService

Tests AES-256-GCM encryption, decryption, key loading, and integrity verification.
"""

import pytest
import tempfile
import os
from pathlib import Path

from src.components.encryption import EncryptionService, IntegrityError, EncryptionError
from src.components.configuration import EncryptionConfig


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def valid_key_file(temp_dir):
    """Create a valid 32-byte encryption key file"""
    key_file = temp_dir / "encryption.key"
    key_file.write_bytes(b'0123456789abcdef0123456789abcdef')  # 32 bytes
    return key_file


@pytest.fixture
def encryption_config_with_file(valid_key_file):
    """Create EncryptionConfig with key file"""
    return EncryptionConfig(
        algorithm='AES-256-GCM',
        key_path=valid_key_file,
        key_env_var='FACE_RECOGNITION_KEY'
    )


@pytest.fixture
def encryption_config_with_env():
    """Create EncryptionConfig with environment variable"""
    return EncryptionConfig(
        algorithm='AES-256-GCM',
        key_path=None,
        key_env_var='TEST_ENCRYPTION_KEY'
    )


class TestEncryptionService:
    """Test suite for EncryptionService"""
    
    def test_initialization_with_key_file(self, encryption_config_with_file):
        """Test successful initialization with key file"""
        service = EncryptionService(encryption_config_with_file)
        
        assert service.key is not None
        assert len(service.key) == 32
        assert service.aesgcm is not None
    
    def test_initialization_with_env_var(self, encryption_config_with_env):
        """Test successful initialization with environment variable"""
        # Set environment variable with 64 hex characters (32 bytes)
        os.environ['TEST_ENCRYPTION_KEY'] = '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef'
        
        try:
            service = EncryptionService(encryption_config_with_env)
            
            assert service.key is not None
            assert len(service.key) == 32