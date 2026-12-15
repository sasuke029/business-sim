# business-sim API and worker. Build: docker compose build
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

# a non-root user runs the app
RUN useradd --create-home --uid 10001 app
COPY --chown=app:app src/ src/
COPY --chown=app:app config/ config/
COPY --chown=app:app alembic/ alembic/
COPY --chown=app:app alembic.ini .
COPY --chown=app:app data/processed/agents.csv data/processed/personas.jsonl data/processed/
COPY --chown=app:app data/processed/suburbs/ data/processed/suburbs/
COPY --chown=app:app docker/entrypoint.sh /entrypoint.sh
RUN sed -i "s/\r$//" /entrypoint.sh && chmod +x /entrypoint.sh
USER app

EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2", "--proxy-headers"]
