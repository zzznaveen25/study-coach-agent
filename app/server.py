"""FastAPI server entrypoint for local runs and Cloud Run deployment."""

from __future__ import annotations

import os

from google.adk.cli.fast_api import get_fast_api_app

AGENTS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MEMORY_SERVICE_URI = os.getenv("MEMORY_SERVICE_URI")
SESSION_SERVICE_URI = os.getenv("SESSION_SERVICE_URI")

app = get_fast_api_app(
    agents_dir=AGENTS_DIR,
    web=True,
    memory_service_uri=MEMORY_SERVICE_URI,
    session_service_uri=SESSION_SERVICE_URI,
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Liveness probe for Cloud Run and container orchestration."""
    return {"status": "ok", "service": "study-coach-agent"}
