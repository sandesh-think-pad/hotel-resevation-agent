from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import chat, health, hotels, metrics, reservations
from app.config import get_settings
from app.db.base import Base, SessionLocal, engine
from app.db.seed import seed_if_empty
from app.monitoring.logging_config import RequestLoggingMiddleware, configure_logging
from app.rag.ingest import ingest as ingest_rag_documents
from app.security.rate_limiter import RateLimitMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_if_empty(db)
    finally:
        db.close()
    ingest_rag_documents()  # idempotent: no-ops if the Chroma collection is already populated
    yield


configure_logging()
settings = get_settings()

app = FastAPI(title="Hotel Reservation Multi-Agent Platform", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestLoggingMiddleware)

app.include_router(health.router)
app.include_router(chat.router)
app.include_router(hotels.router)
app.include_router(reservations.router)
app.include_router(metrics.router)
