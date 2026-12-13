import copy
import re
from pathlib import Path

import orjson

from backend.domain.models import PlaylistSource


class JsonSourceRepository:
    """Adaptador de salida: persiste fuentes IPTV en JSON con orjson (Rust) y caché mtime."""

    def __init__(self, sources_file: Path) -> None:
        self._file = sources_file
        self._cached_mtime_ns: int | None = None
        self._cached_data: dict | None = None

    def _read(self) -> dict:
        if not self._file.exists():
            self._cached_mtime_ns = None
            self._cached_data = None
            return {"active_source_id": "", "sources": []}

        mtime_ns = self._file.stat().st_mtime_ns
        if self._cached_data is not None and self._cached_mtime_ns == mtime_ns:
            return copy.deepcopy(self._cached_data)

        parsed: dict = orjson.loads(self._file.read_bytes())
        self._cached_mtime_ns = mtime_ns
        self._cached_data = parsed
        return copy.deepcopy(parsed)

    def _write(self, data: dict) -> None:
        self._file.parent.mkdir(parents=True, exist_ok=True)
        payload = orjson.dumps(data, option=orjson.OPT_INDENT_2) + b"\n"
        self._file.write_bytes(payload)
        self._cached_mtime_ns = self._file.stat().st_mtime_ns
        self._cached_data = copy.deepcopy(data)

    def list_all(self) -> tuple[str, list[PlaylistSource]]:
        cfg = self._read()
        sources = [PlaylistSource.from_dict(s) for s in cfg.get("sources", [])]
        return str(cfg.get("active_source_id", "")), sources

    def get_by_id(self, source_id: str) -> PlaylistSource | None:
        _, sources = self.list_all()
        for src in sources:
            if src.id == source_id:
                return src
        return None

    def set_active(self, source_id: str) -> None:
        cfg = self._read()
        cfg["active_source_id"] = source_id
        self._write(cfg)

    def add_custom(self, name: str, url: str, category: str) -> PlaylistSource:
        cfg = self._read()
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "custom"
        existing_ids = {s.get("id") for s in cfg.get("sources", [])}
        source_id = f"custom_{slug}"
        idx = 2
        while source_id in existing_ids:
            source_id = f"custom_{slug}_{idx}"
            idx += 1

        new_src = PlaylistSource(
            id=source_id,
            name=name.strip(),
            category=category.strip() or "Mis Listas",
            kind="url",
            url=url.strip(),
            custom=True,
        )
        cfg.setdefault("sources", []).insert(0, new_src.to_dict())
        cfg["active_source_id"] = new_src.id
        self._write(cfg)
        return new_src

    def delete(self, source_id: str) -> bool:
        cfg = self._read()
        sources = cfg.get("sources", [])
        remaining = [s for s in sources if s.get("id") != source_id]
        if len(remaining) == len(sources):
            return False
        cfg["sources"] = remaining
        if cfg.get("active_source_id") == source_id:
            cfg["active_source_id"] = remaining[0]["id"] if remaining else ""
        self._write(cfg)
        return True
