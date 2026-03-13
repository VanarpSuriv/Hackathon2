import cv2
import time

print("Testing camera stream...")
cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)

if not cap.isOpened():
    print("ERROR: Cannot open camera")
    exit()

# Set properties
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
cap.set(cv2.CAP_PROP_FPS, 30)

# Warm up
print("Warming up camera...")
for i in range(30):
    ret, frame = cap.read()
    if ret:
        print(f"Frame {i}: {frame.shape}, min={frame.min()}, max={frame.max()}, mean={frame.mean():.1f}")
    else:
        print(f"Frame {i}: FAILED")
    time.sleep(0.033)

print("\nTesting continuous capture...")
for i in range(10):
    ret, frame = cap.read()
    if ret and frame is not None:
        # Save a test frame
        if i == 5:
            cv2.imwrite('test_frame.jpg', frame)
            print(f"Saved test_frame.jpg - Shape: {frame.shape}")
    time.sleep(0.1)

cap.release()
print("Done! Check test_frame.jpg")
