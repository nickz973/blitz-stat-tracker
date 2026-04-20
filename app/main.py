from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.api.routes.replays import router as replays_router
from app.api.routes.reports import router as reports_router
from app.api.routes.wargaming import router as wargaming_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        debug=settings.app_debug,
        version="0.1.0",
    )
    app.include_router(health_router)
    app.include_router(replays_router)
    app.include_router(reports_router)
    app.include_router(wargaming_router)
    return app


app = create_app()
