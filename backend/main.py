from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.api.routes import router as api_router
from backend.config import BASE_DIR, load_settings
from backend.scheduler import RadarEngine
from backend.storage.db import RadarDatabase

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def create_app(db_path: str | Path | None = None, start_scheduler: bool = True) -> FastAPI:
    settings = load_settings()
    resolved_db = Path(db_path) if db_path else settings.resolved_db_path
    db = RadarDatabase(resolved_db)
    engine = RadarEngine(db=db, settings=settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if start_scheduler:
            engine.start()
        try:
            yield
        finally:
            if start_scheduler:
                await engine.stop()

    app = FastAPI(
        title="CS & AI Open-Source Radar",
        description="Real-time multi-platform hotspot radar for Computer Science and AI.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.engine = engine

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)

    dist_dir = BASE_DIR / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()


if __name__ == "__main__":
    cfg = load_settings()
    uvicorn.run("backend.main:app", host="127.0.0.1", port=cfg.port, reload=False)
