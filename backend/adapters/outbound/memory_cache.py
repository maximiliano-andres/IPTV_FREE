from bisect import insort

from backend.domain.models import Channel
from backend.domain.rules import DEMO_PLAYLIST, parse_m3u


def _alpha_key(channel: Channel) -> tuple[str, str]:
    return (channel.name.casefold(), channel.url)


class InMemoryChannelState:
    """Adaptador de salida: mantiene canales activos ordenados alfabéticamente y caché en memoria."""

    def __init__(self) -> None:
        initial = sorted(parse_m3u(DEMO_PLAYLIST), key=_alpha_key)
        self._current_channels: list[Channel] = initial
        self._current_groups: list[str] = sorted(
            {c.group or "Sin categoría" for c in initial}
        )
        self._active_source_id: str = ""
        self._cache: dict[str, list[Channel]] = {}

    def get_current_channels(self) -> list[Channel]:
        return self._current_channels

    def get_current_groups(self) -> list[str]:
        return self._current_groups

    def set_current_channels(
        self, channels: list[Channel], active_source_id: str = ""
    ) -> None:
        self._current_channels = sorted(channels, key=_alpha_key)
        self._current_groups = sorted(
            {c.group or "Sin categoría" for c in self._current_channels}
        )
        self._active_source_id = active_source_id

    def append_current_channel(self, channel: Channel) -> None:
        insort(self._current_channels, channel, key=_alpha_key)
        grp = channel.group or "Sin categoría"
        if grp not in self._current_groups:
            self._current_groups = sorted([*self._current_groups, grp])

    def remove_channel_by_url(self, url: str) -> None:
        before = len(self._current_channels)
        self._current_channels = [c for c in self._current_channels if c.url != url]
        if len(self._current_channels) != before:
            self._current_groups = sorted(
                {c.group or "Sin categoría" for c in self._current_channels}
            )

    def get_active_source_id(self) -> str:
        return self._active_source_id

    def get_cached(self, source_id: str) -> list[Channel] | None:
        return self._cache.get(source_id)

    def set_cached(self, source_id: str, channels: list[Channel]) -> None:
        self._cache[source_id] = sorted(channels, key=_alpha_key)

    def invalidate_cache(self, source_id: str) -> None:
        self._cache.pop(source_id, None)
