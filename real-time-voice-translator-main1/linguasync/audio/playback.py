import os
import subprocess
import sys
import tempfile
from pathlib import Path


class AudioPlayback:
    def play_file(self, path: str | Path) -> None:
        path = str(path)
        if not os.path.exists(path):
            raise FileNotFoundError(f"Audio file not found: {path}")

        if sys.platform == "win32":
            if self._play_windows(path):
                return

        try:
            from playsound import playsound
            playsound(path)
            return
        except Exception:
            pass

        if sys.platform == "darwin":
            subprocess.run(["afplay", path], check=False)
        else:
            subprocess.run(["xdg-open", path], check=False)

    def _play_windows(self, path: str) -> bool:
        if path.lower().endswith(".wav"):
            try:
                import winsound
                winsound.PlaySound(path, winsound.SND_FILENAME)
                return True
            except Exception:
                pass

        try:
            from playsound import playsound
            playsound(path, block=True)
            return True
        except Exception:
            return False

    def play_and_cleanup(self, path: str | Path) -> None:
        try:
            self.play_file(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass

    def temp_audio_path(self, suffix: str = ".mp3") -> str:
        fd, path = tempfile.mkstemp(suffix=suffix)
        os.close(fd)
        return path
