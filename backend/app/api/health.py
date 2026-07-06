import os

import httpx
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.base import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()

    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    chroma_ok = os.path.isdir(settings.chroma_persist_dir)

    ollama_ok = False
    try:
        resp = httpx.get(f"{settings.ollama_base_url}/api/tags", timeout=2.0)
        ollama_ok = resp.status_code == 200
    except httpx.HTTPError:
        ollama_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "db": db_ok,
        "chroma": chroma_ok,
        "providers": {
            "anthropic": bool(settings.anthropic_api_key),
            "ollama": ollama_ok,
        },
    }
