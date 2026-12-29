from contextlib import asynccontextmanager
import logging

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db, init_db
from app.routers import ai, notes, records
from app.schemas import HealthResponse

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables on startup."""
    init_db()
    logger.info("Database initialized and application started.")
    yield
    logger.info("Application shutting down.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "FastAPI CRUD backend integrated with a local Ollama Llama model "
            "and ready to run as a Linux systemd background service."
        ),
        lifespan=lifespan,
    )

    @app.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check(
        db: Session = Depends(get_db),
        cfg: Settings = Depends(get_settings),
    ) -> HealthResponse:
        """Verify API and database connectivity."""
        db.execute(text("SELECT 1"))
        return HealthResponse(
            status="ok",
            app=cfg.app_name,
            version=cfg.app_version,
            database="connected",
            ollama_base_url=cfg.ollama_base_url,
            default_model=cfg.ollama_model,
        )

    app.include_router(notes.router)
    app.include_router(records.router)
    app.include_router(ai.router)
    return app


app = create_app()
