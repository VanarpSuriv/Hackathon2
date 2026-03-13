# Implementation Plan: Face Recognition Pipeline Refactor

## Overview

This implementation plan transforms the legacy face recognition system into a modern, secure, and scalable solution. The refactor addresses critical code smells (global variables, magic numbers, single-face assumption, thread-safety violations) and introduces state-of-the-art deep learning models, FAISS vector database, passive liveness detection, AES-256 encryption, and FastAPI with WebRTC streaming.

The implementation follows a bottom-up approach: configuration management → core components → data layer → API layer → integration → testing. Each task builds incrementally, ensuring the system remains functional at every checkpoint.

## Tasks

- [x] 1. Set up project structure and dependencies
  - Create directory structure: `src/components/`, `src/api/`, `src/utils/`, `tests/unit/`, `tests/integration/`, `tests/property/`, `models/`, `data/`, `keys/`, `logs/`
  - Create `requirements.txt` with dependencies: fastapi, uvicorn, opencv-python, onnxruntime-gpu, faiss-gpu, cryptography, pyyaml, pydantic, aiortc, hypothesis, pytest, pytest-cov
  - Create `requirements-dev.txt` with development dependencies
  - Create `.gitignore` for Python project
  - Create `config.example.yaml` template with all configuration sections
  - _Requirements: 1.1, 1.2, 18.1_

- [x] 2. Implement configuration management system
  - [x] 2.1 Create configuration dataclasses and ConfigurationManager
    - Implement dataclasses: `DetectionConfig`, `EmbeddingConfig`, `LivenessConfig`, `FAISSConfig`, `CameraConfig`, `EncryptionConfig`, `SystemConfig`
    - Implement `ConfigurationManager` class with `load()`, `_parse_config()`, `_validate_config()` methods
    - Validate file paths exist, numeric ranges are valid, model formats are correct
    - Raise descriptive `ConfigurationError` for invalid parameters
    - _Requirements: 1.1, 1.3, 1.4, 1.5, 1.6, 18.1, 18.2, 18.3, 18.4, 18.5, 18.6_
  
  - [ ]* 2.2 Write property test for configuration round-trip
    - **Property 2: Configuration Round-Trip Preserves Semantics**
    - **Validates: Requirements 21.4**
    - Use Hypothesis to generate valid configuration dictionaries
    - Test: parse → to_yaml → parse produces equivalent configuration
  
  - [ ]* 2.3 Write unit tests for ConfigurationManager
    - Test loading valid config.yaml
    - Test validation errors for missing files, out-of-range values, invalid formats
    - Test error messages contain parameter names and valid ranges
    - _Requirements: 1.3, 1.4, 1.5_

- [x] 3. Implement encryption service
  - [x] 3.1 Create EncryptionService class
    - Implement AES-256-GCM encryption using `cryptography` library
    - Implement `_load_key()` from file or environment variable
    - Implement `encrypt()` method prepending nonce to ciphertext
    - Implement `decrypt()` method with authentication tag verification
    - Raise `IntegrityError` on decryption failure
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5, 9.6, 9.7_
  
  - [ ]* 3.2 Write property test for encryption round-trip
    - **Property 11: Encryption Round-Trip Preserves Data**
    - **Validates: Requirements 9.1, 9.2, 9.4, 9.5**
    - Use Hypothesis to generate random byte arrays
    - Test: encrypt → decrypt produces original data
  
  - [ ]* 3.3 Write property test for tamper detection
    - **Property 12: Tampered Ciphertext Raises Integrity Error**
    - **Validates: Requirements 9.7**
    - Generate encrypted data, modify random byte, verify decryption raises `IntegrityError`
  
  - [ ]* 3.4 Write unit tests for EncryptionService
    - Test key loading from file and environment variable
    - Test encryption produces different ciphertext for same plaintext (due to nonce)
    - Test decryption with wrong key raises error
    - _Requirements: 9.3, 9.7_

- [x] 4. Implement consent logging system
  - [x] 4.1 Create ConsentLogger class
    - Implement `ConsentEvent` dataclass with hash chain field
    - Implement `log_consent_grant()` and `log_consent_revocation()` methods
    - Implement `get_consent_status()` query method
    - Implement `_compute_hash_chain()` for tamper evidence
    - Implement `_persist_event()` using EncryptionService
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.6_
  
  - [x]* 4.2 Write unit tests for ConsentLogger
    - Test consent grant and revocation logging
    - Test consent status queries
    - Test hash chain computation for tamper evidence
    - Test encrypted persistence of events
    - _Requirements: 10.1, 10.2, 10.3, 10.6_

