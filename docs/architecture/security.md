# Security

The API uses email-based JWT authentication. Access and refresh lifetimes are environment-configured; refresh tokens rotate and are blacklistable. Logout blacklists refresh tokens, and password changes/resets revoke outstanding refresh tokens. Secrets and database credentials are environment supplied. Authorization policies live beside the owning domain.
