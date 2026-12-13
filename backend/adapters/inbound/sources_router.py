from fastapi import APIRouter, Query

from backend.adapters.inbound.schemas import NewSourceRequest
from backend.application.playlist_service import PlaylistService


def build_sources_router(playlist_service: PlaylistService) -> APIRouter:
    router = APIRouter(prefix="/api/sources", tags=["sources"])

    @router.get("")
    async def list_sources():
        return playlist_service.list_sources()

    @router.post("/{source_id}/select")
    async def select_source(source_id: str, force: bool = Query(default=False)):
        return await playlist_service.select_source(source_id=source_id, force=force)

    @router.post("")
    async def create_source(payload: NewSourceRequest):
        return await playlist_service.create_custom_source(
            name=payload.name, url=payload.url, category=payload.category
        )

    @router.delete("/{source_id}")
    async def remove_source(source_id: str):
        return playlist_service.delete_custom_source(source_id)

    return router