- [x] 5. Checkpoint - Configuration and security foundations complete
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implement face detection component
  - [x] 6.1 Create FaceDetector class
    - Implement `FaceDetection` dataclass with bbox and confidence fields
    - Implement `FaceDetector.__init__()` with dependency injection of `DetectionConfig`
    - Implement `_load_model()` supporting RetinaFace and YOLO-face models
    - Configure OpenCV DNN with CUDA backend when `use_cuda=True`
    - Implement `detect()` method returning list of `FaceDetection` objects
    - Filter detections below confidence threshold and minimum face size
    - _Requirements: 2.2, 2.3, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 5.1, 5.3_
  
  - [ ]* 6.2 Write property test for detection output structure
    - **Property 3: Face Detection Returns Structured Results**
    - **Validates: Requirements 3.3, 3.5, 3.6**
    - Generate random images, verify all detections have valid bbox and confidence >= threshold
  
  - [ ]* 6.3 Write unit tests for FaceDetector
    - Test model loading with valid and invalid paths
    - Test CUDA backend configuration and CPU fallback
    - Test detection filtering by confidence and size thresholds
    - Test detection on images with 0, 1, and multiple faces
    - _Requirements: 3.3, 3.5, 5.1, 5.3_

- [-] 7. Implement feature extraction component
  - [x] 7.1 Create FeatureExtractor class
    - Implement `FeatureExtractor.__init__()` with dependency injection of `EmbeddingConfig`
    - Implement `_create_session()` with ONNX Runtime and CUDA execution provider
    - Implement `extract()` method with preprocessing (resize, normalize, CHW format)
    - Apply L2 normalization to embedding vectors
    - Reject face regions smaller than 20x20 pixels (return None)
    - _Requirements: 2.2, 2.4, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 5.2, 5.4_
  
  - [ ]* 7.2 Write property test for embedding dimensionality and normalization
    - **Property 4: Embedding Dimensionality and Normalization**
    - **Validates: Requirements 4.3, 4.4**
    - Generate random face regions >= 20x20, verify embedding is 512-dim with L2 norm = 1.0
  
  - [ ]* 7.3 Write property test for undersized face rejection
    - **Property 5: Undersized Face Rejection**
    - **Validates: Requirements 4.6**
    - Generate face regions < 20x20, verify extractor returns None
  
  - [ ]* 7.4 Write unit tests for FeatureExtractor
    - Test ONNX model loading and CUDA provider configuration
    - Test preprocessing pipeline (resize, normalize, transpose)
    - Test L2 normalization produces unit vectors
    - Test rejection of undersized faces
    - _Requirements: 4.5, 4.6, 5.2, 5.4_

- [~] 8. Implement liveness detection component
  - [x] 8.1 Create LivenessValidator class
    - Implement `LivenessValidator.__init__()` with dependency injection of `LivenessConfig`
    - Implement `_create_session()` with ONNX Runtime
    - Implement `validate()` method returning liveness score [0.0, 1.0]
    - Implement `is_live()` method comparing score to threshold
    - _Requirements: 8.1, 8.2, 8.4_
  
  - [ ]* 8.2 Write property test for liveness score range
    - **Property 9: Liveness Score Range Validation**
    - **Validates: Requirements 8.2**
    - Generate random face regions, verify liveness score is in [0.0, 1.0]
  
  - [ ]* 8.3 Write unit tests for LivenessValidator
    - Test liveness score computation
    - Test threshold comparison in `is_live()`
    - Test with mock presentation attack images (if available)
    - _Requirements: 8.2, 8.3_

- [x] 9. Checkpoint - Core detection and extraction components complete
  - Ensure all tests pass, ask the user if questions arise.

