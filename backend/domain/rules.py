import ipaddress
import re
from urllib.parse import quote, urljoin, urlparse

from backend.domain.exceptions import ValidationError
from backend.domain.models import Channel

ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')
URI_ATTR_RE = re.compile(r'URI="([^"]+)"')
TVG_COUNTRY_RE = re.compile(r"\.([a-z]{2})(?:@|$)", re.IGNORECASE)
HD_KEYWORDS = ("1080p", "720p", "2160p", "1280p", "4k", "fhd", " hd")

LANGUAGE_LABELS: dict[str, str] = {
    "es": "Español",
    "en": "Inglés",
    "pt": "Portugués",
    "fr": "Francés",
    "de": "Alemán",
    "it": "Italiano",
    "zh": "Chino",
    "ja": "Japonés",
    "ko": "Coreano",
    "ru": "Ruso",
    "ar": "Árabe",
    "tr": "Turco",
    "pl": "Polaco",
    "nl": "Neerlandés",
    "ro": "Rumano",
    "el": "Griego",
    "he": "Hebreo",
    "hi": "Hindi",
    "uk": "Ucraniano",
    "hu": "Húngaro",
    "cs": "Checo",
    "sv": "Sueco",
    "no": "Noruego",
    "fi": "Finés",
    "da": "Danés",
}

LANGUAGE_ALIASES: dict[str, str] = {
    "es": "es",
    "spa": "es",
    "spanish": "es",
    "español": "es",
    "espanol": "es",
    "castellano": "es",
    "en": "en",
    "eng": "en",
    "english": "en",
    "inglés": "en",
    "ingles": "en",
    "pt": "pt",
    "por": "pt",
    "portuguese": "pt",
    "português": "pt",
    "portugues": "pt",
    "fr": "fr",
    "fra": "fr",
    "fre": "fr",
    "french": "fr",
    "français": "fr",
    "de": "de",
    "deu": "de",
    "ger": "de",
    "german": "de",
    "deutsch": "de",
    "it": "it",
    "ita": "it",
    "italian": "it",
    "italiano": "it",
    "zh": "zh",
    "zho": "zh",
    "chi": "zh",
    "chinese": "zh",
    "ja": "ja",
    "jpn": "ja",
    "japanese": "ja",
    "ko": "ko",
    "kor": "ko",
    "korean": "ko",
    "ru": "ru",
    "rus": "ru",
    "russian": "ru",
    "ar": "ar",
    "ara": "ar",
    "arabic": "ar",
    "tr": "tr",
    "tur": "tr",
    "turkish": "tr",
}

COUNTRY_TO_LANG: dict[str, str] = {
    # Hispanoamérica y España
    **dict.fromkeys(
        (
            "es", "cl", "ar", "mx", "co", "pe", "bo", "ec", "ve", "uy", "py",
            "cr", "pa", "gt", "hn", "sv", "ni", "do", "cu", "pr", "gq",
        ),
        "es",
    ),
    # Angloparlantes
    **dict.fromkeys(("us", "uk", "gb", "ca", "au", "nz", "ie", "jm", "za"), "en"),
    # Lusófonos
    **dict.fromkeys(("br", "pt", "ao", "mz"), "pt"),
    # Francófonos
    **dict.fromkeys(("fr", "mc", "sn", "ci"), "fr"),
    # Germanoparlantes
    **dict.fromkeys(("de", "at", "ch", "li"), "de"),
    # Otros
    "it": "it",
    "sm": "it",
    "cn": "zh",
    "tw": "zh",
    "hk": "zh",
    "jp": "ja",
    "kr": "ko",
    "ru": "ru",
    "by": "ru",
    "kz": "ru",
    "tr": "tr",
    **dict.fromkeys(("sa", "ae", "eg", "qa", "ma", "dz", "tn", "iq", "jo", "lb", "kw", "om", "bh"), "ar"),
    "pl": "pl",
    "nl": "nl",
    "be": "nl",
    "ro": "ro",
    "md": "ro",
    "gr": "el",
    "cy": "el",
    "il": "he",
    "in": "hi",
    "ua": "uk",
    "hu": "hu",
    "cz": "cs",
    "sk": "cs",
    "se": "sv",
    "no": "no",
    "fi": "fi",
    "dk": "da",
}

