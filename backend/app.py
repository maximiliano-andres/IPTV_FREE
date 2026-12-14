import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import orjson
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.adapters.inbound.playlists_router import build_playlists_router
from backend.adapters.inbound.proxy_router import build_proxy_router
from backend.adapters.inbound.security_middleware import (
    OptionalApiTokenMiddleware,
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    security_logger,
)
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
from backend.config import Settings
from backend.domain.exceptions import (
    EmptyPlaylistError,
    NotFoundError,
    UpstreamError,
    ValidationError,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"
SOURCES_FILE = PROJECT_ROOT / "playlists" / "sources.json"


class OrjsonResponse(Response):
    """Respuesta JSON directa con orjson (Rust), sin warnings de deprecación."""

    media_type = "application/json"

    def render(self, content: Any) -> bytes:
        return orjson.dumps(content)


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


class ImmutableAssetsMiddleware:
    """Agrega Cache-Control inmutable a assets con hash de Vite (/assets/*) para recargas 0ms."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope.get("path", "").startswith("/assets/"):
            await self._app(scope, receive, send)
            return

        async def _send_with_cache(message: Message) -> None:
            if message["type"] == "http.response.start" and message.get("status") == 200:
                headers = list(message.get("headers", []))
                headers.append((b"cache-control", b"public, max-age=31536000, immutable"))
                message["headers"] = headers
            await send(message)

        await self._app(scope, receive, _send_with_cache)


logger = logging.getLogger("iptv")


def create_app(
    sources_file: Path = SOURCES_FILE,
    base_dir: Path = PROJECT_ROOT,
    frontend_dir: Path = FRONTEND_DIST_DIR,
    settings: Settings | None = None,
) -> FastAPI:
    """Composition Root: conecta adaptadores concretos con los casos de uso."""
    cfg = settings or Settings.from_env()
    source_repo = JsonSourceRepository(sources_file=sources_file)
    channel_state = InMemoryChannelState()
    playlist_fetcher = HttpPlaylistFetcher(base_dir=base_dir)
    xtream_gateway = HttpxXtreamGateway()
    stream_proxy = HttpxStreamProxy(
        allow_private=cfg.allow_private_proxy,
        verify_tls=cfg.verify_tls,
    )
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
        allow_private_proxy=cfg.allow_private_proxy,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await playlist_service.auto_connect()
        logger.info(
            "IPTV Studio iniciado: fuente=%s canales=%d",
            channel_state.get_active_source_id() or "demo",
            len(channel_state.get_current_channels()),
        )
        try:
            yield
        finally:
            await channel_validator.aclose()
            await stream_proxy.aclose()

    application = FastAPI(
        title="IPTV Player Personal (Hexagonal)",
        version="1.2.0",
        default_response_class=OrjsonResponse,
        lifespan=lifespan,
    )

    # CORS restringido por defecto a orígenes locales (configurable vía IPTV_CORS_ORIGINS)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.add_middleware(SelectiveGZipMiddleware, minimum_size=1024)
    application.add_middleware(ImmutableAssetsMiddleware)
    if cfg.rate_limit_per_min > 0:
        application.add_middleware(
            RateLimitMiddleware, max_requests_per_min=cfg.rate_limit_per_min
        )
    if cfg.api_token:
        application.add_middleware(OptionalApiTokenMiddleware, api_token=cfg.api_token)
    application.add_middleware(SecurityHeadersMiddleware)

    @application.get("/api/health", tags=["system"])
    async def health():
        return {
            "status": "ok",
            "active_source_id": channel_state.get_active_source_id(),
            "channels_loaded": len(channel_state.get_current_channels()),
            "validating": channel_validator.is_validating(),
        }

    # Mapeo centralizado de excepciones de dominio -> respuestas HTTP (orjson en Rust)
    @application.exception_handler(ValidationError)
    async def _handle_validation(req: Request, exc: ValidationError):
        msg = str(exc)
        if "bloqueado" in msg.lower() or "privadas" in msg.lower():
            client_ip = req.client.host if req.client else "unknown"
            security_logger.warning(
                "security.ssrf_blocked ip=%s path=%s reason=%s",
                client_ip,
                req.url.path,
                msg,
            )
        return OrjsonResponse(status_code=400, content={"detail": msg})

    @application.exception_handler(NotFoundError)
    async def _handle_not_found(_req: Request, exc: NotFoundError):
        return OrjsonResponse(status_code=404, content={"detail": str(exc)})

    @application.exception_handler(EmptyPlaylistError)
    async def _handle_empty(_req: Request, exc: EmptyPlaylistError):
        return OrjsonResponse(status_code=422, content={"detail": str(exc)})

    @application.exception_handler(UpstreamError)
    async def _handle_upstream(_req: Request, exc: UpstreamError):
        return OrjsonResponse(status_code=502, content={"detail": str(exc)})

    # Routers de la API (Inbound Adapters)
    application.include_router(build_sources_router(playlist_service))
    application.include_router(
        build_playlists_router(playlist_service, max_upload_bytes=cfg.max_upload_bytes)
    )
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
