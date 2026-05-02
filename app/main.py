"""
DocAgent — AI-Native Document Intelligence Backend

FastAPI application entry point. Configures:
- CORS for cross-origin requests
- Structured logging via structlog
- Database initialization on startup
- Router registration
- Custom OpenAPI metadata for agent discoverability
"""

import logging
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routers import health, ingest, agent


# ── Structured Logging ──
structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.StackInfoRenderer(),
        structlog.dev.set_exc_info,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(
        logging.getLevelName(settings.log_level)
    ),
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()


# ── Lifespan ──
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    logger.info(
        "Starting DocAgent",
        version=settings.app_version,
        embedding_provider=settings.embedding_provider,
    )

    # Initialize database and create tables
    init_db()
    logger.info("Database initialized")

    yield

    logger.info("DocAgent shutting down")


# ── Application ──
app = FastAPI(
    title="DocAgent",
    description=(
        "AI-Native Document Intelligence Backend. "
        "Ingest financial documents, enrich with metadata, and expose "
        "agent-optimized APIs for LLM reasoning systems. "
        "\n\n"
        "**For LLM Agents:** Start by calling `GET /agent/tools` to discover "
        "available capabilities in OpenAI function-calling format."
    ),
    version=settings.app_version,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Register Routers ──
app.include_router(health.router)
app.include_router(ingest.router)
app.include_router(agent.router)


@app.get("/", tags=["root"])
def root():
    """Root endpoint — API info and navigation for agents."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "AI-Native Document Intelligence Backend",
        "for_agents": {
            "start_here": "/agent/tools",
            "discover_schema": "/agent/schema",
            "search_documents": "/agent/search",
            "api_docs": "/docs",
        },
        "for_humans": {
            "interactive_docs": "/docs",
            "health": "/health",
            "upload_document": "/ingest/upload",
        },
    }
