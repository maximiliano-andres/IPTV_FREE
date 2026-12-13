from backend.ports.gateways import XtreamGatewayPort
from backend.ports.repositories import ChannelStatePort


class XtreamService:
    """Casos de uso para catálogos y series de servidores Xtream Codes."""

    def __init__(
        self,
        xtream_gateway: XtreamGatewayPort,
        channel_state: ChannelStatePort,
    ) -> None:
        self._gateway = xtream_gateway
        self._state = channel_state

    async def load_catalog(
        self, server: str, username: str, password: str, content_type: str = "live"
    ) -> dict:
        channels = await self._gateway.fetch_catalog(
            server, username, password, content_type
        )
        self._state.set_current_channels(channels, "")
        sorted_channels = self._state.get_current_channels()
        return {
            "total": len(sorted_channels),
            "groups": self._state.get_current_groups(),
            "items": [c.to_dict() for c in sorted_channels[:250]],
        }

    async def get_series_details(
        self, server: str, username: str, password: str, series_id: int
    ) -> dict:
        details = await self._gateway.fetch_series_details(
            server, username, password, series_id
        )
        return details.to_dict()
