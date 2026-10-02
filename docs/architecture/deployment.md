# Deployment

Docker Compose is the local development environment: it loads `.env`, waits for PostgreSQL health, applies migrations, and starts Django's development server. The built image itself runs as a non-root user, includes a process liveness check, and defaults to Gunicorn for WSGI deployments.

Production must use `DJANGO_SETTINGS_MODULE=config.settings.production` and explicitly configure:

- `DJANGO_SECRET_KEY`: a unique, high-entropy value of at least 50 characters;
- `DJANGO_DEBUG=false` and `DJANGO_ALLOWED_HOSTS` with real hostnames (no wildcard or local/test hosts);
- `DB_ENGINE=django.db.backends.postgresql` and explicit `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and `POSTGRES_PORT` values;
- `POSTGRES_SSLMODE` (defaults to `require`) and `DB_CONN_MAX_AGE` (defaults to 60 seconds);
- optional `DJANGO_CSRF_TRUSTED_ORIGINS` as comma-separated HTTPS origins for trusted browser origins.

Production settings fail during startup when required values are missing or development defaults are used. HTTPS redirect, secure session/CSRF cookies, and one-year HSTS are enabled. When TLS terminates at a reverse proxy, set `DJANGO_TRUST_PROXY_SSL_HEADER=true` only when that proxy overwrites and sanitizes `X-Forwarded-Proto`. Keep `.env.example` development-only and never use its placeholders in production.

The Compose command intentionally remains development-oriented and runs migrations before Django's development server. Production deployments should run migrations as a controlled release step and start the image's Gunicorn command; do not use `runserver` for production traffic.
