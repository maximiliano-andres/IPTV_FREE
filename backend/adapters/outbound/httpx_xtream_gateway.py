from typing import ClassVar

import httpx

from backend.domain.exceptions import UpstreamError, ValidationError
from backend.domain.models import Channel, Episode, SeriesDetails
from backend.domain.rules import normalize_server_url


class HttpxXtreamGateway:
    """Adaptador de salida: consulta catálogos y series en servidores Xtream Codes."""

    ACTION_MAP: ClassVar[dict[str, tuple[str, str]]] = {
        "live": ("get_live_categories", "get_live_streams"),
        "vod": ("get_vod_categories", "get_vod_streams"),
        "series": ("get_series_categories", "get_series"),
    }

    async def fetch_catalog(
        self, server: str, username: str, password: str, content_type: str
    ) -> list[Channel]:
        if content_type not in self.ACTION_MAP:
            raise ValidationError("content_type debe ser 'live', 'vod' o 'series'.")

        base = normalize_server_url(server)
        api_url = f"{base}/player_api.php"
        auth = {"username": username, "password": password}
        cat_action, items_action = self.ACTION_MAP[content_type]

        try:
            async with httpx.AsyncClient(
                timeout=20.0, follow_redirects=True, verify=False
            ) as client:
                cat_resp = await client.get(
                    api_url, params={**auth, "action": cat_action}
                )
                cat_resp.raise_for_status()
                categories_raw = cat_resp.json()

                items_resp = await client.get(
                    api_url, params={**auth, "action": items_action}
                )
                items_resp.raise_for_status()
                items_raw = items_resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError(f"Error conectando a Xtream: {exc}") from exc

        if not isinstance(items_raw, list):
            raise UpstreamError(
                "Credenciales inválidas o respuesta inesperada del servidor Xtream."
            )

        cat_lookup = {
            str(c.get("category_id")): c.get("category_name", "Sin categoría")
            for c in (categories_raw if isinstance(categories_raw, list) else [])
        }

        channels: list[Channel] = []
        for idx, item in enumerate(items_raw, start=1):
            cat_name = cat_lookup.get(str(item.get("category_id")), "Sin categoría")
            if content_type == "live":
                stream_id = item.get("stream_id")
                channels.append(
                    Channel(
                        id=idx,
                        name=item.get("name", f"Canal {idx}"),
                        url=f"{base}/live/{username}/{password}/{stream_id}.m3u8",
                        group=cat_name,
                        logo=item.get("stream_icon", ""),
                        kind="live",
                    )
                )
            elif content_type == "vod":
                stream_id = item.get("stream_id")
                ext = item.get("container_extension", "mp4")
                channels.append(
                    Channel(
                        id=idx,
                        name=item.get("name", f"Película {idx}"),
                        url=f"{base}/movie/{username}/{password}/{stream_id}.{ext}",
                        group=cat_name,
                        logo=item.get("stream_icon", ""),
                        kind="vod",
                    )
                )
            else:
                channels.append(
                    Channel(
                        id=int(item.get("series_id", idx)),
                        name=item.get("name", f"Serie {idx}"),
                        url="",
                        group=cat_name,
                        logo=item.get("cover", ""),
                        kind="series",
                    )
                )

        return channels

    async def fetch_series_details(
        self, server: str, username: str, password: str, series_id: int
    ) -> SeriesDetails:
        base = normalize_server_url(server)
        api_url = f"{base}/player_api.php"
        params = {
            "username": username,
            "password": password,
            "action": "get_series_info",
            "series_id": series_id,
        }

        try:
            async with httpx.AsyncClient(
                timeout=20.0, follow_redirects=True, verify=False
            ) as client:
                resp = await client.get(api_url, params=params)
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise UpstreamError(f"Error obteniendo episodios: {exc}") from exc

        info = data.get("info", {}) if isinstance(data, dict) else {}
        episodes_by_season = data.get("episodes", {}) if isinstance(data, dict) else {}

        seasons: dict[str, list[Episode]] = {}
        if isinstance(episodes_by_season, dict):
            for season_num, eps in episodes_by_season.items():
                formatted = []
                for ep in eps:
                    ep_id = ep.get("id")
                    ext = ep.get("container_extension", "mp4")
                    formatted.append(
                        Episode(
                            id=ep_id,
                            episode_num=ep.get("episode_num"),
                            title=ep.get("title")
                            or f"Episodio {ep.get('episode_num')}",
                            url=f"{base}/series/{username}/{password}/{ep_id}.{ext}",
                        )
                    )
                seasons[str(season_num)] = formatted

        return SeriesDetails(
            title=info.get("name", f"Serie #{series_id}"),
            plot=info.get("plot", ""),
            cover=info.get("cover", ""),
            seasons=seasons,
        )
