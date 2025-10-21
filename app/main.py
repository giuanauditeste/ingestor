from fastapi import FastAPI
from contextlib import asynccontextmanager
from app.core.config import settings
from app.routers import estimation, internal, trigger, health, generation
from app.utils.logger import setup_logger

logger = setup_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Preprocessing Service Starting Up...")
    yield
    logger.info("Preprocessing Service Shutting Down...")

def create_app() -> FastAPI:
    """Creates and configures the FastAPI application."""
    app = FastAPI(
        title="Preprocessing Service",
        description="Handles text chunking, artifact generation, and orchestration.",
        version="1.0.0",
        lifespan=lifespan
    )

    app.include_router(
        estimation.router,
        prefix="/api/v1",
        tags=["Estimation & Processing"]
    )
    
    app.include_router(
        internal.router,
        prefix="/internal",
        tags=["Internal"]
    )
    
    app.include_router(
        trigger.router,
        prefix="/api/v1",
        tags=["Trigger & Orchestration"]
    )
    
    app.include_router(
        health.router,
        prefix="/api/v1",
        tags=["Health & Monitoring"]
    )

    app.include_router(
        generation.router,
        prefix="/api/v1",
        tags=["Artifact Generation"]
    )

    @app.get("/health", tags=["Health"])
    async def health_check():
        return {"status": "ok"}

    logger.info("FastAPI application created successfully.")
    return app

# Create the FastAPI application instance
app = create_app()

# Instance for Uvicorn/Gunicorn if running directly (optional)
application = app