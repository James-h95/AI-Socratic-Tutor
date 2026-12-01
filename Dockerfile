# One image serves both the API and the built React app (docs/DECISIONS.md D9).

# --- Stage 1: build the frontend --------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Stage 2: Python runtime ------------------------------------------------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ backend/
COPY data/ data/
COPY --from=frontend /app/frontend/dist frontend/dist

WORKDIR /app/backend
# Collect admin static files at build time (a dummy key is fine for this step).
RUN DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput

# The host sets $PORT. --proxy-headers: trust X-Forwarded-* from the host's proxy.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec uvicorn config.asgi:application --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
