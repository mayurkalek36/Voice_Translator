from abc import ABC, abstractmethod
from pathlib import Path


class TextToSpeechProvider(ABC):
    @abstractmethod
    def synthesize(self, text: str, language: str, output_path: Path) -> Path:
        pass

    @property
    @abstractmethod
    def name(self) -> str:
        pass

    @property
    def is_available(self) -> bool:
        return True
