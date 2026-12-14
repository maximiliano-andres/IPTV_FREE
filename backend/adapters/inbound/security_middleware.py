import logging
import secrets
import time
from collections import deque
from urllib.parse import parse_qs

import orjson
from starlette.types import ASGIApp, Message, Receive, Scope, Send

security_logger = logging.getLogger("iptv.security")

CSP_HEADER = (
    "default-src 'self'; "
    "script-src 'self' blob:; "
    "worker-src 'self' blob:; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' https: http: data:; "
    "media-src 'self' https: http: blob:; "
    "connect-src 'self' https: http:; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
).encode("ascii")

BASE_SECURITY_HEADERS: tuple[tuple[bytes, bytes], ...] = (
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
    (b"referrer-policy", b"strict-origin-when-cross-origin"),
    (b"permissions-policy", b"geolocation=(), microphone=(), camera=()"),
)


def _client_ip(scope: Scope) -> str:
    client = scope.get("client")
    if client and isinstance(client, (tuple, list)) and client[0]:
        return str(client[0])
    return "unknown"


async def _send_json_error(
    send: Send,
    *,
    status: int,
    detail: str,
    extra_headers: list[tuple[bytes, bytes]] | None = None,
) -> None:
    body = orjson.dumps({"detail": detail})
    headers: list[tuple[bytes, bytes]] = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
        *BASE_SECURITY_HEADERS,
    ]
    if extra_headers:
        headers.extend(extra_headers)
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class SecurityHeadersMiddleware:
    """Inyecta cabeceras HTTP de endurecimiento (ISO/IEC 27002 A.8.26) en cada respuesta."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        include_csp = not path.startswith("/api/proxy")

        async def _send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                existing = {k.lower() for k, _ in headers}
                for key, val in BASE_SECURITY_HEADERS:
                    if key not in existing:
                        headers.append((key, val))
                if include_csp and b"content-security-policy" not in existing:
                    headers.append((b"content-security-policy", CSP_HEADER))
                message["headers"] = headers
            await send(message)

        await self._app(scope, receive, _send_with_headers)


class OptionalApiTokenMiddleware:
    """Autenticación opcional por token (ISO/IEC 25010 Autenticidad) activada vía IPTV_API_TOKEN."""

    def __init__(self, app: ASGIApp, api_token: str) -> None:
        self._app = app
        self._token = api_token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._token or scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        method: str = scope.get("method", "GET").upper()
        if method == "OPTIONS":
            await self._app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        is_protected = (
            (path.startswith("/api/") and path != "/api/health")
            or path == "/playlist.m3u"
            or path.startswith("/playlist/")
        )
        if not is_protected:
            await self._app(scope, receive, send)
            return

        provided = ""
        for raw_key, raw_val in scope.get("headers", []):
            key = raw_key.lower()
            if key == b"authorization":
                val = raw_val.decode("latin-1").strip()
                if val.lower().startswith("bearer "):
                    provided = val[7:].strip()
                    break
            elif key == b"x-api-key":
                provided = raw_val.decode("latin-1").strip()
                break

        if not provided:
            qs = scope.get("query_string", b"").decode("latin-1")
            if qs:
                tokens = parse_qs(qs).get("token")
                if tokens:
                    provided = tokens[0].strip()

        if not provided or not secrets.compare_digest(provided, self._token):
            security_logger.warning(
                "security.auth_failed ip=%s method=%s path=%s",
                _client_ip(scope),
                method,
                path,
            )
            await _send_json_error(
                send,
                status=401,
                detail="Acceso no autorizado. Se requiere token válido.",
                extra_headers=[(b"www-authenticate", b"Bearer")],
            )
            return

        await self._app(scope, receive, send)


class RateLimitMiddleware:
    """Limitador de tasa deslizante por IP para endpoints críticos (/api/proxy y mutaciones)."""

    def __init__(self, app: ASGIApp, max_requests_per_min: int = 600) -> None:
        self._app = app
        self._limit = max_requests_per_min
        self._window = 60.0
        self._hits: dict[str, deque[float]] = {}

    def _is_limited_path(self, path: str, method: str) -> bool:
        if path.startswith("/api/proxy"):
            return True
        return method in ("POST", "PUT", "PATCH", "DELETE") and path.startswith("/api/")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if self._limit <= 0 or scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        path: str = scope.get("path", "")
        method: str = scope.get("method", "GET").upper()
        if not self._is_limited_path(path, method):
            await self._app(scope, receive, send)
            return

        now = time.monotonic()
        cutoff = now - self._window
        ip = _client_ip(scope)

        # Limpieza acotada de IPs inactivas para evitar crecimiento ilimitado en memoria
        if len(self._hits) > 2000:
            stale = [k for k, dq in self._hits.items() if not dq or dq[-1] < cutoff]
            for k in stale:
                del self._hits[k]

        dq = self._hits.get(ip)
        if dq is None:
            dq = deque()
            self._hits[ip] = dq

        while dq and dq[0] < cutoff:
            dq.popleft()

        if len(dq) >= self._limit:
            security_logger.warning(
                "security.rate_limited ip=%s method=%s path=%s limit=%d",
                ip,
                method,
                path,
                self._limit,
            )
            await _send_json_error(
                send,
                status=429,
                detail="Demasiadas solicitudes. Intenta nuevamente en unos segundos.",
                extra_headers=[(b"retry-after", b"60")],
            )
            return

        dq.append(now)
        await self._app(scope, receive, send)
