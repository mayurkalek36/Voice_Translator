"""
Multi-person meeting translator with transcript export and speaker management.
"""

from dataclasses import dataclass, field
from pathlib import Path
from time import time


@dataclass
class SpeakerTurn:
    speaker_id: str
    source_text: str
    translated_text: str
    emotion: str = "neutral"
    timestamp: float = field(default_factory=time)


class MeetingTranslator:
    def __init__(self):
        self.speakers: dict[str, str] = {}
        self.turns: list[SpeakerTurn] = []
        self._next_id = 1
        self._current_speaker = "Speaker 1"
        self.title = "Meeting"
        self.started_at: float | None = None

    def register_speaker(self, name: str | None = None) -> str:
        speaker_id = name or f"Speaker {self._next_id}"
        if name is None:
            self._next_id += 1
        self.speakers[speaker_id] = speaker_id
        self._current_speaker = speaker_id
        return speaker_id

    def remove_speaker(self, speaker_id: str) -> None:
        if speaker_id not in self.speakers:
            raise ValueError(f"Speaker '{speaker_id}' not found.")
        if len(self.speakers) <= 1:
            raise ValueError("At least one speaker must remain.")
        del self.speakers[speaker_id]
        if self._current_speaker == speaker_id:
            self._current_speaker = next(iter(self.speakers))

    def rename_speaker(self, old_id: str, new_name: str) -> None:
        new_name = new_name.strip()
        if not new_name:
            raise ValueError("Speaker name cannot be empty.")
        if old_id not in self.speakers:
            raise ValueError(f"Speaker '{old_id}' not found.")
        if new_name != old_id and new_name in self.speakers:
            raise ValueError(f"Speaker '{new_name}' already exists.")
        self.speakers[new_name] = new_name
        if old_id in self.speakers:
            del self.speakers[old_id]
        for turn in self.turns:
            if turn.speaker_id == old_id:
                turn.speaker_id = new_name
        if self._current_speaker == old_id:
            self._current_speaker = new_name

    def set_active_speaker(self, speaker_id: str) -> None:
        if speaker_id not in self.speakers:
            self.register_speaker(speaker_id)
        self._current_speaker = speaker_id

    def start_session(self, title: str = "") -> None:
        if title.strip():
            self.title = title.strip()
        self.started_at = time()

    def add_turn(
        self,
        source_text: str,
        translated_text: str,
        emotion: str = "neutral",
        speaker_id: str | None = None,
    ) -> SpeakerTurn:
        sid = speaker_id or self._current_speaker
        turn = SpeakerTurn(
            speaker_id=sid,
            source_text=source_text,
            translated_text=translated_text,
            emotion=emotion,
        )
        self.turns.append(turn)
        return turn

    def get_stats(self) -> dict:
        duration = 0.0
        if self.started_at:
            duration = max(time() - self.started_at, 0.0)
        speakers_used = {turn.speaker_id for turn in self.turns}
        return {
            "turns": len(self.turns),
            "speakers": len(speakers_used) if speakers_used else len(self.speakers),
            "duration_seconds": duration,
        }

    def _format_timestamp(self, turn: SpeakerTurn) -> str:
        if not self.started_at:
            return ""
        elapsed = int(turn.timestamp - self.started_at)
        mins, secs = divmod(max(elapsed, 0), 60)
        return f"[{mins:02d}:{secs:02d}] "

    def get_transcript(self, include_timestamps: bool = False) -> str:
        lines = []
        for turn in self.turns:
            emoji = {"happy": "😊", "sad": "😢", "angry": "😠", "neutral": "😐"}.get(
                turn.emotion, "😐"
            )
            prefix = self._format_timestamp(turn) if include_timestamps else ""
            lines.append(
                f"{prefix}[{turn.speaker_id}] {emoji} {turn.source_text}\n"
                f"  → {turn.translated_text}"
            )
        return "\n\n".join(lines)

    def get_source_lines(self) -> str:
        return "\n".join(f"[{t.speaker_id}] {t.source_text}" for t in self.turns)

    def get_translated_lines(self) -> str:
        return "\n".join(f"[{t.speaker_id}] {t.translated_text}" for t in self.turns)

    def export_transcript(self, path: Path, bilingual: bool = True) -> None:
        stats = self.get_stats()
        header = f"{self.title}\n{'=' * max(len(self.title), 8)}\n\n"
        body = self.get_transcript(include_timestamps=True)
        if bilingual:
            body += "\n\n--- Bilingual ---\n\n"
            for turn in self.turns:
                body += f"[{turn.speaker_id}]\n{turn.source_text}\n→ {turn.translated_text}\n\n"
        footer = (
            f"\n---\nTurns: {stats['turns']} | "
            f"Speakers: {stats['speakers']} | "
            f"Duration: {int(stats['duration_seconds'])}s"
        )
        path.write_text(header + body + footer, encoding="utf-8")

    def clear(self) -> None:
        self.turns.clear()
        self.started_at = None
