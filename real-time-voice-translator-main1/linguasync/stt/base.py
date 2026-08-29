from abc import ABC, abstractmethod


class SpeechToTextProvider(ABC):
    @abstractmethod
    def transcribe(self, audio, language: str = "auto") -> str:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    def is_available(self) -> bool:
        return True
