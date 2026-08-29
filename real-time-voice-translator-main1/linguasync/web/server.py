"""FastAPI web server — use LinguaSync from browser."""

import json
from pathlib import Path

from linguasync.config import load_settings, save_settings
from linguasync.constants import LANGUAGE_CODES
from linguasync.pipeline import TranslationPipeline

WEB_DIR = Path(__file__).parent / "static"

_pipeline: TranslationPipeline | None = None


def get_pipeline() -> TranslationPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = TranslationPipeline()
    return _pipeline


def create_app():
    try:
        from fastapi import FastAPI, WebSocket, WebSocketDisconnect
        from fastapi.responses import FileResponse, HTMLResponse
        from fastapi.staticfiles import StaticFiles
        from pydantic import BaseModel
    except ImportError as exc:
        raise RuntimeError(
            "Web server requires: pip install fastapi uvicorn websockets"
        ) from exc

    app = FastAPI(title="LinguaSync API", version="3.1.0")

    class TranslateRequest(BaseModel):
        text: str
        source_lang: str = "auto"
        target_lang: str = "en"

    class SettingsUpdate(BaseModel):
        mode: str | None = None
        noise_cancellation: bool | None = None
        emotion_detection: bool | None = None
        translation_memory: bool | None = None
        voice_clone_enabled: bool | None = None

    @app.get("/")
    async def index():
        index_path = WEB_DIR / "index.html"
        if index_path.exists():
            return FileResponse(index_path)
        return HTMLResponse("<h1>LinguaSync</h1><p>static/index.html missing</p>")

    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "service": "LinguaSync"}

    @app.get("/api/languages")
    async def languages():
        return {"languages": LANGUAGE_CODES}

    @app.get("/api/settings")
    async def get_settings():
        return load_settings()

    @app.post("/api/settings")
    async def update_settings(body: SettingsUpdate):
        settings = load_settings()
        for key, value in body.model_dump(exclude_none=True).items():
            settings[key] = value
        save_settings(settings)
        get_pipeline().reload_settings()
        return settings

    @app.post("/api/translate")
    async def translate(body: TranslateRequest):
        pipeline = get_pipeline()
        result = pipeline.translate_text(
            body.text,
            body.source_lang,
            body.target_lang,
        )
        return {
            "source": result.source_text,
            "translated": result.translated_text,
            "emotion": result.emotion,
            "from_memory": result.from_memory,
            "mode": result.mode,
        }

    @app.get("/api/memory")
    async def memory(limit: int = 20):
        phrases = get_pipeline().memory.get_frequent_phrases(limit=limit)
        return [
            {"source": s, "translated": t, "hits": h}
            for s, t, h in phrases
        ]

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket):
        await websocket.accept()
        pipeline = get_pipeline()
        try:
            while True:
                raw = await websocket.receive_text()
                data = json.loads(raw)
                msg_type = data.get("type", "translate")

                if msg_type == "translate":
                    result = pipeline.translate_text(
                        data.get("text", ""),
                        data.get("source_lang", "auto"),
                        data.get("target_lang", "en"),
                    )
                    await websocket.send_json({
                        "type": "result",
                        "source": result.source_text,
                        "translated": result.translated_text,
                        "emotion": result.emotion,
                        "from_memory": result.from_memory,
                        "mode": result.mode,
                    })
                elif msg_type == "ping":
                    await websocket.send_json({"type": "pong"})
        except WebSocketDisconnect:
            pass

    return app
