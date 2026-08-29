from deep_translator import GoogleTranslator

from linguasync.lang_utils import translate_source, translate_target
from linguasync.translation.base import TranslationProvider


class GoogleTranslateProvider(TranslationProvider):
    @property
    def name(self) -> str:
        return "Google Translate"

    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: str | None = None,
    ) -> str:
        _ = context
        if not text or not text.strip():
            return ""

        src = translate_source(source_lang)
        tgt = translate_target(target_lang)
        result = GoogleTranslator(source=src, target=tgt).translate(text=text.strip())
        return result.strip() if result else ""
