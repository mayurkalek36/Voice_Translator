"""Translate and dub video files with a new voice track."""

import subprocess
import tempfile
import wave
from pathlib import Path

from linguasync.audio.video_recorder import find_ffmpeg, merge_video_audio
from linguasync.features.translated_audio_timeline import TranslatedAudioTimeline


def extract_audio_from_video(video_path: Path, wav_path: Path) -> Path:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise RuntimeError("ffmpeg required. Run: pip install imageio-ffmpeg")

    cmd = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "pcm_s16le",
        "-ar",
        "44100",
        "-ac",
        "1",
        str(wav_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Could not extract audio:\n{result.stderr}")
    return wav_path


def get_video_duration(video_path: Path) -> float:
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return 60.0
    cmd = [
        ffmpeg,
        "-i",
        str(video_path),
        "-f",
        "null",
        "-",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    for line in (result.stderr or "").splitlines():
        if "Duration:" in line:
            part = line.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 60.0


def transcribe_audio_file(wav_path: Path, language: str, settings: dict) -> list[dict]:
    """Return segments: [{start, end, text}, ...]"""
    try:
        import whisper

        model_name = settings.get("offline_whisper_model", "base")
        model = whisper.load_model(model_name)
        kwargs = {}
        if language not in ("auto", ""):
            kwargs["language"] = language.split("-")[0]
        result = model.transcribe(str(wav_path), **kwargs)
        segments = []
        for seg in result.get("segments", []):
            text = (seg.get("text") or "").strip()
            if text:
                segments.append(
                    {
                        "start": float(seg.get("start", 0)),
                        "end": float(seg.get("end", 0)),
                        "text": text,
                    }
                )
        if segments:
            return segments
        full = (result.get("text") or "").strip()
        if full:
            with wave.open(str(wav_path), "rb") as wf:
                dur = wf.getnframes() / max(wf.getframerate(), 1)
            return [{"start": 0.0, "end": dur, "text": full}]
    except ImportError:
        pass

    import speech_recognition as sr

    recognizer = sr.Recognizer()
    with sr.AudioFile(str(wav_path)) as source:
        audio = recognizer.record(source)
    try:
        text = recognizer.recognize_google(audio, language=language if language != "auto" else "en-US")
    except Exception as exc:
        raise RuntimeError(f"Could not transcribe video audio: {exc}") from exc
    return [{"start": 0.0, "end": 60.0, "text": text}]


class VideoDubbingService:
    def __init__(self, pipeline):
        self.pipeline = pipeline

    def dub_video(
        self,
        video_path: Path,
        output_path: Path,
        input_lang: str,
        output_lang: str,
        on_progress=None,
    ) -> Path:
        def progress(msg: str) -> None:
            if on_progress:
                on_progress(msg)

        video_path = Path(video_path)
        output_path = Path(output_path)
        if output_path.suffix.lower() not in {".mp4", ".avi", ".mov", ".mkv"}:
            output_path = output_path.with_suffix(".mp4")

        progress("Extracting audio from video…")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            wav_path = tmp_dir / "source.wav"
            dubbed_wav = tmp_dir / "dubbed.wav"
            extract_audio_from_video(video_path, wav_path)

            progress("Transcribing speech…")
            self.pipeline.reload_settings()
            segments = transcribe_audio_file(
                wav_path, input_lang, self.pipeline.settings
            )

            timeline = TranslatedAudioTimeline()
            total = len(segments)
            mode = self.pipeline.settings.get("mode", "online")

            for i, seg in enumerate(segments, 1):
                progress(f"Translating segment {i}/{total}…")
                result = self.pipeline.translate_text(
                    seg["text"], input_lang, output_lang, speak=False
                )
                tts_path = self.pipeline.synthesize_to_file(
                    result.translated_text, output_lang, mode
                )
                timeline.add_segment(seg["start"], tts_path, result.translated_text)

            duration = get_video_duration(video_path)
            progress("Building translated voice track…")
            timeline.build_wav(duration + 1.0, dubbed_wav)

            progress("Merging video with translated voice…")
            merge_video_audio(video_path, dubbed_wav, output_path)
            timeline.cleanup()

        progress("Done")
        return output_path
