import queue
import threading
from dataclasses import dataclass
from pathlib import Path

import speech_recognition as sr

from linguasync.audio.capture import AudioCapture
from linguasync.audio.playback import AudioPlayback
from linguasync.config import load_settings
from linguasync.constants import MODE_OFFLINE, MODE_ONLINE
from linguasync.emotion.detector import EmotionDetector
from linguasync.features.subtitles import SubtitleManager
from linguasync.lang_utils import INDIC_LANGS, resolve_lang
from linguasync.providers import effective_mode, resolve_providers
from linguasync.translation.context_engine import ContextEngine
from linguasync.translation.memory import TranslationMemory

try:
    from google.transliteration import transliterate_text
except ImportError:
    def transliterate_text(text, lang_code=""):  # type: ignore[misc]
        return text


@dataclass
class TranslationResult:
    source_text: str
    translated_text: str
    emotion: str
    from_memory: bool
    mode: str


class TranslationPipeline:
    def __init__(self, event_queue: queue.Queue | None = None):
        self.settings = load_settings()
        self.event_queue = event_queue or queue.Queue()
        self.keep_running = False
        self._thread: threading.Thread | None = None
        self.meeting_active = False
        self.camera_voice_active = False
        self.video_record_active = False
        self.realtime_mode = False
        self._audio_timeline = None

        self.audio = AudioCapture(
            noise_cancellation=self.settings.get("noise_cancellation", True)
        )
        self.playback = AudioPlayback()
        self.memory = TranslationMemory()
        self.context = ContextEngine(
            window_size=int(self.settings.get("context_window", 5))
        )
        self.emotion = EmotionDetector()
        self.subtitles = SubtitleManager()

        self.stt, self.translator, self.tts = resolve_providers(
            self.settings, recognizer=self.audio.recognizer_instance
        )

    def _refresh_providers(self) -> None:
        self.settings = load_settings()
        self.stt, self.translator, self.tts = resolve_providers(
            self.settings, recognizer=self.audio.recognizer_instance
        )

    def reload_settings(self) -> None:
        self._refresh_providers()
        self.audio.noise_cancellation = self.settings.get("noise_cancellation", True)
        self.audio._calibrated = False
        self.context = ContextEngine(
            window_size=int(self.settings.get("context_window", 5))
        )

    def _emit(self, event_type: str, **payload) -> None:
        self.event_queue.put({"type": event_type, **payload})

    def _normalize_langs(self, input_lang: str, output_lang: str) -> tuple[str, str]:
        return resolve_lang(input_lang), resolve_lang(output_lang)

    def _apply_transliteration(self, text: str, input_lang: str) -> str:
        lang = resolve_lang(input_lang)
        if lang in ("auto", "en") or not self.settings.get("accent_adaptation", True):
            return text
        if lang not in INDIC_LANGS:
            return text
        try:
            return transliterate_text(text, lang_code=lang)
        except Exception:
            return text

    def translate_text(
        self,
        text: str,
        input_lang: str,
        output_lang: str,
        speaker: str = "",
        speak: bool = False,
    ) -> TranslationResult:
        if not text or not text.strip():
            raise ValueError("No text to translate")

        input_lang, output_lang = self._normalize_langs(input_lang, output_lang)
        display_text = self._apply_transliteration(text.strip(), input_lang)

        detected_emotion = (
            self.emotion.detect(text)
            if self.settings.get("emotion_detection", True)
            else "neutral"
        )

        from_memory = False
        translated_text = None
        if self.settings.get("translation_memory", True):
            translated_text = self.memory.lookup(text.strip(), input_lang, output_lang)
            if translated_text:
                from_memory = True

        if not translated_text:
            context_payload = None
            if self.settings.get("context_understanding", True):
                context_payload = self.context.enrich_for_translation(display_text)
            translated_text = self.translator.translate(
                display_text, input_lang, output_lang, context=context_payload
            )
            if not translated_text:
                raise RuntimeError("Translation returned empty result")
            if self.settings.get("translation_memory", True):
                self.memory.store(text.strip(), translated_text, input_lang, output_lang)

        if self.settings.get("context_understanding", True):
            self.context.add_turn(display_text, translated_text)

        self.subtitles.add(
            source=display_text,
            translated=translated_text,
            speaker=speaker,
            emotion=detected_emotion,
        )

        mode = effective_mode(self.settings, self.stt, self.translator, self.tts)

        if speak:
            self._speak(translated_text, output_lang, mode)

        return TranslationResult(
            source_text=display_text,
            translated_text=translated_text,
            emotion=detected_emotion,
            from_memory=from_memory,
            mode=mode,
        )

    def synthesize_to_file(self, text: str, output_lang: str, mode: str | None = None) -> Path:
        mode = mode or effective_mode(self.settings, self.stt, self.translator, self.tts)
        suffix = ".wav" if mode in (MODE_OFFLINE, "offline") else ".mp3"
        out_path = Path(self.playback.temp_audio_path(suffix=suffix))
        self.tts.synthesize(text, output_lang, out_path)
        return out_path

    def _speak(self, text: str, output_lang: str, mode: str, blocking: bool = True) -> None:
        try:
            out_path = self.synthesize_to_file(text, output_lang, mode)
            if blocking:
                self.playback.play_and_cleanup(out_path)
            else:
                threading.Thread(
                    target=self.playback.play_and_cleanup,
                    args=(out_path,),
                    daemon=True,
                ).start()
        except Exception as exc:
            self._emit("error", message=f"Speech playback failed: {exc}")

    def _speak_async(self, text: str, output_lang: str, mode: str) -> None:
        self._speak(text, output_lang, mode, blocking=False)

    def process_utterance(
        self,
        input_lang: str,
        output_lang: str,
        speaker: str = "",
    ) -> TranslationResult | None:
        input_lang, output_lang = self._normalize_langs(input_lang, output_lang)
        mode_setting = self.settings.get("mode", MODE_ONLINE)

        if mode_setting == MODE_OFFLINE:
            if not getattr(self.stt, "is_available", True):
                raise RuntimeError(
                    "Offline speech recognition unavailable.\n"
                    "Run: pip install openai-whisper\n"
                    "Or switch Settings → mode → online"
                )
            if not getattr(self.translator, "is_available", True):
                raise RuntimeError(
                    "Offline translation unavailable.\n"
                    "Run: pip install argostranslate\n"
                    "Or switch Settings → mode → online"
                )

        listen_timeout = 5.0 if self.realtime_mode else 10.0
        phrase_limit = 8.0 if self.realtime_mode else 15.0
        self._emit("status", message="Listening… speak now")

        try:
            audio = self.audio.listen(timeout=listen_timeout, phrase_time_limit=phrase_limit)
        except sr.WaitTimeoutError:
            self._emit("status", message="No speech detected — still listening…")
            return None
        except OSError as exc:
            self._emit("error", message=f"Microphone error: {exc}")
            return None

        self._emit("status", message="Recognizing speech…")

        try:
            speech_text = self.stt.transcribe(audio, language=input_lang)
        except sr.UnknownValueError:
            self._emit("error", message="Could not understand — try speaking louder and clearer.")
            return None
        except sr.RequestError as exc:
            self._emit(
                "error",
                message=f"Recognition service error (check internet): {exc}",
            )
            return None
        except Exception as exc:
            self._emit("error", message=f"Recognition failed: {exc}")
            return None

        if not speech_text or not speech_text.strip():
            self._emit("error", message="Empty recognition result — please try again.")
            return None

        if speech_text.lower().strip() in {"exit", "stop"}:
            self.stop()
            return None

        self._emit("status", message="Translating…")

        try:
            result = self.translate_text(
                speech_text, input_lang, output_lang, speaker=speaker, speak=False
            )
        except Exception as exc:
            self._emit("error", message=f"Translation failed: {exc}")
            return None

        if self.video_record_active and self._audio_timeline is not None:
            try:
                start_sec = self._audio_timeline.elapsed_sec
                tts_path = self.synthesize_to_file(
                    result.translated_text, output_lang, result.mode
                )
                self._audio_timeline.add_segment(
                    start_sec, tts_path, result.translated_text
                )
            except Exception as exc:
                self._emit("error", message=f"Video dub segment failed: {exc}")

        self._emit("result", result=result)

        should_speak = (
            not self.video_record_active
            and (not self.meeting_active or self.settings.get("meeting_auto_speak", True))
        )
        if should_speak:
            if self.realtime_mode:
                self._speak_async(result.translated_text, output_lang, result.mode)
            else:
                self._emit("status", message="Speaking translation…")
                self._speak(result.translated_text, output_lang, result.mode)

        return result

    def _loop(self, input_lang: str, output_lang: str, speaker: str = "") -> None:
        try:
            self.audio.calibrate()
            self._emit("status", message="Microphone ready — speak now")
        except Exception as exc:
            self._emit("error", message=str(exc))
            self.keep_running = False
            return

        while self.keep_running:
            try:
                self.process_utterance(input_lang, output_lang, speaker=speaker)
            except Exception as exc:
                self._emit("error", message=str(exc))

    def start(
        self,
        input_lang: str,
        output_lang: str,
        speaker: str = "",
        meeting: bool = False,
        camera_voice: bool = False,
        video_record: bool = False,
        audio_timeline=None,
        realtime: bool = False,
    ) -> None:
        if self.keep_running:
            return
        self._refresh_providers()
        self.meeting_active = meeting
        self.camera_voice_active = camera_voice
        self.video_record_active = video_record
        self._audio_timeline = audio_timeline
        self.realtime_mode = realtime or (
            meeting and self.settings.get("meeting_realtime", True)
        )
        self.keep_running = True
        self._thread = threading.Thread(
            target=self._loop,
            args=(input_lang, output_lang, speaker),
            daemon=True,
        )
        self._thread.start()

    def stop(self) -> None:
        self.keep_running = False
        self.meeting_active = False
        self.camera_voice_active = False
        self.video_record_active = False
        self.realtime_mode = False
        self._audio_timeline = None
        self._emit("status", message="Stopped.")
