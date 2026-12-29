# Read-only private migration smoke, not a production deployment.
FROM python:3.12.10-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY deploy/railway-smoke/requirements.lock.txt /app/deploy/railway-smoke/requirements.lock.txt
RUN pip install --no-cache-dir -r deploy/railway-smoke/requirements.lock.txt && pip check
COPY . /app
# Requires explicit CIKGULAJU_RAILWAY_SMOKE_ONLY=1 in a NEW environment.
# No credentials, no public networking, no auto deploy from production.
CMD ["sh", "-c", "exec gunicorn --workers 1 --bind 0.0.0.0:${PORT:-8000} 'tools.railway_private_smoke:create_app()'"]
