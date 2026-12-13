from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from backend.adapters.inbound.playlists_router import build_playlists_router
from backend.adapters.inbound.proxy_router import build_proxy_router
from backend.adapters.inbound.sources_router import build_sources_router
from backend.adapters.inbound.xtream_router import build_xtream_router
from backend.adapters.outbound.http_playlist_fetcher import HttpPlaylistFetcher
from backend.adapters.outbound.httpx_channel_validator import HttpxChannelValidator
from backend.adapters.outbound.httpx_stream_proxy import HttpxStreamProxy
from backend.adapters.outbound.httpx_xtream_gateway import HttpxXtreamGateway
from backend.adapters.outbound.json_source_repo import JsonSourceRepository
from backend.adapters.outbound.memory_cache import InMemoryChannelState
from backend.application.playlist_service import PlaylistService
from backend.application.proxy_service import ProxyService
from backend.application.xtream_service import XtreamService
from backend.domain.exceptions import (
    EmptyPlaylistError,
    NotFoundError,
    UpstreamError,
    ValidationError,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
SOURCES_FILE = PROJECT_ROOT / "playlists" / "sources.json"


class SelectiveGZipMiddleware:
    """Comprime respuestas JSON/HTML/JS/CSS con GZip sin tocar streams binarios en /api/proxy."""

    def __init__(self, app: ASGIApp, minimum_size: int = 1024) -> None:
        self._app = app
        self._gzip = GZipMiddleware(app, minimum_size=minimum_size)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope.get("path", "").startswith("/api/proxy"):
            await self._app(scope, receive, send)
            return
        await self._gzip(scope, receive, send)


def create_app(
    sources_file: Path = SOURCES_FILE,
    base_dir: Path = PROJECT_ROOT,
    frontend_dir: Path = FRONTEND_DIST_DIR,
) -> FastAPI:
    """Composition Root: conecta adaptadores concretos con los casos de uso."""
    source_repo = JsonSourceRepository(sources_file=sources_file)
    channel_state = InMemoryChannelState()
    playlist_fetcher = HttpPlaylistFetcher(base_dir=base_dir)
    xtream_gateway = HttpxXtreamGateway()
    stream_proxy = HttpxStreamProxy()
    channel_validator = HttpxChannelValidator()

    playlist_service = PlaylistService(
        source_repo=source_repo,
        channel_state=channel_state,
        playlist_fetcher=playlist_fetcher,
        channel_validator=channel_validator,
    )
    xtream_service = XtreamService(
        xtream_gateway=xtream_gateway,
        channel_state=channel_state,
    )
    proxy_service = ProxyService(
        stream_proxy=stream_proxy,
        channel_validator=channel_validator,
        channel_state=channel_state,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await playlist_service.auto_connect()
        try:
            yield
        finally:
            await channel_validator.aclose()
            await stream_proxy.aclose()

    application = FastAPI(
        title="IPTV Player Personal (Hexagonal)",
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS habilitado para permitir servir el frontend de forma independiente si se desea
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(SelectiveGZipMiddleware, minimum_size=1024)

    # Mapeo centralizado de excepciones de dominio -> respuestas HTTP
    @application.exception_handler(ValidationError)
    async def _handle_validation(_req: Request, exc: ValidationError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @application.exception_handler(NotFoundError)
    async def _handle_not_found(_req: Request, exc: NotFoundError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(EmptyPlaylistError)
    async def _handle_empty(_req: Request, exc: EmptyPlaylistError):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(UpstreamError)
    async def _handle_upstream(_req: Request, exc: UpstreamError):
        return JSONResponse(status_code=502, content={"detail": str(exc)})

    # Routers de la API (Inbound Adapters)
    application.include_router(build_sources_router(playlist_service))
    application.include_router(build_playlists_router(playlist_service))
    application.include_router(build_xtream_router(xtream_service))
    application.include_router(build_proxy_router(proxy_service))

    # Servir el build de React (frontend/dist) si está compilado
    assets_dir = frontend_dir / "assets"
    if frontend_dir.exists() and (frontend_dir / "index.html").exists():
        if assets_dir.exists():
            application.mount(
                "/assets", StaticFiles(directory=assets_dir), name="frontend-assets"
            )

        @application.get("/")
        async def serve_frontend():
            return FileResponse(frontend_dir / "index.html")

    return application


app = create_app()
