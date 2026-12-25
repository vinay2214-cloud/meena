# Build from the repo root, because the server reads content/:
#   docker build -f server/Dockerfile -t meena-server .
FROM ghcr.io/astral-sh/uv:0.11.28 AS uv

FROM python:3.12-slim
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /srv/server
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
COPY server/pyproject.toml server/uv.lock server/.python-version ./
RUN uv sync --locked --no-dev
# Explicit mode: a checkout on exFAT has owner-only files, which the non-root user could not read.
COPY --chmod=755 content /srv/content
COPY --chmod=755 server/app ./app
# The database lives in a directory the non-root user owns; mount a volume here to keep it.
RUN useradd --system --no-create-home meena && install -d -o meena -g meena /srv/data
ENV DATABASE_PATH=/srv/data/meena.db
USER meena
ENV PATH="/srv/server/.venv/bin:$PATH"
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