SPANISH_NAME_RE = re.compile(
    r"(\ben\s+espa[nñ]ol\b|\bespa[nñ]ol\b|\blatin\s*america\b|\blatino\b|\blatam\b|"
    r"\bcastellano\b|\bhispan|\bdeportes\b|\bnoticias\b|\btelemundo\b|\bunivision\b|"
    r"\bclaro\s+sports\b|\btigo\s+sports\b|\bgol\s*tv\b|\bwin\s+sports\b|"
    r"@(colombia|chile|mexico|argentina|peru|south|andes|panregional|ecuador|bolivia|venezuela))",
    re.IGNORECASE,
)

CATEGORY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "Deportes",
        re.compile(
            r"\b(sports?|deportes?|f[uú]tbol|soccer|racing|golf|tennis|fight|box|motor|"
            r"espn|bein|tyc|dazn|tudn|gol\s*tv|nba|nfl|mlb|ufc)\b",
            re.IGNORECASE,
        ),
    ),
    ("Noticias", re.compile(r"\b(news|noticias?|informativos?|actualidad)\b", re.IGNORECASE)),
    ("Series", re.compile(r"\b(series?|novelas?|drama|comedy|comedia)\b", re.IGNORECASE)),
    ("Animación", re.compile(r"\b(animation|animaci[oó]n|anime|cartoons?)\b", re.IGNORECASE)),
    ("Infantil", re.compile(r"\b(kids?|infantil|ni[nñ]os?|family|familia)\b", re.IGNORECASE)),
    ("Documentales", re.compile(r"\b(documentar\w*|ciencia|science|history|historia|nature|naturaleza|education|educaci[oó]n|culture|cultura)\b", re.IGNORECASE)),
    ("Música", re.compile(r"\b(music|m[uú]sica)\b", re.IGNORECASE)),
    ("Entretenimiento", re.compile(r"\b(entertainment|entretenimiento|general|lifestyle|variedades|classic|movies?|cine)\b", re.IGNORECASE)),
    ("Religión", re.compile(r"\b(religi\w*|christian|cristian\w*)\b", re.IGNORECASE)),
)


def normalize_category_group(raw_group: str, channel_name: str = "") -> str:
    """Unifica categorías multilingües (Sports/Deportes, News/Noticias, etc.) en secciones claras."""
    primary = raw_group.strip()
    if primary:
        for label, pattern in CATEGORY_RULES:
            if pattern.search(primary):
                return label
    if channel_name:
        for label, pattern in CATEGORY_RULES[:7]:
            if pattern.search(channel_name):
                return label
    if not primary or primary.lower() in ("undefined", "uncategorized", "other", "otras", "sin categoría"):
        return "General"
    return primary.split(";")[0].strip() or "General"

OTHER_LANG_NAME_RE: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pt", re.compile(r"\b(portugu[eê]s|brasil|brazil)\b", re.IGNORECASE)),
    ("fr", re.compile(r"\b(fran[cç]ais|french|france)\b", re.IGNORECASE)),
    ("de", re.compile(r"\b(deutsch|german|germany)\b", re.IGNORECASE)),
    ("it", re.compile(r"\b(italiano|italian|italy)\b", re.IGNORECASE)),
    ("tr", re.compile(r"\b(t[uü]rk|turkish|turkey)\b", re.IGNORECASE)),
    ("ar", re.compile(r"\b(arabic|[aá]rabe)\b", re.IGNORECASE)),
    ("en", re.compile(r"\b(english|ingl[eé]s)\b", re.IGNORECASE)),
)


