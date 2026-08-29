"""Build a single audio track from translated TTS clips on a timeline."""

import shutil
import struct
import wave
from dataclasses import dataclass, field
from pathlib import Path
from time import time


@dataclass
class TimelineSegment:
    start_sec: float
    audio_path: Path
    duration_sec: float = 0.0
    text: str = ""


class TranslatedAudioTimeline:
    """Collect TTS clips with timestamps for dubbed video output."""

    def __init__(self, sample_rate: int = 44100):
        self.sample_rate = sample_rate
        self._segments: list[TimelineSegment] = []
        self._started_at = time()
        self._frame_count = 0
        self.fps = 20.0

    def reset(self) -> None:
        self._segments.clear()
        self._started_at = time()
        self._frame_count = 0

    def tick_frame(self) -> None:
        self._frame_count += 1

    @property
    def elapsed_sec(self) -> float:
        return max(time() - self._started_at, self._frame_count / self.fps)

    def add_segment(self, start_sec: float, audio_path: Path, text: str = "") -> None:
        duration = _wav_duration(audio_path)
        self._segments.append(
            TimelineSegment(
                start_sec=max(start_sec, 0.0),
                audio_path=Path(audio_path),
                duration_sec=duration,
                text=text,
            )
        )

    def build_wav(self, total_duration_sec: float, output_path: Path) -> Path:
        total_frames = max(int(total_duration_sec * self.sample_rate), self.sample_rate)
        silent = b"\x00\x00" * total_frames
        buffer = bytearray(silent)

        for seg in sorted(self._segments, key=lambda s: s.start_sec):
            if not seg.audio_path.exists():
                continue
            try:
                pcm, rate, channels = _read_wav_pcm(seg.audio_path)
            except Exception:
                continue
            if rate != self.sample_rate:
                pcm = _resample_simple(pcm, rate, self.sample_rate)
            if channels > 1:
                pcm = _to_mono(pcm, channels)
            start_frame = int(seg.start_sec * self.sample_rate)
            _overlay_pcm(buffer, pcm, start_frame)

        output_path = Path(output_path)
        with wave.open(str(output_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(bytes(buffer))
        return output_path

    def cleanup(self) -> None:
        for seg in self._segments:
            try:
                if seg.audio_path.exists():
                    seg.audio_path.unlink()
            except OSError:
                pass
        self._segments.clear()


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / max(wf.getframerate(), 1)


def _read_wav_pcm(path: Path) -> tuple[bytes, int, int]:
    with wave.open(str(path), "rb") as wf:
        return wf.readframes(wf.getnframes()), wf.getframerate(), wf.getnchannels()


def _to_mono(pcm: bytes, channels: int) -> bytes:
    samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    mono = []
    for i in range(0, len(samples), channels):
        mono.append(sum(samples[i : i + channels]) // channels)
    return struct.pack(f"<{len(mono)}h", *mono)


def _resample_simple(pcm: bytes, from_rate: int, to_rate: int) -> bytes:
    if from_rate == to_rate:
        return pcm
    samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    ratio = to_rate / from_rate
    new_len = max(int(len(samples) * ratio), 1)
    out = []
    for i in range(new_len):
        src = min(int(i / ratio), len(samples) - 1)
        out.append(samples[src])
    return struct.pack(f"<{len(out)}h", *out)


def _overlay_pcm(buffer: bytearray, pcm: bytes, start_frame: int) -> None:
    samples = struct.unpack(f"<{len(pcm) // 2}h", pcm)
    for i, sample in enumerate(samples):
        idx = (start_frame + i) * 2
        if idx + 1 >= len(buffer):
            break
        existing = struct.unpack_from("<h", buffer, idx)[0]
        mixed = max(min(existing + sample, 32767), -32768)
        struct.pack_into("<h", buffer, idx, mixed)
