import unittest

import httpx

from backend.adapters.outbound.httpx_stream_proxy import VLC_UA, HttpxStreamProxy
from backend.domain.exceptions import UpstreamError, ValidationError
from backend.ports.gateways import ProxiedManifest


class TestHttpxStreamProxyFallback(unittest.IsolatedAsyncioTestCase):
    async def test_falls_back_to_vlc_on_403_and_caches_host_profile(self):
        seen_uas: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            ua = request.headers.get("user-agent", "")
            seen_uas.append(ua)
            if ua == VLC_UA:
                return httpx.Response(
                    200,
                    text="#EXTM3U\nseg1.ts\n",
                    headers={"content-type": "application/vnd.apple.mpegurl"},
                )
            return httpx.Response(403, text="Forbidden")

        proxy = HttpxStreamProxy(transport=httpx.MockTransport(handler))

        # 1ra petición: Chrome -> 403, reintenta con VLC -> 200
        res1 = await proxy.fetch_upstream("https://vlc-only.test/live/stream.m3u8")
        self.assertIsInstance(res1, ProxiedManifest)
        self.assertEqual(len(seen_uas), 2)
        self.assertEqual(seen_uas[-1], VLC_UA)

        # 2da petición al mismo host: usa VLC directamente al primer intento (caché)
        seen_uas.clear()
        res2 = await proxy.fetch_upstream("https://vlc-only.test/live/seg1.m3u8")
        self.assertIsInstance(res2, ProxiedManifest)
        self.assertEqual(seen_uas, [VLC_UA])

    async def test_raises_upstream_error_when_all_profiles_return_403(self):
        def handler(_request: httpx.Request) -> httpx.Response:
            return httpx.Response(403, text="Forbidden")

        proxy = HttpxStreamProxy(transport=httpx.MockTransport(handler))
        with self.assertRaises(UpstreamError) as ctx:
            await proxy.fetch_upstream("https://blocked.test/live.m3u8")
        self.assertIn("403", str(ctx.exception))
        await proxy.aclose()

    async def test_blocks_ssrf_redirect_to_private_ip(self):
        def handler(request: httpx.Request) -> httpx.Response:
            if "public.test" in str(request.url):
                return httpx.Response(302, headers={"location": "http://127.0.0.1:8000/secret"})
            return httpx.Response(200, text="secret")

        proxy = HttpxStreamProxy(transport=httpx.MockTransport(handler))
        with self.assertRaises(ValidationError):
            await proxy.fetch_upstream("https://public.test/stream.m3u8")
        await proxy.aclose()

    async def test_retries_transient_503_silently(self):
        attempts = 0

        def handler(_request: httpx.Request) -> httpx.Response:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return httpx.Response(503, text="Temporarily Unavailable")
            return httpx.Response(
                200,
                text="#EXTM3U\nseg1.ts\n",
                headers={"content-type": "application/vnd.apple.mpegurl"},
            )

        proxy = HttpxStreamProxy(transport=httpx.MockTransport(handler))
        res = await proxy.fetch_upstream("https://flaky.test/live.m3u8")
        self.assertIsInstance(res, ProxiedManifest)
        self.assertEqual(attempts, 2)
        await proxy.aclose()


if __name__ == "__main__":
    unittest.main()
