from typing import Annotated

from fastapi import APIRouter, File, Query, Request, UploadFile
from fastapi.responses import Response

from backend.adapters.inbound.schemas import PlaylistUrlRequest
from backend.application.playlist_service import PlaylistService
from backend.domain.exceptions import ValidationError


def build_playlists_router(
    playlist_service: PlaylistService, max_upload_bytes: int = 15 * 1024 * 1024
) -> APIRouter:
    router = APIRouter(tags=["playlists"])

    @router.post("/api/playlist/demo")
    async def load_demo_playlist():
        return playlist_service.load_demo()

    @router.post("/api/playlist/url")
    async def load_playlist_from_url(payload: PlaylistUrlRequest):
        return await playlist_service.load_from_url(payload.url)

    @router.post("/api/playlist/upload")
    async def load_playlist_from_file(file: Annotated[UploadFile, File(...)]):
        raw = await file.read(max_upload_bytes + 1)
        if len(raw) > max_upload_bytes:
            max_mb = max_upload_bytes // (1024 * 1024)
            raise ValidationError(
                f"El archivo excede el tamaño máximo permitido ({max_mb} MB)."
            )
        text = raw.decode("utf-8", errors="ignore")
        return playlist_service.load_from_text(
            text=text, filename=file.filename or "archivo.m3u"
        )

    @router.get("/api/channels")
    async def list_channels(
        q: str = Query(default="", description="Texto de búsqueda"),
        group: str = Query(default="", description="Filtrar por categoría"),
        hd_only: bool = Query(default=False, description="Solo canales HD/24-7"),
        lang: str = Query(default="", description="Filtrar por código de idioma (ej. es, en)"),
        limit: int = Query(default=250, ge=1, le=2000),
    ):
        return playlist_service.list_channels(
            q=q, group=group, hd_only=hd_only, lang=lang, limit=limit
        )

    @router.get("/playlist.m3u")
    async def export_active_m3u(
        request: Request,
        q: str = Query(default=""),
        group: str = Query(default=""),
        hd_only: bool = Query(default=False),
        lang: str = Query(default=""),
        proxied: bool = Query(default=False, description="Enrutar streams a través de /api/proxy"),
    ):
        proxy_base = str(request.base_url).rstrip("/") if proxied else ""
        content = await playlist_service.export_m3u_playlist(
            q=q, group=group, hd_only=hd_only, lang=lang, proxy_base_url=proxy_base
        )
        return Response(
            content=content,
            media_type="audio/x-mpegurl",
            headers={
                "Content-Disposition": 'inline; filename="iptv-studio.m3u"',
                "Cache-Control": "no-cache",
            },
        )

    @router.get("/playlist/{source_id}.m3u")
    async def export_source_m3u(
        source_id: str,
        request: Request,
        q: str = Query(default=""),
        group: str = Query(default=""),
        hd_only: bool = Query(default=False),
        lang: str = Query(default=""),
        proxied: bool = Query(default=False, description="Enrutar streams a través de /api/proxy"),
    ):
        proxy_base = str(request.base_url).rstrip("/") if proxied else ""
        content = await playlist_service.export_m3u_playlist(
            source_id=source_id,
            q=q,
            group=group,
            hd_only=hd_only,
            lang=lang,
            proxy_base_url=proxy_base,
        )
        return Response(
            content=content,
            media_type="audio/x-mpegurl",
            headers={
                "Content-Disposition": f'inline; filename="{source_id}.m3u"',
                "Cache-Control": "no-cache",
            },
        )

    return router
