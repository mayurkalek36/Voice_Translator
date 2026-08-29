from linguasync.translation.base import TranslationProvider

_installed_pairs: set[tuple[str, str]] = set()


class ArgosTranslateProvider(TranslationProvider):
    @property
    def name(self) -> str:
        return "Argos Translate (offline)"

    @property
    def is_available(self) -> bool:
        try:
            import argostranslate.package  # noqa: F401
            import argostranslate.translate  # noqa: F401
            return True
        except ImportError:
            return False

    def _ensure_package(self, source_lang: str, target_lang: str) -> None:
        import argostranslate.package
        import argostranslate.translate

        pair = (source_lang.split("-")[0], target_lang.split("-")[0])
        if pair in _installed_pairs:
            return

        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        match = next(
            (
                p
                for p in available
                if p.from_code == pair[0] and p.to_code == pair[1]
            ),
            None,
        )
        if match is None:
            raise RuntimeError(
                f"No offline translation package for {pair[0]} → {pair[1]}. "
                "Install via argostranslate package manager."
            )
        argostranslate.package.install_from_path(match.download())
        _installed_pairs.add(pair)

    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: str | None = None,
    ) -> str:
        if not self.is_available:
            raise RuntimeError(
                "Argos Translate not installed. Run: pip install argostranslate"
            )

        import argostranslate.translate

        from linguasync.lang_utils import resolve_lang, translate_target

        src = resolve_lang(source_lang)
        if src in ("auto", ""):
            src = "en"
        else:
            src = src.split("-")[0]
        tgt = translate_target(target_lang).split("-")[0]
        self._ensure_package(src, tgt)
        _ = context
        return argostranslate.translate.translate(text, src, tgt)
