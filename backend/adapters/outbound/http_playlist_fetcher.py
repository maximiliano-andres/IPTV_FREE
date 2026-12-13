from pathlib import Path

import httpx

from backend.domain.exceptions import NotFoundError, UpstreamError
from backend.domain.models import PlaylistSource
from backend.domain.rules import validate_http_url

DEFAULT_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class HttpPlaylistFetcher:
    """Adaptador de salida: lee listas M3U desde archivo local o URL HTTP/HTTPS."""

    def __init__(self, base_dir: Path, timeout_seconds: float = 20.0) -> None:
        self._base_dir = base_dir
        self._timeout = timeout_seconds

    async def fetch_text(self, source: PlaylistSource) -> str:
        if source.kind == "local":
            file_path = self._base_dir / source.path
            if not file_path.exists():
                raise NotFoundError(f"Archivo local no encontrado: {file_path.name}")
            return file_path.read_text(encoding="utf-8", errors="ignore")

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout, follow_redirects=True, verify=False
            ) as client:
                resp = await client.get(source.url, headers={"User-Agent": DEFAULT_UA})
                validate_http_url(str(resp.url))
                resp.raise_for_status()
                return resp.text
        except httpx.HTTPError as exc:
            raise UpstreamError(f"No se pudo descargar la fuente: {exc}") from exc
