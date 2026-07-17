# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build
COPY pyproject.toml constraints.txt README.md ./
COPY src ./src
RUN python -m pip wheel --constraint constraints.txt --wheel-dir /wheels .

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system yani && useradd --system --gid yani --create-home yani
WORKDIR /app
COPY --from=builder /wheels /wheels
RUN python -m pip install /wheels/* && rm -rf /wheels
COPY alembic.ini ./
COPY migrations ./migrations
USER yani

EXPOSE 8000
CMD ["uvicorn", "yani_backend.bootstrap:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
