from collections import deque


class ContextEngine:
    """Keeps recent conversation turns for context-aware translation."""

    def __init__(self, window_size: int = 5):
        self.window_size = window_size
        self._history: deque[tuple[str, str]] = deque(maxlen=window_size)

    def add_turn(self, source: str, translated: str) -> None:
        if source.strip():
            self._history.append((source.strip(), translated.strip()))

    def get_context_prompt(self) -> str:
        if not self._history:
            return ""
        lines = []
        for src, tgt in self._history:
            lines.append(f"Speaker: {src}")
            lines.append(f"Translation: {tgt}")
        return "\n".join(lines)

    def enrich_for_translation(self, text: str) -> str:
        context = self.get_context_prompt()
        if not context:
            return text
        return (
            "Previous conversation context (use for meaning, not literal replay):\n"
            f"{context}\n\n"
            f"Current utterance to translate:\n{text}"
        )

    def clear(self) -> None:
        self._history.clear()
