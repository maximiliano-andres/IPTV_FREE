from pydantic import BaseModel


class PlaylistUrlRequest(BaseModel):
    url: str


class NewSourceRequest(BaseModel):
    name: str
    url: str
    category: str = "Mis Listas"


class XtreamCatalogRequest(BaseModel):
    server: str
    username: str
    password: str
    content_type: str = "live"  # live | vod | series


class XtreamSeriesRequest(BaseModel):
    server: str
    username: str
    password: str
