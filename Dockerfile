FROM ghcr.io/astral-sh/uv:0.10.4 AS uv
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY --chmod=644 pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY --chmod=u=rwX,go=rX src/ src/
COPY --chmod=u=rwX,go=rX alembic/ alembic/
COPY --chmod=644 alembic.ini ./

RUN useradd --no-create-home appuser
USER appuser

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/live', timeout=3).close()"]

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
