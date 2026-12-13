from fastapi import APIRouter

from backend.adapters.inbound.schemas import XtreamCatalogRequest, XtreamSeriesRequest
from backend.application.xtream_service import XtreamService


def build_xtream_router(xtream_service: XtreamService) -> APIRouter:
    router = APIRouter(prefix="/api/xtream", tags=["xtream"])

    @router.post("/catalog")
    async def xtream_catalog(payload: XtreamCatalogRequest):
        return await xtream_service.load_catalog(
            server=payload.server,
            username=payload.username,
            password=payload.password,
            content_type=payload.content_type,
        )

    @router.post("/series/{series_id}")
    async def xtream_series_info(series_id: int, payload: XtreamSeriesRequest):
        return await xtream_service.get_series_details(
            server=payload.server,
            username=payload.username,
            password=payload.password,
            series_id=series_id,
        )

    return router
