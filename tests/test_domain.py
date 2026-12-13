import unittest

from backend.domain.exceptions import ValidationError
from backend.domain.models import Channel
from backend.domain.rules import (
    is_hd_channel,
    normalize_server_url,
    parse_m3u,
    rewrite_m3u8,
    validate_http_url,
)


class TestDomainRules(unittest.TestCase):
    def test_parse_m3u_with_extvlcopt(self):
        raw = """#EXTM3U
#EXTINF:-1 tvg-id="ch1" tvg-logo="https://img.test/a.png" group-title="Deportes",Canal Uno (1080p)
#EXTVLCOPT:http-referrer=https://tv.test/
#EXTVLCOPT:http-user-agent=CustomAgent/2.0
https://cdn.test/live/ch1.m3u8
"""
        channels = parse_m3u(raw)
        self.assertEqual(len(channels), 1)
        ch = channels[0]
        self.assertEqual(ch.name, "Canal Uno (1080p)")
        self.assertEqual(ch.group, "Deportes")
        self.assertEqual(ch.referer, "https://tv.test/")
        self.assertEqual(ch.user_agent, "CustomAgent/2.0")
        self.assertEqual(ch.url, "https://cdn.test/live/ch1.m3u8")

    def test_is_hd_channel(self):
        self.assertTrue(is_hd_channel(Channel(1, "ATV (1080p)", "https://a.m3u8")))
        self.assertTrue(is_hd_channel(Channel(2, "Cine HD", "https://b.m3u8")))
        self.assertFalse(is_hd_channel(Channel(3, "Canal SD (480p)", "https://c.m3u8")))
        self.assertFalse(
            is_hd_channel(Channel(4, "Canal (1080p) [Not 24/7]", "https://d.m3u8"))
        )
        self.assertFalse(
            is_hd_channel(Channel(5, "Canal (1080p) [Geo-blocked]", "https://e.m3u8"))
        )

    def test_validate_http_url(self):
        validate_http_url("https://example.com/live.m3u8")
        with self.assertRaises(ValidationError):
            validate_http_url("file:///etc/passwd")
        with self.assertRaises(ValidationError):
            validate_http_url("not-a-url")

    def test_normalize_server_url(self):
        self.assertEqual(
            normalize_server_url("iptv.example.com:8080/"),
            "http://iptv.example.com:8080",
        )
        self.assertEqual(
            normalize_server_url("https://tv.example.com/"), "https://tv.example.com"
        )

    def test_rewrite_m3u8(self):
        manifest = '#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="key.bin"\nseg01.ts\n'
        out = rewrite_m3u8(
            manifest,
            base_url="https://cdn.example.com/hls/master.m3u8",
            referer="https://ref.test/",
            ua="Agent/1",
        )
        self.assertIn(
            'URI="/api/proxy?url=https%3A%2F%2Fcdn.example.com%2Fhls%2Fkey.bin', out
        )
        self.assertIn(
            "/api/proxy?url=https%3A%2F%2Fcdn.example.com%2Fhls%2Fseg01.ts", out
        )
        self.assertIn("referer=https%3A%2F%2Fref.test%2F", out)
        self.assertIn("ua=Agent%2F1", out)


if __name__ == "__main__":
    unittest.main()
