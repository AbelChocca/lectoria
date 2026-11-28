from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from lectoria.api.errors import register_error_handlers
from lectoria.api.v1 import router as v1_router
from lectoria.infrastructure.config import Settings, get_settings
from lectoria.infrastructure.database import build_engine


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
        app.state.db_engine = build_engine(settings.database_url)
        try:
            yield
        finally:
            app.state.db_engine.dispose()

    app = FastAPI(title="Pasito API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    register_error_handlers(app)
    app.include_router(v1_router)
    return app


app = create_app()
