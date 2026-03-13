import cv2
import time

print("Testing camera backends...")

# Try different backends
backends = [
    (cv2.CAP_DSHOW, "DirectShow"),
    (cv2.CAP_MSMF, "Media Foundation"),
    (cv2.CAP_ANY, "Auto")
]

for backend, name in backends:
    print(f"\nTrying {name}...")
    cap = cv2.VideoCapture(0, backend)
    
    if cap.isOpened():
        ret, frame = cap.read()
        if ret and frame is not None:
            print(f"✓ {name} works! Frame shape: {frame.shape}")
            cap.release()
            print(f"Recommended backend: {backend}")
            break
        else:
            print(f"✗ {name} opened but no frame")
    else:
        print(f"✗ {name} failed to open")
    cap.release()
