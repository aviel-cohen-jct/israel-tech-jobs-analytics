# The jobmarket app (API, collect, transform) in a container.
# Used by docker-compose.yml: `docker compose up` starts the database and the API.

FROM python:3.13-slim

# uv, the same tool used in development and CI; exact versions come from uv.lock.
COPY --from=ghcr.io/astral-sh/uv:0.9.24 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 1. Dependencies first: this layer is reused as long as uv.lock does not change.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project

# 2. The project itself. config/ is read relative to /app (e.g. config/companies.yaml).
COPY src ./src
COPY config ./config
COPY migrations ./migrations
COPY alembic.ini ./
RUN uv sync --locked --no-dev

ENV PATH="/app/.venv/bin:$PATH"

# Do not run as root inside the container.
RUN useradd --create-home appuser
USER appuser

# Every start brings the database schema up to date, then runs the given command.
ENTRYPOINT ["sh", "-c", "alembic upgrade head && exec \"$@\"", "--"]
CMD ["jobmarket", "api", "--host", "0.0.0.0"]
