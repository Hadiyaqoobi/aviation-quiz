# SkyTrivia Aviation Quiz - Production Docker Configuration
# Multi-stage build for optimized container

# ============================================
# STAGE 1: Python Backend Build
# ============================================
FROM python:3.11-slim AS python-builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

# Copy application code
COPY backend/ ./backend/

# ============================================
# STAGE 2: Go API Build
# ============================================
FROM golang:1.21-alpine AS go-builder

WORKDIR /app

# Install dependencies
RUN apk add --no-cache git

# Copy Go source
COPY go-api/ ./go-api/

# Build Go binary
WORKDIR /app/go-api
RUN CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -o skytrivi-api .

# ============================================
# STAGE 3: Frontend Build
# ============================================
FROM node:20-alpine AS frontend-builder

WORKDIR /app

# Copy frontend files
COPY frontend/ ./frontend/
COPY typescript-client/ ./typescript-client/

# Build TypeScript client (if needed)
WORKDIR /app/typescript-client
RUN npm install && npm run build 2>/dev/null || true

# ============================================
# STAGE 4: Production Image
# ============================================
FROM python:3.11-slim AS production

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=5000 \
    GO_PORT=8080

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    nginx \
    supervisor \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy Python dependencies and app
COPY --from=python-builder /root/.local /root/.local
COPY --from=python-builder /app/backend ./backend

# Copy Go binary
COPY --from=go-builder /app/go-api/skytrivi-api ./go-api/

# Copy frontend
COPY --from=frontend-builder /app/frontend ./frontend

# Copy configuration files
COPY docker/nginx.conf /etc/nginx/nginx.conf
COPY docker/supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Make sure scripts in .local are usable
ENV PATH=/root/.local/bin:$PATH

# Create necessary directories
RUN mkdir -p /var/log/supervisor /var/run

# Expose ports
EXPOSE 80 5000 8080

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost/api/health || exit 1

# Start supervisor
CMD ["/usr/bin/supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
