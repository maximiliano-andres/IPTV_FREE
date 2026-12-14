import json
import shutil
import tempfile
import unittest
from pathlib import Path

import httpx

from backend.app import PROJECT_ROOT, create_app
from backend.config import Settings


class TestISOSecurityControls(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self._tmpdir = Path(tempfile.mkdtemp())
        self._sources_copy = self._tmpdir / "sources.json"
        raw = json.loads(
            (PROJECT_ROOT / "playlists" / "sources.json").read_text(encoding="utf-8")
        )
        raw["active_source_id"] = "spa_hd_local"
        self._sources_copy.write_text(
            json.dumps(raw, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    async def asyncTearDown(self):
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    async def test_security_headers_and_restricted_default_cors(self):
        app = create_app(sources_file=self._sources_copy, settings=Settings())
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                r = await client.get(
                    "/api/health", headers={"Origin": "https://evil.example.com"}
                )
                self.assertEqual(r.status_code, 200)
                self.assertEqual(r.headers.get("x-content-type-options"), "nosniff")
                self.assertEqual(r.headers.get("x-frame-options"), "DENY")
                self.assertEqual(
                    r.headers.get("referrer-policy"), "strict-origin-when-cross-origin"
                )
                self.assertIn("geolocation=()", r.headers.get("permissions-policy", ""))
                self.assertIn("default-src 'self'", r.headers.get("content-security-policy", ""))
                # CORS no debe reflejar un origen externo no autorizado
                self.assertNotEqual(
                    r.headers.get("access-control-allow-origin"), "https://evil.example.com"
                )
                self.assertNotEqual(r.headers.get("access-control-allow-origin"), "*")

    async def test_optional_api_token_enforces_auth_when_configured(self):
        cfg = Settings(api_token="super-secret-token-2026")
        app = create_app(sources_file=self._sources_copy, settings=cfg)
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                # /api/health sigue público para healthchecks de Docker
                r_health = await client.get("/api/health")
                self.assertEqual(r_health.status_code, 200)

                # Sin token -> 401
                r_unauth = await client.get("/api/channels")
                self.assertEqual(r_unauth.status_code, 401)
                self.assertEqual(r_unauth.headers.get("www-authenticate"), "Bearer")

                r_m3u_unauth = await client.get("/playlist.m3u")
                self.assertEqual(r_m3u_unauth.status_code, 401)

                # Con token incorrecto -> 401
                r_wrong = await client.get(
                    "/api/channels", headers={"Authorization": "Bearer wrong-token"}
                )
                self.assertEqual(r_wrong.status_code, 401)

                # Con Bearer válido -> 200
                r_bearer = await client.get(
                    "/api/channels",
                    headers={"Authorization": "Bearer super-secret-token-2026"},
                )
                self.assertEqual(r_bearer.status_code, 200)

                # Con X-API-Key válido -> 200
                r_key = await client.get(
                    "/api/channels", headers={"X-API-Key": "super-secret-token-2026"}
                )
                self.assertEqual(r_key.status_code, 200)

                # Con ?token= válido (útil para VLC / Smart TVs) -> 200
                r_qs = await client.get("/playlist.m3u?token=super-secret-token-2026")
                self.assertEqual(r_qs.status_code, 200)
                self.assertIn("#EXTM3U", r_qs.text)

    async def test_rate_limit_blocks_excess_requests_with_429(self):
        cfg = Settings(rate_limit_per_min=3)
        app = create_app(sources_file=self._sources_copy, settings=cfg)
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                for _ in range(3):
                    r_ok = await client.post("/api/playlist/demo")
                    self.assertEqual(r_ok.status_code, 200)

                r_429 = await client.post("/api/playlist/demo")
                self.assertEqual(r_429.status_code, 429)
                self.assertEqual(r_429.headers.get("retry-after"), "60")

    async def test_ssrf_block_logs_security_warning(self):
        app = create_app(sources_file=self._sources_copy, settings=Settings())
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                with self.assertLogs("iptv.security", level="WARNING") as cm:
                    r = await client.get("/api/proxy?url=http://127.0.0.1:8000/api/health")
                self.assertEqual(r.status_code, 400)
                self.assertTrue(any("security.ssrf_blocked" in line for line in cm.output))


if __name__ == "__main__":
    unittest.main()
