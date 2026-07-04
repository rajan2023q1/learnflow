# LearnFlow backend — FastAPI on Google Cloud Run.
# Build context is the backend/ directory.
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so the layer is cached across code-only changes.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Application code.
COPY . .

# Documentation only — Cloud Run injects the real port via $PORT.
EXPOSE 8000

# Honor Cloud Run's $PORT (defaults to 8000 for local runs). `exec` makes
# uvicorn PID 1 so it receives SIGTERM for graceful shutdown.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
