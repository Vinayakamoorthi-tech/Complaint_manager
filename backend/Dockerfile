# Build from the repository root so trained ML artifacts are included:
#   docker build -f backend/Dockerfile -t smart-complaint-backend .

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FLASK_ENV=production \
    PYTHONPATH=/app:/app/backend \
    ML_MODELS_DIR=/app/ml/models \
    UPLOAD_FOLDER=/app/backend/uploads

WORKDIR /app/backend

# Create an unprivileged runtime user.
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser

# Install Python dependencies first for better layer caching.
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend application source and required ML runtime artifacts only.
COPY backend /app/backend
COPY ml/preprocess.py /app/ml/preprocess.py
COPY ml/models /app/ml/models

# Ensure uploads directory exists and is writable by the non-root user.
RUN mkdir -p /app/backend/uploads \
    && touch /app/ml/__init__.py \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--timeout", "60", "--no-control-socket", "run:app"]
