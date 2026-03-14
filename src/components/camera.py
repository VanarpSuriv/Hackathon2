"""
Camera Management Component for Face Recognition Pipeline

This module provides the CameraManager class for thread-safe video capture.
"""

import cv2
import threading
import time
import logging
import numpy as np
from typing import Optional
from queue import Queue, Empty

from src.components.configuration import CameraConfig
from src.exceptions import CameraError, retry_with_backoff

logger = logging.getLogger(__name__)

class CameraManager:
    """
    Thread-safe camera manager handling background frame capture.
    """
    
    def __init__(self, config: CameraConfig):
        self.config = config
        self.cap: Optional[cv2.VideoCapture] = None
        
        self.frame_queue: Queue = Queue(maxsize=1)
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._ready_event = threading.Event()
        
    @retry_with_backoff(retries=3, backoff_in_seconds=2)
    def _initialize_camera(self) -> None:
        """Initialize OpenCV VideoCapture with fallback options."""
        logger.info(f"Initializing camera on device id {self.config.device_id}")
        
        # Try DSHOW on Windows for faster initialization if on Windows, otherwise default
        try:
            self.cap = cv2.VideoCapture(self.config.device_id, cv2.CAP_DSHOW)
        except Exception:
            self.cap = cv2.VideoCapture(self.config.device_id)
            
        if not self.cap or not self.cap.isOpened():
            # Fallback to default backend
            self.cap = cv2.VideoCapture(self.config.device_id)
        
        if not self.cap.isOpened():
            raise CameraError(f"Could not open camera device {self.config.device_id}")

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
        self.cap.set(cv2.CAP_PROP_FPS, self.config.fps)
        
        # Warmup period
        logger.info(f"Warming up camera for {self.config.warmup_frames} frames")
        for _ in range(self.config.warmup_frames):
            ret, _ = self.cap.read()
            if not ret:
                logger.warning("Failed to read frame during warmup")
            time.sleep(1.0 / self.config.fps if self.config.fps > 0 else 0.033)
            
    def start(self) -> None:
        """Start the background capture thread."""
        if self._thread is not None and self._thread.is_alive():
            logger.warning("CameraManager capture thread is already running.")
            return
            
        self._stop_event.clear()
        self._ready_event.clear()
        
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        
        # Wait for camera to be ready
        if not self._ready_event.wait(timeout=10.0):
            self.stop()
            raise CameraError("Camera failed to become ready within timeout.")
            
    def _capture_loop(self) -> None:
        """Background thread execution loop."""
        try:
            self._initialize_camera()
            self._ready_event.set()
            
            while not self._stop_event.is_set():
                ret, frame = self.cap.read()
                if not ret:
                    logger.error("Failed to read frame from camera")
                    # Short sleep before retry
                    time.sleep(0.1)
                    continue
                
                # Push frame to queue: empty it first so we always have the latest frame
                try:
                    while not self.frame_queue.empty():
                        self.frame_queue.get_nowait()
                except Empty:
                    pass
                
                self.frame_queue.put(frame)
                
        except Exception as e:
            logger.error(f"Error in capture loop: {e}")
            self._stop_event.set()
        finally:
            if self.cap is not None:
                self.cap.release()
                
    def get_frame(self, timeout: float = 1.0) -> Optional[np.ndarray]:
        """
        Get the latest frame from the camera.
        
        Args:
            timeout: Timeout in seconds
            
        Returns:
            Current frame or None if timeout occurs
        """
        if not self._ready_event.is_set() or self._stop_event.is_set():
            return None
            
        try:
            # We don't remove from queue if we want multiple readers to get same frame
            # But Queue.get removes it. To keep the frame for others, we could use a lock.
            # However, mostly there's 1 consumer (WebRTC or main loop).
            # We will return the one from queue.
            # Actually, let's use a simpler queue get
            return self.frame_queue.get(timeout=timeout)
        except Empty:
            return None
            
    def stop(self) -> None:
        """Stop capture and cleanup."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._ready_event.clear()
        
        if self.cap is not None and self.cap.isOpened():
            self.cap.release()
