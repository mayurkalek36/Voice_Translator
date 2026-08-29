import hashlib
import sqlite3
import time
from pathlib import Path

from linguasync.config import get_data_dir


class TranslationMemory:
    def __init__(self, db_path: Path | None = None):
        self.db_path = db_path or (get_data_dir() / "translation_memory.db")
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS tm_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_hash TEXT NOT NULL,
                    source_text TEXT NOT NULL,
                    source_lang TEXT NOT NULL,
                    target_lang TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    hit_count INTEGER DEFAULT 1,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    UNIQUE(source_hash, source_lang, target_lang)
                )
                """
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_tm_lookup ON tm_entries(source_hash, source_lang, target_lang)"
            )

    @staticmethod
    def _hash(text: str) -> str:
        normalized = " ".join(text.strip().lower().split())
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    def lookup(self, text: str, source_lang: str, target_lang: str) -> str | None:
        key = self._hash(text)
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT translated_text FROM tm_entries
                WHERE source_hash = ? AND source_lang = ? AND target_lang = ?
                """,
                (key, source_lang, target_lang),
            ).fetchone()
            if row:
                conn.execute(
                    """
                    UPDATE tm_entries SET hit_count = hit_count + 1, updated_at = ?
                    WHERE source_hash = ? AND source_lang = ? AND target_lang = ?
                    """,
                    (time.time(), key, source_lang, target_lang),
                )
                return row[0]
        return None

    def store(
        self, text: str, translated: str, source_lang: str, target_lang: str
    ) -> None:
        key = self._hash(text)
        now = time.time()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO tm_entries (
                    source_hash, source_text, source_lang, target_lang,
                    translated_text, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_hash, source_lang, target_lang) DO UPDATE SET
                    translated_text = excluded.translated_text,
                    hit_count = hit_count + 1,
                    updated_at = excluded.updated_at
                """,
                (key, text, source_lang, target_lang, translated, now, now),
            )

    def get_frequent_phrases(self, limit: int = 20) -> list[tuple[str, str, int]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT source_text, translated_text, hit_count
                FROM tm_entries ORDER BY hit_count DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return rows

    def clear(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM tm_entries")
