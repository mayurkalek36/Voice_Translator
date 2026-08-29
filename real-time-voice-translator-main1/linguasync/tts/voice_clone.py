"""Voice cloning — XTTS when available, profile-based TTS fallback."""

from pathlib import Path

from linguasync.config import get_data_dir
from linguasync.tts.gtts_provider import GTTSProvider
from linguasync.tts.pyttsx3_provider import Pyttsx3Provider

VOICE_SAMPLE_NAME = "voice_sample.wav"


def get_voice_sample_path() -> Path:
    return get_data_dir() / VOICE_SAMPLE_NAME


class VoiceCloneTTS:
    def __init__(self, profile: str = "default", use_online_fallback: bool = True):
        self.profile = profile
        self.use_online_fallback = use_online_fallback
        self._reference_sample: Path | None = None
        self._xtts = None
        self._offline_fallback = Pyttsx3Provider(profile=profile)
        self._online_fallback = GTTSProvider()

        saved = get_voice_sample_path()
        if saved.exists():
            self.enroll_voice(saved)

    def enroll_voice(self, sample_path: Path) -> None:
        self._reference_sample = sample_path
        try:
            from linguasync.tts.xtts_provider import XTTSProvider

            xtts = XTTSProvider(speaker_wav=sample_path)
            if xtts.is_available:
                self._xtts = xtts
        except Exception:
            self._xtts = None

    @property
    def has_reference(self) -> bool:
        return self._reference_sample is not None and self._reference_sample.exists()

    @property
    def clone_engine(self) -> str:
        if self._xtts and self.has_reference:
            return "XTTS v2"
        if self.has_reference:
            return "profile (install TTS for real clone)"
        return "default voice"

    def synthesize(self, text: str, language: str, output_path: Path) -> Path:
        if self._xtts and self.has_reference:
            try:
                return self._xtts.synthesize(text, language, output_path)
            except Exception:
                pass

        if self._offline_fallback.is_available:
            try:
                return self._offline_fallback.synthesize(text, language, output_path)
            except Exception:
                pass

        return self._online_fallback.synthesize(text, language, output_path)
