import unittest

from backend.domain.exceptions import ValidationError
from backend.domain.models import Channel
from backend.domain.rules import (
    detect_channel_language,
    is_hd_channel,
    normalize_category_group,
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

    def test_detect_channel_language_5_layers(self):
        # Capa 1: atributo explícito tvg-language
        self.assertEqual(
            detect_channel_language(name="Channel X", tvg_language="Spanish"),
            ("es", "Español"),
        )
        # Capa 2: señal hispana prevalece sobre dominio .us
        self.assertEqual(
            detect_channel_language(
                name="beIN SPORTS XTRA en Espanol (1080p)",
                tvg_id="beINSPORTSXTRAenEspanol.us@SD",
            ),
            ("es", "Español"),
        )
        self.assertEqual(
            detect_channel_language(
                name="ESPN 2 Latin America Colombia (1080p)",
                tvg_id="ESPN2LatinAmerica.us@Colombia",
            ),
            ("es", "Español"),
        )
        # Capa 3: código ISO-2 de país en tvg-id
        self.assertEqual(
            detect_channel_language(name="Claro Sports", tvg_id="ClaroSports.mx@SD"),
            ("es", "Español"),
        )
        self.assertEqual(
            detect_channel_language(name="ESPN 4", tvg_id="ESPN4.br@SD"),
            ("pt", "Portugués"),
        )
        self.assertEqual(
            detect_channel_language(name="CCTV-Billiards", tvg_id="CCTVBilliards.cn@HD"),
            ("zh", "Chino"),
        )
        self.assertEqual(
            detect_channel_language(name="DraftKings Network", tvg_id="DraftKingsNetwork.us@SD"),
            ("en", "Inglés"),
        )
        # Capa 5: escritura Unicode
        self.assertEqual(
            detect_channel_language(name="قناة الرياضية"),
            ("ar", "Árabe"),
        )

    def test_parse_m3u_groups_duplicate_channels_as_backup_mirrors(self):
        raw = (
            "#EXTM3U\n"
            '#EXTINF:-1 group-title="Sports",Claro Sports (1080p)\n'
            "https://cdn1.test/claro.m3u8\n"
            '#EXTINF:-1 group-title="Sports",Claro Sports (1080p)\n'
            "https://cdn2.test/claro.m3u8\n"
        )
        channels = parse_m3u(raw)
        self.assertEqual(len(channels), 1)
        self.assertEqual(channels[0].url, "https://cdn1.test/claro.m3u8")
        self.assertEqual(channels[0].backup_urls, ["https://cdn2.test/claro.m3u8"])

    def test_normalize_category_group(self):
        self.assertEqual(normalize_category_group("Sports"), "Deportes")
        self.assertEqual(normalize_category_group("Sports;General"), "Deportes")
        self.assertEqual(normalize_category_group("News"), "Noticias")
        self.assertEqual(normalize_category_group("Kids"), "Infantil")
        self.assertEqual(normalize_category_group("Music"), "Música")
        self.assertEqual(normalize_category_group("Documentary"), "Documentales")
        self.assertEqual(normalize_category_group("Entertainment"), "Entretenimiento")
        self.assertEqual(normalize_category_group(""), "General")
        self.assertEqual(normalize_category_group("Undefined", "ESPN 2 HD"), "Deportes")


if __name__ == "__main__":
    unittest.main()
