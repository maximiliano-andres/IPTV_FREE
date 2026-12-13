from backend.domain.rules import rewrite_m3u8, validate_http_url
from backend.ports.gateways import (
    ChannelValidatorPort,
    ProxiedManifest,
    ProxiedStream,
    StreamProxyPort,
)
from backend.ports.repositories import ChannelStatePort


class ProxyService:
    """Caso de uso de proxy de streams HLS/MP4 y reescritura de manifiestos .m3u8."""

    def __init__(
        self,
        stream_proxy: StreamProxyPort,
        channel_validator: ChannelValidatorPort | None = None,
        channel_state: ChannelStatePort | None = None,
        *,
        allow_private_proxy: bool = False,
    ) -> None:
        self._proxy = stream_proxy
        self._validator = channel_validator
        self._state = channel_state
        self._allow_private_proxy = allow_private_proxy

    async def proxy(
        self, url: str, referer: str = "", ua: str = "", range_header: str = ""
    ) -> ProxiedManifest | ProxiedStream:
        validate_http_url(url, allow_private=self._allow_private_proxy)
        result = await self._proxy.fetch_upstream(
            url=url, referer=referer, ua=ua, range_header=range_header
        )
        if isinstance(result, ProxiedManifest):
            rewritten = rewrite_m3u8(
                result.content, base_url=result.final_url, referer=referer, ua=ua
            )
            return ProxiedManifest(
                content=rewritten,
                final_url=result.final_url,
                media_type=result.media_type,
            )
        return result
