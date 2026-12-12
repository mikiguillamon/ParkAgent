FROM python:3.14-slim-bookworm AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache

FROM python:3.14-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 parkagent && useradd --no-create-home --uid 10001 --gid 10001 parkagent
WORKDIR /app
ENV PATH="/app/.venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=dependencies /app/.venv .venv/
COPY services/ services/
COPY docs/auditoria/ docs/auditoria/
COPY Data/Pre/ Data/Pre/
COPY deploy/ deploy/
RUN test ! -f docs/auditoria/parkings/2026-12-12/operadores.json \
 && test ! -f docs/auditoria/parkings/2026-12-12/area.json \
 && mkdir -p /var/lib/parkagent && chown 10001:10001 /var/lib/parkagent \
 && for sub in raw derived review updates; do ln -s "/var/lib/parkagent/$sub" "Data/$sub"; done
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --start-period=35s --interval=30s --timeout=6s --retries=3 CMD curl -fsS http://127.0.0.1:8080/healthz || exit 1
CMD ["python", "-m", "services.delivery.server"]
