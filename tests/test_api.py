import json
import shutil
import tempfile
import unittest
from pathlib import Path

import httpx

from backend.app import PROJECT_ROOT, create_app


class TestHexagonalAPI(unittest.IsolatedAsyncioTestCase):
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
        self.app = create_app(sources_file=self._sources_copy)

    async def asyncTearDown(self):
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    async def test_autoconnect_and_frontend_serving(self):
        async with self.app.router.lifespan_context(self.app):
            transport = httpx.ASGITransport(app=self.app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                # Frontend React compilado servido correctamente
                r_home = await client.get("/")
                self.assertEqual(r_home.status_code, 200)
                self.assertIn("IPTV Studio", r_home.text)
                self.assertIn("/assets/index-", r_home.text)

                # Auto-conexión a la fuente activa
                r_src = await client.get("/api/sources")
                self.assertEqual(r_src.status_code, 200)
                src_data = r_src.json()
                self.assertEqual(src_data["active_source_id"], "spa_hd_local")
                self.assertGreaterEqual(len(src_data["sources"]), 18)

                r_ch = await client.get("/api/channels")
                self.assertEqual(r_ch.status_code, 200)
                ch_data = r_ch.json()
                self.assertGreaterEqual(ch_data["total"], 200)
                self.assertIsInstance(ch_data.get("languages"), list)
                self.assertTrue(any(lang["code"] == "es" for lang in ch_data["languages"]))

                # Selección de fuente virtual "Ver Todo" (combina todas las listas locales HD)
                r_all = await client.post("/api/sources/all_channels/select")
                self.assertEqual(r_all.status_code, 200)
                self.assertGreaterEqual(r_all.json()["total"], 300)

                r_all_deportes = await client.get("/api/channels?group=Deportes")
                self.assertEqual(r_all_deportes.status_code, 200)
                self.assertGreaterEqual(r_all_deportes.json()["total"], 100)

                # Carga de demo y subida de archivo M3U
                r_demo = await client.post("/api/playlist/demo")
                self.assertEqual(r_demo.status_code, 200)
                self.assertEqual(r_demo.json()["total"], 3)

                m3u = '#EXTM3U\n#EXTINF:-1 group-title="Noticias",Canal Upload (1080p)\nhttps://ex.test/1.m3u8\n'
                r_up = await client.post(
                    "/api/playlist/upload",
                    files={"file": ("subida.m3u", m3u.encode(), "text/plain")},
                )
                self.assertEqual(r_up.status_code, 200)
                self.assertEqual(r_up.json()["total"], 1)

                r_q = await client.get("/api/channels?q=upload&hd_only=true")
                self.assertEqual(r_q.json()["total"], 1)

                # Validación de seguridad en /api/proxy (file:// y SSRF loopback)
                r_bad = await client.get("/api/proxy?url=file:///etc/passwd")
                self.assertEqual(r_bad.status_code, 400)

                r_ssrf = await client.get("/api/proxy?url=http://127.0.0.1:8000/api/sources")
                self.assertEqual(r_ssrf.status_code, 400)

                # Endpoint de salud /api/health
                r_health = await client.get("/api/health")
                self.assertEqual(r_health.status_code, 200)
                self.assertEqual(r_health.json()["status"], "ok")

                # Endpoints M3U propios (/playlist.m3u y /playlist/{source_id}.m3u)
                r_m3u = await client.get("/playlist.m3u")
                self.assertEqual(r_m3u.status_code, 200)
                self.assertIn("#EXTM3U", r_m3u.text)
                self.assertIn("Canal Upload (1080p)", r_m3u.text)

                r_src_m3u = await client.get("/playlist/spa_hd_local.m3u?lang=es&proxied=true")
                self.assertEqual(r_src_m3u.status_code, 200)
                self.assertIn("#EXTM3U", r_src_m3u.text)
                self.assertIn("http://test/api/proxy?url=", r_src_m3u.text)

                r_m3u_404 = await client.get("/playlist/no_existe.m3u")
                self.assertEqual(r_m3u_404.status_code, 404)

                # Validación de 404 en fuente inexistente
                r_404 = await client.post("/api/sources/no_existe/select")
                self.assertEqual(r_404.status_code, 404)


if __name__ == "__main__":
    unittest.main()
