from backend.domain.exceptions import (
    DomainError,
    EmptyPlaylistError,
    NotFoundError,
    ValidationError,
)
from backend.domain.models import Channel, PlaylistSource
from backend.domain.rules import (
    DEMO_PLAYLIST,
    export_m3u,
    is_hd_channel,
    parse_m3u,
    validate_http_url,
)
from backend.ports.gateways import ChannelValidatorPort, PlaylistFetcherPort
from backend.ports.repositories import ChannelStatePort, SourceRepositoryPort

SPANISH_SOURCE_IDS = frozenset(
    {
        "spa_hd_local",
        "iptv_spa",
        "tdtchannels",
        "iptv_cl",
        "iptv_ar",
        "iptv_mx",
        "iptv_co",
        "iptv_pe",
        "iptv_es",
    }
)


class PlaylistService:
    """Casos de uso de gestión de fuentes IPTV, listas M3U, validación interna y búsqueda."""

    def __init__(
        self,
        source_repo: SourceRepositoryPort,
        channel_state: ChannelStatePort,
        playlist_fetcher: PlaylistFetcherPort,
        channel_validator: ChannelValidatorPort | None = None,
    ) -> None:
        self._sources = source_repo
        self._state = channel_state
        self._fetcher = playlist_fetcher
        self._validator = channel_validator
        self._scan_generation = 0

    def _publish_channels(
        self,
        channels: list[Channel],
        active_source_id: str = "",
        *,
        verify_in_background: bool = False,
    ) -> int:
        self._scan_generation += 1
        current_gen = self._scan_generation

        if self._validator is None:
            self._state.set_current_channels(channels, active_source_id)
            return len(channels)

        self._validator.cancel_background()

        if not verify_in_background:
            visible = [c for c in channels if self._validator.is_known_alive(c.url) is not False]
            self._state.set_current_channels(visible, active_source_id)
            return len(visible)

        # Validación interna progresiva: muestra los ya verificados al instante y filtra el resto en background
        known_alive: list[Channel] = []
        to_probe: list[Channel] = []
        for ch in channels:
            status = self._validator.is_known_alive(ch.url)
            if status is True:
                known_alive.append(ch)
            elif status is None:
                to_probe.append(ch)

        self._state.set_current_channels(known_alive, active_source_id)

        if to_probe:

            def _on_alive(valid_ch: Channel) -> None:
                if self._scan_generation == current_gen:
                    self._state.append_current_channel(valid_ch)

            self._validator.schedule_validation(to_probe, on_alive=_on_alive)

        return len(known_alive)

    async def _load_source_channels(
        self, source: PlaylistSource, force: bool = False
    ) -> list[Channel]:
        if not force and source.id != "all_channels":
            cached = self._state.get_cached(source.id)
            if cached is not None:
                return cached

        # Si es "all_channels" (Ver Todo), combina todas las listas locales + listas cacheadas
        if source.id == "all_channels":
            _, all_sources = self._sources.list_all()
            merged: list[Channel] = []
            seen_urls: set[str] = set()
            for s in all_sources:
                if s.id == "all_channels":
                    continue
                sub_channels: list[Channel] | None = None
                if s.kind == "local":
                    try:
                        sub_channels = await self._load_source_channels(s, force=force)
                    except (DomainError, OSError):
                        sub_channels = None
                else:
                    sub_channels = self._state.get_cached(s.id)
                if not sub_channels:
                    continue
                for ch in sub_channels:
                    if ch.url not in seen_urls:
                        seen_urls.add(ch.url)
                        merged.append(ch)
            if not merged:
                raise EmptyPlaylistError("No hay canales cargados para combinar.")
            self._state.set_cached(source.id, merged)
            return merged

        raw_text = await self._fetcher.fetch_text(source)
        default_lang = "es" if source.id in SPANISH_SOURCE_IDS else ""
        channels = parse_m3u(raw_text, default_lang_code=default_lang)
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
            self._publish_channels(parse_m3u(DEMO_PLAYLIST), "", verify_in_background=False)
            return

        try:
            channels = await self._load_source_channels(src)
            self._publish_channels(
                channels, src.id, verify_in_background=(src.kind == "url")
            )
        except (DomainError, OSError):
            self._publish_channels(parse_m3u(DEMO_PLAYLIST), "", verify_in_background=False)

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
        visible_now = self._publish_channels(
            channels, src.id, verify_in_background=(src.kind == "url")
        )
        self._sources.set_active(src.id)
        return {
            "total": visible_now if src.kind == "url" and self._validator else len(channels),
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
        visible_now = self._publish_channels(channels, new_src.id, verify_in_background=True)
        return {
            "total": visible_now if self._validator else len(channels),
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
        self._publish_channels(channels, "", verify_in_background=False)
        return {"total": len(channels), "message": "Lista demo cargada"}

    async def load_from_url(self, url: str) -> dict:
        validate_http_url(url)
        ad_hoc = PlaylistSource(id="_ad_hoc", name="URL temporal", kind="url", url=url)
        raw_text = await self._fetcher.fetch_text(ad_hoc)
        channels = parse_m3u(raw_text)
        if not channels:
            raise EmptyPlaylistError("No se encontraron canales válidos en la lista M3U.")

        visible_now = self._publish_channels(channels, "", verify_in_background=True)
        return {
            "total": visible_now if self._validator else len(channels),
            "message": "Lista M3U cargada correctamente",
        }

    def load_from_text(self, text: str, filename: str = "archivo.m3u") -> dict:
        channels = parse_m3u(text)
        if not channels:
            raise EmptyPlaylistError("El archivo no contiene canales M3U válidos.")

        self._publish_channels(channels, "", verify_in_background=False)
        return {"total": len(channels), "message": f"Archivo '{filename}' cargado"}

    def list_channels(
        self,
        q: str = "",
        group: str = "",
        hd_only: bool = False,
        lang: str = "",
        limit: int = 250,
    ) -> dict:
        channels = self._state.get_current_channels()
        groups = self._state.get_current_groups()

        # Resumen de idiomas disponibles en la lista actual (ordenado por cantidad desc)
        lang_counts: dict[str, tuple[str, int]] = {}
        for ch in channels:
            if ch.language_code and ch.language:
                prev = lang_counts.get(ch.language_code)
                lang_counts[ch.language_code] = (ch.language, (prev[1] if prev else 0) + 1)
        languages = [
            {"code": code, "label": label, "count": count}
            for code, (label, count) in sorted(
                lang_counts.items(), key=lambda item: (-item[1][1], item[1][0])
            )
        ]

        filtered = channels
        if hd_only:
            filtered = [c for c in filtered if is_hd_channel(c)]
        if lang:
            target_lang = lang.strip().lower()
            filtered = [c for c in filtered if c.language_code == target_lang]
        if group:
            filtered = [c for c in filtered if c.group == group]
        if q:
            needle = q.lower()
            filtered = [
                c
                for c in filtered
                if needle in c.name.lower()
                or needle in c.group.lower()
                or needle in c.language.lower()
            ]

        return {
            "total": len(filtered),
            "groups": groups,
            "languages": languages,
            "items": [c.to_dict() for c in filtered[:limit]],
            "active_source_id": self._state.get_active_source_id(),
            "validating": self._validator.is_validating() if self._validator else False,
        }

    async def export_m3u_playlist(
        self,
        *,
        source_id: str = "",
        q: str = "",
        group: str = "",
        hd_only: bool = False,
        lang: str = "",
        proxy_base_url: str = "",
    ) -> str:
        """Exporta los canales activos o una fuente específica en formato M3U estándar."""
        if source_id:
            src = self._sources.get_by_id(source_id)
            if not src:
                raise NotFoundError("Fuente no encontrada.")
            channels = sorted(
                await self._load_source_channels(src),
                key=lambda c: (c.name.casefold(), c.url),
            )
        else:
            channels = self._state.get_current_channels()

        filtered = channels
        if hd_only:
            filtered = [c for c in filtered if is_hd_channel(c)]
        if lang:
            target_lang = lang.strip().lower()
            filtered = [c for c in filtered if c.language_code == target_lang]
        if group:
            filtered = [c for c in filtered if c.group == group]
        if q:
            needle = q.lower()
            filtered = [
                c
                for c in filtered
                if needle in c.name.lower()
                or needle in c.group.lower()
                or needle in c.language.lower()
            ]

        return export_m3u(filtered, proxy_base_url=proxy_base_url)