- [~] 10. Implement FAISS identity database
  - [x] 10.1 Create IdentityDatabase class
    - Implement `Identity` dataclass with id, name, embedding, metadata fields
    - Implement `IdentityDatabase.__init__()` with dependency injection of `FAISSConfig` and `EncryptionService`
    - Implement `build_index()` creating FAISS IndexIVFPQ with training
    - Implement `add_identity()` for incremental addition without retraining
    - Implement `search()` returning top-k nearest neighbors with distances
    - _Requirements: 2.2, 2.5, 7.1, 7.2, 7.3, 7.4, 7.7_
  
  - [x] 10.2 Implement encrypted persistence for IdentityDatabase
    - Implement `save()` method serializing index and identities to encrypted files
    - Implement `load()` method deserializing from encrypted storage
    - Use EncryptionService for encryption/decryption
    - Validate index integrity after loading
    - _Requirements: 7.5, 7.6, 9.4, 9.5_
  
  - [ ]* 10.3 Write property test for FAISS search returns top-k
    - **Property 7: FAISS Search Returns Top-K Neighbors**
    - **Validates: Requirements 7.3**
    - Generate random embeddings, build index, verify search returns <= k results sorted by distance
  
  - [ ]* 10.4 Write property test for incremental addition retrieval
    - **Property 8: FAISS Incremental Addition Retrieval**
    - **Validates: Requirements 7.4**
    - Build index, add new identity, search with its embedding, verify it's returned as top result
  
  - [ ]* 10.5 Write unit tests for IdentityDatabase
    - Test index building with various embedding counts
    - Test incremental addition
    - Test search with different k values
    - Test encrypted save and load
    - Test fallback to flat index when insufficient embeddings
    - _Requirements: 7.4, 7.5, 7.6, 16.6_

- [~] 11. Implement embedding serialization
  - [ ] 11.1 Create serialization functions
    - Implement `serialize_identity()` function with versioned binary format
    - Implement `deserialize_identity()` function parsing binary format
    - Include magic number, version, identity fields, embedding data, metadata
    - _Requirements: 21.5, 21.6_
  
  - [ ]* 11.2 Write property test for serialization round-trip
    - **Property 13: Embedding Serialization Round-Trip Preserves Values**
    - **Validates: Requirements 21.7**
    - Generate random Identity objects, serialize → deserialize, verify numerical equivalence
  
  - [ ]* 11.3 Write unit tests for serialization
    - Test serialization format structure (magic number, version, fields)
    - Test deserialization with invalid data raises errors
    - Test version compatibility checking
    - _Requirements: 21.5, 21.6_

- [~] 12. Implement camera management
  - [~] 12.1 Create CameraManager class
    - Implement `CameraManager.__init__()` with dependency injection of `CameraConfig`
    - Implement `start()` method initializing camera and starting capture thread
    - Implement `_initialize_camera()` with optimal settings and warmup period
    - Implement `_capture_loop()` background thread pushing frames to queue
    - Implement `get_frame()` thread-safe method returning latest frame
    - Implement `stop()` method for cleanup
    - Use threading.Event for ready signaling
    - _Requirements: 2.2, 11.1, 11.2, 11.3, 11.4, 11.5, 11.6, 11.7_
  
  - [ ]* 12.2 Write unit tests for CameraManager
    - Test camera initialization with valid and invalid device IDs
    - Test warmup period and ready event signaling
    - Test thread-safe frame distribution
    - Test graceful handling of frame capture failures
    - Use mock camera for testing without hardware
    - _Requirements: 11.1, 11.5, 11.6, 11.7_

- [~] 13. Checkpoint - Data layer and camera management complete
  - Ensure all tests pass, ask the user if questions arise.

