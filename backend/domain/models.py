from dataclasses import dataclass, field


@dataclass(slots=True)
class Channel:
    id: int
    name: str
    url: str
    group: str = "Sin categoría"
    logo: str = ""
    tvg_id: str = ""
    referer: str = ""
    user_agent: str = ""
    kind: str = "live"  # live | vod | series
    language: str = ""
    language_code: str = ""
    backup_urls: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "group": self.group,
            "logo": self.logo,
            "tvg_id": self.tvg_id,
            "referer": self.referer,
            "user_agent": self.user_agent,
            "kind": self.kind,
            "language": self.language,
            "language_code": self.language_code,
            "backup_urls": self.backup_urls,
        }


@dataclass(slots=True)
class PlaylistSource:
    id: str
    name: str
    category: str = "Otras"
    kind: str = "url"  # url | local
    url: str = ""
    path: str = ""
    custom: bool = False

    def to_dict(self) -> dict:
        data: dict = {
            "id": self.id,
            "name": self.name,
            "category": self.category,
            "kind": self.kind,
            "url": self.url,
            "custom": self.custom,
        }
        if self.kind == "local":
            data["path"] = self.path
        return data

    @classmethod
    def from_dict(cls, data: dict) -> "PlaylistSource":
        return cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "")),
            category=str(data.get("category", "Otras")),
            kind=str(data.get("kind", "url")),
            url=str(data.get("url", "")),
            path=str(data.get("path", "")),
            custom=bool(data.get("custom", False)),
        )


@dataclass(slots=True)
class Episode:
    id: str | int | None
    episode_num: int | str | None
    title: str
    url: str

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "episode_num": self.episode_num,
            "title": self.title,
            "url": self.url,
        }


@dataclass(slots=True)
class SeriesDetails:
    title: str
    plot: str = ""
    cover: str = ""
    seasons: dict[str, list[Episode]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "plot": self.plot,
            "cover": self.cover,
            "seasons": {
                k: [ep.to_dict() for ep in eps] for k, eps in self.seasons.items()
            },
        }
