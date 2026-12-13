import unittest

from backend.adapters.outbound.memory_cache import InMemoryChannelState
from backend.application.playlist_service import PlaylistService
from backend.application.proxy_service import ProxyService
from backend.domain.exceptions import EmptyPlaylistError, NotFoundError, ValidationError
from backend.domain.models import PlaylistSource
from backend.ports.gateways import ProxiedManifest


class FakeSourceRepo:
    def __init__(self, sources: list[PlaylistSource], active_id: str = ""):
        self._sources = list(sources)
        self._active = active_id

    def list_all(self):
        return self._active, list(self._sources)

    def get_by_id(self, source_id: str):
        return next((s for s in self._sources if s.id == source_id), None)

    def set_active(self, source_id: str):
        self._active = source_id

    def add_custom(self, name: str, url: str, category: str):
        src = PlaylistSource(
            id="custom_1", name=name, url=url, category=category, custom=True
        )
        self._sources.insert(0, src)
        self._active = src.id
        return src

    def delete(self, source_id: str):
        before = len(self._sources)
        self._sources = [s for s in self._sources if s.id != source_id]
        return len(self._sources) < before


class FakeFetcher:
    def __init__(self, payloads: dict[str, str]):
        self._payloads = payloads
        self.calls = 0

    async def fetch_text(self, source: PlaylistSource) -> str:
        self.calls += 1
        return self._payloads.get(source.url or source.path, "")


class FakeStreamProxy:
    async def fetch_upstream(
        self, url: str, referer: str = "", ua: str = "", range_header: str = ""
    ):
        return ProxiedManifest(content="#EXTM3U\nchunk.ts\n", final_url=url)


class TestApplicationUseCases(unittest.IsolatedAsyncioTestCase):
    async def test_select_source_uses_cache_and_filters_hd(self):
        m3u = (
            "#EXTM3U\n"
            '#EXTINF:-1 group-title="Cine",Pelis (1080p)\nhttps://a.test/1.m3u8\n'
            '#EXTINF:-1 group-title="Cine",Canal SD (480p)\nhttps://a.test/2.m3u8\n'
        )
        src = PlaylistSource(
            id="s1", name="Fuente 1", kind="url", url="https://list.test/a.m3u"
        )
        repo = FakeSourceRepo([src], active_id="s1")
        state = InMemoryChannelState()
        fetcher = FakeFetcher({"https://list.test/a.m3u": m3u})

        service = PlaylistService(repo, state, fetcher)
        res = await service.select_source("s1")
        self.assertEqual(res["total"], 2)
        self.assertEqual(fetcher.calls, 1)

        # Segunda llamada usa caché
        await service.select_source("s1")
        self.assertEqual(fetcher.calls, 1)

        # Filtro HD
        hd = service.list_channels(hd_only=True)
        self.assertEqual(hd["total"], 1)
        self.assertEqual(hd["items"][0]["name"], "Pelis (1080p)")

    async def test_create_and_delete_custom_source(self):
        m3u = "#EXTM3U\n#EXTINF:-1,Canal Test\nhttps://a.test/1.m3u8\n"
        base_src = PlaylistSource(
            id="builtin",
            name="Builtin",
            kind="url",
            url="https://b.test/b.m3u",
            custom=False,
        )
        repo = FakeSourceRepo([base_src], active_id="builtin")
        service = PlaylistService(
            repo, InMemoryChannelState(), FakeFetcher({"https://c.test/c.m3u": m3u})
        )

        created = await service.create_custom_source("Mi Lista", "https://c.test/c.m3u")
        self.assertEqual(created["source"]["id"], "custom_1")

        # No permite borrar fuentes no personalizadas
        with self.assertRaises(ValidationError):
            service.delete_custom_source("builtin")

        # Permite borrar la personalizada
        deleted = service.delete_custom_source("custom_1")
        self.assertIn("eliminada", deleted["message"].lower())

        with self.assertRaises(NotFoundError):
            service.delete_custom_source("inexistente")

    async def test_empty_playlist_raises_domain_error(self):
        service = PlaylistService(
            FakeSourceRepo([]), InMemoryChannelState(), FakeFetcher({})
        )
        with self.assertRaises(EmptyPlaylistError):
            service.load_from_text("#EXTM3U\n# sin canales\n")

    async def test_channels_are_always_sorted_alphabetically(self):
        state = InMemoryChannelState()
        from backend.domain.models import Channel

        state.set_current_channels(
            [
                Channel(1, "Zeta TV", "https://a.test/z.m3u8"),
                Channel(2, "alpha TV", "https://a.test/a.m3u8"),
            ]
        )
        state.append_current_channel(Channel(3, "Beta TV", "https://a.test/b.m3u8"))
        names = [c.name for c in state.get_current_channels()]
        self.assertEqual(names, ["alpha TV", "Beta TV", "Zeta TV"])

    async def test_proxy_service_rewrites_manifest(self):
        proxy = ProxyService(FakeStreamProxy())
        res = await proxy.proxy("https://cdn.test/live/master.m3u8")
        if not isinstance(res, ProxiedManifest):
            self.fail("Expected ProxiedManifest")
        self.assertIn(
            "/api/proxy?url=https%3A%2F%2Fcdn.test%2Flive%2Fchunk.ts", res.content
        )


if __name__ == "__main__":
    unittest.main()
