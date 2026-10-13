# syntax=docker/dockerfile:1
# ------------------------------------------------------------------------------
# Stage 1: Build & Dependencies
# ------------------------------------------------------------------------------
FROM python:3.11-slim-bookworm AS builder

WORKDIR /build

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
# Install dependencies into virtual environment
RUN pip install --no-cache-dir --upgrade pip wheel && \
    pip install --no-cache-dir -r requirements.txt

# ------------------------------------------------------------------------------
# Stage 2: Production Distroless/Slim Runtime
# ------------------------------------------------------------------------------
FROM python:3.11-slim-bookworm AS runtime

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CUDA_VISIBLE_DEVICES="" \
    PATH="/opt/venv/bin:$PATH"

# Install only minimal runtime shared libraries (OpenMP for LightGBM/XGBoost, curl for healthcheck)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create dedicated unprivileged user and group
RUN groupadd -g 10001 carbonq && \
    useradd -u 10001 -g carbonq -s /sbin/nologin -d /app carbonq

# Copy compiled virtualenv from builder stage
COPY --from=builder --chown=carbonq:carbonq /opt/venv /opt/venv

# Copy application source code
COPY --chown=carbonq:carbonq . /app

# Ensure data and cache directories exist and belong to carbonq
RUN mkdir -p /app/data /app/results && \
    chown -R carbonq:carbonq /app

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://127.0.0.1:8000/health/live || exit 1

CMD ["uvicorn", "carbonq.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
