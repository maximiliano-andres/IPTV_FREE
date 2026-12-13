from typing import Annotated

from fastapi import APIRouter, File, Query, UploadFile

from backend.adapters.inbound.schemas import PlaylistUrlRequest
from backend.application.playlist_service import PlaylistService
from backend.domain.exceptions import ValidationError


def build_playlists_router(
    playlist_service: PlaylistService, max_upload_bytes: int = 15 * 1024 * 1024
) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["playlists"])

    @router.post("/playlist/demo")
    async def load_demo_playlist():
        return playlist_service.load_demo()

    @router.post("/playlist/url")
    async def load_playlist_from_url(payload: PlaylistUrlRequest):
        return await playlist_service.load_from_url(payload.url)

    @router.post("/playlist/upload")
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

    @router.get("/channels")
    async def list_channels(
        q: str = Query(default="", description="Texto de búsqueda"),
        group: str = Query(default="", description="Filtrar por categoría"),
        hd_only: bool = Query(default=False, description="Solo canales HD/24-7"),
        limit: int = Query(default=250, ge=1, le=2000),
    ):
        return playlist_service.list_channels(
            q=q, group=group, hd_only=hd_only, limit=limit
        )

    return router
