import ipaddress
import re
from urllib.parse import quote, urljoin, urlparse

from backend.domain.exceptions import ValidationError
from backend.domain.models import Channel

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
URI_ATTR_RE = re.compile(r'URI="([^"]+)"')
HD_KEYWORDS = ("1080p", "720p", "2160p", "1280p", "4k", "fhd", " hd")

DEMO_PLAYLIST = """#EXTM3U
#EXTINF:-1 tvg-id="demo.mux" tvg-logo="https://upload.wikimedia.org/wikipedia/commons/c/c5/Big_buck_bunny_poster_big.jpg" group-title="Demo / Pruebas",Big Buck Bunny (HLS Demo)
https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8
#EXTINF:-1 tvg-id="demo.apple" tvg-logo="" group-title="Demo / Pruebas",Apple BipBop 16x9 (HLS Demo)
https://devstreaming-cdn.apple.com/videos/streaming/examples/img_bipbop_adv_example_fmp4/master.m3u8
#EXTINF:-1 tvg-id="demo.sintel" tvg-logo="" group-title="Cine Demo",Tears of Steel (HLS Demo)
https://demo.unified-streaming.com/k8s/features/stable/video/tears-of-steel/tears-of-steel.ism/.m3u8
"""


def validate_http_url(url: str, *, allow_private: bool = False) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValidationError("URL inválida (solo http/https).")

    if not allow_private:
        host = (parsed.hostname or "").strip().lower()
        if host in ("localhost", "0.0.0.0") or host.endswith((".local", ".internal")):
            raise ValidationError("Acceso bloqueado a direcciones locales/privadas.")
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is not None and (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
        ):
            raise ValidationError("Acceso bloqueado a direcciones IP privadas o locales.")


def normalize_server_url(server: str) -> str:
    cleaned = server.strip().rstrip("/")
    if not cleaned.startswith(("http://", "https://")):
        cleaned = f"http://{cleaned}"
    validate_http_url(cleaned)
    return cleaned


def parse_m3u(content: str) -> list[Channel]:
    """Parsea el texto de una lista M3U/M3U8 (incluyendo #EXTVLCOPT) en entidades Channel."""
    channels: list[Channel] = []
    current_meta: dict[str, str] | None = None
    pending_referer = ""
    pending_ua = ""

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.startswith("#EXTINF"):
            attrs = dict(ATTR_RE.findall(line))
            name = (
                line.rsplit(",", 1)[-1].strip() if "," in line else "Canal sin nombre"
            )
            current_meta = {
                "name": name or "Canal sin nombre",
                "group": attrs.get("group-title") or "Sin categoría",
                "logo": attrs.get("tvg-logo", ""),
                "tvg_id": attrs.get("tvg-id", ""),
            }
            pending_referer = attrs.get("http-referrer", "")
            pending_ua = attrs.get("http-user-agent", "")
        elif line.startswith("#EXTVLCOPT:"):
            opt = line[len("#EXTVLCOPT:") :].strip()
            if opt.lower().startswith("http-referrer="):
                pending_referer = opt.split("=", 1)[1].strip()
            elif opt.lower().startswith("http-user-agent="):
                pending_ua = opt.split("=", 1)[1].strip()
        elif line.startswith("#"):
            continue
        elif line.startswith(("http://", "https://")):
            meta = current_meta or {
                "name": f"Canal {len(channels) + 1}",
                "group": "Sin categoría",
                "logo": "",
                "tvg_id": "",
            }
            channels.append(
                Channel(
                    id=len(channels) + 1,
                    name=meta["name"],
                    url=line,
                    group=meta["group"],
                    logo=meta["logo"],
                    tvg_id=meta["tvg_id"],
                    referer=pending_referer,
                    user_agent=pending_ua,
                )
            )
            current_meta = None
            pending_referer = ""
            pending_ua = ""

    return channels


def is_hd_channel(channel: Channel) -> bool:
    name_low = channel.name.lower()
    if "[not 24/7]" in name_low or "[geo-blocked]" in name_low:
        return False
    return any(keyword in name_low for keyword in HD_KEYWORDS)


def build_proxy_url(target_url: str, referer: str = "", ua: str = "") -> str:
    params = f"url={quote(target_url, safe='')}"
    if referer:
        params += f"&referer={quote(referer, safe='')}"
    if ua:
        params += f"&ua={quote(ua, safe='')}"
    return f"/api/proxy?{params}"


def rewrite_m3u8(content: str, base_url: str, referer: str = "", ua: str = "") -> str:
    """Reescribe URLs dentro de un manifiesto HLS (.m3u8) para enrutarlas por /api/proxy."""

    def _replace_uri(match: re.Match[str]) -> str:
        abs_uri = urljoin(base_url, match.group(1))
        return f'URI="{build_proxy_url(abs_uri, referer, ua)}"'

    rewritten: list[str] = []
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped:
            rewritten.append(line)
        elif stripped.startswith("#"):
            if 'URI="' in line:
                rewritten.append(URI_ATTR_RE.sub(_replace_uri, line))
            else:
                rewritten.append(line)
        else:
            abs_url = urljoin(base_url, stripped)
            rewritten.append(build_proxy_url(abs_url, referer, ua))
    return "\n".join(rewritten)