def detect_channel_language(
    *,
    name: str,
    tvg_id: str = "",
    tvg_language: str = "",
    tvg_country: str = "",
    default_lang_code: str = "",
) -> tuple[str, str]:
    """Detecta (language_code, language_label) con máxima precisión determinista (5 capas)."""
    # Capa 1: atributo explícito tvg-language
    if tvg_language:
        first_token = re.split(r"[,;/|\s]+", tvg_language.strip().lower())[0]
        code = LANGUAGE_ALIASES.get(first_token)
        if code:
            return code, LANGUAGE_LABELS[code]

    # Capa 2: señales explícitas en nombre o tvg-id (prioriza español sobre dominio .us en canales latinos)
    combined = f"{name} {tvg_id}"
    if SPANISH_NAME_RE.search(combined):
        return "es", LANGUAGE_LABELS["es"]
    for code, pattern in OTHER_LANG_NAME_RE:
        if pattern.search(name):
            return code, LANGUAGE_LABELS[code]

    # Capa 3: código ISO-2 de país en tvg-id (ej. ClaroSports.mx@SD) o tvg-country
    country = tvg_country.strip().lower()[:2]
    if not country and tvg_id:
        match = TVG_COUNTRY_RE.search(tvg_id)
        if match:
            country = match.group(1).lower()
    if country and country in COUNTRY_TO_LANG:
        code = COUNTRY_TO_LANG[country]
        return code, LANGUAGE_LABELS[code]

    # Capa 4: idioma por defecto de la fuente (solo si la fuente es monolingüe, ej. spa.m3u / cl.m3u)
    if default_lang_code and default_lang_code in LANGUAGE_LABELS:
        return default_lang_code, LANGUAGE_LABELS[default_lang_code]

    # Capa 5: escritura Unicode del nombre
    for ch in name:
        cp = ord(ch)
        if 0x0600 <= cp <= 0x06FF:
            return "ar", LANGUAGE_LABELS["ar"]
        if 0x0400 <= cp <= 0x04FF:
            return "ru", LANGUAGE_LABELS["ru"]
        if 0x0590 <= cp <= 0x05FF:
            return "he", LANGUAGE_LABELS["he"]
        if 0x0370 <= cp <= 0x03FF:
            return "el", LANGUAGE_LABELS["el"]
        if 0xAC00 <= cp <= 0xD7AF:
            return "ko", LANGUAGE_LABELS["ko"]
        if 0x3040 <= cp <= 0x30FF:
            return "ja", LANGUAGE_LABELS["ja"]
        if 0x4E00 <= cp <= 0x9FFF:
            return "zh", LANGUAGE_LABELS["zh"]

    return "", ""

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


def parse_m3u(content: str, default_lang_code: str = "") -> list[Channel]:
    """Parsea el texto de una lista M3U/M3U8 (incluyendo #EXTVLCOPT, idioma y mirrors)."""
    channels: list[Channel] = []
    by_identity: dict[tuple[str, str], Channel] = {}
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
            raw_group = attrs.get("group-title", "")
            clean_name = name or "Canal sin nombre"
            current_meta = {
                "name": clean_name,
                "group": normalize_category_group(raw_group, clean_name),
                "logo": attrs.get("tvg-logo", ""),
                "tvg_id": attrs.get("tvg-id", ""),
                "tvg_language": attrs.get("tvg-language", ""),
                "tvg_country": attrs.get("tvg-country", ""),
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
                "tvg_language": "",
                "tvg_country": "",
            }
            identity = (meta["name"].casefold(), meta["group"].casefold())
            existing = by_identity.get(identity)
            if existing is not None:
                if line != existing.url and line not in existing.backup_urls:
                    existing.backup_urls.append(line)
            else:
                lang_code, lang_label = detect_channel_language(
                    name=meta["name"],
                    tvg_id=meta["tvg_id"],
                    tvg_language=meta["tvg_language"],
                    tvg_country=meta["tvg_country"],
                    default_lang_code=default_lang_code,
                )
                ch = Channel(
                    id=len(channels) + 1,
                    name=meta["name"],
                    url=line,
                    group=meta["group"],
                    logo=meta["logo"],
                    tvg_id=meta["tvg_id"],
                    referer=pending_referer,
                    user_agent=pending_ua,
                    language=lang_label,
                    language_code=lang_code,
                )
                channels.append(ch)
                by_identity[identity] = ch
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


def _escape_attr(value: str) -> str:
    return value.replace('"', "'").replace("\n", " ").replace("\r", " ").strip()


def export_m3u(channels: list[Channel], *, proxy_base_url: str = "") -> str:
    """Genera una lista #EXTM3U estándar compatible con VLC, Kodi, TiviMate y Smart TVs."""
    lines = ["#EXTM3U"]
    base = proxy_base_url.rstrip("/")

    for ch in channels:
        if not ch.url:
            continue
        attrs: list[str] = []
        if ch.tvg_id:
            attrs.append(f'tvg-id="{_escape_attr(ch.tvg_id)}"')
        if ch.logo:
            attrs.append(f'tvg-logo="{_escape_attr(ch.logo)}"')
        if ch.language:
            attrs.append(f'tvg-language="{_escape_attr(ch.language)}"')
        attrs.append(f'group-title="{_escape_attr(ch.group or "Sin categoría")}"')

        attr_str = " ".join(attrs)
        lines.append(f"#EXTINF:-1 {attr_str},{ch.name}")

        if base:
            lines.append(f"{base}{build_proxy_url(ch.url, ch.referer, ch.user_agent)}")
        else:
            if ch.referer:
                lines.append(f"#EXTVLCOPT:http-referrer={ch.referer}")
            if ch.user_agent:
                lines.append(f"#EXTVLCOPT:http-user-agent={ch.user_agent}")
            lines.append(ch.url)

    return "\n".join(lines) + "\n"
