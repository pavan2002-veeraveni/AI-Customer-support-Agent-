# CloudPulse AI Customer Support Agent — Backend Dockerfile
FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install Python deps + PostgreSQL driver for Compose/production DB
COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt psycopg2-binary==2.9.10

# Copy application, migrations, seed data, and Topic 8 CLI wrappers
COPY backend/ ./backend/
COPY database/ ./database/
COPY kb.py ticket_tools.py policy.py agent_support.py eval_support.py ./

# Create non-root runtime user and ensure writable persistence dirs
RUN useradd --create-home appuser \
    && mkdir -p /app/backend/data /app/backend/audit /app/backend/traces \
    && chown -R appuser:appuser /app

USER appuser
WORKDIR /app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1

CMD ["sh", "-c", "python ../database/migrations/migrate.py && python ../database/seed/seed_data.py && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
