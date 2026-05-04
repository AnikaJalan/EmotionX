import serial
import time

# 🔴 CHANGE THIS PORT
PORT = '/dev/cu.usbmodem11101'   # Mac
# PORT = 'COM3'                  # Windows

try:
    arduino = serial.Serial(PORT, 9600, timeout=1)
    time.sleep(2)  # allow Arduino reset
    print("✅ Arduino connected")
except:
    print("❌ Arduino not found")
    arduino = None


def send_signal(signal):
    if arduino:
        try:
            arduino.write(signal.encode())
        except:
            print("⚠️ Error sending signal")