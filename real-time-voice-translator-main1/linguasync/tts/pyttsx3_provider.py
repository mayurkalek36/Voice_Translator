from pathlib import Path

from linguasync.tts.base import TextToSpeechProvider

VOICE_PROFILES = {
    "default": {"rate": 175, "volume": 1.0},
    "calm": {"rate": 150, "volume": 0.9},
    "energetic": {"rate": 200, "volume": 1.0},
    "deep": {"rate": 140, "volume": 1.0},
}


class Pyttsx3Provider(TextToSpeechProvider):
    def __init__(self, profile: str = "default"):
        self.profile = profile

    @property
    def name(self) -> str:
        return f"Offline TTS ({self.profile})"

    @property
    def is_available(self) -> bool:
        try:
            import pyttsx3  # noqa: F401
            return True
        except ImportError:
            return False

    def synthesize(self, text: str, language: str, output_path: Path) -> Path:
        if not self.is_available:
            raise RuntimeError("pyttsx3 not installed. Run: pip install pyttsx3")

        import pyttsx3

        engine = pyttsx3.init()
        settings = VOICE_PROFILES.get(self.profile, VOICE_PROFILES["default"])
        engine.setProperty("rate", settings["rate"])
        engine.setProperty("volume", settings["volume"])
        engine.save_to_file(text, str(output_path))
        engine.runAndWait()
        return output_path
