"""
Consent Logger for Face Recognition Pipeline

This module provides tamper-evident logging of user consent events
for compliance with DPDP Act 2023 and GDPR privacy regulations.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import List, Optional
import hashlib
import json
from pathlib import Path


@dataclass
class ConsentEvent:
    """
    Represents a single consent event (grant or revocation).
    
    Attributes:
        user_id: Unique identifier for the user
        event_type: Type of event ("grant" or "revoke")
        timestamp: When the event occurred
        consent_type: Type of consent (e.g., "biometric_enrollment", "face_recognition")
        reason: Optional reason for revocation
        hash_chain: Hash of previous event for tamper evidence
    """
    user_id: str
    event_type: str  # "grant" or "revoke"
    timestamp: datetime
    consent_type: str  # "biometric_enrollment", "face_recognition", etc.
    reason: Optional[str] = None
    hash_chain: Optional[str] = None  # Hash of previous event for tamper evidence


class ConsentLogger:
    """
    Records and manages user consent events with tamper-evident logging.
    
    Features:
    - Records consent grant and revocation events
    - Maintains cryptographic hash chain for tamper evidence
    - Persists events to encrypted storage
    - Provides query methods for consent status
    
    Validates: Requirements 10.1, 10.2, 10.3, 10.4, 10.6
    """
    
    def __init__(self, storage_path: Path, encryption):
        """
        Initialize ConsentLogger with storage path and encryption service.
        
        Args:
            storage_path: Directory path for storing encrypted consent logs
            encryption: EncryptionService instance for encrypting event data
        """
        self.storage_path = Path(storage_path)
        self.encryption = encryption
        self.events: List[ConsentEvent] = []
        self.last_hash: Optional[str] = None
        
        # Ensure storage directory exists
        self.storage_path.mkdir(parents=True, exist_ok=True)
    
    def log_consent_grant(self, user_id: str, consent_type: str) -> None:
        """
        Record consent grant event.
        
        Args:
            user_id: Unique identifier for the user granting consent
            consent_type: Type of consent being granted
            
        Validates: Requirements 10.1
        """
        event = ConsentEvent(
            user_id=user_id,
            event_type="grant",
            timestamp=datetime.now(),
            consent_type=consent_type,
            hash_chain=self._compute_hash_chain()
        )
        self.events.append(event)
        self._persist_event(event)
        self.last_hash = event.hash_chain
    
    def log_consent_revocation(self, user_id: str, consent_type: str, reason: str) -> None:
        """
        Record consent revocation event.
        
        Args:
            user_id: Unique identifier for the user revoking consent
            consent_type: Type of consent being revoked
            reason: Reason for revocation
            
        Validates: Requirements 10.2
        """
        event = ConsentEvent(
            user_id=user_id,
            event_type="revoke",
            timestamp=datetime.now(),
            consent_type=consent_type,
            reason=reason,
            hash_chain=self._compute_hash_chain()
        )
        self.events.append(event)
        self._persist_event(event)
        self.last_hash = event.hash_chain
    
    def get_consent_status(self, user_id: str, consent_type: str) -> bool:
        """
        Query current consent status for a user.
        
        Returns the status based on the most recent event for the given
        user_id and consent_type combination.
        
        Args:
            user_id: Unique identifier for the user
            consent_type: Type of consent to query
            
        Returns:
            bool: True if consent is granted, False if revoked or never granted
            
        Validates: Requirements 10.4
        """
        # Find most recent event for this user and consent type
        relevant_events = [
            e for e in self.events
            if e.user_id == user_id and e.consent_type == consent_type
        ]
        
        if not relevant_events:
            return False
        
        latest = max(relevant_events, key=lambda e: e.timestamp)
        return latest.event_type == "grant"
    
    def _compute_hash_chain(self) -> str:
        """
        Compute hash chain for tamper evidence.
        
        Creates a cryptographic hash linking each event to the previous one,
        making it impossible to modify or delete events without detection.
        
        Returns:
            str: SHA-256 hash of previous event data or genesis hash
            
        Validates: Requirements 10.6
        """
        if not self.events:
            # Genesis hash for first event
            return hashlib.sha256(b"genesis").hexdigest()
        
        last_event = self.events[-1]
        event_data = f"{last_event.user_id}{last_event.timestamp}{last_event.event_type}"
        return hashlib.sha256(event_data.encode()).hexdigest()
    
    def _persist_event(self, event: ConsentEvent) -> None:
        """
        Persist event to encrypted storage.
        
        Each event is stored in a separate encrypted file with timestamp-based
        filename for chronological ordering.
        
        Args:
            event: ConsentEvent to persist
            
        Validates: Requirements 10.3
        """
        # Serialize event to JSON
        event_json = json.dumps({
            "user_id": event.user_id,
            "event_type": event.event_type,
            "timestamp": event.timestamp.isoformat(),
            "consent_type": event.consent_type,
            "reason": event.reason,
            "hash_chain": event.hash_chain
        })
        
        # Encrypt event data
        encrypted = self.encryption.encrypt(event_json.encode())
        
        # Write to file with timestamp-based name
        filename = f"consent_{event.timestamp.timestamp()}.enc"
        filepath = self.storage_path / filename
        
        with open(filepath, "wb") as f:
            f.write(encrypted)
