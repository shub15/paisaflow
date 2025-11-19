# ======================
# Builder stage
# ======================
FROM python:3.11-slim as builder

WORKDIR /app

# Install only what's needed to build wheels
RUN apt-get update && apt-get install -y \
    gcc g++ libpq-dev poppler-utils \
    && rm -rf /var/lib/apt/lists/*

# Copy ONLY requirements first (cache layer)
COPY requirements.txt .

RUN pip install --upgrade pip && \
    pip install --prefix=/install -r requirements.txt


# ======================
# Production stage
# ======================
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Runtime deps only
RUN apt-get update && apt-get install -y \
    postgresql-client libpq-dev poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application code LAST (cache preserved)
COPY . .

# Create non-root user
RUN useradd -m -u 1000 paisaflow && \
    mkdir -p /app/logs /app/ml/saved_models /app/ml/checkpoints && \
    chown -R paisaflow:paisaflow /app
USER paisaflow

EXPOSE 8000
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}
