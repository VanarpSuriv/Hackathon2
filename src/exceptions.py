"""
Custom exception hierarchy and error handling utilities for Face Recognition Pipeline.

Validates:
- Requirement 14.1
- Requirement 14.3
- Requirement 14.4
"""

import time
import logging
import functools
from typing import Callable, Any

logger = logging.getLogger(__name__)

class FaceRecognitionError(Exception):
    """Base exception for all face recognition errors."""
    pass

class CameraError(FaceRecognitionError):
    """Raised when camera initialization or capture fails."""
    pass

class EngineError(FaceRecognitionError):
    """Raised when the recognition orchestration engine encounters an error."""
    pass

def retry_with_backoff(retries: int = 3, backoff_in_seconds: float = 1.0, max_backoff: float = 10.0) -> Callable:
    """
    Decorator for retrying operations with exponential backoff.
    
    Args:
        retries: Maximum number of retries
        backoff_in_seconds: Initial backoff duration
        max_backoff: Maximum backoff duration
    """
    def wrapper(func: Callable) -> Callable:
        @functools.wraps(func)
        def inner(*args, **kwargs) -> Any:
            attempt = 0
            while True:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    attempt += 1
                    if attempt > retries:
                        logger.error(f"Operation failed after {retries} retries: {e}")
                        raise FaceRecognitionError(f"Operation {func.__name__} failed after retries") from e
                    
                    sleep_time = min(backoff_in_seconds * (2 ** (attempt - 1)), max_backoff)
                    logger.warning(f"Error executing {func.__name__}: {e}. Retrying in {sleep_time}s...")
                    time.sleep(sleep_time)
        return inner
    return wrapper
