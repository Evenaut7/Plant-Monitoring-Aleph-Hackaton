from datetime import datetime
from pathlib import Path
import sys
import threading
import time
import cv2
import schedule


def _get_capture_backend():
    return cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY


def detect_available_cameras(max_index: int = 6) -> list[int]:
    """Probes camera hardware indices and returns those that can be opened."""
    available = []
    backend = _get_capture_backend()
    prev_level = None
    if hasattr(cv2, "utils") and hasattr(cv2.utils, "logging"):
        prev_level = cv2.utils.logging.getLogLevel()
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    try:
        for i in range(max_index):
            cap = cv2.VideoCapture(i, backend)
            try:
                if cap is not None and cap.isOpened():
                    available.append(i)
            finally:
                if cap is not None:
                    cap.release()
    finally:
        if prev_level is not None:
            cv2.utils.logging.setLogLevel(prev_level)
    return available


class CameraDevice:
    def __init__(self, ID, state="active", plant=None, interval_seconds=None, initial_observation=None):
        self.ID = ID
        self.state = state
        self.plant = plant
        self.plant_name = plant.plant_description if plant else "Unknown Plant"
        self.specimen_name = (
            plant.specimen.specimen_name
            if plant and getattr(plant, "specimen", None)
            else "Unknown Specimen"
        )
        self.interval_seconds = interval_seconds

        self._backend = _get_capture_backend()
        self.cam = cv2.VideoCapture(ID, self._backend)
        self.job = None
        self.scheduler = schedule.Scheduler()
        self.running = False
        self.video_thread = None

        self._frame_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._analysis_lock = threading.Lock()

        self.current_frame = None
        self._frame_id = 0
        self._on_photo = None
        self._save_path = Path("temp")

        self.status = "active" if self.cam.isOpened() else "offline"
        self.is_analyzing = False
        self.last_error = None
        self.analysis_version = 0
        self.last_analysis_time = None
        self.latest_analysis = None
        self.latest_analysis_text = "Waiting for the first AI analysis...\n(This will take a few seconds)"

        if initial_observation is not None:
            self._set_analysis_result(
                {
                    "health_state": initial_observation.health_state,
                    "maturation_phase": initial_observation.maduration_phase,
                    "foliage_color": initial_observation.foliage_color,
                    "soil_condition": initial_observation.soil_condition,
                    "pests": initial_observation.pests,
                    "health_tendency": initial_observation.health_tendence,
                },
                timestamp=initial_observation.date_time,
            )

        if not self.cam.isOpened():
            print(f"Warning: Could not open camera ID {ID}")
        else:
            print(f"Camera {ID} ({self.plant_name}) ready.")

    def _set_analysis_result(self, result_data: dict, timestamp=None):
        text = (
            f"• Health: {result_data.get('health_state', 'N/A')}\n\n"
            f"• Phase: {result_data.get('maturation_phase', 'N/A')}\n\n"
            f"• Color: {result_data.get('foliage_color', 'N/A')}\n\n"
            f"• Soil: {result_data.get('soil_condition', 'N/A')}\n\n"
            f"• Pests: {result_data.get('pests', 'N/A')}\n\n"
            f"• Tendency: {result_data.get('health_tendency', 'N/A')}"
        )
        with self._state_lock:
            self.latest_analysis = dict(result_data)
            self.latest_analysis_text = text
            self.last_analysis_time = timestamp or datetime.now()
            self.last_error = None
            self.analysis_version += 1

    def get_state_snapshot(self) -> dict:
        with self._state_lock:
            return {
                "status": self.status,
                "is_analyzing": self.is_analyzing,
                "last_error": self.last_error,
                "analysis_version": self.analysis_version,
                "last_analysis_time": self.last_analysis_time,
                "latest_analysis": dict(self.latest_analysis) if self.latest_analysis else None,
                "latest_analysis_text": self.latest_analysis_text,
            }

    @staticmethod
    def _prepare_snapshot(frame, max_dim: int = 1024):
        """Downscales high-res frames before JPEG encoding to speed up upload & inference."""
        h, w = frame.shape[:2]
        longest = max(h, w)
        if longest > max_dim:
            scale = max_dim / float(longest)
            return cv2.resize(frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
        return frame

    def _trigger_analysis(self, path=None, on_photo=None):
        # Prevent overlapping analysis runs for the same camera
        if not self._analysis_lock.acquire(blocking=False):
            return

        try:
            with self._frame_lock:
                frame = None if self.current_frame is None else self.current_frame.copy()

            if frame is None:
                return

            with self._state_lock:
                self.is_analyzing = True
                self.last_error = None
                self.analysis_version += 1

            target_dir = Path(path) if path is not None else self._save_path
            target_dir.mkdir(parents=True, exist_ok=True)
            filepath = target_dir / f"cam_{self.ID}.jpg"

            optimized = self._prepare_snapshot(frame)
            cv2.imwrite(str(filepath), optimized, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            print(f"[{datetime.now().strftime('%H:%M:%S')}] [Camera {self.ID}] Snapshot sent for AI analysis...")

            callback = on_photo if on_photo is not None else self._on_photo
            if callback:
                result_data = callback(str(filepath))
                if result_data:
                    self._set_analysis_result(result_data)
                else:
                    with self._state_lock:
                        self.last_error = "AI analysis returned no data. Check API key or network."
                        self.analysis_version += 1
        except Exception as e:
            print(f"Analysis error (Camera {self.ID}): {e}")
            with self._state_lock:
                self.last_error = str(e)
                self.analysis_version += 1
        finally:
            with self._state_lock:
                self.is_analyzing = False
                self.analysis_version += 1
            self._analysis_lock.release()

    def trigger_manual_analysis(self):
        """Immediately triggers a non-blocking AI analysis on the latest frame."""
        if not self.running or self._on_photo is None:
            return False
        threading.Thread(
            target=self._trigger_analysis,
            args=(self._save_path, self._on_photo),
            daemon=True,
        ).start()
        return True

    def activate_job(self, interval=5, path="temp", on_photo=None, analyze_on_start=True):
        self._save_path = Path(path)
        self._on_photo = on_photo
        self.interval_seconds = interval

        if self.job is None:
            def job():
                threading.Thread(
                    target=self._trigger_analysis,
                    args=(self._save_path, self._on_photo),
                    daemon=True,
                ).start()

            self.job = self.scheduler.every(interval).seconds.do(job)
            self.running = True
            self._analyze_on_start = analyze_on_start

            self.video_thread = threading.Thread(target=self._read_video_loop, daemon=True)
            self.video_thread.start()

    def _read_video_loop(self):
        first_frame_time = None
        initial_triggered = False
        consecutive_failures = 0

        while self.running:
            if self.cam is None or not self.cam.isOpened():
                with self._state_lock:
                    if self.status != "offline":
                        self.status = "offline"
                        self.analysis_version += 1
                time.sleep(1.5)
                if not self.running:
                    break
                # Attempt camera reconnect
                self.cam = cv2.VideoCapture(self.ID, self._backend)
                if self.cam.isOpened():
                    consecutive_failures = 0
                    with self._state_lock:
                        self.status = "active"
                        self.analysis_version += 1
                continue

            ret, frame = self.cam.read()
            if ret and frame is not None:
                consecutive_failures = 0
                with self._frame_lock:
                    self.current_frame = frame
                    self._frame_id += 1

                if self.status != "active":
                    with self._state_lock:
                        self.status = "active"
                        self.analysis_version += 1

                # Trigger an initial warmup analysis ~2s after first frame so user isn't stuck waiting
                if self._analyze_on_start and not initial_triggered and self._on_photo is not None:
                    now = time.monotonic()
                    if first_frame_time is None:
                        first_frame_time = now
                    elif now - first_frame_time >= 2.0:
                        initial_triggered = True
                        self.trigger_manual_analysis()
            else:
                consecutive_failures += 1
                if consecutive_failures >= 30:
                    with self._state_lock:
                        self.status = "offline"
                        self.analysis_version += 1
                    self.cam.release()
                    time.sleep(0.5)
                    continue

            self.scheduler.run_pending()
            time.sleep(0.03)  # ~33 FPS cap prevents unnecessary CPU burn

    def get_display_frame(self, max_width: int = 680, max_height: int = 500, last_frame_id: int | None = None):
        """Returns (frame_id, rgb_frame) resized efficiently in OpenCV, or (last_frame_id, None)
        if no new frame has arrived since last_frame_id."""
        with self._frame_lock:
            if self.current_frame is None or self._frame_id == last_frame_id:
                return self._frame_id, None
            frame = self.current_frame
            frame_id = self._frame_id

        h, w = frame.shape[:2]
        if w > 0 and h > 0 and max_width > 0 and max_height > 0:
            scale = min(max_width / w, max_height / h, 1.0)
            if scale < 1.0:
                new_w = max(1, int(w * scale))
                new_h = max(1, int(h * scale))
                frame = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_AREA)

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return frame_id, rgb

    def get_tkinter_frame(self):
        """Backwards-compatible helper returning the current frame in RGB format."""
        _, rgb = self.get_display_frame(max_width=1920, max_height=1080, last_frame_id=None)
        return rgb

    def deactivate_job(self):
        self.running = False
        if self.job is not None:
            self.scheduler.cancel_job(self.job)
            self.job = None

    def release(self):
        self.running = False
        if self.video_thread is not None and self.video_thread.is_alive():
            self.video_thread.join(timeout=2.0)
        if self.cam is not None and self.cam.isOpened():
            self.cam.release()
