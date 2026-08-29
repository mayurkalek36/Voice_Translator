"""Provider resolution with online / offline / hybrid fallback."""

from linguasync.constants import MODE_HYBRID, MODE_OFFLINE, MODE_ONLINE
from linguasync.stt.google_provider import GoogleSTT
from linguasync.stt.whisper_provider import WhisperSTT
from linguasync.translation.argos_provider import ArgosTranslateProvider
from linguasync.translation.google_provider import GoogleTranslateProvider
from linguasync.tts.gtts_provider import GTTSProvider
from linguasync.tts.pyttsx3_provider import Pyttsx3Provider
from linguasync.tts.voice_clone import VoiceCloneTTS


class HybridSTT:
    """Online first for speed and reliability; offline fallback when online fails."""

    def __init__(self, online: GoogleSTT, offline: WhisperSTT):
        self.online = online
        self.offline = offline
        self._last_used = "hybrid"

    @property
    def name(self) -> str:
        return f"Hybrid STT ({self.online.name} → {self.offline.name})"

    @property
    def last_used(self) -> str:
        return self._last_used

    def transcribe(self, audio, language: str = "auto") -> str:
        try:
            text = self.online.transcribe(audio, language=language)
            if text.strip():
                self._last_used = "online"
                return text
        except Exception:
            pass

        if self.offline.is_available:
            text = self.offline.transcribe(audio, language=language)
            self._last_used = "offline"
            return text

        raise RuntimeError(
            "Speech recognition failed. Check your internet connection and microphone."
        )


class HybridTranslator:
    """Online first; offline fallback when online fails."""

    def __init__(self, online: GoogleTranslateProvider, offline: ArgosTranslateProvider):
        self.online = online
        self.offline = offline
        self._last_used = "hybrid"

    @property
    def name(self) -> str:
        return "Hybrid Translate"

    @property
    def last_used(self) -> str:
        return self._last_used

    def translate(self, text, source_lang, target_lang, context=None) -> str:
        try:
            result = self.online.translate(text, source_lang, target_lang, context)
            if result and result.strip():
                self._last_used = "online"
                return result
        except Exception:
            pass

        if self.offline.is_available:
            result = self.offline.translate(text, source_lang, target_lang, context)
            self._last_used = "offline"
            return result

        raise RuntimeError(
            "Translation failed. Check your internet connection or install offline packages."
        )


class HybridTTS:
    """Online gTTS first; offline pyttsx3 fallback."""

    def __init__(self, online: GTTSProvider, offline: Pyttsx3Provider):
        self.online = online
        self.offline = offline
        self._last_used = "hybrid"

    @property
    def name(self) -> str:
        return "Hybrid TTS"

    @property
    def last_used(self) -> str:
        return self._last_used

    def synthesize(self, text, language, output_path):
        try:
            return self.online.synthesize(text, language, output_path)
        except Exception:
            pass

        if self.offline.is_available:
            self._last_used = "offline"
            return self.offline.synthesize(text, language, output_path)

        self._last_used = "online"
        raise RuntimeError("Text-to-speech failed. Check your internet connection.")


def resolve_providers(settings: dict, recognizer=None):
    mode = settings.get("mode", MODE_ONLINE)
    whisper_model = settings.get("offline_whisper_model", "base")
    voice_profile = settings.get("voice_profile", "default")

    google_stt = GoogleSTT(recognizer=recognizer)
    whisper_stt = WhisperSTT(whisper_model)
    google_trans = GoogleTranslateProvider()
    argos = ArgosTranslateProvider()
    gtts_tts = GTTSProvider()
    pyttsx3_tts = Pyttsx3Provider(profile=voice_profile)

    if mode == MODE_OFFLINE:
        stt = whisper_stt
        translator = argos
        tts = pyttsx3_tts
    elif mode == MODE_HYBRID:
        stt = HybridSTT(google_stt, whisper_stt)
        translator = HybridTranslator(google_trans, argos)
        tts = HybridTTS(gtts_tts, pyttsx3_tts)
    else:
        stt = google_stt
        translator = google_trans
        tts = gtts_tts

    if settings.get("voice_clone_enabled"):
        from pathlib import Path

        from linguasync.tts.voice_clone import get_voice_sample_path

        sample = settings.get("voice_sample_path", "") or str(get_voice_sample_path())
        if sample and Path(sample).exists():
            clone = VoiceCloneTTS(profile=voice_profile)
            clone.enroll_voice(Path(sample))
            tts = clone

    return stt, translator, tts


def effective_mode(settings: dict, stt, translator, tts) -> str:
    base = settings.get("mode", MODE_ONLINE)
    if base != MODE_HYBRID:
        return base
    parts = []
    for provider in (stt, translator, tts):
        if hasattr(provider, "last_used"):
            parts.append(provider.last_used)
    if "online" in parts and "offline" in parts:
        return "hybrid"
    return parts[0] if parts else "hybrid"
