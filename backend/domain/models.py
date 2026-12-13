from dataclasses import asdict, dataclass, field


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

    def to_dict(self) -> dict:
        return asdict(self)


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
        data = asdict(self)
        if self.kind != "local":
            data.pop("path", None)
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
        return asdict(self)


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
