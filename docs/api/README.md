# API

All public endpoints are versioned below `/api/v1/`.

| Area | Route |
| --- | --- |
| Authentication | `/auth/register/`, `/auth/token/`, `/auth/token/refresh/`, `/auth/me/`, `/auth/logout/`, `/auth/change-password/`, `/auth/password-reset/request/`, `/auth/password-reset/confirm/` |
| Restaurants | `/restaurants/` |
| Menu | `/menu/` |
| Tables | `/tables/` |
| Reservations | `/reservations/` |
| Orders | `/orders/` |
| Inventory | `/inventory/` |
| Reports | `/reports/` |

Register with `email`, `password`, and optional names. Obtain an access/refresh JWT pair with email and password; pass the access token as `Authorization: Bearer <access>`. Refresh tokens rotate and are blacklisted after use. Logout blacklists its submitted refresh token.

`/auth/me/` returns only safe user profile fields. Password changes and completed password resets revoke outstanding refresh tokens. Password-reset requests always return the same response, whether or not the email exists; delivery currently uses Django's configured email backend through the notification abstraction.

Domain route placeholders require JWT authentication and return `501` until business APIs are implemented. `/health/live` is process-only; `/health/ready` validates database connectivity.
