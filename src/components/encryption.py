"""
Encryption Service for Face Recognition Pipeline

This module provides AES-256-GCM authenticated encryption for securing
face embeddings and FAISS indices at rest, ensuring compliance with
DPDP Act 2023 and GDPR data protection requirements.
"""

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
from pathlib import Path
from typing import Optional


class IntegrityError(Exception):
    """Raised when decryption fails due to tampering or incorrect key"""
    pass


class EncryptionError(Exception):
    """Raised when encryption/decryption operations fail"""
    pass


class EncryptionService:
    """
    Provides AES-256-GCM authenticated encryption for data at rest.
    
    Features:
    - AES-256-GCM authenticated encryption with 96-bit nonces
    - Automatic nonce generation and prepending to ciphertext
    - Authentication tag verification to detect tampering
    - Key loading from file or environment variable
    
    Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7
    """
    
    def __init__(self, config):
        """
        Initialize EncryptionService with configuration.
        
        Args:
            config: EncryptionConfig object containing algorithm, key_path, and key_env_var
            
        Raises:
            EncryptionError: If key cannot be loaded or is invalid
        """
        self.config = config
        self.key = self._load_key()
        self.aesgcm = AESGCM(self.key)
    
    def _load_key(self) -> bytes:
        """
        Load encryption key from file or environment variable.
        
        Priority:
        1. Load from key_path if it exists
        2. Load from environment variable if set
        3. Raise error if neither is available
        
        Returns:
            bytes: 32-byte encryption key for AES-256
            
        Raises:
            EncryptionError: If key not found or invalid format
        """
        # Try loading from file first
        if self.config.key_path and self.config.key_path.exists():
            try:
                with open(self.config.key_path, "rb") as f:
                    key = f.read()
                
                # Validate key length (must be 32 bytes for AES-256)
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
        elif self.config.key_env_var in os.environ:
            try:
                key_hex = os.environ[self.config.key_env_var]
                key = bytes.fromhex(key_hex)
                
                # Validate key length
                if len(key) != 32:
                    raise EncryptionError(
                        f"Encryption key must be exactly 32 bytes for AES-256, got {len(key)} bytes. "
                        f"Environment variable: {self.config.key_env_var}"
                    )
                
                return key
            except ValueError as e:
                raise EncryptionError(
                    f"Invalid hex format in environment variable {self.config.key_env_var}. "
                    f"Key must be 64 hexadecimal characters. Error: {e}"
                )
        
        # No key source available
        else:
            raise EncryptionError(
                f"Encryption key not found. Please provide either:\n"
                f"  - Key file at: {self.config.key_path}\n"
                f"  - Environment variable: {self.config.key_env_var}"
            )
    
    def encrypt(self, plaintext: bytes) -> bytes:
        """
        Encrypt data using AES-256-GCM authenticated encryption.
        
        The nonce is automatically generated and prepended to the ciphertext.
        Format: [12-byte nonce][ciphertext + 16-byte authentication tag]
        
        Args:
            plaintext: Raw bytes to encrypt
            
        Returns:
            bytes: Nonce + ciphertext + authentication tag
            
        Raises:
            EncryptionError: If encryption fails
        """
        try:
            # Generate random 96-bit (12-byte) nonce for GCM
            nonce = os.urandom(12)
            
            # Encrypt and authenticate (authentication tag is appended by AESGCM)
            ciphertext = self.aesgcm.encrypt(nonce, plaintext, None)
            
            # Prepend nonce to ciphertext for storage
            return nonce + ciphertext
        except Exception as e:
            raise EncryptionError(f"Encryption failed: {e}")
    
    def decrypt(self, ciphertext: bytes) -> bytes:
        """
        Decrypt data and verify authentication tag.
        
        Expects format: [12-byte nonce][ciphertext + 16-byte authentication tag]
        
        Args:
            ciphertext: Encrypted bytes with prepended nonce
            
        Returns:
            bytes: Decrypted plaintext
            
        Raises:
            IntegrityError: If authentication tag verification fails (tampering detected)
            EncryptionError: If decryption fails for other reasons
        """
        try:
            # Validate minimum length (12-byte nonce + 16-byte tag)
            if len(ciphertext) < 28:
                raise IntegrityError(
                    f"Invalid ciphertext: too short. Expected at least 28 bytes, got {len(ciphertext)} bytes"
                )
            
            # Extract nonce and actual ciphertext
            nonce = ciphertext[:12]
            actual_ciphertext = ciphertext[12:]
            
            # Decrypt and verify authentication tag
            plaintext = self.aesgcm.decrypt(nonce, actual_ciphertext, None)
            
            return plaintext
        except Exception as e:
            # AESGCM raises InvalidTag exception on authentication failure
            # Convert to IntegrityError for consistency with requirements
            raise IntegrityError(
                f"Decryption failed - data may be tampered or key is incorrect: {e}"
            )
