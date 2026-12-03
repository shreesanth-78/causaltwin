# CausalTwin API image. Build from the repository root (the evaluation reports are copied in):
#   docker build -f backend/Dockerfile -t causaltwin-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# LightGBM needs the OpenMP runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependencies first (from a throwaway stub package) so code changes reuse this layer.
COPY backend/pyproject.toml backend/README.md /tmp/deps/
RUN mkdir -p /tmp/deps/causaltwin && touch /tmp/deps/causaltwin/__init__.py \
    && pip install /tmp/deps && pip uninstall -y causaltwin && rm -rf /tmp/deps

# The package itself, built from a clean directory.
COPY backend/pyproject.toml backend/README.md /tmp/src/
COPY backend/causaltwin /tmp/src/causaltwin
RUN pip install --no-deps /tmp/src && rm -rf /tmp/src \
    && python -c "import causaltwin, causaltwin.api.main; print('causaltwin', causaltwin.__version__)"

COPY evaluation /app/evaluation

# A fixed non-root UID (1000), which also suits hosts that run containers as that user.
RUN useradd --create-home --uid 1000 causaltwin \
    && mkdir -p /data/cache \
    && chown causaltwin /data/cache \
    && chmod 0777 /data/cache
USER causaltwin

# Reports and the learned-model cache live outside the installed package.
ENV EVALUATION_DIR=/app/evaluation \
    CACHE_DIR=/data/cache \
    WARMUP=none

# Learn the live-session model and its interval ensemble at build time (full|fast|both|none)
# so a fresh container serves sessions at once instead of learning on first use; the cache
# key includes a fingerprint of the code, so a rebuilt image never reuses a stale model.
ARG PREBUILD_MODEL=full
RUN case "$PREBUILD_MODEL" in \
      none) echo "no model prebuilt" ;; \
      *) python -W ignore -m causaltwin.api.learned "$PREBUILD_MODEL" ;; \
    esac

# Hosts such as Render pass the port in $PORT; 8000 otherwise (Docker Compose, local runs).
ENV PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
    CMD python -c "import os, sys, urllib.request; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/api/health', timeout=4).status == 200 else 1)"

CMD ["sh", "-c", "exec uvicorn causaltwin.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
