"""Entry point: `python run.py` (or `flask --app run run`)."""

from __future__ import annotations

import os

from rightbin.app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5057")),
        debug=os.environ.get("FLASK_DEBUG") == "1",
    )
