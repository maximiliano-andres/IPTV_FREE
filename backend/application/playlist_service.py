from backend.domain.exceptions import (
    DomainError,
    EmptyPlaylistError,
    NotFoundError,
    ValidationError,
)
from backend.domain.models import Channel, PlaylistSource
from backend.domain.rules import (
    DEMO_PLAYLIST,
    is_hd_channel,
    parse_m3u,
    validate_http_url,
)
from backend.ports.gateways import PlaylistFetcherPort
from backend.ports.repositories import ChannelStatePort, SourceRepositoryPort


class PlaylistService:
    """Casos de uso de gestión de fuentes IPTV, listas M3U y búsqueda de canales."""

    def __init__(
        self,
        source_repo: SourceRepositoryPort,
        channel_state: ChannelStatePort,
        playlist_fetcher: PlaylistFetcherPort,
    ) -> None:
        self._sources = source_repo
        self._state = channel_state
        self._fetcher = playlist_fetcher

    async def _load_source_channels(
        self, source: PlaylistSource, force: bool = False
    ) -> list[Channel]:
        if not force:
            cached = self._state.get_cached(source.id)
            if cached is not None:
                return cached

        raw_text = await self._fetcher.fetch_text(source)
        channels = parse_m3u(raw_text)
        if not channels:
            raise EmptyPlaylistError("La fuente no contiene canales M3U válidos.")

        self._state.set_cached(source.id, channels)
        return channels

    async def auto_connect(self) -> None:
        """Conecta automáticamente a la fuente activa guardada al iniciar el backend."""
        active_id, sources = self._sources.list_all()
        src = self._sources.get_by_id(active_id) if active_id else None
        if not src and sources:
            src = sources[0]

        if not src:
            self._state.set_current_channels(parse_m3u(DEMO_PLAYLIST), "")
            return

        try:
            channels = await self._load_source_channels(src)
            self._state.set_current_channels(channels, src.id)
        except (DomainError, OSError):
            self._state.set_current_channels(parse_m3u(DEMO_PLAYLIST), "")

    def list_sources(self) -> dict:
        cfg_active_id, sources = self._sources.list_all()
        active_id = self._state.get_active_source_id() or cfg_active_id
        return {
            "active_source_id": active_id,
            "sources": [s.to_dict() for s in sources],
        }

    async def select_source(self, source_id: str, force: bool = False) -> dict:
        src = self._sources.get_by_id(source_id)
        if not src:
            raise NotFoundError("Fuente no encontrada.")

        channels = await self._load_source_channels(src, force=force)
        self._state.set_current_channels(channels, src.id)
        self._sources.set_active(src.id)
        return {
            "total": len(channels),
            "source": src.to_dict(),
            "message": f"Conectado a: {src.name}",
        }

    async def create_custom_source(
        self, name: str, url: str, category: str = "Mis Listas"
    ) -> dict:
        if not name.strip():
            raise ValidationError("El nombre de la fuente no puede estar vacío.")
        validate_http_url(url)

        probe_source = PlaylistSource(id="_probe", name=name, kind="url", url=url)
        raw_text = await self._fetcher.fetch_text(probe_source)
        channels = parse_m3u(raw_text)
        if not channels:
            raise EmptyPlaylistError("La URL no contiene canales M3U válidos.")

        new_src = self._sources.add_custom(name=name, url=url, category=category)
        self._state.set_cached(new_src.id, channels)
        self._state.set_current_channels(channels, new_src.id)
        return {
            "total": len(channels),
            "source": new_src.to_dict(),
            "message": f"Fuente guardada y conectada: {new_src.name}",
        }

    def delete_custom_source(self, source_id: str) -> dict:
        src = self._sources.get_by_id(source_id)
        if not src:
            raise NotFoundError("Fuente no encontrada.")
        if not src.custom:
            raise ValidationError("Solo se pueden eliminar fuentes personalizadas.")

        self._sources.delete(source_id)
        self._state.invalidate_cache(source_id)
        return {"message": "Fuente eliminada"}

    def load_demo(self) -> dict:
        channels = parse_m3u(DEMO_PLAYLIST)
        self._state.set_current_channels(channels, "")
        return {"total": len(channels), "message": "Lista demo cargada"}

    async def load_from_url(self, url: str) -> dict:
        validate_http_url(url)
        ad_hoc = PlaylistSource(id="_ad_hoc", name="URL temporal", kind="url", url=url)
        raw_text = await self._fetcher.fetch_text(ad_hoc)
        channels = parse_m3u(raw_text)
        if not channels:
            raise EmptyPlaylistError(
                "No se encontraron canales válidos en la lista M3U."
            )

        self._state.set_current_channels(channels, "")
        return {"total": len(channels), "message": "Lista M3U cargada correctamente"}

    def load_from_text(self, text: str, filename: str = "archivo.m3u") -> dict:
        channels = parse_m3u(text)
        if not channels:
            raise EmptyPlaylistError("El archivo no contiene canales M3U válidos.")

        self._state.set_current_channels(channels, "")
        return {"total": len(channels), "message": f"Archivo '{filename}' cargado"}

    def list_channels(
        self, q: str = "", group: str = "", hd_only: bool = False, limit: int = 250
    ) -> dict:
        channels = self._state.get_current_channels()
        groups = self._state.get_current_groups()

        filtered = channels
        if hd_only:
            filtered = [c for c in filtered if is_hd_channel(c)]
        if group:
            filtered = [c for c in filtered if c.group == group]
        if q:
            needle = q.lower()
            filtered = [
                c
                for c in filtered
                if needle in c.name.lower() or needle in c.group.lower()
            ]

        return {
            "total": len(filtered),
            "groups": groups,
            "items": [c.to_dict() for c in filtered[:limit]],
            "active_source_id": self._state.get_active_source_id(),
        }
