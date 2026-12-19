"""FastAPI application factory, lifespan wiring, and static file mounts."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, func, select

from app.config import Settings
from app.database import create_db_engine, init_db
from app.engine import create_detector
from app.models import Report
from app.routers import inspections, reports, settings as settings_router
from app.schemas import HealthResponse
from app.seed import seed_sample_data


def create_app(app_settings: Settings | None = None) -> FastAPI:
    """Create and configure a JalanSiaga FastAPI application instance."""
    cfg = app_settings or Settings()

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        cfg.uploads_dir.mkdir(parents=True, exist_ok=True)
        for sub in ("reports", "inspections", "samples"):
            (cfg.uploads_dir / sub).mkdir(parents=True, exist_ok=True)

        engine = create_db_engine(cfg.database_url)
        init_db(engine)

        detector, engine_status = create_detector(cfg)
        app_instance.state.settings = cfg
        app_instance.state.engine = engine
        app_instance.state.detector = detector
        app_instance.state.engine_status = engine_status

        if cfg.auto_seed:
            with Session(engine) as session:
                seed_sample_data(session, cfg.uploads_dir)

        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="JalanSiaga API",
        description="Deteksi kerusakan jalan berbasis AI dan prioritisasi pemeliharaan preventif.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(reports.router)
    app.include_router(inspections.router)
    app.include_router(settings_router.router)

    @app.get("/api/health", response_model=HealthResponse, tags=["health"])
    def health_check() -> HealthResponse:
        engine_status = app.state.engine_status
        database_ok = False
        report_count = 0
        try:
            with Session(app.state.engine) as session:
                count = session.exec(select(func.count()).select_from(Report)).one()
                report_count = int(count)
                database_ok = True
        except Exception:
            database_ok = False

        return HealthResponse(
            status="ok" if database_ok else "degraded",
            configured_mode=engine_status.configured_mode,
            active_engine=engine_status.active_engine,
            model_path=engine_status.model_path,
            model_exists=engine_status.model_exists,
            fallback_reason=engine_status.fallback_reason,
            database_ok=database_ok,
            report_count=report_count,
        )

    cfg.uploads_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(cfg.uploads_dir)), name="uploads")

    dist_dir = Path(cfg.frontend_dist_dir)
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if (
                full_path in {"api", "uploads"}
                or full_path.startswith("api/")
                or full_path.startswith("uploads/")
            ):
                raise HTTPException(status_code=404, detail="Not found")
            candidate = (dist_dir / full_path).resolve()
            if full_path and candidate.is_file() and candidate.is_relative_to(dist_dir.resolve()):
                return FileResponse(candidate)
            index_file = dist_dir / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)
            raise HTTPException(status_code=404, detail="Frontend build not found")

    return app


app = create_app()
