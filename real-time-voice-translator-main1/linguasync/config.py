import json
import os
from pathlib import Path

DEFAULT_SETTINGS = {
    "mode": "online",
    "noise_cancellation": True,
    "context_understanding": True,
    "emotion_detection": True,
    "translation_memory": True,
    "accent_adaptation": True,
    "voice_clone_enabled": False,
    "voice_profile": "default",
    "context_window": 5,
    "meeting_auto_speak": True,
    "meeting_show_timestamps": True,
    "meeting_realtime": True,
    "meeting_source": "in_app",
    "import_speak_lines": True,
    "offline_whisper_model": "base",
    "subtitle_export_path": "",
    "voice_sample_path": "",
    "web_server_port": 8765,
}


def get_data_dir() -> Path:
    base = Path(os.environ.get("LINGUASYNC_DATA", Path.home() / ".linguasync"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_settings_path() -> Path:
    return get_data_dir() / "settings.json"


def load_settings() -> dict:
    path = get_settings_path()
    if not path.exists():
        return DEFAULT_SETTINGS.copy()
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        merged = DEFAULT_SETTINGS.copy()
        merged.update(data)
        if merged.get("voice_clone_enabled") and not merged.get("voice_sample_path"):
            from linguasync.tts.voice_clone import get_voice_sample_path
            if not get_voice_sample_path().exists():
                merged["voice_clone_enabled"] = False
        return merged
    except (json.JSONDecodeError, OSError):
        return DEFAULT_SETTINGS.copy()


def save_settings(settings: dict) -> None:
    path = get_settings_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
