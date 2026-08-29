import speech_recognition as sr

from linguasync.lang_utils import stt_language
from linguasync.stt.base import SpeechToTextProvider


class GoogleSTT(SpeechToTextProvider):
    def __init__(self, recognizer: sr.Recognizer | None = None):
        self._recognizer = recognizer or sr.Recognizer()

    @property
    def name(self) -> str:
        return "Google Speech Recognition"

    def transcribe(self, audio, language: str = "auto") -> str:
        lang = stt_language(language)
        text = self._recognizer.recognize_google(audio, language=lang)
        return text.strip()
