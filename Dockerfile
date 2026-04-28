# ── Stage 1: build frontend ───────────────────────────────────────────────────
FROM node:20-slim AS frontend-build
WORKDIR /build

COPY frontend/package*.json ./
RUN npm ci --prefer-offline

COPY frontend/ ./
RUN npm run build          # outputs to /build/dist


# ── Stage 2: Python runtime ───────────────────────────────────────────────────
FROM python:3.10-slim AS runtime
WORKDIR /app

# Build deps: gcc for native extensions, libgomp1 for LLVM/numba
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libgomp1 tk && \
    rm -rf /var/lib/apt/lists/*

# Install PyTorch CPU wheel first (not on PyPI — hosted by pytorch.org)
RUN pip install --no-cache-dir \
    torch==2.2.0+cpu \
    --index-url https://download.pytorch.org/whl/cpu

# Install remaining dependencies (pip sees torch already satisfied, skips it)
COPY backend/requirements.txt ./
RUN grep -v "^torch==" requirements.txt | \
    pip install --no-cache-dir -r /dev/stdin

# Application code
COPY backend/app ./app
COPY backend/tests/fixtures ./tests/fixtures

# React build output — FastAPI will serve this as static files
COPY --from=frontend-build /build/dist ./static

# Cloud Run injects PORT (default 8080)
ENV PORT=8080
EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port $PORT"]
