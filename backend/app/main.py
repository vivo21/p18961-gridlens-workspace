"""FastAPI application factory for GridLens.

Run with:  uvicorn app.main:create_app --factory --app-dir backend --host 127.0.0.1 --port 8000
The factory accepts an explicit database path; without one it reads GRIDLENS_DB or uses
data/gridlens_demo.sqlite3. GRIDLENS_AUTOSEED=1 fills an empty database with deterministic demo data.
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import sessionmaker

from . import db
from .routes_alarms import router as alarms_router
from .routes_sites import router as sites_router


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="GridLens API")
    engine = db.make_engine(db_path or db.default_db_path())
    db.ensure_schema(engine)
    app.state.engine = engine
    app.state.SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

    if os.environ.get("GRIDLENS_AUTOSEED", "0") == "1":
        from .seed import seed_if_empty

        seed_if_empty(engine)

    @app.get("/api/health")
    def health() -> dict:
        return {"status": "ok"}

    app.include_router(sites_router)
    app.include_router(alarms_router)

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if (dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="web")
    return app
