# Production Release Checklist

Complete this checklist for each production release. It is a release gate, not a substitute for environment-specific infrastructure, backup, and access-control procedures.

## Configuration

- [ ] Production settings validated at startup.
- [ ] Secrets configured externally; no `.env` or credentials committed or baked into the image.
- [ ] `DEBUG` disabled.
- [ ] PostgreSQL configured with non-default credentials and TLS.
- [ ] Real `ALLOWED_HOSTS` configured.
- [ ] HTTPS and trusted origins/proxy settings reviewed; no wildcard CORS is enabled.
- [ ] Secure cookies and HSTS settings reviewed for the deployment topology.

## Database

- [ ] PostgreSQL reachable from the application runtime.
- [ ] A recoverable database backup is available under the database operator's policy.
- [ ] Release migrations reviewed and applied as a controlled one-off task.
- [ ] No pending model migrations remain.

## Runtime

- [ ] Docker image builds from the reviewed commit.
- [ ] Web container is healthy and runs as non-root.
- [ ] PostgreSQL is healthy.
- [ ] Gunicorn is the production server; Django `runserver` is not used for production traffic.
- [ ] HTTPS ingress/proxy is configured before redirects are enabled.

## Application smoke checks

- [ ] Authentication responds correctly.
- [ ] Restaurant RBAC and tenant isolation work.
- [ ] Orders are accessible to authorized restaurant roles.
- [ ] Payment summary and payment access work as authorized.
- [ ] Reports and analytics are accessible to authorized roles.
- [ ] CSV export returns an attachment with expected data/headers.
- [ ] Inventory access respects role and restaurant scope.
- [ ] Audit trail is readable only by authorized restaurant roles.
- [ ] No real payment-provider transaction is part of the smoke test.

## Operations

- [ ] `/health/live` returns HTTP 200.
- [ ] `/health/ready` returns HTTP 200 after the database is ready.
- [ ] Logs include request IDs and do not expose tokens, passwords, or database credentials.
- [ ] Rollback image and database recovery considerations have been reviewed.

## Automated verification

- [ ] Local tests pass.
- [ ] PostgreSQL-backed tests pass, including concurrency tests.
- [ ] Django system check passes.
- [ ] Migration check passes.
- [ ] Ruff passes.
- [ ] Ruff format check passes.
- [ ] Mypy passes.
- [ ] `git diff --check` passes.
- [ ] Docker Compose configuration validates.

See [deployment.md](deployment.md) for required environment variables, build/migration commands, health behavior, rollout sequence, and rollback guidance.
