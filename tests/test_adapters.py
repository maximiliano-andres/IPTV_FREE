import shutil
import tempfile
import unittest
from pathlib import Path

from backend.adapters.outbound.json_source_repo import JsonSourceRepository
from backend.domain.exceptions import ValidationError
from backend.domain.rules import validate_http_url


class TestAdaptersAndSecurity(unittest.TestCase):
    def setUp(self):
        self._tmpdir = Path(tempfile.mkdtemp())
        self._file = self._tmpdir / "sources.json"

    def tearDown(self):
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def test_json_source_repo_crud_and_slug_dedup(self):
        repo = JsonSourceRepository(self._file)
        active, items = repo.list_all()
        self.assertEqual(active, "")
        self.assertEqual(items, [])

        s1 = repo.add_custom("Deportes HD", "https://ex.test/1.m3u", "Mis Listas")
        s2 = repo.add_custom("Deportes HD", "https://ex.test/2.m3u", "Mis Listas")
        self.assertEqual(s1.id, "custom_deportes_hd")
        self.assertEqual(s2.id, "custom_deportes_hd_2")

        repo.set_active(s1.id)
        active2, all_sources = repo.list_all()
        self.assertEqual(active2, s1.id)
        self.assertEqual(len(all_sources), 2)

        self.assertTrue(repo.delete(s1.id))
        self.assertFalse(repo.delete("inexistente"))
        active3, remaining = repo.list_all()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(active3, s2.id)

    def test_ssrf_guard_blocks_private_and_local_addresses(self):
        validate_http_url("https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8")
        for blocked in (
            "http://127.0.0.1:8000/api/sources",
            "http://localhost/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://192.168.1.10/stream.m3u8",
            "http://10.0.0.5/live.m3u8",
            "http://printer.local/status",
        ):
            with self.assertRaises(ValidationError, msg=f"Should block {blocked}"):
                validate_http_url(blocked)

        # Con allow_private=True se permite explícitamente
        validate_http_url("http://192.168.1.10/stream.m3u8", allow_private=True)


if __name__ == "__main__":
    unittest.main()
