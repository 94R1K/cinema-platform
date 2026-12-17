FROM python:3.14.7-slim-trixie AS builder

WORKDIR /build

ARG POETRY_VERSION=2.5.1

ENV POETRY_NO_INTERACTION=1

RUN pip install --no-cache-dir "poetry==${POETRY_VERSION}" \
    && python -m venv /opt/venv

ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    POETRY_VIRTUALENVS_CREATE=false

COPY pyproject.toml poetry.lock ./

RUN poetry install --only main --no-root


FROM python:3.14.7-slim-trixie AS runtime

WORKDIR /app

ENV VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    WEB_CONCURRENCY=2

COPY --from=builder /opt/venv /opt/venv
COPY src/ /app/

RUN chmod +x /app/start.sh
ENTRYPOINT ["/app/start.sh"]

FROM runtime AS development
CMD ["python", "-m", "uvicorn", "main:fastapi_app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/auth", "--reload"]

FROM runtime AS production
CMD ["python", "-m", "uvicorn", "main:fastapi_app", "--host", "0.0.0.0", "--port", "8000", "--root-path", "/auth"]
