import unittest

import httpx

from backend.adapters.outbound.httpx_channel_validator import HttpxChannelValidator
from backend.domain.models import Channel


class TestChannelValidator(unittest.IsolatedAsyncioTestCase):
    async def test_validation_accepts_live_and_rejects_404_with_cache(self):
        calls = 0

        def handler(request: httpx.Request) -> httpx.Response:
            nonlocal calls
            calls += 1
            url = str(request.url)
            if url.endswith("/ok/master.m3u8"):
                return httpx.Response(
                    200, text="#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nvar.m3u8\n"
                )
            if url.endswith("/ok/var.m3u8"):
                return httpx.Response(200, text="#EXTM3U\n#EXTINF:4.0,\nseg01.ts\n")
            return httpx.Response(404)

        validator = HttpxChannelValidator(transport=httpx.MockTransport(handler))
        ch_ok = Channel(1, "Canal Vivo", "https://cdn.test/ok/master.m3u8")
        ch_dead = Channel(2, "Canal Caído", "https://cdn.test/dead/master.m3u8")

        self.assertTrue(await validator.validate_one(ch_ok))
        self.assertFalse(await validator.validate_one(ch_dead))

        # Caché TTL evita repetir peticiones HTTP para 200 y 404 definitivos
        prev_calls = calls
        self.assertTrue(await validator.validate_one(ch_ok))
        self.assertFalse(await validator.validate_one(ch_dead))
        self.assertEqual(calls, prev_calls)

        await validator.aclose()

    async def test_5xx_is_not_cached_as_permanently_dead(self):
        attempts = 0

        def handler(_request: httpx.Request) -> httpx.Response:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return httpx.Response(503, text="Busy")
            return httpx.Response(200, text="#EXTM3U\n#EXTINF:4.0,\nseg01.ts\n")

        validator = HttpxChannelValidator(transport=httpx.MockTransport(handler))
        ch = Channel(1, "Canal Ocupado", "https://cdn.test/busy.m3u8")

        self.assertFalse(await validator.validate_one(ch))
        # No quedó bloqueado en caché: al reintentar cuando se recupera, pasa
        self.assertTrue(await validator.validate_one(ch))
        await validator.aclose()


if __name__ == "__main__":
    unittest.main()
