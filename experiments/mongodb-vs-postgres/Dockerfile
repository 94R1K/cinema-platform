FROM python:3.13-slim-trixie

ARG POETRY_VERSION=2.5.3

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    POETRY_NO_INTERACTION=1 \
    POETRY_VIRTUALENVS_IN_PROJECT=true

WORKDIR /workspace

RUN pip install --no-cache-dir "poetry==${POETRY_VERSION}"

COPY . .

RUN poetry install --only main --no-root --no-ansi

ENV PATH="/workspace/.venv/bin:${PATH}"

RUN mkdir -p /workspace/results

ENTRYPOINT ["python", "-m", "app.cli"]
CMD ["--help"]