- [~] 14. Implement recognition engine orchestrator
  - [~] 14.1 Create RecognitionEngine class
    - Implement `RecognitionResult` dataclass with all required fields
    - Implement `RecognitionEngine.__init__()` with dependency injection of all components
    - Implement `process_frame()` orchestrating detection → liveness → extraction → identification
    - Implement `_process_face()` for single face processing
    - Process all detected faces (eliminate single-face assumption)
    - Associate each result with corresponding bounding box
    - Label unknown faces as "Unknown" with identity_id=None
    - _Requirements: 2.1, 2.2, 2.7, 6.1, 6.2, 6.3, 6.4, 6.5, 8.3, 17.1, 17.2, 17.3, 17.4_
  
  - [ ]* 14.2 Write property test for multi-face processing completeness
    - **Property 6: Multi-Face Processing Completeness**
    - **Validates: Requirements 6.2, 6.4**
    - Generate frames with N faces, verify N results returned with correct bbox associations
  
  - [ ]* 14.3 Write property test for recognition result structure
    - **Property 14: Recognition Results Contain Required Fields**
    - **Validates: Requirements 17.3**
    - Process random frames, verify all results have bbox, identity_name, confidence, liveness_score, is_live
  
  - [ ]* 14.4 Write property test for unknown face labeling
    - **Property 15: Unknown Face Labeling**
    - **Validates: Requirements 17.4**
    - Process faces not in database, verify identity_name="Unknown" and identity_id=None
  
  - [ ]* 14.5 Write property test for liveness rejection
    - **Property 10: Liveness Rejection Below Threshold**
    - **Validates: Requirements 8.3**
    - Generate faces with low liveness scores, verify no identity matching performed
  
  - [ ]* 14.6 Write property test for pipeline stage execution
    - **Property 18: Recognition Pipeline Executes All Stages**
    - **Validates: Requirements 17.2**
    - Verify detection, liveness, extraction, and search stages execute for each face
  
  - [ ]* 14.7 Write unit tests for RecognitionEngine
    - Test frame processing with 0, 1, and multiple faces
    - Test liveness rejection flow
    - Test unknown face handling
    - Test integration with all components
    - _Requirements: 6.2, 8.3, 17.2, 17.3, 17.4_

- [~] 15. Implement error handling and resilience
  - [~] 15.1 Create custom exception hierarchy
    - Implement base `FaceRecognitionError` and specific exceptions
    - Implement `retry_with_backoff()` utility function
    - Add try-except blocks to all I/O operations
    - Implement graceful degradation for GPU unavailability
    - Log errors with context information
    - _Requirements: 2.6, 5.3, 14.1, 14.2, 14.3, 14.4_
  
  - [ ]* 15.2 Write unit tests for error handling
    - Test exception hierarchy and error messages
    - Test retry logic with exponential backoff
    - Test graceful degradation scenarios
    - Test error logging with context
    - _Requirements: 14.1, 14.2, 14.3_

- [~] 16. Checkpoint - Core recognition pipeline complete
  - Ensure all tests pass, ask the user if questions arise.

- [~] 17. Implement embedding extraction pipeline script
  - [~] 17.1 Create extract_embeddings.py script
    - Accept dataset directory path as command-line argument
    - Iterate through directory structure deriving identity labels from folder names
    - For each image: detect faces, validate liveness, extract embeddings
    - Skip images with no faces or undersized faces (log skipped files)
    - Save extracted embeddings to encrypted storage using serialization format
    - Display progress indicators (processed count / total count)
    - Report total embeddings extracted and errors encountered
    - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5, 15.6, 15.7_
  
  - [ ]* 17.2 Write property test for multi-face embedding extraction
    - **Property 16: Multi-Face Embedding Extraction**
    - **Validates: Requirements 15.2**
    - Generate images with N faces, verify N embeddings extracted with correct labels
  
  - [ ]* 17.3 Write integration test for extraction pipeline
    - Test with sample dataset directory
    - Verify embeddings saved to encrypted storage
    - Verify progress reporting and error handling
    - _Requirements: 15.5, 15.6, 15.7_

- [~] 18. Implement FAISS index building script
  - [~] 18.1 Create build_index.py script
    - Accept embeddings directory path as command-line argument
    - Load embeddings from encrypted storage
    - Train FAISS IndexIVFPQ with parameters from config.yaml
    - Persist trained index to encrypted storage
    - Validate index integrity after persistence
    - Report index statistics (vector count, size, quantization parameters)
    - Implement fallback to flat index when insufficient embeddings
    - _Requirements: 16.1, 16.2, 16.3, 16.4, 16.5, 16.6_
  
  - [ ]* 18.2 Write integration test for index building
    - Test with sample embeddings
    - Verify index persistence and loading
    - Verify index statistics reporting
    - Test fallback to flat index
    - _Requirements: 16.3, 16.4, 16.5, 16.6_

