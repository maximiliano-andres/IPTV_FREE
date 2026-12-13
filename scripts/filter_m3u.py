"""Verificador M3U de máxima precisión (3 saltos: master -> variant -> segmento de video real).

Ejemplos de uso:
    uv run python scripts/filter_m3u.py --preset spa
    uv run python scripts/filter_m3u.py --preset sports
"""

import argparse
import asyncio
import re
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx

ROOT_DIR = Path(__file__).resolve().parent.parent
RES_TAG_RE = re.compile(r"\((\d{3,4})p\)")
STREAM_RES_RE = re.compile(r"RESOLUTION=\d+x(\d+)")
SPORTS_RE = re.compile(
    r"(sport|deport|f[uú]tbol|soccer|motor|racing|golf|tennis|fight|box|nba|nfl|fifa|red\s*bull|esport|cycling|surf)",
    re.IGNORECASE,
)

CHROME_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
VLC_UA = "VLC/3.0.21 LibVLC/3.0.21"
CONCURRENCY = 80
MAX_MANIFEST_BYTES = 65536
MIN_SEGMENT_BYTES = 4096

PRESETS = {
    "spa": {
        "sources": [("https://iptv-org.github.io/iptv/languages/spa.m3u", False)],
        "output": ROOT_DIR / "playlists" / "spa_hd_estables.m3u",
    },
    "sports": {
        "sources": [
            ("https://iptv-org.github.io/iptv/categories/sports.m3u", False),
            ("https://www.tdtchannels.com/lists/tv.m3u8", True),
            (
                "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlist.m3u8",
                True,
            ),
        ],
        "output": ROOT_DIR / "playlists" / "deportes_hd_estables.m3u",
    },
}


def parse_raw_entries(content: str) -> list[dict]:
    entries: list[dict] = []
    extinf = ""
    vlc_opts: list[str] = []
    referer = ""
    ua = ""

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#EXTINF"):
            extinf = line
            vlc_opts = []
            referer = ""
            ua = ""
        elif line.startswith("#EXTVLCOPT:"):
            vlc_opts.append(line)
            opt = line[len("#EXTVLCOPT:") :].strip()
            if opt.lower().startswith("http-referrer="):
                referer = opt.split("=", 1)[1].strip()
            elif opt.lower().startswith("http-user-agent="):
                ua = opt.split("=", 1)[1].strip()
        elif line.startswith("#"):
            continue
        elif line.startswith(("http://", "https://")) and extinf:
            name = extinf.rsplit(",", 1)[-1].strip() if "," in extinf else "Sin nombre"
            entries.append(
                {
                    "name": name,
                    "extinf": extinf,
                    "vlc_opts": vlc_opts,
                    "referer": referer,
                    "ua": ua,
                    "url": line,
                }
            )
            extinf = ""
            vlc_opts = []
            referer = ""
            ua = ""

    return entries


def _labeled_height(name: str) -> int:
    m = RES_TAG_RE.search(name)
    if m:
        return int(m.group(1))
    low = name.lower()
    if "4k" in low or "2160p" in low:
        return 2160
    return 0


def _build_headers(entry: dict, ua_override: str | None = None) -> dict[str, str]:
    headers = {
        "User-Agent": ua_override or entry["ua"] or CHROME_UA,
        "Accept": "*/*",
    }
    if entry["referer"]:
        headers["Referer"] = entry["referer"]
        parsed = urlparse(entry["referer"])
        if parsed.scheme and parsed.netloc:
            headers["Origin"] = f"{parsed.scheme}://{parsed.netloc}"
    return headers


async def _fetch_limited(
    client: httpx.AsyncClient, url: str, headers: dict[str, str], max_bytes: int
) -> tuple[int, str, bytes]:
    async with client.stream("GET", url, headers=headers) as resp:
        if resp.status_code != 200:
            return resp.status_code, str(resp.url), b""
        chunks: list[bytes] = []
        total = 0
        async for chunk in resp.aiter_bytes(chunk_size=8192):
            chunks.append(chunk)
            total += len(chunk)
            if total >= max_bytes:
                break
        return resp.status_code, str(resp.url), b"".join(chunks)


def _pick_best_variant(master_text: str, base_url: str) -> tuple[str | None, int]:
    """Elige la variante de mayor resolución en un master playlist HLS."""
    lines = [ln.strip() for ln in master_text.splitlines() if ln.strip()]
    best_url: str | None = None
    best_height = 0
    pending_height = 0

    for line in lines:
        if line.startswith("#EXT-X-STREAM-INF"):
            m = STREAM_RES_RE.search(line)
            pending_height = int(m.group(1)) if m else 0
        elif not line.startswith("#"):
            abs_url = urljoin(base_url, line)
            if best_url is None or pending_height >= best_height:
                best_url = abs_url
                best_height = max(best_height, pending_height)
            pending_height = 0

    return best_url, best_height


def _pick_first_segment(media_text: str, base_url: str) -> str | None:
    for line in media_text.splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            return urljoin(base_url, s)
    return None


