FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install runtime dependencies first for better layer caching.
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Copy the application source.
COPY src ./src
COPY templates ./templates
COPY static ./static
COPY data ./data

# Writable location for the SQLite database and uploaded receipts.
RUN mkdir -p /app/output && \
    useradd --create-home --uid 10001 appuser && \
    chown -R appuser:appuser /app
USER appuser

ENV GST_DATABASE_URL=sqlite:////app/output/app.db \
    GST_UPLOAD_DIR=/app/output/uploads

EXPOSE 8000

# GST_SECRET_KEY must be provided at runtime in production.
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
