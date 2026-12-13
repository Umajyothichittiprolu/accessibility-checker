"""Puts the application together. Start it with: uvicorn app.main:app --reload"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.database import create_client
from app.errors import add_error_handlers
from app.routes import health, reference, scans
from app.throttle import Throttle
from app.worker import ScanWorker


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        """Runs at the start, pauses at `yield` while the app works, and cleans up at the end."""
        client = create_client(settings)
        app.state.settings = settings
        app.state.database = client[settings.database_name]
        app.state.throttle = Throttle(settings.scans_per_minute)
        app.state.queue_lock = asyncio.Lock()
        app.state.worker = ScanWorker(app.state.database, settings)
        app.state.worker.start()
        yield
        await app.state.worker.stop()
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
    for router in (scans.router, reference.router, health.router):
        api.include_router(router)
    app.include_router(api)
    return app


app = create_app(get_settings())
