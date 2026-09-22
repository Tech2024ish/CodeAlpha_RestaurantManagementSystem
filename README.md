# Restaurant Management System

A Django modular monolith foundation for restaurant operations. It uses Django REST Framework, JWT authentication, PostgreSQL, and explicit domain boundaries.

## Quick start

Copy `.env.example` to `.env`, choose a strong `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`, then run:

```bash
docker compose up --build
```

The API is served at `http://localhost:8000/api/v1/`. Health probes are available at `/health/live` and `/health/ready`. Identity endpoints provide email registration, JWT login/refresh, logout revocation, current-user lookup, password changes, and password-reset foundations.

For local development, install the `dev` extras and run `python backend/manage.py migrate` followed by `python backend/manage.py runserver`. PostgreSQL connection values are supplied exclusively by environment variables.

## Verification

```bash
python backend/manage.py check
python backend/manage.py test
ruff check .
mypy backend
```

## Design

Each domain owns its HTTP boundary, application services, read selectors, and domain-specific policies. Cross-domain infrastructure belongs in `backend/infrastructure`; generic utilities belong in `backend/common`. This repository intentionally provides a foundation and route contracts, not CRUD or business workflows.

See [architecture documentation](docs/architecture/system-overview.md) and the [API guide](docs/api/README.md).