- [~] 19. Implement FastAPI application structure
  - [~] 19.1 Create FastAPI app with middleware
    - Create `src/api/app.py` with FastAPI application
    - Configure CORS middleware with allowed origins from config
    - Implement startup event initializing all components
    - Implement shutdown event for cleanup
    - Add exception handlers for custom exceptions
    - _Requirements: 12.1, 12.2, 12.4, 14.5_
  
  - [~] 19.2 Create Pydantic request/response models
    - Implement models: `BoundingBox`, `RecognitionResultResponse`, `FrameRecognitionResponse`
    - Implement models: `EnrollmentRequest`, `EnrollmentResponse`, `ConsentRequest`, `ConsentResponse`
    - Implement models: `HealthCheckResponse`, `ErrorResponse`
    - Add field validators for identity_id, consent_type, action
    - _Requirements: 12.5, 12.6_
  
  - [ ]* 19.3 Write property test for invalid request validation
    - **Property 17: Invalid Request Data Returns HTTP 422**
    - **Validates: Requirements 12.6**
    - Generate invalid request data, verify API returns 422 with validation errors
  
  - [ ]* 19.4 Write unit tests for Pydantic models
    - Test field validation for all models
    - Test validator functions for identity_id, consent_type
    - Test error messages for invalid data
    - _Requirements: 12.5, 12.6_

- [~] 20. Implement HTTP API endpoints
  - [~] 20.1 Implement core endpoints
    - Implement `GET /` root endpoint with API information
    - Implement `GET /health` health check endpoint reporting component status
    - Implement `GET /identities` listing enrolled identities
    - Implement `DELETE /identities/{identity_id}` for identity removal
    - _Requirements: 12.3, 14.5_
  
  - [~] 20.2 Implement enrollment endpoint
    - Implement `POST /enroll` accepting identity data and images
    - Process uploaded images: detect faces, validate liveness, extract embeddings
    - Add identities to database and persist
    - Return enrollment response with embeddings count
    - Handle errors (no faces detected, liveness failures)
    - _Requirements: 15.2, 8.3_
  
  - [~] 20.3 Implement consent management endpoint
    - Implement `POST /consent` for grant/revoke actions
    - Log consent events using ConsentLogger
    - Trigger embedding removal on consent revocation
    - Return consent response with status
    - _Requirements: 10.1, 10.2, 10.4, 10.5_
  
  - [ ]* 20.4 Write integration tests for HTTP endpoints
    - Test health check endpoint
    - Test enrollment with valid and invalid images
    - Test consent grant and revocation
    - Test identity listing and deletion
    - _Requirements: 12.3, 14.5_

- [~] 21. Checkpoint - HTTP API complete
  - Ensure all tests pass, ask the user if questions arise.

- [~] 22. Implement WebRTC video streaming
  - [~] 22.1 Create RecognitionVideoTrack class
    - Implement `RecognitionVideoTrack` extending `VideoStreamTrack`
    - Implement `recv()` method getting frames from CameraManager
    - Run recognition engine on each frame
    - Draw bounding boxes and labels on frames
    - Convert frames to aiortc VideoFrame format
    - _Requirements: 13.1, 13.2, 13.3, 17.5, 17.6_
  
  - [~] 22.2 Implement WebRTC signaling endpoint
    - Implement `WebSocket /ws/webrtc` endpoint
    - Handle WebRTC offer/answer exchange
    - Handle ICE candidate exchange
    - Add RecognitionVideoTrack to peer connection
    - Manage peer connection lifecycle
    - _Requirements: 13.1, 13.2, 13.4, 13.5, 13.6_
  
  - [ ]* 22.3 Write integration test for WebRTC streaming
    - Test WebSocket connection establishment
    - Test offer/answer exchange
    - Test video track creation and frame delivery
    - Test connection cleanup on disconnect
    - _Requirements: 13.2, 13.5_

