"""Stateless FastAPI application entrypoint (optional API layer; cloud jobs run via GitHub Actions)."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.collectors.sources import DEFAULT_SOURCES
from app.config import PROJECT_ROOT, RuntimeConfig, Settings
from app.db.repository import AccountingRepository, create_store
from app.jobs.runner import CloudJobRunner


def create_app(*, sqlite_path: str | Path | None = None) -> FastAPI:
    settings = Settings()
    if sqlite_path is not None:
        settings.storage_backend = "sqlite"
        settings.local_sqlite_path = str(sqlite_path)

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    store = create_store(settings)
    repo = AccountingRepository(store)
    repo.ensure_seeded(DEFAULT_SOURCES)

    config = RuntimeConfig(settings)
    try:
        config.load_from_db(repo.get_settings())
    except Exception:
        pass

    runner = CloudJobRunner(repo, config)

    app = FastAPI(
        title="Accounting Industry Intelligence API",
        description="Cloud-first AI Research, Competitor, Regulatory & Business Opportunity API",
        version="1.0.0",
    )
    app.state.config = config
    app.state.repo = repo
    app.state.runner = runner

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)

    dist_dir = PROJECT_ROOT / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        async def spa_fallback(full_path: str):
            target = dist_dir / full_path
            if full_path and target.exists() and target.is_file():
                return FileResponse(str(target))
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
