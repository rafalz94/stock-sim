FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps: build-essential only if compiling; torch wheels are prebuilt.
RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip \
 && pip install --index-url https://download.pytorch.org/whl/cpu torch==2.3.0 \
 && pip install -r requirements.txt

# Create a non-root user for container runtime hardening.
RUN adduser --disabled-password --gecos "" appuser

COPY --chown=appuser:appuser app ./app
# Copy pre-trained LSTM weights (models/ directory is committed in the repo;
# if weights are absent at runtime, Predictor safely falls back to momentum baseline).
COPY --chown=appuser:appuser models ./models

USER appuser

EXPOSE 8082

HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=3 \
  CMD curl -fsS http://localhost:8082/health || exit 1

CMD ["python", "-m", "app.main"]
