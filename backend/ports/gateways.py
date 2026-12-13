from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from typing import Protocol

from backend.domain.models import Channel, PlaylistSource, SeriesDetails


@dataclass(slots=True)
class ProxiedManifest:
    content: str
    final_url: str
    media_type: str = "application/vnd.apple.mpegurl"


@dataclass(slots=True)
class ProxiedStream:
    status_code: int
    media_type: str
    chunks: AsyncIterator[bytes]
    extra_headers: dict[str, str] = field(default_factory=dict)


class PlaylistFetcherPort(Protocol):
    """Puerto para obtener el texto M3U desde archivo local o URL remota."""

    async def fetch_text(self, source: PlaylistSource) -> str: ...


class XtreamGatewayPort(Protocol):
    """Puerto para consultar servidores Xtream Codes."""

    async def fetch_catalog(
        self, server: str, username: str, password: str, content_type: str
    ) -> list[Channel]: ...

    async def fetch_series_details(
        self, server: str, username: str, password: str, series_id: int
    ) -> SeriesDetails: ...


class StreamProxyPort(Protocol):
    """Puerto para hacer proxy de manifiestos HLS y streams de video."""

    async def fetch_upstream(
        self, url: str, referer: str = "", ua: str = "", range_header: str = ""
    ) -> ProxiedManifest | ProxiedStream: ...


class ChannelValidatorPort(Protocol):
    """Puerto interno para validar en segundo plano qué canales son realmente reproducibles."""

    def is_validating(self) -> bool: ...

    def is_known_alive(self, url: str) -> bool | None: ...

    def mark_dead(self, url: str) -> None: ...

    def cancel_background(self) -> None: ...

    def schedule_validation(
        self, channels: list[Channel], on_alive: Callable[[Channel], None]
    ) -> None: ...

    async def validate_one(self, channel: Channel) -> bool: ...

    async def aclose(self) -> None: ...