- [~] 23. Implement logging and observability
  - [~] 23.1 Configure structured logging
    - Configure logging with JSON formatter
    - Add log levels (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    - Include timestamps, component names, correlation IDs
    - Configure log output destinations from config.yaml
    - Implement log rotation
    - _Requirements: 19.1, 19.2, 19.3, 19.5, 19.6_
  
  - [~] 23.2 Add performance metrics logging
    - Log frame processing time
    - Log inference latency for each component
    - Log database query time
    - Log presentation attack attempts
    - _Requirements: 8.6, 19.4_
  
  - [ ]* 23.3 Write unit tests for logging
    - Test log format and structure
    - Test log levels and filtering
    - Test log rotation
    - _Requirements: 19.1, 19.2, 19.6_

- [~] 24. Create deployment artifacts
  - [~] 24.1 Create Docker deployment files
    - Create `Dockerfile` with Python 3.10 base image
    - Install system dependencies (OpenCV, etc.)
    - Create `docker-compose.yml` with service configuration
    - Configure volume mounts for data, keys, logs
    - Configure GPU access for CUDA support
    - _Requirements: 23.1, 23.2_
  
  - [~] 24.2 Create installation and setup scripts
    - Create `scripts/download_models.py` for model downloads
    - Create `scripts/generate_key.py` for encryption key generation
    - Create `scripts/init_database.py` for database initialization
    - Create installation documentation
    - _Requirements: 23.3, 23.4_

- [~] 25. Create performance benchmarking scripts
  - [~] 25.1 Implement benchmarking scripts
    - Create `scripts/benchmark_detection.py` measuring detection latency
    - Create `scripts/benchmark_extraction.py` measuring extraction latency
    - Create `scripts/benchmark_search.py` measuring FAISS search latency
    - Report latency percentiles (p50, p95, p99)
    - Report throughput (FPS, searches/second)
    - Compare CPU vs GPU performance
    - _Requirements: 22.1, 22.2, 22.3, 22.4, 22.5, 22.6_
  
  - [ ]* 25.2 Write integration tests for benchmarks
    - Test benchmark scripts execute successfully
    - Verify metrics reporting format
    - _Requirements: 22.4, 22.5_

- [~] 26. Create documentation
  - [~] 26.1 Write architecture documentation
    - Document component responsibilities and interactions
    - Create component diagrams
    - Document data flow through pipeline
    - Document security architecture
    - _Requirements: 23.1_
  
  - [~] 26.2 Write API documentation
    - Document all public methods and classes with docstrings
    - Document API endpoints (auto-generated by FastAPI)
    - Document request/response formats
    - Provide API usage examples
    - _Requirements: 23.2_
  
  - [~] 26.3 Write deployment and user documentation
    - Document installation steps
    - Document configuration options
    - Document troubleshooting procedures
    - Document enrollment, recognition, and consent workflows
    - Document migration from legacy system
    - _Requirements: 23.3, 23.4_
  
  - [~] 26.4 Add inline code comments
    - Add comments explaining complex algorithms
    - Add comments explaining design decisions
    - Add comments for security-critical sections
    - _Requirements: 23.5_

- [~] 27. Create migration tooling
  - [~] 27.1 Create legacy data migration script
    - Create `scripts/migrate_legacy_data.py`
    - Load legacy pickle files (embeddings.pickle, le.pickle)
    - Document incompatibility of 128-dim vs 512-dim embeddings
    - Provide bulk re-enrollment tool
    - _Requirements: 15.2_
  
  - [ ]* 27.2 Write integration test for migration
    - Test migration script with sample legacy data
    - Verify error handling for incompatible embeddings
    - _Requirements: 15.2_

- [~] 28. Final integration and end-to-end testing
  - [ ]* 28.1 Write end-to-end recognition workflow test
    - Test complete flow: enrollment → index building → recognition
    - Test with multiple identities and images
    - Verify recognition accuracy and performance
    - _Requirements: 17.1, 17.2, 17.3, 17.4, 17.5, 17.6_
  
  - [ ]* 28.2 Write end-to-end API workflow test
    - Test complete API flow: enroll → consent → recognition → delete
    - Test WebRTC streaming connection
    - Verify all endpoints work together
    - _Requirements: 12.1, 12.2, 12.3, 13.1, 13.2_
  
  - [ ]* 28.3 Run full test suite and verify coverage
    - Execute all unit tests, integration tests, property tests
    - Verify minimum 80% code coverage
    - Fix any failing tests
    - _Requirements: 20.1, 20.2, 20.3, 20.4, 20.5, 20.6, 20.7_

- [~] 29. Final checkpoint - System complete and tested
  - Ensure all tests pass, ask the user if questions arise.
  - Verify all requirements are implemented
  - Verify all documentation is complete
  - System ready for deployment

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation at major milestones
- Property tests validate universal correctness properties across all inputs
- Unit tests validate specific examples, edge cases, and error conditions
- Integration tests validate component interactions and end-to-end workflows
- The implementation eliminates all legacy code smells: global variables, magic numbers, single-face assumption, thread-safety violations
- Modern architecture enables independent testing, GPU acceleration, and production deployment
