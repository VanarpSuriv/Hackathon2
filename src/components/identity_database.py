"""
Identity Database for Face Recognition Pipeline

This module provides a FAISS-based vector database for efficient similarity search
of face embeddings, supporting incremental addition and encrypted persistence.
"""

import faiss
import numpy as np
from typing import List, Tuple, Optional
from pathlib import Path
import pickle
from dataclasses import dataclass


@dataclass
class Identity:
    """
    Represents an identity with associated face embedding.
    
    Attributes:
        id: Unique identifier for the identity (UUID string)
        name: Human-readable name
        embedding: 512-dimensional normalized face embedding vector
        metadata: Additional metadata (enrollment date, photo path, etc.)
    """
    id: str
    name: str
    embedding: np.ndarray
    metadata: dict


class IdentityDatabase:
    """
    FAISS-based vector database for face recognition.
    
    Features:
    - IndexIVFPQ for efficient similarity search with product quantization
    - Incremental addition without full retraining
    - Encrypted persistence of index and identities
    - Top-k nearest neighbor search with distances
    
    Validates: Requirements 2.2, 2.5, 7.1, 7.2, 7.3, 7.4, 7.7
    """
    
    def __init__(self, config, encryption_service):
        """
        Initialize IdentityDatabase with dependency injection.
        
        Args:
            config: FAISSConfig object containing index parameters
            encryption_service: EncryptionService for encrypted persistence
        """
        self.config = config
        self.encryption = encryption_service
        self.index: Optional[faiss.Index] = None
        self.identities: List[Identity] = []
    
    def build_index(self, identities: List[Identity]) -> None:
        """
        Build FAISS IndexIVFPQ from identity embeddings with training.
        
        Creates an inverted file index with product quantization for memory-efficient
        similarity search. The index is trained on the provided embeddings.
        
        Args:
            identities: List of Identity objects with embeddings
            
        Raises:
            ValueError: If insufficient identities for clustering
        """
        if not identities:
            raise ValueError("Cannot build index with empty identity list")
        
        self.identities = identities
        embeddings = np.array([i.embedding for i in identities]).astype('float32')
        
        d = embeddings.shape[1]  # Embedding dimension
        n = embeddings.shape[0]  # Number of embeddings
        
        # Check if we have enough embeddings for IVF clustering
        # Need at least n_clusters embeddings for training
        if n < self.config.n_clusters:
            # Fall back to flat index if insufficient data
            self.index = faiss.IndexFlatL2(d)
            self.index.add(embeddings)
            return
        
        # Create quantizer for IVF (inverted file index)
        quantizer = faiss.IndexFlatL2(d)
        
        # Create IndexIVFPQ
        # Parameters:
        # - quantizer: coarse quantizer for IVF
        # - d: embedding dimension
        # - n_clusters: number of Voronoi cells
        # - pq_m: number of subquantizers (must divide d)
        # - pq_bits: bits per subquantizer code
        self.index = faiss.IndexIVFPQ(
            quantizer,
            d,
            self.config.n_clusters,
            self.config.pq_m,
            self.config.pq_bits
        )
        
        # Train index on embeddings
        self.index.train(embeddings)
        
        # Add embeddings to index
        self.index.add(embeddings)
    
    def add_identity(self, identity: Identity) -> None:
        """
        Add new identity to index without full retraining.
        
        Supports incremental addition by adding embedding to existing index
        without requiring retraining on all data.
        
        Args:
            identity: Identity object to add
            
        Raises:
            RuntimeError: If index has not been built yet
        """
        if self.index is None:
            raise RuntimeError(
                "Index not initialized. Call build_index() first or load() from disk."
            )
        
        # Add to identities list
        self.identities.append(identity)
        
        # Add embedding to FAISS index
        embedding = identity.embedding.reshape(1, -1).astype('float32')
        self.index.add(embedding)
    
    def search(self, query_embedding: np.ndarray, k: int = 1) -> List[Tuple[Identity, float]]:
        """
        Search for top-k nearest neighbors with distances.
        
        Performs similarity search using L2 distance in the FAISS index.
        Returns identities sorted by ascending distance (closest first).
        
        Args:
            query_embedding: Query embedding vector (512-dim)
            k: Number of nearest neighbors to return
            
        Returns:
            List of (Identity, distance) tuples sorted by distance
            
        Raises:
            RuntimeError: If index has not been built yet
        """
        if self.index is None:
            raise RuntimeError(
                "Index not initialized. Call build_index() first or load() from disk."
            )
        
        # Reshape query to (1, d) for FAISS
        query = query_embedding.reshape(1, -1).astype('float32')
        
        # Search index
        distances, indices = self.index.search(query, k)
        
        # Build results list
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            # Check if index is valid (FAISS returns -1 for missing results)
            if 0 <= idx < len(self.identities):
                results.append((self.identities[idx], float(dist)))
        
        return results
    
    def save(self, path: Path) -> None:
        """
        Persist index and identities to encrypted storage.
        
        Serializes FAISS index and identities list, encrypts them,
        and writes to disk for later loading.
        
        Args:
            path: Directory path for saving encrypted files
            
        Raises:
            RuntimeError: If index has not been built yet
            IOError: If file operations fail
        """
        if self.index is None:
            raise RuntimeError(
                "Index not initialized. Call build_index() first."
            )
        
        # Create directory if it doesn't exist
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        
        # Serialize FAISS index to bytes
        index_bytes = faiss.serialize_index(self.index)
        
        # Serialize identities to bytes using pickle
        identities_bytes = pickle.dumps(self.identities)
        
        # Encrypt both
        encrypted_index = self.encryption.encrypt(index_bytes)
        encrypted_identities = self.encryption.encrypt(identities_bytes)
        
        # Write to disk
        with open(path / "index.enc", "wb") as f:
            f.write(encrypted_index)
        with open(path / "identities.enc", "wb") as f:
            f.write(encrypted_identities)
    
    def load(self, path: Path) -> None:
        """
        Load index and identities from encrypted storage.
        
        Reads encrypted files, decrypts them, and deserializes
        FAISS index and identities list.
        
        Args:
            path: Directory path containing encrypted files
            
        Raises:
            FileNotFoundError: If encrypted files don't exist
            IntegrityError: If decryption fails (tampering detected)
            IOError: If file operations fail
        """
        path = Path(path)
        
        # Check if files exist
        index_file = path / "index.enc"
        identities_file = path / "identities.enc"
        
        if not index_file.exists():
            raise FileNotFoundError(
                f"Encrypted index file not found: {index_file}"
            )
        if not identities_file.exists():
            raise FileNotFoundError(
                f"Encrypted identities file not found: {identities_file}"
            )
        
        # Read encrypted data
        with open(index_file, "rb") as f:
            encrypted_index = f.read()
        with open(identities_file, "rb") as f:
            encrypted_identities = f.read()
        
        # Decrypt (will raise IntegrityError if tampered)
        index_bytes = self.encryption.decrypt(encrypted_index)
        identities_bytes = self.encryption.decrypt(encrypted_identities)
        
        # Deserialize FAISS index
        self.index = faiss.deserialize_index(index_bytes)
        
        # Deserialize identities
        self.identities = pickle.loads(identities_bytes)
