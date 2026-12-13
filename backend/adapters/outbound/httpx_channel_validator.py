import asyncio
import contextlib
import time
from collections import OrderedDict
from collections.abc import Callable
from urllib.parse import urljoin, urlparse

import httpx

from backend.adapters.outbound.httpx_stream_proxy import (
    CHROME_UA,
    RETRYABLE_STATUSES,
    VLC_UA,
)
from backend.domain.models import Channel

MAX_CACHE_URLS = 5000
ALIVE_TTL_SECONDS = 1200.0  # 20 min
DEAD_TTL_SECONDS = 300.0  # 5 min (solo para errores definitivos 404/410/403)
MAX_MANIFEST_BYTES = 65536
CONCURRENCY = 35
PROBE_TIMEOUT_SECONDS = 10.0


def _origin_of(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}"
    return ""


def _probe_headers_list(channel: Channel) -> list[dict[str, str]]:
    base = {"Accept": "*/*"}
    profiles: list[dict[str, str]] = []

    p1 = {**base, "User-Agent": channel.user_agent or CHROME_UA}
    if channel.referer:
        p1["Referer"] = channel.referer
        origin = _origin_of(channel.referer)
        if origin:
            p1["Origin"] = origin
    profiles.append(p1)

    if (channel.user_agent or CHROME_UA) != VLC_UA:
        p2 = {**base, "User-Agent": VLC_UA}
        if channel.referer:
            p2["Referer"] = channel.referer
        profiles.append(p2)

    if not channel.referer:
        own = _origin_of(channel.url)
        if own:
            profiles.append(
                {**base, "User-Agent": CHROME_UA, "Referer": f"{own}/", "Origin": own}
            )

    return profiles


def _pick_first_uri(m3u8_text: str, base_url: str) -> str | None:
    for line in m3u8_text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return urljoin(base_url, stripped)
    return None


class HttpxChannelValidator:
    """Validador interno invisible calibrado para cero falsos negativos:
    verifica manifiesto HLS (+ sub-playlist si es master) con HTTP/1.1, timeout holgado (10s)
    y fallback Chrome -> VLC -> Same-Origin sin saturar ancho de banda bajando .ts.
    """

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._cache: OrderedDict[str, tuple[bool, float]] = OrderedDict()
        self._bg_task: asyncio.Task[None] | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            kwargs: dict = {
                "timeout": httpx.Timeout(connect=5.0, read=6.0, write=5.0, pool=5.0),
                "follow_redirects": True,
                "verify": False,
                "limits": httpx.Limits(
                    max_connections=70,
                    max_keepalive_connections=25,
                    keepalive_expiry=45.0,
                ),
            }
            if self._transport is not None:
                kwargs["transport"] = self._transport
            self._client = httpx.AsyncClient(**kwargs)
        return self._client

    def is_validating(self) -> bool:
        return self._bg_task is not None and not self._bg_task.done()

    def is_known_alive(self, url: str) -> bool | None:
        entry = self._cache.get(url)
        if entry is None:
            return None
        alive, expires_at = entry
        if time.monotonic() >= expires_at:
            self._cache.pop(url, None)
            return None
        self._cache.move_to_end(url)
        return alive

    def _record(self, url: str, alive: bool) -> None:
        ttl = ALIVE_TTL_SECONDS if alive else DEAD_TTL_SECONDS
        self._cache[url] = (alive, time.monotonic() + ttl)
        self._cache.move_to_end(url)
        while len(self._cache) > MAX_CACHE_URLS:
            self._cache.popitem(last=False)

    def mark_dead(self, url: str) -> None:
        self._record(url, False)

    def cancel_background(self) -> None:
        if self._bg_task is not None and not self._bg_task.done():
            self._bg_task.cancel()
        self._bg_task = None

    async def _fetch_limited(
        self, url: str, headers: dict[str, str], max_bytes: int
    ) -> tuple[int, str, bytes]:
        client = self._get_client()
        async with client.stream("GET", url, headers=headers) as resp:
            if resp.status_code not in (200, 206):
                return resp.status_code, str(resp.url), b""
            chunks: list[bytes] = []
            total = 0
            async for chunk in resp.aiter_bytes(chunk_size=8192):
                chunks.append(chunk)
                total += len(chunk)
                if total >= max_bytes:
                    break
            return resp.status_code, str(resp.url), b"".join(chunks)

    async def _probe_channel(self, channel: Channel) -> tuple[bool, bool]:
        """Devuelve (is_alive, should_cache). No cachea timeouts transitorios como muertos."""
        if not channel.url or channel.kind == "series":
            return True, True

        profiles = _probe_headers_list(channel)
        status = 0
        final_url = channel.url
        raw = b""
        working_headers: dict[str, str] = profiles[0]

        for headers in profiles:
            req_headers = (
                headers
                if ".m3u8" in channel.url.lower()
                else {**headers, "Range": "bytes=0-4095"}
            )
            status, final_url, raw = await self._fetch_limited(
                channel.url, req_headers, MAX_MANIFEST_BYTES
            )
            if status in RETRYABLE_STATUSES:
                continue
            working_headers = headers
            break

        if status not in (200, 206):
            # 403/404/410 son definitivos; 5xx pueden ser transitorios
            return False, status in (403, 404, 410)

        # Stream directo no-HLS (ej. MP4)
        if ".m3u8" not in channel.url.lower() and b"#EXTM3U" not in raw[:200]:
            return len(raw) >= 512, True

        text = raw.decode("utf-8", errors="ignore")
        if "#EXTM3U" not in text[:200]:
            return False, True

        # Si es master playlist, verificar que al menos la primera variante responda 200 con #EXTM3U
        if "#EXT-X-STREAM-INF" in text:
            variant_url = _pick_first_uri(text, final_url)
            if not variant_url:
                return False, True
            s2, _, raw2 = await self._fetch_limited(
                variant_url, working_headers, MAX_MANIFEST_BYTES
            )
            if s2 != 200:
                return False, s2 in (403, 404, 410)
            media_text = raw2.decode("utf-8", errors="ignore")
            return "#EXTM3U" in media_text[:200], True

        # Media playlist directa: verificar que tenga al menos un segmento listado
        return _pick_first_uri(text, final_url) is not None, True

    async def validate_one(self, channel: Channel) -> bool:
        cached = self.is_known_alive(channel.url)
        if cached is not None:
            return cached

        try:
            alive, should_cache = await asyncio.wait_for(
                self._probe_channel(channel), timeout=PROBE_TIMEOUT_SECONDS
            )
        except TimeoutError:
            # No cachear timeouts transitorios como muertos
            return False
        except (httpx.HTTPError, OSError, ValueError):
            alive, should_cache = False, False

        if should_cache:
            self._record(channel.url, alive)
        return alive

    def schedule_validation(
        self, channels: list[Channel], on_alive: Callable[[Channel], None]
    ) -> None:
        self.cancel_background()
        sem = asyncio.Semaphore(CONCURRENCY)

        async def _worker(ch: Channel) -> None:
            async with sem:
                if await self.validate_one(ch):
                    on_alive(ch)

        async def _runner() -> None:
            await asyncio.gather(*(_worker(ch) for ch in channels), return_exceptions=True)

        self._bg_task = asyncio.create_task(_runner())

    async def aclose(self) -> None:
        if self._bg_task is not None and not self._bg_task.done():
            self._bg_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._bg_task
        self._bg_task = None
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None
