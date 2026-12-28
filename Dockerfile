# Web publica de Horizonte de Gol (RNF-012, ADR-011).
# Los artefactos (modelo actual y retro) se generan en el build desde el dataset
# versionado: la imagen no descarga nada al arrancar.
# Imagenes fijadas por hash: el tag solo es informativo. Dependabot propone las nuevas.
FROM ghcr.io/astral-sh/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c AS uv

FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_NO_CACHE=1 \
    PATH="/app/.venv/bin:$PATH"

COPY --from=uv /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY config ./config
COPY data/raw ./data/raw
COPY data/torneos ./data/torneos
COPY data/destacados.yaml ./data/destacados.yaml
COPY data/destacados_congelados ./data/destacados_congelados
COPY scripts ./scripts
RUN uv sync --frozen --no-dev

# Modelo actual: corte al dia siguiente del ultimo partido del dataset.
# Modelo retro: corte el dia del partido inaugural del Mundial 2026.
# Clubes (ADR-013): mismo motor con su dataset y su config; retro al inicio de la temporada 2026.
# El guardado atomico deja los JSON en 0600: el usuario de la app tiene que poder leerlos.
RUN scripts/generar_artefactos.sh data/artifacts/actual "$(python scripts/corte_actual.py)" \
 && scripts/generar_artefactos.sh data/artifacts/retro 2026-06-11 \
 && scripts/generar_artefactos.sh data/artifacts/clubes \
      "$(python scripts/corte_actual.py data/raw/clubes/argentina.csv)" \
      data/raw/clubes/argentina.csv config/clubes.yaml \
 && scripts/generar_artefactos.sh data/artifacts/clubes_retro 2026-01-01 \
      data/raw/clubes/argentina.csv config/clubes.yaml \
 && chmod -R a+rX data/artifacts

RUN useradd --create-home --uid 10001 hdg
USER hdg

ENV HDG_PROXY_DE_CONFIANZA=1 \
    PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/salud', timeout=4)"

# Un worker (ADR-011). Sin access log de uvicorn (guarda IPs) ni proxy headers de uvicorn:
# la IP y el log los maneja el middleware de la app (RNF-013).
CMD ["sh", "-c", "exec uvicorn --factory horizonte_de_gol.web.app:app_desde_entorno --host 0.0.0.0 --port \"$PORT\" --workers 1 --no-access-log --no-proxy-headers --no-server-header"]
