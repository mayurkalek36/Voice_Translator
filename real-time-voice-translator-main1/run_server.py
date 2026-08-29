"""Start LinguaSync web server.

Usage: python run_server.py
Then open http://127.0.0.1:8765
"""

import uvicorn

from linguasync.config import load_settings


def main():
    settings = load_settings()
    port = int(settings.get("web_server_port", 8765))
    uvicorn.run(
        "linguasync.web.server:create_app",
        factory=True,
        host="0.0.0.0",
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    main()
