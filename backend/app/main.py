"""Puts the application together. Start it with: uvicorn app.main:app --reload"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.database import create_client
from app.errors import add_error_handlers
from app.routes import health


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Runs at the start, pauses at `yield` while the app works, and cleans up at the end."""
        client = create_client(settings)
        app.state.settings = settings
        app.state.database = client[settings.database_name]
        yield
        await client.close()

    app = FastAPI(
        title="Access Check",
        description="Finds accessibility problems on web pages and explains how to fix them.",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
    add_error_handlers(app)

    api = APIRouter(prefix="/api")
    api.include_router(health.router)
    app.include_router(api)
    return app


app = create_app(get_settings())