async def _probe_channel_deep(client: httpx.AsyncClient, entry: dict) -> dict | None:
    t0 = time.perf_counter()

    # Intenta con Chrome (o UA explícito) y fallback a VLC si recibe 403/406
    headers = _build_headers(entry)
    status, final_url, raw = await _fetch_limited(
        client, entry["url"], headers, MAX_MANIFEST_BYTES
    )
    if status in (403, 406) and headers["User-Agent"] != VLC_UA:
        headers = _build_headers(entry, ua_override=VLC_UA)
        status, final_url, raw = await _fetch_limited(
            client, entry["url"], headers, MAX_MANIFEST_BYTES
        )

    if status != 200:
        return None

    text = raw.decode("utf-8", errors="ignore")
    if "#EXTM3U" not in text[:200]:
        return None

    media_text = text
    media_base = final_url
    detected_height = _labeled_height(entry["name"])

    # Salto 2: si es master playlist, verificar la variante de mayor resolución
    if "#EXT-X-STREAM-INF" in text:
        variant_url, stream_height = _pick_best_variant(text, final_url)
        detected_height = max(detected_height, stream_height)
        if not variant_url or detected_height < 720:
            return None

        s2, u2, raw2 = await _fetch_limited(
            client, variant_url, headers, MAX_MANIFEST_BYTES
        )
        if s2 != 200:
            return None
        media_text = raw2.decode("utf-8", errors="ignore")
        media_base = u2
        if "#EXTM3U" not in media_text[:200]:
            return None
    elif detected_height < 720:
        return None

    # Salto 3: verificar que el primer segmento de video real (.ts / .m4s) responda 200 y entregue bytes
    seg_url = _pick_first_segment(media_text, media_base)
    if not seg_url:
        return None

    s3, _, seg_bytes = await _fetch_limited(client, seg_url, headers, MIN_SEGMENT_BYTES)
    if s3 != 200 or len(seg_bytes) < 1024:
        return None

    latency_ms = int((time.perf_counter() - t0) * 1000)
    return {
        **entry,
        "height": detected_height,
        "latency_ms": latency_ms,
    }


async def check_channel(
    client: httpx.AsyncClient, sem: asyncio.Semaphore, entry: dict
) -> dict | None:
    async with sem:
        try:
            return await asyncio.wait_for(
                _probe_channel_deep(client, entry), timeout=9.0
            )
        except (httpx.HTTPError, TimeoutError, OSError, ValueError):
            return None


async def run_preset(preset_name: str) -> None:
    cfg = PRESETS[preset_name]
    output_path: Path = cfg["output"]

    all_entries: list[dict] = []
    async with httpx.AsyncClient(
        timeout=20.0, follow_redirects=True, verify=False
    ) as dl:
        for url, filter_sports_only in cfg["sources"]:
            print(f"Descargando {url} ...")
            try:
                r = await dl.get(url, headers={"User-Agent": CHROME_UA})
                r.raise_for_status()
            except (httpx.HTTPError, OSError) as exc:
                print(f"  [AVISO] No se pudo descargar {url}: {exc}")
                continue

            parsed = parse_raw_entries(r.text)
            if filter_sports_only:
                parsed = [e for e in parsed if SPORTS_RE.search(e["extinf"])]
            print(f"  -> {len(parsed)} canales candidatos")
            all_entries.extend(parsed)

    seen_urls: set[str] = set()
    candidates: list[dict] = []
    for e in all_entries:
        low = e["name"].lower()
        if "[not 24/7]" in low or "[geo-blocked]" in low:
            continue
        if e["url"] in seen_urls:
            continue
        seen_urls.add(e["url"])
        candidates.append(e)

    print(f"\nTotal candidatos únicos 24/7: {len(candidates)}")
    print(
        f"Verificación profunda (3 saltos + segmento real + HD >=720p) con {CONCURRENCY} workers..."
    )

    sem = asyncio.Semaphore(CONCURRENCY)
    timeout = httpx.Timeout(connect=4.0, read=5.0, write=5.0, pool=4.0)
    limits = httpx.Limits(
        max_connections=CONCURRENCY + 10, max_keepalive_connections=25
    )

    async with httpx.AsyncClient(
        timeout=timeout, follow_redirects=True, verify=False, limits=limits
    ) as client:
        results = await asyncio.gather(
            *(check_channel(client, sem, c) for c in candidates)
        )

    valid = [r for r in results if r is not None]
    valid.sort(key=lambda x: (-x["height"], x["latency_ms"], x["name"].lower()))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["#EXTM3U"]
    for item in valid:
        lines.append(item["extinf"])
        lines.extend(item["vlc_opts"])
        lines.append(item["url"])

    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    hd_1080 = sum(1 for v in valid if v["height"] >= 1080)
    hd_720 = sum(1 for v in valid if 720 <= v["height"] < 1080)
    print(
        f"\nListo! Guardados {len(valid)} canales HD verificados (3 saltos) en: {output_path}"
    )
    print(f"  - 1080p o superior: {hd_1080}")
    print(f"  - 720p:             {hd_720}")
    print("\nTop 15 más rápidos:")
    for item in valid[:15]:
        print(f"  [{item['height']}p | {item['latency_ms']}ms] {item['name']}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verificador M3U HD de máxima precisión"
    )
    parser.add_argument("--preset", choices=list(PRESETS.keys()), default="spa")
    args = parser.parse_args()
    asyncio.run(run_preset(args.preset))


if __name__ == "__main__":
    main()
