from abc import ABC, abstractmethod


class TranslationProvider(ABC):
    @abstractmethod
    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        context: str | None = None,
    ) -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    def is_available(self) -> bool:
        return True
