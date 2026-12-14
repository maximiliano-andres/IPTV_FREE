# ==============================================================================
# Stage 1: Frontend React + TypeScript + Rust SWC builder
# ==============================================================================
FROM node:22-alpine AS frontend-builder

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build

# ==============================================================================
# Stage 2: Backend Python + uv dependency builder (solo prod, sin dev tools)
# ==============================================================================
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS backend-builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# ==============================================================================
# Stage 3: Runtime mínimo de alto rendimiento (Granian ASGI en Rust + uvloop)
# ==============================================================================
FROM python:3.12-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    IPTV_CORS_ORIGINS="http://localhost:8000,http://127.0.0.1:8000" \
    IPTV_ALLOW_PRIVATE_PROXY="false" \
    IPTV_MAX_UPLOAD_MB="15" \
    IPTV_RATE_LIMIT_PER_MIN="600" \
    IPTV_VERIFY_TLS="false"

WORKDIR /app

# Usuario sin privilegios
RUN groupadd --system appuser && useradd --system --gid appuser appuser

# Copiar entorno precompilado, código backend y build estático de React
COPY --from=backend-builder /app/.venv /app/.venv
COPY backend/ ./backend/
COPY main.py ./main.py
COPY scripts/ ./scripts/
COPY playlists/ ./playlists/
COPY --from=frontend-builder /frontend/dist ./frontend/dist

RUN chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

# 1 worker ASGI para mantener consistente el estado/caché en memoria + 4 hilos Tokio en Rust
CMD ["granian", "--interface", "asgi", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--runtime-threads", "4", "--loop", "uvloop", "--http", "auto", "--backpressure", "256", "main:app"]
