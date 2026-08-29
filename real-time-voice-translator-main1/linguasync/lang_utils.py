"""Normalize language codes for STT, translation, and TTS APIs."""

from linguasync.constants import LANGUAGE_CODES

# Google Speech Recognition (BCP-47)
STT_CODES = {
    "auto": None,
    "en": "en-US",
    "hi": "hi-IN",
    "bn": "bn-IN",
    "es": "es-ES",
    "zh-CN": "zh-CN",
    "ru": "ru-RU",
    "ja": "ja-JP",
    "ko": "ko-KR",
    "de": "de-DE",
    "fr": "fr-FR",
    "ta": "ta-IN",
    "te": "te-IN",
    "kn": "kn-IN",
    "gu": "gu-IN",
    "pa": "pa-IN",
}

# deep_translator GoogleTranslator
TRANSLATE_CODES = {
    "auto": "auto",
    "zh-CN": "zh-CN",
}

# gTTS language tags
TTS_CODES = {
    "zh-CN": "zh-CN",
    "en": "en",
    "hi": "hi",
    "bn": "bn",
    "es": "es",
    "ru": "ru",
    "ja": "ja",
    "ko": "ko",
    "de": "de",
    "fr": "fr",
    "ta": "ta",
    "te": "te",
    "kn": "kn",
    "gu": "gu",
    "pa": "pa",
}

INDIC_LANGS = {"hi", "bn", "ta", "te", "kn", "gu", "pa"}


def resolve_lang(name_or_code: str) -> str:
    """Convert UI label or code to canonical short code."""
    if not name_or_code:
        return "auto"
    if name_or_code == "auto":
        return "auto"
    if name_or_code in LANGUAGE_CODES:
        return LANGUAGE_CODES[name_or_code]
    if name_or_code in LANGUAGE_CODES.values():
        return name_or_code
    return name_or_code


def stt_language(code: str) -> str | None:
    code = resolve_lang(code)
    if code in ("auto", ""):
        return None
    return STT_CODES.get(code, code)


def translate_source(code: str) -> str:
    code = resolve_lang(code)
    return TRANSLATE_CODES.get(code, code if code not in ("",) else "auto")


def translate_target(code: str) -> str:
    code = resolve_lang(code)
    if code in ("auto", ""):
        return "en"
    return TRANSLATE_CODES.get(code, code)


def tts_language(code: str) -> str:
    code = resolve_lang(code)
    if code in ("auto", ""):
        return "en"
    return TTS_CODES.get(code, code.split("-")[0])
