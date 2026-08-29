"""Record microphone audio and merge with video files."""

import shutil
import subprocess
import tempfile
import threading
import wave
from pathlib import Path


class MicrophoneRecorder:
    """Capture microphone PCM audio in a background thread."""

    def __init__(self, rate: int = 44100, channels: int = 1, chunk: int = 1024):
        self.rate = rate
        self.channels = channels
        self.chunk = chunk
        self._frames: list[bytes] = []
        self._recording = False
        self._thread: threading.Thread | None = None

    @property
    def is_recording(self) -> bool:
        return self._recording

    def start(self) -> None:
        if self._recording:
            return
        self._frames = []
        self._recording = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def _capture_loop(self) -> None:
        import pyaudio

        pa = pyaudio.PyAudio()
        stream = pa.open(
            format=pyaudio.paInt16,
            channels=self.channels,
            rate=self.rate,
            input=True,
            frames_per_buffer=self.chunk,
        )
        try:
            while self._recording:
                data = stream.read(self.chunk, exception_on_overflow=False)
                self._frames.append(data)
        finally:
            stream.stop_stream()
            stream.close()
            pa.terminate()

    def stop(self, wav_path: str | Path) -> Path:
        self._recording = False
        if self._thread:
            self._thread.join(timeout=8)

        path = Path(wav_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(self.channels)
            wf.setsampwidth(2)
            wf.setframerate(self.rate)
            wf.writeframes(b"".join(self._frames))
        return path


def find_ffmpeg() -> str | None:
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def merge_video_audio(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
) -> Path:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError(
            "ffmpeg is required to save video with audio.\n"
            "Install ffmpeg and add it to PATH, or run:\n"
            "  pip install imageio-ffmpeg"
        )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.suffix.lower() not in {".mp4", ".avi", ".mov", ".mkv"}:
        output_path = output_path.with_suffix(".mp4")

    def _run(cmd: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(cmd, capture_output=True, text=True, check=False)

    copy_cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]
    result = _run(copy_cmd)
    if result.returncode == 0 and output_path.exists():
        return output_path

    encode_cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-crf",
        "23",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-shortest",
        str(output_path),
    ]
    result = _run(encode_cmd)
    if result.returncode != 0:
        raise RuntimeError(
            "Could not merge video and audio.\n"
            f"{result.stderr.strip() or result.stdout.strip()}"
        )
    return output_path


def save_video_with_audio(
    video_only_path: Path,
    audio_wav_path: Path,
    final_path: Path,
) -> Path:
    """Merge temp video + wav into the user's chosen file."""
    suffix = final_path.suffix.lower()
    if suffix not in {".mp4", ".avi", ".mov", ".mkv"}:
        final_path = final_path.with_suffix(".mp4")

    merge_video_audio(video_only_path, audio_wav_path, final_path)
    return final_path
