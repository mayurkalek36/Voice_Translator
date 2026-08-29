from pathlib import Path

from gtts import gTTS

from linguasync.lang_utils import tts_language
from linguasync.tts.base import TextToSpeechProvider


class GTTSProvider(TextToSpeechProvider):
    @property
    def name(self) -> str:
        return "Google TTS (online)"

    def synthesize(self, text: str, language: str, output_path: Path) -> Path:
        if not text or not text.strip():
            raise ValueError("Nothing to speak")
        lang = tts_language(language)
        voice = gTTS(text=text.strip(), lang=lang)
        voice.save(str(output_path))
        return output_path
