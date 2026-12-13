import os
from dataclasses import dataclass


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True, slots=True)
class Settings:
    allow_private_proxy: bool = False
    cors_origins: tuple[str, ...] = ("*",)
    max_upload_bytes: int = 15 * 1024 * 1024  # 15 MB

    @classmethod
    def from_env(cls) -> "Settings":
        origins_raw = os.getenv("IPTV_CORS_ORIGINS", "*").strip()
        origins = tuple(o.strip() for o in origins_raw.split(",") if o.strip()) or ("*",)
        max_mb = int(os.getenv("IPTV_MAX_UPLOAD_MB", "15"))
        return cls(
            allow_private_proxy=_env_bool("IPTV_ALLOW_PRIVATE_PROXY", default=False),
            cors_origins=origins,
            max_upload_bytes=max(1, max_mb) * 1024 * 1024,
        )
