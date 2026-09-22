# Identity

Owns authentication and identity-facing authorization policies.

The domain provides an email-based custom user model, registration, SimpleJWT access/refresh tokens, token rotation and blacklist-backed logout, current-user retrieval, password change, and password-reset request/confirmation. Passwords use Django password hashers and validators. Reset requests do not disclose account existence, and passwords, token values, and password hashes are never returned by API user responses.

No restaurant tenancy or restaurant-role policy is implemented here; those concerns remain separated for Phase 2.
