"""FastAPI application factory for the podcast column settings service."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import models  # noqa: F401 - registers tables on the metadata
from .config import Settings, get_settings
from .db import make_engine, make_session_factory
from .routers import admin_columns, public_feed


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)

    app = FastAPI(
        title="Podcast Column Settings",
        version="1.0.0",
        description="Channel metadata for podcast columns (S6-POD-032).",
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = session_factory

    app.include_router(admin_columns.router)
    app.include_router(public_feed.router)

    media_root = Path(settings.media_root)
    media_root.mkdir(parents=True, exist_ok=True)
    app.mount(settings.media_url_prefix, StaticFiles(directory=str(media_root)), name="media")

    @app.get("/healthz", tags=["ops"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
