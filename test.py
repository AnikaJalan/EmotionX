# from arduino_control import send_signal
# import time

# print("🚀 Starting Arduino Test...")

# while True:
#     print("🟢 GREEN")
#     send_signal('G')
#     time.sleep(2)

#     print("🟡 YELLOW")
#     send_signal('Y')
#     time.sleep(2)

#     print("🔴 RED + BUZZER")
#     send_signal('R')
#     time.sleep(2)

#     print("💧 HYDRATION")
#     send_signal('H')
#     time.sleep(4)

import cv2

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("❌ Camera not accessible")
else:
    print("✅ Camera working")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    cv2.imshow("Camera Test", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()