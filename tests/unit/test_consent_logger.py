"""
Unit tests for ConsentLogger

Tests consent logging, revocation, status queries, hash chain computation,
and encrypted persistence.
"""

import pytest
import tempfile
from pathlib import Path
from datetime import datetime
import json
import time

from src.components.consent import ConsentLogger, ConsentEvent
from src.components.encryption import EncryptionService
from src.components.configuration import EncryptionConfig


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files"""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def encryption_service(temp_dir):
    """Create an EncryptionService for testing"""
    # Create encryption key file (32 bytes for AES-256)
    key_file = temp_dir / "encryption.key"
    key_file.write_bytes(b'0' * 32)
    
    config = EncryptionConfig(
        algorithm='AES-256-GCM',
        key_path=key_file,
        key_env_var='TEST_KEY'
    )
    
    return EncryptionService(config)


@pytest.fixture
def consent_logger(temp_dir, encryption_service):
    """Create a ConsentLogger instance for testing"""
    storage_path = temp_dir / "consent_logs"
    return ConsentLogger(storage_path, encryption_service)


class TestConsentLogger:
    """Test suite for ConsentLogger"""
    
    def test_initialization(self, temp_dir, encryption_service):
        """Test ConsentLogger initialization creates storage directory"""
        storage_path = temp_dir / "consent_logs"
        logger = ConsentLogger(storage_path, encryption_service)
        
        assert logger.storage_path == storage_path
        assert logger.storage_path.exists()
        assert logger.storage_path.is_dir()
        assert logger.encryption == encryption_service
        assert logger.events == []
        assert logger.last_hash is None
    
    def test_log_consent_grant(self, consent_logger):
        """Test logging a consent grant event"""
        user_id = "user123"
        consent_type = "biometric_enrollment"
        
        consent_logger.log_consent_grant(user_id, consent_type)
        
        # Verify event was added to events list
        assert len(consent_logger.events) == 1
        event = consent_logger.events[0]
        
        assert event.user_id == user_id
        assert event.event_type == "grant"
        assert event.consent_type == consent_type
        assert event.reason is None
        assert event.hash_chain is not None
        assert isinstance(event.timestamp, datetime)
        
        # Verify last_hash was updated
        assert consent_logger.last_hash == event.hash_chain
    
    def test_log_consent_revocation(self, consent_logger):
        """Test logging a consent revocation event"""
        user_id = "user456"
        consent_type = "face_recognition"
        reason = "User requested data deletion"
        
        consent_logger.log_consent_revocation(user_id, consent_type, reason)
        
        # Verify event was added to events list
        assert len(consent_logger.events) == 1
        event = consent_logger.events[0]
        
        assert event.user_id == user_id
        assert event.event_type == "revoke"
        assert event.consent_type == consent_type
        assert event.reason == reason
        assert event.hash_chain is not None
        assert isinstance(event.timestamp, datetime)
        
        # Verify last_hash was updated
        assert consent_logger.last_hash == event.hash_chain
    
    def test_get_consent_status_never_granted(self, consent_logger):
        """Test consent status for user who never granted consent"""
        status = consent_logger.get_consent_status("user999", "biometric_enrollment")
        assert status is False
    
    def test_get_consent_status_granted(self, consent_logger):
        """Test consent status after granting consent"""
        user_id = "user123"
        consent_type = "biometric_enrollment"
        
        consent_logger.log_consent_grant(user_id, consent_type)
        
        status = consent_logger.get_consent_status(user_id, consent_type)
        assert status is True
    
    def test_get_consent_status_revoked(self, consent_logger):
        """Test consent status after revoking consent"""
        user_id = "user123"
        consent_type = "biometric_enrollment"
        
        consent_logger.log_consent_grant(user_id, consent_type)
        consent_logger.log_consent_revocation(user_id, consent_type, "User request")
        
        status = consent_logger.get_consent_status(user_id, consent_type)
        assert status is False
    
    def test_get_consent_status_grant_after_revoke(self, consent_logger):
        """Test consent status after granting again after revocation"""
        user_id = "user123"
        consent_type = "biometric_enrollment"
        
        consent_logger.log_consent_grant(user_id, consent_type)
        consent_logger.log_consent_revocation(user_id, consent_type, "User request")
        time.sleep(0.01)  # Ensure different timestamps
        consent_logger.log_consent_grant(user_id, consent_type)
        
        status = consent_logger.get_consent_status(user_id, consent_type)
        assert status is True
    
    def test_get_consent_status_multiple_consent_types(self, consent_logger):
        """Test consent status with multiple consent types for same user"""
        user_id = "user123"
        
        consent_logger.log_consent_grant(user_id, "biometric_enrollment")
        consent_logger.log_consent_revocation(user_id, "face_recognition", "Not needed")
        
        # biometric_enrollment should be granted
        assert consent_logger.get_consent_status(user_id, "biometric_enrollment") is True
        
        # face_recognition should be revoked
        assert consent_logger.get_consent_status(user_id, "face_recognition") is False
    
    def test_get_consent_status_multiple_users(self, consent_logger):
        """Test consent status with multiple users"""
        consent_logger.log_consent_grant("user1", "biometric_enrollment")
        consent_logger.log_consent_revocation("user2", "biometric_enrollment", "User request")
        
        assert consent_logger.get_consent_status("user1", "biometric_enrollment") is True
        assert consent_logger.get_consent_status("user2", "biometric_enrollment") is False
    
    def test_compute_hash_chain_genesis(self, consent_logger):
        """Test hash chain computation for first event (genesis)"""
        hash_chain = consent_logger._compute_hash_chain()
        
        # Genesis hash should be consistent
        import hashlib
        expected = hashlib.sha256(b"genesis").hexdigest()
        assert hash_chain == expected
    
    def test_compute_hash_chain_subsequent_events(self, consent_logger):
        """Test hash chain computation links events together"""
        # Log first event
        consent_logger.log_consent_grant("user1", "biometric_enrollment")
        first_hash = consent_logger.events[0].hash_chain
        
        # Log second event
        time.sleep(0.01)  # Ensure different timestamps
        consent_logger.log_consent_grant("user2", "face_recognition")
        second_hash = consent_logger.events[1].hash_chain
        
        # Hashes should be different
        assert first_hash != second_hash
        
        # Second hash should be computed from first event data
        import hashlib
        first_event = consent_logger.events[0]
        event_data = f"{first_event.user_id}{first_event.timestamp}{first_event.event_type}"
        expected_second_hash = hashlib.sha256(event_data.encode()).hexdigest()
        assert second_hash == expected_second_hash
    
    def test_persist_event_creates_file(self, consent_logger):
        """Test that persisting an event creates an encrypted file"""
        consent_logger.log_consent_grant("user123", "biometric_enrollment")
        
        # Check that a file was created
        files = list(consent_logger.storage_path.glob("consent_*.enc"))
        assert len(files) == 1
        
        # Verify file is not empty
        assert files[0].stat().st_size > 0
    
    def test_persist_event_encryption(self, consent_logger, encryption_service):
        """Test that persisted events are encrypted"""
        user_id = "user123"
        consent_type = "biometric_enrollment"
        
        consent_logger.log_consent_grant(user_id, consent_type)
        
        # Read the encrypted file
        files = list(consent_logger.storage_path.glob("consent_*.enc"))
        with open(files[0], "rb") as f:
            encrypted_data = f.read()
        
        # Decrypt and verify content
        decrypted_data = encryption_service.decrypt(encrypted_data)
        event_dict = json.loads(decrypted_data.decode())
        
        assert event_dict["user_id"] == user_id
        assert event_dict["event_type"] == "grant"
        assert event_dict["consent_type"] == consent_type
        assert event_dict["reason"] is None
        assert "timestamp" in event_dict
        assert "hash_chain" in event_dict
    
    def test_persist_event_multiple_files(self, consent_logger):
        """Test that multiple events create multiple files"""
        consent_logger.log_consent_grant("user1", "biometric_enrollment")
        time.sleep(0.01)  # Ensure different timestamps
        consent_logger.log_consent_grant("user2", "face_recognition")
        time.sleep(0.01)
        consent_logger.log_consent_revocation("user1", "biometric_enrollment", "Test")
        
        # Check that three files were created
        files = list(consent_logger.storage_path.glob("consent_*.enc"))
        assert len(files) == 3
    
    def test_persist_event_filename_format(self, consent_logger):
        """Test that persisted event filenames follow expected format"""
        consent_logger.log_consent_grant("user123", "biometric_enrollment")
        
        files = list(consent_logger.storage_path.glob("consent_*.enc"))
        assert len(files) == 1
        
        # Filename should be consent_<timestamp>.enc
        filename = files[0].name
        assert filename.startswith("consent_")
        assert filename.endswith(".enc")
        
        # Extract timestamp from filename
        timestamp_str = filename[8:-4]  # Remove "consent_" and ".enc"
        timestamp = float(timestamp_str)
        
        # Timestamp should be reasonable (within last minute)
        now = datetime.now().timestamp()
        assert abs(now - timestamp) < 60
    
    def test_hash_chain_tamper_evidence(self, consent_logger):
        """Test that hash chain provides tamper evidence"""
        # Log multiple events
        consent_logger.log_consent_grant("user1", "biometric_enrollment")
        time.sleep(0.01)
        consent_logger.log_consent_grant("user2", "face_recognition")
        time.sleep(0.01)
        consent_logger.log_consent_grant("user3", "biometric_enrollment")
        
        # Each event should have a unique hash
        hashes = [event.hash_chain for event in consent_logger.events]
        assert len(hashes) == len(set(hashes))  # All hashes are unique
        
        # Modifying an event would break the chain
        original_user_id = consent_logger.events[1].user_id
        consent_logger.events[1].user_id = "tampered"
        
        # Recompute hash for third event
        import hashlib
        second_event = consent_logger.events[1]
        event_data = f"{second_event.user_id}{second_event.timestamp}{second_event.event_type}"
        recomputed_hash = hashlib.sha256(event_data.encode()).hexdigest()
        
        # Recomputed hash should differ from stored hash in third event
        assert recomputed_hash != consent_logger.events[2].hash_chain
        
        # Restore original value
        consent_logger.events[1].user_id = original_user_id
    
    def test_consent_event_dataclass(self):
        """Test ConsentEvent dataclass creation"""
        timestamp = datetime.now()
        event = ConsentEvent(
            user_id="user123",
            event_type="grant",
            timestamp=timestamp,
            consent_type="biometric_enrollment",
            reason=None,
            hash_chain="abc123"
        )
        
        assert event.user_id == "user123"
        assert event.event_type == "grant"
        assert event.timestamp == timestamp
        assert event.consent_type == "biometric_enrollment"
        assert event.reason is None
        assert event.hash_chain == "abc123"
    
    def test_consent_event_with_reason(self):
        """Test ConsentEvent with revocation reason"""
        event = ConsentEvent(
            user_id="user456",
            event_type="revoke",
            timestamp=datetime.now(),
            consent_type="face_recognition",
            reason="User requested data deletion",
            hash_chain="def456"
        )
        
        assert event.reason == "User requested data deletion"
    
    def test_multiple_consent_types_same_user(self, consent_logger):
        """Test handling multiple consent types for the same user"""
        user_id = "user123"
        
        # Grant different types of consent
        consent_logger.log_consent_grant(user_id, "biometric_enrollment")
        consent_logger.log_consent_grant(user_id, "face_recognition")
        consent_logger.log_consent_grant(user_id, "data_processing")
        
        # All should be granted
        assert consent_logger.get_consent_status(user_id, "biometric_enrollment") is True
        assert consent_logger.get_consent_status(user_id, "face_recognition") is True
        assert consent_logger.get_consent_status(user_id, "data_processing") is True
        
        # Revoke one type
        consent_logger.log_consent_revocation(user_id, "face_recognition", "Not needed")
        
        # Only face_recognition should be revoked
        assert consent_logger.get_consent_status(user_id, "biometric_enrollment") is True
        assert consent_logger.get_consent_status(user_id, "face_recognition") is False
        assert consent_logger.get_consent_status(user_id, "data_processing") is True
    
    def test_storage_path_creation(self, temp_dir, encryption_service):
        """Test that storage path is created if it doesn't exist"""
        storage_path = temp_dir / "nested" / "consent_logs"
        assert not storage_path.exists()
        
        logger = ConsentLogger(storage_path, encryption_service)
        
        assert storage_path.exists()
        assert storage_path.is_dir()
    
    def test_empty_events_list_initially(self, consent_logger):
        """Test that events list is empty on initialization"""
        assert consent_logger.events == []
        assert len(consent_logger.events) == 0
    
    def test_events_list_grows_with_logging(self, consent_logger):
        """Test that events list grows as events are logged"""
        assert len(consent_logger.events) == 0
        
        consent_logger.log_consent_grant("user1", "biometric_enrollment")
        assert len(consent_logger.events) == 1
        
        consent_logger.log_consent_grant("user2", "face_recognition")
        assert len(consent_logger.events) == 2
        
        consent_logger.log_consent_revocation("user1", "biometric_enrollment", "Test")
        assert len(consent_logger.events) == 3
