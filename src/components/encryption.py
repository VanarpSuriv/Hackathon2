"""
Encryption Service for Face Recognition Pipeline

This module provides AES-256-GCM authenticated encryption for securing
face embeddings and FAISS indices at rest, ensuring compliance with
DPDP Act 2023 and GDPR data protection requirements.
"""

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
from pathlib import Path
from typing import Optional, Union


class IntegrityError(Exception):
    """Raised when decryption fails due to tampering or incorrect key"""
    pass


class EncryptionError(Exception):
    """Raised when encryption/decryption operations fail"""
    pass


class EncryptionService:
    """
    Provides AES-256-GCM authenticated encryption for data at rest.
    
    Supports initialization from:
    - Raw 32-byte key (bytes)
    - EncryptionConfig object with key_path / key_env_var

    Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7
    """
    
    def __init__(self, key_or_config):
        """
        Initialize EncryptionService.
        
        Args:
            key_or_config: Either raw 32-byte key (bytes) or EncryptionConfig object
            
        Raises:
            EncryptionError: If key cannot be loaded or is invalid
        """
        if isinstance(key_or_config, bytes):
            self.key = key_or_config
        else:
            # It's a config object
            self.config = key_or_config
            self.key = self._load_key()
        
        if self.key is None or len(self.key) != 32:
            raise EncryptionError(
                f"Encryption key must be exactly 32 bytes for AES-256, "
                f"got {len(self.key) if self.key else 0} bytes"
            )
        
        self.aesgcm = AESGCM(self.key)
    
    def _load_key(self) -> bytes:
        """
        Load encryption key from file or environment variable.
        """
        # Try loading from file first
        if hasattr(self.config, 'key_path') and self.config.key_path and self.config.key_path.exists():
            try:
                with open(self.config.key_path, "rb") as f:
                    key = f.read()
                if len(key) != 32:
                    raise EncryptionError(
                        f"Encryption key must be exactly 32 bytes for AES-256, got {len(key)} bytes. "
                        f"Key file: {self.config.key_path}"
                    )
                return key
            except IOError as e:
                raise EncryptionError(
                    f"Failed to read encryption key from file: {self.config.key_path}. Error: {e}"
                )
        
        # Try loading from environment variable
        env_var = getattr(self.config, 'key_env_var', '')
        if env_var and env_var in os.environ:
            try:
                key_hex = os.environ[env_var]
                key = bytes.fromhex(key_hex)
                if len(key) != 32:
                    raise EncryptionError(
                        f"Encryption key must be exactly 32 bytes for AES-256, got {len(key)} bytes. "
                        f"Environment variable: {env_var}"
                    )
                return key
            except ValueError as e:
                raise EncryptionError(
                    f"Invalid hex format in environment variable {env_var}. Error: {e}"
                )
        
        raise EncryptionError(
            f"Encryption key not found. Please provide either:\n"
            f"  - Key file at: {getattr(self.config, 'key_path', 'N/A')}\n"
            f"  - Environment variable: {getattr(self.config, 'key_env_var', 'N/A')}"
        )
    
    def encrypt(self, plaintext: bytes) -> bytes:
        """
        Encrypt data using AES-256-GCM authenticated encryption.
        Format: [12-byte nonce][ciphertext + 16-byte authentication tag]
        """
        try:
            nonce = os.urandom(12)
            ciphertext = self.aesgcm.encrypt(nonce, plaintext, None)
            return nonce + ciphertext
        except Exception as e:
            raise EncryptionError(f"Encryption failed: {e}")
    
    def decrypt(self, ciphertext: bytes) -> bytes:
        """
        Decrypt data and verify authentication tag.
        """
        try:
            if len(ciphertext) < 28:
                raise IntegrityError(
                    f"Invalid ciphertext: too short. Expected at least 28 bytes, got {len(ciphertext)} bytes"
                )
            nonce = ciphertext[:12]
            actual_ciphertext = ciphertext[12:]
            plaintext = self.aesgcm.decrypt(nonce, actual_ciphertext, None)
            return plaintext
        except Exception as e:
            raise IntegrityError(
                f"Decryption failed - data may be tampered or key is incorrect: {e}"
            )
