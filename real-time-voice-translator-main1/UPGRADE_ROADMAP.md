# LinguaSync v3 — Upgrade Roadmap

## What works now (v3.1)

| New in v3.1 | Description |
|-------------|-------------|
| Hybrid mode | Offline first, auto-fallback to online (default) |
| Web app | `python run_server.py` → http://127.0.0.1:8765 |
| Voice enrollment | Record/upload 8s sample in Settings |
| XTTS cloning | Optional `pip install -r requirements-voiceclone.txt` |
| Setup script | `.\setup.ps1 -All` on Windows |

## What works now (v3 foundation)

| Feature | Status | How |
|---------|--------|-----|
| Real-time voice translation | ✅ | Voice tab — Google STT → Translate → gTTS |
| Online / Offline modes | ✅ | Settings tab — switch `online` / `offline` |
| Noise cancellation | ✅ | Ambient noise calibration before each listen |
| Translation memory | ✅ | SQLite cache — Memory tab |
| Emotion detection | ✅ | Text-based tags (happy/sad/angry/neutral) |
| Context understanding | ✅ | Conversation history window (foundation) |
| Accent / dialect help | ✅ | Transliteration for Indic scripts |
| Multi-person meeting | ✅ Basic | Meeting tab — manual speaker labels |
| AR camera translator | ✅ Basic | Camera tab — OCR + translate (optional deps) |
| Live subtitles export | ✅ | Export SRT / JSON from Voice tab |
| Voice clone | 🔶 Beta | Voice profiles (full XTTS planned) |

## Install

```bash
# Core (online mode)
pip install -r requirements.txt
python main.py

# Offline AI stack
pip install -r requirements-offline.txt

# Camera / AR OCR
pip install -r requirements-camera.txt
# Also install Tesseract: https://github.com/tesseract-ocr/tesseract
```

## Next phases

### Phase 2 — Voice cloning (real)
- Integrate [Coqui XTTS](https://github.com/coqui-ai/TTS) or OpenVoice
- Enroll 6–30s voice sample in Settings
- Clone prosody + timbre in translated speech

### Phase 3 — Live video calls
- WebRTC or OBS virtual camera bridge
- Real-time subtitle overlay (OBS / browser extension)
- Lip-sync optional TTS output

### Phase 4 — Full meeting AI
- [pyannote-audio](https://github.com/pyannote/pyannote-audio) speaker diarization
- Per-speaker voice profiles
- Meeting summary export

### Phase 5 — Web / mobile
- FastAPI backend + React frontend
- Same pipeline as REST + WebSocket streaming
- Deploy online at linguasync.app (example)

### Phase 6 — Advanced context
- Local LLM (Llama, Mistral) or OpenAI API for meaning-aware translation
- Glossary / domain terms (medical, legal)

## Architecture

```
main.py
└── linguasync/
    ├── pipeline.py          # Orchestrates STT → translate → TTS
    ├── audio/               # Mic capture + playback
    ├── stt/                 # Google (online) / Whisper (offline)
    ├── translation/         # Google / Argos + memory + context
    ├── tts/                 # gTTS / pyttsx3 / voice clone hook
    ├── emotion/             # Emotion tagging
    ├── features/            # Camera, meeting, subtitles
    └── ui/                  # Tabbed desktop app
```

Settings and translation memory are stored in `~/.linguasync/`.
