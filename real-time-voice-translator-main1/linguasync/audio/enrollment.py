"""Record a short voice sample for cloning enrollment."""

from pathlib import Path

import speech_recognition as sr


def record_voice_sample(
    output_path: Path,
    duration_seconds: float = 8.0,
    on_progress=None,
) -> Path:
    """
    Record `duration_seconds` of audio from the default microphone.
    Saves as 16-bit PCM WAV suitable for XTTS enrollment.
    """
    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        if on_progress:
            on_progress(f"Recording {int(duration_seconds)}s — speak clearly…")
        audio = recognizer.listen(source, phrase_time_limit=duration_seconds)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "wb") as f:
        f.write(audio.get_wav_data(convert_rate=22050, convert_width=2))

    if on_progress:
        on_progress(f"Saved voice sample → {output_path}")
    return output_path
