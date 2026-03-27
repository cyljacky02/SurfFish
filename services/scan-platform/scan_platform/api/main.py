from __future__ import annotations

import os
import secrets

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.cors import CORSMiddleware

from ..bootstrap import PlatformContainer, build_default_container
from .routes import router


API_KEY_HEADER = "X-API-Key"
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("SCAN_PLATFORM_ALLOWED_ORIGINS", "*").split(",")
    if origin.strip()
]
EXEMPT_PATHS = {
    "/health",
}


def resolve_api_key() -> str:
    api_key = os.getenv("SCAN_PLATFORM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("SCAN_PLATFORM_API_KEY must be set before starting the API.")
    return api_key


class ApiKeyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, *, api_key: str):
        super().__init__(app)
        self.api_key = api_key

    async def dispatch(self, request, call_next):
        if request.method == "OPTIONS" or request.url.path in EXEMPT_PATHS:
            return await call_next(request)
        provided_key = request.headers.get(API_KEY_HEADER, "")
        if not secrets.compare_digest(provided_key, self.api_key):
            return JSONResponse(
                status_code=401,
                content={"detail": "invalid api key"},
            )
        return await call_next(request)


def create_app(*, container: PlatformContainer | None = None, api_key: str | None = None) -> FastAPI:
    app = FastAPI(title="Hybrid Scan Platform API", version="0.1.0")
    app.state.container = container or build_default_container()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS or ["*"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS", "PUT", "PATCH", "DELETE"],
        allow_headers=["*", API_KEY_HEADER],
    )
    app.add_middleware(ApiKeyMiddleware, api_key=api_key or resolve_api_key())
    app.include_router(router)
    return app


app = create_app()
