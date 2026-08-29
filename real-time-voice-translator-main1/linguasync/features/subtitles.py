import json
from dataclasses import dataclass, field
from pathlib import Path
from time import time


@dataclass
class SubtitleLine:
    start: float
    end: float
    source: str
    translated: str
    speaker: str = ""
    emotion: str = "neutral"


@dataclass
class SubtitleManager:
    lines: list[SubtitleLine] = field(default_factory=list)
    _session_start: float = field(default_factory=time)

    def add(
        self,
        source: str,
        translated: str,
        speaker: str = "",
        emotion: str = "neutral",
        duration: float = 3.0,
    ) -> None:
        now = time() - self._session_start
        self.lines.append(
            SubtitleLine(
                start=now,
                end=now + duration,
                source=source,
                translated=translated,
                speaker=speaker,
                emotion=emotion,
            )
        )

    def to_srt(self) -> str:
        blocks = []
        for i, line in enumerate(self.lines, 1):
            blocks.append(
                f"{i}\n"
                f"{_fmt_srt_time(line.start)} --> {_fmt_srt_time(line.end)}\n"
                f"{line.translated}\n"
            )
        return "\n".join(blocks)

    def export_srt(self, path: Path) -> None:
        path.write_text(self.to_srt(), encoding="utf-8")

    def export_json(self, path: Path) -> None:
        data = [
            {
                "start": l.start,
                "end": l.end,
                "source": l.source,
                "translated": l.translated,
                "speaker": l.speaker,
                "emotion": l.emotion,
            }
            for l in self.lines
        ]
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def clear(self) -> None:
        self.lines.clear()
        self._session_start = time()


def _fmt_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
