class DomainError(Exception):
    """Error base del dominio."""


class ValidationError(DomainError):
    """Datos de entrada inválidos (HTTP 400)."""


class NotFoundError(DomainError):
    """Recurso no encontrado (HTTP 404)."""


class EmptyPlaylistError(DomainError):
    """La fuente o archivo no contiene canales M3U válidos (HTTP 422)."""


class UpstreamError(DomainError):
    """Error al comunicarse con un servidor externo de IPTV/Xtream (HTTP 502)."""
