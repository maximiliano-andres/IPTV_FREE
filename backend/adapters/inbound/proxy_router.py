from fastapi import APIRouter, Query, Request
from fastapi.responses import Response, StreamingResponse

from backend.application.proxy_service import ProxyService
from backend.ports.gateways import ProxiedManifest


def build_proxy_router(proxy_service: ProxyService) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["proxy"])

    @router.get("/proxy")
    async def proxy_stream(
        request: Request,
        url: str = Query(..., description="URL del stream a reenviar"),
        referer: str = Query(
            default="", description="Cabecera Referer opcional (#EXTVLCOPT)"
        ),
        ua: str = Query(
            default="", description="Cabecera User-Agent opcional (#EXTVLCOPT)"
        ),
    ):
        range_header = request.headers.get("range", "")
        result = await proxy_service.proxy(
            url=url, referer=referer, ua=ua, range_header=range_header
        )
        if isinstance(result, ProxiedManifest):
            return Response(
                content=result.content,
                media_type=result.media_type,
                headers={
                    "Cache-Control": "no-cache",
                    "Access-Control-Allow-Origin": "*",
                },
            )

        headers = {"Access-Control-Allow-Origin": "*", **result.extra_headers}
        return StreamingResponse(
            result.chunks,
            status_code=result.status_code,
            media_type=result.media_type,
            headers=headers,
        )

    return router
