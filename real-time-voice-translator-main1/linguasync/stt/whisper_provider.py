from linguasync.stt.base import SpeechToTextProvider

_whisper = None
_whisper_model_name = None


def _load_whisper(model_name: str = "base"):
    global _whisper, _whisper_model_name
    if _whisper is not None and _whisper_model_name == model_name:
        return _whisper
    import whisper

    _whisper = whisper.load_model(model_name)
    _whisper_model_name = model_name
    return _whisper


class WhisperSTT(SpeechToTextProvider):
    def __init__(self, model_name: str = "base"):
        self.model_name = model_name
        self._available = None

    @property
    def name(self) -> str:
        return f"Whisper ({self.model_name})"

    @property
    def is_available(self) -> bool:
        if self._available is None:
            try:
                import whisper  # noqa: F401
                self._available = True
            except ImportError:
                self._available = False
        return self._available

    def transcribe(self, audio, language: str = "auto") -> str:
        if not self.is_available:
            raise RuntimeError(
                "Whisper is not installed. Run: pip install openai-whisper"
            )

        import tempfile

        import speech_recognition as sr

        model = _load_whisper(self.model_name)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            with open(tmp_path, "wb") as f:
                f.write(audio.get_wav_data())
            kwargs = {}
            if language not in ("auto", ""):
                kwargs["language"] = language.split("-")[0]
            result = model.transcribe(tmp_path, **kwargs)
            return result.get("text", "").strip()
        finally:
            import os

            try:
                os.remove(tmp_path)
            except OSError:
                pass
