import cv2
import time
import threading
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk

from arduino_control import send_signal
from emotion_detection import EmotionDetector
from audio_alert import AudioAlertSystem
from posture_detection import PostureDetector
from logger import EmotionLogger


class SmartStudyApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Emotion-Aware Smart Study Assistant")
        self.root.geometry("900x700")
        self.root.configure(bg="#1e1e2e")

        # State & Options
        self.is_monitoring = False
        self.emotion_enabled = tk.BooleanVar(value=True)
        self.posture_enabled = tk.BooleanVar(value=True)
        self.hydration_enabled = tk.BooleanVar(value=True)

        # Hardware & Logic
        self.cap = None
        self.detector = None
        self.posture_detector = None
        self.audio_system = None
        self.logger = None

        # Timers
        self.PERSISTENCE_THRESHOLD = 3.0
        self.POSTURE_THRESHOLD = 10.0
        self.COOLDOWN_PERIOD = 3.0
        self.HYDRATION_INTERVAL = 60.0

        self.negative_start_time = None
        self.bad_posture_start_time = None
        self.face_missing_start_time = None
        self.last_alert_time = 0.0
        self.last_hydration_time = None

        self.setup_ui()

    def setup_ui(self):
        main_frame = tk.Frame(self.root, bg="#1e1e2e")
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        self.video_label = tk.Label(
            main_frame,
            bg="#11111b",
            text="Camera Feed Offline",
            fg="#cdd6f4",
            font=("Segoe UI", 16),
        )
        self.video_label.pack(fill=tk.BOTH, expand=True, pady=(0, 20))

        control_frame = tk.Frame(main_frame, bg="#1e1e2e")
        control_frame.pack(fill=tk.X)

        settings_frame = tk.Frame(control_frame, bg="#1e1e2e")
        settings_frame.pack(side=tk.LEFT, padx=10)

        tk.Label(
            settings_frame,
            text="Active Modules:",
            fg="#cdd6f4",
            bg="#1e1e2e",
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor=tk.W, pady=5)

        tk.Checkbutton(settings_frame, text="Emotion Alerts", variable=self.emotion_enabled,
                       fg="#cdd6f4", bg="#1e1e2e", selectcolor="#2e3440").pack(anchor=tk.W)

        tk.Checkbutton(settings_frame, text="Posture Alerts", variable=self.posture_enabled,
                       fg="#cdd6f4", bg="#1e1e2e", selectcolor="#2e3440").pack(anchor=tk.W)

        tk.Checkbutton(settings_frame, text="Hydration Reminders", variable=self.hydration_enabled,
                       fg="#cdd6f4", bg="#1e1e2e", selectcolor="#2e3440").pack(anchor=tk.W)

        power_frame = tk.Frame(control_frame, bg="#1e1e2e")
        power_frame.pack(side=tk.RIGHT, padx=10)

        self.status_label = tk.Label(
            power_frame,
            text="Status: IDLE",
            fg="#89dceb",
            bg="#1e1e2e",
            font=("Segoe UI", 14, "bold"),
        )
        self.status_label.pack(pady=(0, 10))

        self.btn_start = tk.Button(
            power_frame,
            text="START MONITORING",
            bg="#a6e3a1",
            fg="#11111b",
            font=("Segoe UI", 14, "bold"),
            command=self.toggle_monitoring,
            relief=tk.FLAT,
        )
        self.btn_start.pack()

    def toggle_monitoring(self):
        if not self.is_monitoring:
            self.start_monitoring()
        else:
            self.stop_monitoring()

    def start_monitoring(self):
        self.btn_start.config(text="INITIALIZING...", bg="#f9e2af")
        self.root.update()

        if self.detector is None:
            self.detector = EmotionDetector()
            self.posture_detector = PostureDetector()
            self.audio_system = AudioAlertSystem()
            self.logger = EmotionLogger("emotion_log.csv")

        self.cap = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)

        if not self.cap.isOpened():
            messagebox.showerror("Camera Error", "Could not access webcam.")
            self.btn_start.config(text="START MONITORING", bg="#a6e3a1")
            return

        self.is_monitoring = True
        self.last_hydration_time = time.time()

        self.btn_start.config(text="STOP MONITORING", bg="#f38ba8")
        self.status_label.config(text="Status: ACTIVE", fg="#a6e3a1")

        self.thread = threading.Thread(target=self.video_loop, daemon=True)
        self.thread.start()

    def stop_monitoring(self):
        self.is_monitoring = False
        self.btn_start.config(text="START MONITORING", bg="#a6e3a1")
        self.status_label.config(text="Status: IDLE", fg="#89b4fa")
        self.video_label.config(image='', text="Camera Feed Offline")

    def update_frame(self, imgtk):
        self.video_label.imgtk = imgtk
        self.video_label.configure(image=imgtk)

    def video_loop(self):
        while self.is_monitoring:
            ret, frame = self.cap.read()
            if not ret:
                continue

            frame = cv2.flip(frame, 1)
            current_time = time.time()
            system_status = "Monitoring"
            alert_triggered = False

            dominant_emotion, score, box = self.detector.detect_emotion(frame)
            is_bad_posture, posture_reason = self.posture_detector.check_posture(box)

            in_cooldown = (current_time - self.last_alert_time) < self.COOLDOWN_PERIOD

            # FACE MISSING
            if box is None:
                if self.face_missing_start_time is None:
                    self.face_missing_start_time = current_time
                elif current_time - self.face_missing_start_time > 2:
                    if not in_cooldown:
                        send_signal('Y')
                        self.last_alert_time = current_time
            else:
                self.face_missing_start_time = None

            # POSTURE
            if self.posture_enabled.get() and is_bad_posture:
                system_status = posture_reason

                if self.bad_posture_start_time is None:
                    self.bad_posture_start_time = current_time

                elif current_time - self.bad_posture_start_time > self.POSTURE_THRESHOLD:
                    if not in_cooldown:
                        self.audio_system.play_posture_alert()
                        send_signal('R')
                        self.last_alert_time = current_time
                        self.bad_posture_start_time = None
                        alert_triggered = True
            else:
                self.bad_posture_start_time = None

            # EMOTION
            if self.emotion_enabled.get() and dominant_emotion:
                if self.detector.is_negative(dominant_emotion):
                    if self.negative_start_time is None:
                        self.negative_start_time = current_time

                    elif current_time - self.negative_start_time > self.PERSISTENCE_THRESHOLD:
                        if not in_cooldown:
                            self.audio_system.play_stress_alert()
                            send_signal('R')
                            self.last_alert_time = current_time
                            self.negative_start_time = None
                            alert_triggered = True
                else:
                    self.negative_start_time = None

                # NORMAL STATES
                if not in_cooldown:
                    if dominant_emotion in ["happy", "neutral"] and not is_bad_posture:
                        send_signal('G')
                    elif dominant_emotion in ["sad", "surprise"]:
                        send_signal('Y')

                # DRAW BOX
                if box:
                    x, y, w, h = box
                    cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                    cv2.putText(frame, f"{dominant_emotion} ({score:.2f})",
                                (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,255,0), 2)

            # HYDRATION
            if self.hydration_enabled.get():
                if current_time - self.last_hydration_time > self.HYDRATION_INTERVAL:
                    self.audio_system.play_hydration_alert()
                    send_signal('H')
                    self.last_hydration_time = current_time

            # LOG
            if box is not None:
                self.logger.log(str(dominant_emotion), float(score or 0), system_status, alert_triggered)

            # UI
            cv2.putText(frame, f"Status: {system_status}", (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0,165,255), 2)

            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(frame_rgb)
            img = img.resize((640, 480))
            imgtk = ImageTk.PhotoImage(image=img)

            self.root.after(0, self.update_frame, imgtk)

        if self.cap:
            self.cap.release()


def main():
    root = tk.Tk()
    app = SmartStudyApp(root)

    def on_closing():
        app.is_monitoring = False
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()