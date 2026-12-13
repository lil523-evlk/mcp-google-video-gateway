FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OAUTH_RUNTIME_DIR=/tmp/mcp-oauth \
    VIDEO_RUNTIME_DIR=/tmp/mcp-video

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg python3-opencv libgl1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
RUN chmod +x scripts/bootstrap_oauth.py \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /tmp/mcp-oauth /tmp/mcp-video \
    && chown -R appuser:appuser /app /tmp/mcp-oauth /tmp/mcp-video

USER appuser
EXPOSE 8000

CMD ["sh", "-c", "python scripts/bootstrap_oauth.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
