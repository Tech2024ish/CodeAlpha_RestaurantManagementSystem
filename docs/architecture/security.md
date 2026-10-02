# Security

The API uses email-based JWT authentication. Access and refresh lifetimes are environment-configured; refresh tokens rotate and are blacklistable. Logout blacklists refresh tokens, and password changes/resets revoke outstanding refresh tokens. Secrets and database credentials are environment supplied. Authorization policies live beside the owning domain.

Production settings reject debug mode, placeholder/low-entropy secret keys, non-PostgreSQL databases, default credentials, local database hosts, wildcard/local allowed hosts, and non-HTTPS/local CSRF trusted origins. They enable TLS redirects, secure session and CSRF cookies, HSTS, content-type sniffing protection, frame denial, and a restrictive Permissions-Policy response header. CORS middleware is not installed, so the API does not grant cross-origin browser access by default.

Unexpected API exceptions are logged server-side with request correlation and return a generic 500 response. JSON logs redact common credential/token fields and bearer/JWT values. Request IDs are bounded/validated before reflection and are propagated into log context. `/health/live` checks only that the application can respond; `/health/ready` checks PostgreSQL and returns a generic 503 when it is unavailable.
