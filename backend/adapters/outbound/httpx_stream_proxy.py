import asyncio
from collections import OrderedDict
from urllib.parse import urlparse

import httpx

from backend.domain.exceptions import UpstreamError
from backend.domain.rules import validate_http_url
from backend.ports.gateways import ProxiedManifest, ProxiedStream

CHROME_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
VLC_UA = "VLC/3.0.21 LibVLC/3.0.21"
RETRYABLE_STATUSES = {403, 406}
TRANSIENT_STATUSES = {502, 503, 504}
TRANSIENT_RETRY_DELAY = 0.25
MAX_HOST_CACHE = 500
STREAM_CHUNK_BYTES = 131072  # 128 KB para alto rendimiento en 1080p


def _origin_of(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return ""


def _build_header_profiles(
    url: str, referer: str = "", ua: str = "", range_header: str = ""
) -> list[dict[str, str]]:
    """Construye perfiles estándar de cabeceras HTTP para compatibilidad con servidores IPTV."""
    base_headers = {
        "Accept": "*/*",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
    }
    if range_header:
        base_headers["Range"] = range_header

    profiles: list[dict[str, str]] = []

    p1 = {**base_headers, "User-Agent": ua or CHROME_UA}
    if referer:
        p1["Referer"] = referer
        origin = _origin_of(referer)
        if origin:
            p1["Origin"] = origin
    profiles.append(p1)

    if (ua or CHROME_UA) != VLC_UA:
        p2 = {**base_headers, "User-Agent": VLC_UA}
        if referer:
            p2["Referer"] = referer
        profiles.append(p2)

    if not referer:
        own_origin = _origin_of(url)
        if own_origin:
            profiles.append(
                {
                    **base_headers,
                    "User-Agent": CHROME_UA,
                    "Referer": f"{own_origin}/",
                    "Origin": own_origin,
                }
            )

    return profiles


class HttpxStreamProxy:
    """Adaptador de salida optimizado:
    - Pool persistente httpx con Keep-Alive y HTTP/2 + fallback automático a HTTP/1.1
    - Validación anti-SSRF post-redirección
    - Fallback de cabeceras (Chrome -> VLC -> Same-Origin) + caché LRU por host
    - Soporte de Range/Content-Range para VOD/MP4
    """

    def __init__(
        self,
        transport: httpx.AsyncBaseTransport | None = None,
        *,
        allow_private: bool = False,
        verify_tls: bool = False,
    ) -> None:
        self._transport = transport
        self._allow_private = allow_private
        self._verify_tls = verify_tls
        self._client_h2: httpx.AsyncClient | None = None
        self._client_h1: httpx.AsyncClient | None = None
        self._http1_hosts: set[str] = set()
        self._host_profile_cache: OrderedDict[str, int] = OrderedDict()

    def _build_client(self, *, http2: bool) -> httpx.AsyncClient:
        timeout = httpx.Timeout(connect=6.0, read=15.0, write=10.0, pool=6.0)
        limits = httpx.Limits(
            max_connections=120,
            max_keepalive_connections=50,
            keepalive_expiry=60.0,
        )
        kwargs: dict = {
            "timeout": timeout,
            "follow_redirects": True,
            "verify": self._verify_tls,
            "limits": limits,
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        elif http2:
            kwargs["http2"] = True
        return httpx.AsyncClient(**kwargs)

    def _get_client(self, host: str, *, force_http1: bool = False) -> httpx.AsyncClient:
        use_h1 = force_http1 or host in self._http1_hosts or self._transport is not None
        if use_h1:
            if self._client_h1 is None or self._client_h1.is_closed:
                self._client_h1 = self._build_client(http2=False)
            return self._client_h1
        if self._client_h2 is None or self._client_h2.is_closed:
            self._client_h2 = self._build_client(http2=True)
        return self._client_h2

    async def aclose(self) -> None:
        for attr in ("_client_h2", "_client_h1"):
            client: httpx.AsyncClient | None = getattr(self, attr)
            if client is not None and not client.is_closed:
                await client.aclose()
            setattr(self, attr, None)

    def _remember_profile(self, host: str, index: int) -> None:
        if not host:
            return
        self._host_profile_cache[host] = index
        self._host_profile_cache.move_to_end(host)
        while len(self._host_profile_cache) > MAX_HOST_CACHE:
            self._host_profile_cache.popitem(last=False)

    def _ordered_profiles(
        self, url: str, referer: str, ua: str, range_header: str
    ) -> list[tuple[int, dict[str, str]]]:
        profiles = list(enumerate(_build_header_profiles(url, referer, ua, range_header)))
        host = urlparse(url).netloc.lower()
        preferred = self._host_profile_cache.get(host)
        if preferred is not None and 0 <= preferred < len(profiles):
            profiles.sort(key=lambda item: 0 if item[0] == preferred else 1)
        return profiles

    async def _send_with_h1_fallback(
        self, host: str, url: str, headers: dict[str, str]
    ) -> httpx.Response:
        client = self._get_client(host)
        req = client.build_request("GET", url, headers=headers)
        try:
            resp = await client.send(req, stream=True)
        except (httpx.RemoteProtocolError, httpx.ReadError):
            if host not in self._http1_hosts and self._transport is None:
                self._http1_hosts.add(host)
                h1_client = self._get_client(host, force_http1=True)
                req_h1 = h1_client.build_request("GET", url, headers=headers)
                resp = await h1_client.send(req_h1, stream=True)
            else:
                raise
        except (httpx.ConnectTimeout, httpx.ReadTimeout):
            # Reintento silencioso único tras 250ms ante micro-corte de red
            await asyncio.sleep(TRANSIENT_RETRY_DELAY)
            req_retry = client.build_request("GET", url, headers=headers)
            resp = await client.send(req_retry, stream=True)

        if resp.status_code in TRANSIENT_STATUSES:
            await resp.aclose()
            await asyncio.sleep(TRANSIENT_RETRY_DELAY)
            req_retry = self._get_client(host).build_request("GET", url, headers=headers)
            resp = await self._get_client(host).send(req_retry, stream=True)

        return resp

    async def fetch_upstream(
        self, url: str, referer: str = "", ua: str = "", range_header: str = ""
    ) -> ProxiedManifest | ProxiedStream:
        host = urlparse(url).netloc.lower()
        ordered = self._ordered_profiles(url, referer, ua, range_header)

        last_status: int | None = None
        last_error: Exception | None = None

        for idx, headers in ordered:
            try:
                upstream = await self._send_with_h1_fallback(host, url, headers)
            except httpx.HTTPError as exc:
                last_error = exc
                continue

            # Validación anti-SSRF sobre la URL final tras redirecciones 301/302
            final_url = str(upstream.url)
            try:
                validate_http_url(final_url, allow_private=self._allow_private)
            except Exception:
                await upstream.aclose()
                raise

            if upstream.status_code in RETRYABLE_STATUSES:
                last_status = upstream.status_code
                await upstream.aclose()
                continue

            if upstream.status_code >= 400:
                status = upstream.status_code
                await upstream.aclose()
                raise UpstreamError(
                    f"El servidor del canal respondió HTTP {status} (caído, bloqueado o geo-restringido)"
                )

            self._remember_profile(host, idx)

            content_type = upstream.headers.get("content-type", "application/octet-stream")
            is_m3u8 = (
                ".m3u8" in url.lower()
                or "mpegurl" in content_type.lower()
                or "vnd.apple" in content_type.lower()
            )

            if is_m3u8:
                try:
                    body = (await upstream.aread()).decode("utf-8", errors="ignore")
                finally:
                    await upstream.aclose()
                return ProxiedManifest(content=body, final_url=final_url)

            extra_headers: dict[str, str] = {}
            for hdr in ("content-length", "content-range", "accept-ranges"):
                val = upstream.headers.get(hdr)
                if val:
                    extra_headers[hdr] = val

            async def _stream_chunks(u=upstream):
                try:
                    async for chunk in u.aiter_bytes(chunk_size=STREAM_CHUNK_BYTES):
                        yield chunk
                finally:
                    await u.aclose()

            return ProxiedStream(
                status_code=upstream.status_code,
                media_type=content_type,
                chunks=_stream_chunks(),
                extra_headers=extra_headers,
            )

        if last_status is not None:
            raise UpstreamError(
                f"El servidor del canal respondió HTTP {last_status} con todos los perfiles "
                "(geo-bloqueado o acceso restringido por el emisor)"
            )
        raise UpstreamError(f"No se pudo conectar al canal: {last_error}")
