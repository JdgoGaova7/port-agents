FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.11.28 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
COPY results ./results
RUN useradd --uid 10001 app
USER 10001
EXPOSE 8001
CMD ["/app/.venv/bin/uvicorn", "port_agents.entrypoints.api:app", "--host", "0.0.0.0", "--port", "8001"]
