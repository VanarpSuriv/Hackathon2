import cv2
import time

print("Fixing camera settings...")
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    print("ERROR: Cannot open camera")
    exit()

# Set all properties
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FPS, 30)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

# Try to enable auto exposure and brightness
cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)  # Auto mode
cap.set(cv2.CAP_PROP_BRIGHTNESS, 128)
cap.set(cv2.CAP_PROP_CONTRAST, 128)
cap.set(cv2.CAP_PROP_SATURATION, 128)

print("Waiting for camera to adjust (30 seconds)...")
start = time.time()
frame_count = 0

while time.time() - start < 30:
    ret, frame = cap.read()
    if ret and frame is not None:
        mean_val = frame.mean()
        frame_count += 1
        if frame_count % 30 == 0:
            print(f"Time: {time.time()-start:.1f}s, Mean brightness: {mean_val:.1f}")
            if mean_val > 20:
                print(f"✓ Camera adjusted! Saving frame...")
                cv2.imwrite('good_frame.jpg', frame)
                break
    time.sleep(0.033)

cap.release()
print("Check good_frame.jpg")
