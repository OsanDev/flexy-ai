"""Compatibility entrypoint for platforms that launch ``uvicorn main:app``.

The production Dockerfile uses ``app.main:app`` directly. Railway's detected
FastAPI development command uses ``main:app`` from the backend root, so this
module keeps both launch paths valid without changing application behavior.
"""

from app.main import app

__all__ = ["app"]
