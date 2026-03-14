import json
import logging
import cv2
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from av import VideoFrame

logger = logging.getLogger(__name__)
router = APIRouter()

# Keep track of active peer connections
peer_connections = set()

class RecognitionVideoTrack(VideoStreamTrack):
    """
    A WebRTC VideoStreamTrack that pulls frames from a CameraManager,
    runs the RecognitionEngine, and draws bounding boxes before returning.
    """
    
    def __init__(self, camera_manager, engine):
        super().__init__()
        self.camera = camera_manager
        self.engine = engine
        
    async def recv(self):
        pts, time_base = await self.next_timestamp()
        
        # In a real async environment we would want to await camera.get_frame_async()
        # For simplicity, we get frame via thread-safe queue:
        frame = self.camera.get_frame(timeout=0.1)
        
        if frame is None:
            # If no frame is ready, return a blank frame
            # (or we could wait, but waiting blocks aiortc track thread)
            frame = cv2.cvtColor(
                cv2.resize(cv2.imread("data/placeholder.jpg") or 
                cv2.imread("test_frame.jpg") or 
                cv2.imread("good_frame.jpg"), (640,480)), 
                cv2.COLOR_BGR2RGB
            )
            return VideoFrame.from_ndarray(frame, format="rgb24")
            
        try:
            # Run recognition pipeline
            results = self.engine.process_frame(frame)
            
            # Draw bounding boxes and labels
            for res in results:
                x, y, w, h = res.bbox
                # Green for live/recognized, Red for spoof/rejected
                color = (0, 255, 0) if res.is_live and res.identity_id else (0, 0, 255)
                
                label = f"{res.identity_name} ({res.confidence:.2f})"
                if not res.is_live:
                    label += " [SPOOF]"
                    
                cv2.rectangle(frame, (x, y), (x+w, y+h), color, 2)
                cv2.putText(frame, label, (x, max(10, y-10)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                
        except Exception as e:
            logger.error(f"Error processing frame in WebRTC track: {e}")
            
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Create aiortc VideoFrame
        video_frame = VideoFrame.from_ndarray(rgb_frame, format="rgb24")
        video_frame.pts = pts
        video_frame.time_base = time_base
        
        return video_frame

@router.websocket("/ws/webrtc")
async def webrtc_endpoint(websocket: WebSocket):
    await websocket.accept()
    pc = RTCPeerConnection()
    peer_connections.add(pc)
    
    camera_manager = websocket.app.state.camera
    engine = websocket.app.state.engine
    
    # Add our Recognition Video Track to the peer connection
    video_track = RecognitionVideoTrack(camera_manager, engine)
    pc.addTrack(video_track)

    async def on_ice_connection_state_change():
        if pc.iceConnectionState == "failed" or pc.iceConnectionState == "closed":
            peer_connections.discard(pc)
            
    try:
        while True:
            # Wait for messages from the frontend
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data["type"] == "offer":
                offer = RTCSessionDescription(sdp=data["sdp"], type=data["type"])
                await pc.setRemoteDescription(offer)
                
                answer = await pc.createAnswer()
                await pc.setLocalDescription(answer)
                
                await websocket.send_text(json.dumps({
                    "type": pc.localDescription.type,
                    "sdp": pc.localDescription.sdp
                }))
                
            elif data["type"] == "answer":
                answer = RTCSessionDescription(sdp=data["sdp"], type=data["type"])
                await pc.setRemoteDescription(answer)
                
            elif data["type"] == "iceConnectionStateChange":
                await on_ice_connection_state_change()

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
    except Exception as e:
        logger.error(f"WebRTC signaling error: {e}")
    finally:
        peer_connections.discard(pc)
        await pc.close()
