import os
from dataclasses import dataclass

DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True, slots=True)
class Settings:
    allow_private_proxy: bool = False
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    max_upload_bytes: int = 15 * 1024 * 1024  # 15 MB
    api_token: str = ""
    rate_limit_per_min: int = 600
    verify_tls: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        origins_raw = os.getenv("IPTV_CORS_ORIGINS", "").strip()
        if origins_raw:
            origins = tuple(o.strip() for o in origins_raw.split(",") if o.strip()) or DEFAULT_CORS_ORIGINS
        else:
            origins = DEFAULT_CORS_ORIGINS
        max_mb = int(os.getenv("IPTV_MAX_UPLOAD_MB", "15"))
        rate_limit = int(os.getenv("IPTV_RATE_LIMIT_PER_MIN", "600"))
        return cls(
            allow_private_proxy=_env_bool("IPTV_ALLOW_PRIVATE_PROXY", default=False),
            cors_origins=origins,
            max_upload_bytes=max(1, max_mb) * 1024 * 1024,
            api_token=os.getenv("IPTV_API_TOKEN", "").strip(),
            rate_limit_per_min=max(0, rate_limit),
            verify_tls=_env_bool("IPTV_VERIFY_TLS", default=False),
        )
