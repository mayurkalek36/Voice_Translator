"""Camera preview, video recording with audio, and OCR text scanning."""

import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from linguasync.audio.video_recorder import MicrophoneRecorder, save_video_with_audio
from linguasync.features.translated_audio_timeline import TranslatedAudioTimeline


@dataclass
class DetectedText:
    text: str
    confidence: float
    bbox: tuple[int, int, int, int] | None = None


def _configure_tesseract() -> str | None:
    """Set Tesseract path on Windows when not in PATH. Returns resolved path."""
    try:
        import pytesseract
    except ImportError:
        return None

    if shutil.which("tesseract"):
        return shutil.which("tesseract")

    if os.name != "nt":
        return None

    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            pytesseract.pytesseract.tesseract_cmd = path
            return path
    return None


def _tesseract_ready() -> bool:
    try:
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    path = _configure_tesseract()
    return bool(path or shutil.which("tesseract"))


class CameraTranslator:
    def __init__(self):
        self._cap = None
        self._camera_index = 0
        self._writer = None
        self._recording = False
        self._record_path: Path | None = None
        self._video_temp_path: Path | None = None
        self._audio_temp_path: Path | None = None
        self._mic = MicrophoneRecorder()
        self._frame_size: tuple[int, int] = (640, 480)
        self._use_translated_audio = False
        self._timeline: TranslatedAudioTimeline | None = None
        self._frame_count = 0
        self._record_fps = 20.0

    @property
    def has_camera(self) -> bool:
        try:
            import cv2  # noqa: F401
            return True
        except ImportError:
            return False

    @property
    def has_ocr(self) -> bool:
        try:
            import pytesseract  # noqa: F401
        except ImportError:
            return False
        return _tesseract_ready()

    @property
    def is_available(self) -> bool:
        return self.has_camera and self.has_ocr

    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()

    @property
    def is_recording(self) -> bool:
        return self._recording

    def _open_capture(self, camera_index: int = 0):
        import cv2

        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, 0] if os.name == "nt" else [0]
        indices = [camera_index] + [i for i in range(3) if i != camera_index]
        last_error = "Could not open camera."

        for idx in indices:
            for backend in backends:
                try:
                    cap = cv2.VideoCapture(idx, backend) if backend else cv2.VideoCapture(idx)
                except Exception:
                    continue
                if not cap.isOpened():
                    cap.release()
                    continue
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                for _ in range(10):
                    cap.read()
                ret, frame = cap.read()
                if ret and frame is not None:
                    self._camera_index = idx
                    h, w = frame.shape[:2]
                    self._frame_size = (w, h)
                    return cap
                cap.release()
                last_error = f"Camera {idx} opened but could not read a frame."

        raise RuntimeError(
            f"{last_error}\n"
            "Check that a webcam is connected, not used by another app, "
            "and that camera permissions are enabled in Windows Settings."
        )

    def start_preview(self, camera_index: int = 0) -> None:
        self.stop_preview()
        self._cap = self._open_capture(camera_index)

    def _prepare_frame(self, frame, mirror: bool = True):
        import cv2

        if mirror:
            frame = cv2.flip(frame, 1)
        return frame

    def read_frame(self, mirror: bool = True):
        if not self.is_open:
            return None
        ret, frame = self._cap.read()
        if not ret or frame is None:
            return None
        frame = self._prepare_frame(frame, mirror=mirror)
        if self._recording and self._writer is not None:
            self._writer.write(frame)
            self._frame_count += 1
            if self._timeline is not None:
                self._timeline.tick_frame()
        return frame

    def stop_preview(self) -> None:
        self.stop_recording(save=False)
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def set_translated_audio_mode(
        self, enabled: bool, timeline: TranslatedAudioTimeline | None = None
    ) -> None:
        self._use_translated_audio = enabled
        self._timeline = timeline

    def start_recording(
        self,
        path: str | Path,
        use_translated_audio: bool = False,
        timeline: TranslatedAudioTimeline | None = None,
    ) -> None:
        import cv2

        if not self.is_open:
            raise RuntimeError("Open the camera before recording.")
        if self._recording:
            raise RuntimeError("Already recording. Stop the current recording first.")

        self._use_translated_audio = use_translated_audio
        self._timeline = timeline
        self._frame_count = 0
        if self._timeline is not None:
            self._timeline.reset()
            self._timeline.fps = self._record_fps

        final_path = Path(path)
        video_fd, video_temp = tempfile.mkstemp(suffix=".avi")
        os.close(video_fd)
        audio_fd, audio_temp = tempfile.mkstemp(suffix=".wav")
        os.close(audio_fd)

        self._video_temp_path = Path(video_temp)
        self._audio_temp_path = Path(audio_temp)
        self._record_path = final_path

        fourcc = cv2.VideoWriter_fourcc(*"XVID")

        w, h = self._frame_size
        writer = cv2.VideoWriter(
            str(self._video_temp_path), fourcc, self._record_fps, (w, h)
        )
        if not writer.isOpened():
            self._cleanup_temp_files()
            raise RuntimeError("Could not start video recording. Try saving as .avi")

        self._writer = writer
        self._recording = True
        if not self._use_translated_audio:
            self._mic.start()

    def stop_recording(self, save: bool = True) -> tuple[Path | None, str]:
        """
        Stop recording. Returns (saved_path, message).
        message describes audio merge status.
        """
        if not self._recording:
            return None, ""

        self._recording = False
        if self._writer is not None:
            self._writer.release()
            self._writer = None

        final_path = self._record_path
        video_temp = self._video_temp_path
        audio_temp = self._audio_temp_path

        audio_msg = ""
        saved: Path | None = None

        if save and final_path and video_temp and video_temp.exists():
            try:
                if self._use_translated_audio and self._timeline is not None:
                    duration = max(self._frame_count / self._record_fps, 1.0)
                    self._timeline.build_wav(duration + 0.5, audio_temp)
                    has_audio = audio_temp.exists() and audio_temp.stat().st_size > 44
                    if has_audio:
                        save_video_with_audio(video_temp, audio_temp, final_path)
                        audio_msg = (
                            "Video saved with TRANSLATED voice (not original speech)."
                        )
                        saved = final_path
                    else:
                        shutil.copy2(video_temp, final_path)
                        audio_msg = (
                            "Video saved without translated audio — "
                            "speak clearly while recording."
                        )
                        saved = final_path
                elif audio_temp:
                    self._mic.stop(audio_temp)
                    has_audio = audio_temp.exists() and audio_temp.stat().st_size > 44
                    if has_audio:
                        save_video_with_audio(video_temp, audio_temp, final_path)
                        audio_msg = "Video saved with original microphone audio."
                        saved = final_path
                    else:
                        shutil.copy2(video_temp, final_path)
                        audio_msg = "Video saved — no microphone audio was captured."
                        saved = final_path
                else:
                    shutil.move(str(video_temp), str(final_path))
                    audio_msg = "Video saved (audio unavailable)."
                    saved = final_path
            except Exception as exc:
                try:
                    shutil.copy2(video_temp, final_path)
                    saved = final_path
                    audio_msg = (
                        f"Video saved without audio.\n{exc}\n\n"
                        "Install ffmpeg or run: pip install imageio-ffmpeg"
                    )
                except Exception:
                    saved = video_temp
                    audio_msg = f"Video saved without audio: {exc}"
        elif not save:
            audio_msg = "Recording cancelled."

        self._cleanup_temp_files()
        self._record_path = None
        self._use_translated_audio = False
        self._timeline = None
        self._frame_count = 0
        return saved, audio_msg

    def _cleanup_temp_files(self) -> None:
        for path in (self._video_temp_path, self._audio_temp_path):
            if path and path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass
        self._video_temp_path = None
        self._audio_temp_path = None

    def capture_frame(self, camera_index: int = 0, mirror: bool = True):
        if self.is_open:
            frame = self.read_frame(mirror=mirror)
            if frame is not None:
                return frame

        cap = self._open_capture(camera_index)
        try:
            ret, frame = cap.read()
            if not ret or frame is None:
                raise RuntimeError("Could not read camera frame.")
            return self._prepare_frame(frame, mirror=mirror)
        finally:
            cap.release()

    def extract_text(self, frame) -> list[DetectedText]:
        try:
            import cv2
            import pytesseract
        except ImportError as exc:
            raise RuntimeError(
                "Camera OCR requires:\n  pip install opencv-python pytesseract"
            ) from exc

        if not _tesseract_ready():
            raise RuntimeError(
                "Tesseract OCR is not installed.\n"
                "Download from: https://github.com/UB-Mannheim/tesseract/wiki\n"
                "Or run: .\\setup.ps1 -Camera"
            )

        _configure_tesseract()
        results: list[DetectedText] = []
        seen: set[str] = set()

        def add_text(text: str, confidence: float = 90.0) -> None:
            cleaned = " ".join(text.split())
            if len(cleaned) < 2:
                return
            key = cleaned.lower()
            if key in seen:
                return
            seen.add(key)
            results.append(DetectedText(text=cleaned, confidence=confidence))

        def run_ocr(image, config: str = "") -> None:
            try:
                raw = pytesseract.image_to_string(image, config=config).strip()
                for line in raw.splitlines():
                    add_text(line)
            except Exception:
                pass

            try:
                data = pytesseract.image_to_data(
                    image, config=config, output_type=pytesseract.Output.DICT
                )
                line_words: dict[tuple[int, int, int], list[str]] = {}
                n = len(data["text"])
                for i in range(n):
                    word = (data["text"][i] or "").strip()
                    if not word:
                        continue
                    try:
                        conf = float(data["conf"][i])
                    except (ValueError, TypeError):
                        conf = 0.0
                    if conf < 0:
                        continue
                    block = data["block_num"][i]
                    par = data["par_num"][i]
                    line = data["line_num"][i]
                    line_words.setdefault((block, par, line), []).append(word)

                for words in line_words.values():
                    add_text(" ".join(words), confidence=80.0)
            except Exception:
                pass

        color = frame.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        scaled = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        enhanced = cv2.convertScaleAbs(scaled, alpha=1.4, beta=20)
        denoised = cv2.fastNlMeansDenoising(enhanced, h=10)
        _, binary = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        for image, cfg in (
            (color, "--psm 6"),
            (scaled, "--psm 6"),
            (enhanced, "--psm 6"),
            (binary, "--psm 6"),
            (color, "--psm 11"),
            (enhanced, "--psm 3"),
        ):
            run_ocr(image, cfg)

        return results
