"""
SafeRAG FastAPI Application.

Main entry point for the backend API server.
"""

from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.config import get_settings
from app.logging_config import setup_logging
from app.api.router import api_router
from app.models.responses import HealthResponse


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan: startup and shutdown events."""
    settings = get_settings()

    # Setup logging
    setup_logging(
        log_dir=settings.log_dir,
        log_level=settings.log_level,
        log_rotation=settings.log_rotation,
        log_retention=settings.log_retention,
    )

    # Ensure directories exist
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    settings.chroma_persist_dir.mkdir(parents=True, exist_ok=True)

    logger.info("SafeRAG v{} starting up", settings.app_version)
    logger.info("Upload dir: {}", settings.upload_dir.resolve())
    logger.info("ChromaDB dir: {}", settings.chroma_persist_dir.resolve())
    logger.info("LLM model: {}", settings.llm_model)
    logger.info("Embedding model: {}", settings.embedding_model_name)

    yield

    logger.info("SafeRAG shutting down")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="Secure local Retrieval-Augmented Generation application",
        lifespan=lifespan,
    )

    # CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Security middleware (Phase 3)
    if settings.security_log_enabled:
        from app.security.middleware import SecurityMiddleware
        app.add_middleware(SecurityMiddleware)

    # Include API routes
    app.include_router(api_router)

    # Health check
    @app.get("/health", response_model=HealthResponse, tags=["health"])
    async def health_check() -> HealthResponse:
        """Health check endpoint."""
        return HealthResponse(version=settings.app_version)

    return app


app = create_app()
