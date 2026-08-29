"""Coqui XTTS v2 voice cloning (optional — requires pip install TTS)."""

from pathlib import Path

_tts_model = None


def _get_xtts():
    global _tts_model
    if _tts_model is None:
        from TTS.api import TTS

        _tts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    return _tts_model


class XTTSProvider:
    def __init__(self, speaker_wav: Path | None = None):
        self.speaker_wav = speaker_wav

    @property
    def name(self) -> str:
        return "XTTS v2 Voice Clone"

    @property
    def is_available(self) -> bool:
        try:
            import TTS  # noqa: F401
            return True
        except ImportError:
            return False

    def synthesize(self, text: str, language: str, output_path: Path) -> Path:
        if not self.is_available:
            raise RuntimeError("XTTS not installed. Run: pip install TTS")
        if not self.speaker_wav or not self.speaker_wav.exists():
            raise RuntimeError("No voice sample enrolled. Record or upload a sample first.")

        lang = language.split("-")[0] if language else "en"
        model = _get_xtts()
        model.tts_to_file(
            text=text,
            speaker_wav=str(self.speaker_wav),
            language=lang,
            file_path=str(output_path),
        )
        return output_path
