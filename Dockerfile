# Container build definition for DIGITWIN Technical Pilot & Linux OR-Tools MIP Solver
FROM python:3.11-slim

WORKDIR /app

# Install runtime utilities & C++ stdlib needed for OR-Tools native CBC solver on Linux
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source & prepare non-root persistent data volume
COPY . .
RUN useradd -m -u 10001 digitwin \
    && mkdir -p /app/data /app/backups \
    && chown -R digitwin:digitwin /app

USER digitwin

EXPOSE 8000

ENV HOST=0.0.0.0
ENV PORT=8000
ENV UVICORN_WORKERS=2
ENV SQLITE_DB_PATH=/app/data/digitwin.db

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD sh -c 'curl -f "http://localhost:${PORT:-8000}/api/health/live" || exit 1'

CMD ["sh", "-c", "uvicorn main:app --host ${HOST:-0.0.0.0} --port ${PORT:-8000} --workers ${UVICORN_WORKERS:-2}"]
