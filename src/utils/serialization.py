"""
Serialization utilities for Identity objects

This module provides versioned binary serialization for Identity objects,
enabling efficient storage and retrieval of face embeddings with metadata.

Binary Format:
- Magic number (4 bytes): b'FACE'
- Version (4 bytes): uint32 little-endian
- Identity ID (64 bytes): UTF-8 string, null-padded
- Name (256 bytes): UTF-8 string, null-padded
- Embedding dimension (4 bytes): uint32 little-endian
- Embedding data (dimension * 4 bytes): float32 array
- Metadata length (4 bytes): uint32 little-endian
- Metadata (variable): JSON-encoded UTF-8 string

Validates: Requirements 21.5, 21.6
"""

import json
import numpy as np
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.components.identity_database import Identity

# Binary format constants
MAGIC_NUMBER = b'FACE'
VERSION = 1


def serialize_identity(identity: 'Identity') -> bytes:
    """
    Serialize identity to versioned binary format.
    
    Converts an Identity object into a binary representation suitable for
    storage or transmission. The format includes a magic number and version
    for validation and future compatibility.
    
    Args:
        identity: Identity object to serialize
        
    Returns:
        Binary representation of the identity
        
    Example:
        >>> identity = Identity(
        ...     id="user-123",
        ...     name="John Doe",
        ...     embedding=np.random.randn(512).astype('float32'),
        ...     metadata={"enrolled": "2024-01-01"}
        ... )
        >>> data = serialize_identity(identity)
        >>> len(data)  # Magic + version + ID + name + dim + embedding + metadata
        
    Validates: Requirements 21.5
    """
    buffer = bytearray()
    
    # Magic number for format validation
    buffer.extend(MAGIC_NUMBER)
    
    # Version for compatibility checking
    buffer.extend(VERSION.to_bytes(4, 'little'))
    
    # Identity ID (UUID) - fixed 64 bytes, null-padded
    id_bytes = identity.id.encode('utf-8')
    if len(id_bytes) > 64:
        raise ValueError(f"Identity ID too long: {len(id_bytes)} bytes (max 64)")
    buffer.extend(id_bytes.ljust(64, b'\x00'))
    
    # Name - fixed 256 bytes, null-padded
    name_bytes = identity.name.encode('utf-8')
    if len(name_bytes) > 256:
        raise ValueError(f"Name too long: {len(name_bytes)} bytes (max 256)")
    buffer.extend(name_bytes.ljust(256, b'\x00'))
    
    # Embedding dimension
    embedding_dim = len(identity.embedding)
    buffer.extend(embedding_dim.to_bytes(4, 'little'))
    
    # Embedding data as float32
    embedding_float32 = identity.embedding.astype('float32')
    buffer.extend(embedding_float32.tobytes())
    
    # Metadata as JSON
    metadata_json = json.dumps(identity.metadata).encode('utf-8')
    buffer.extend(len(metadata_json).to_bytes(4, 'little'))
    buffer.extend(metadata_json)
    
    return bytes(buffer)


def deserialize_identity(data: bytes) -> 'Identity':
    """
    Deserialize identity from versioned binary format.
    
    Parses binary data created by serialize_identity() and reconstructs
    an Identity object. Validates magic number and version for compatibility.
    
    Args:
        data: Binary data to deserialize
        
    Returns:
        Reconstructed Identity object
        
    Raises:
        ValueError: If magic number is invalid, version is unsupported,
                   or data is corrupted/truncated
        
    Example:
        >>> data = serialize_identity(identity)
        >>> restored = deserialize_identity(data)
        >>> restored.id == identity.id
        True
        >>> np.allclose(restored.embedding, identity.embedding)
        True
        
    Validates: Requirements 21.6
    """
    # Import here to avoid circular dependency
    from src.components.identity_database import Identity
    
    offset = 0
    
    # Validate minimum size (magic + version + ID + name + dim)
    min_size = 4 + 4 + 64 + 256 + 4
    if len(data) < min_size:
        raise ValueError(
            f"Data too short: {len(data)} bytes (minimum {min_size})"
        )
    
    # Validate magic number
    magic = data[offset:offset+4]
    if magic != MAGIC_NUMBER:
        raise ValueError(
            f"Invalid magic number: {magic!r} (expected {MAGIC_NUMBER!r})"
        )
    offset += 4
    
    # Validate version
    version = int.from_bytes(data[offset:offset+4], 'little')
    if version != VERSION:
        raise ValueError(
            f"Unsupported version: {version} (expected {VERSION})"
        )
    offset += 4
    
    # Parse identity ID
    identity_id = data[offset:offset+64].rstrip(b'\x00').decode('utf-8')
    offset += 64
    
    # Parse name
    name = data[offset:offset+256].rstrip(b'\x00').decode('utf-8')
    offset += 256
    
    # Parse embedding dimension
    if offset + 4 > len(data):
        raise ValueError("Data truncated: missing embedding dimension")
    embedding_dim = int.from_bytes(data[offset:offset+4], 'little')
    offset += 4
    
    # Validate embedding dimension is reasonable
    if embedding_dim <= 0 or embedding_dim > 10000:
        raise ValueError(
            f"Invalid embedding dimension: {embedding_dim}"
        )
    
    # Parse embedding
    embedding_size = embedding_dim * 4  # 4 bytes per float32
    if offset + embedding_size > len(data):
        raise ValueError(
            f"Data truncated: expected {embedding_size} bytes for embedding, "
            f"but only {len(data) - offset} bytes remaining"
        )
    embedding_bytes = data[offset:offset+embedding_size]
    embedding = np.frombuffer(embedding_bytes, dtype='float32')
    offset += embedding_size
    
    # Parse metadata length
    if offset + 4 > len(data):
        raise ValueError("Data truncated: missing metadata length")
    metadata_length = int.from_bytes(data[offset:offset+4], 'little')
    offset += 4
    
    # Validate metadata length is reasonable
    if metadata_length < 0 or metadata_length > 1_000_000:
        raise ValueError(
            f"Invalid metadata length: {metadata_length}"
        )
    
    # Parse metadata
    if offset + metadata_length > len(data):
        raise ValueError(
            f"Data truncated: expected {metadata_length} bytes for metadata, "
            f"but only {len(data) - offset} bytes remaining"
        )
    metadata_json = data[offset:offset+metadata_length]
    
    try:
        metadata = json.loads(metadata_json.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise ValueError(f"Invalid metadata JSON: {e}")
    
    return Identity(
        id=identity_id,
        name=name,
        embedding=embedding,
        metadata=metadata
    )
