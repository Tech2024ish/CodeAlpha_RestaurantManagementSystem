# API

All public endpoints are versioned below `/api/v1/`.

| Area | Route |
| --- | --- |
| Authentication | `/auth/register/`, `/auth/token/`, `/auth/token/refresh/`, `/auth/me/`, `/auth/logout/`, `/auth/change-password/`, `/auth/password-reset/request/`, `/auth/password-reset/confirm/` |
| Restaurants | `/restaurants/` |
| Menu | `/menu/categories/`, `/menu/items/` |
| Tables | `/tables/` |
| Reservations | `/reservations/` |
| Orders | `/orders/` |
| Inventory | `/inventory/` |
| Reports | `/reports/` |

Register with `email`, `password`, and optional names. Obtain an access/refresh JWT pair with email and password; pass the access token as `Authorization: Bearer <access>`. Refresh tokens rotate and are blacklisted after use. Logout blacklists its submitted refresh token.

`/auth/me/` returns only safe user profile fields. Password changes and completed password resets revoke outstanding refresh tokens. Password-reset requests always return the same response, whether or not the email exists; delivery currently uses Django's configured email backend through the notification abstraction.

Domain route placeholders require JWT authentication and return `501` until business APIs are implemented. `/health/live` is process-only; `/health/ready` validates database connectivity.

Restaurant management endpoints are JWT-protected and scoped to the authenticated owner: `GET, POST /restaurants/` and `GET, PUT, PATCH, DELETE /restaurants/{id}/`. Menu management follows the same ownership boundary with `/menu/categories/` and `/menu/items/`; optional query filters are `restaurant`, `category`, `active`, `available`, and `search` as applicable. `GET /restaurants/{id}/menu/` is public and returns only active restaurant categories and available items.

Restaurant membership is JWT-protected. Owners can list, add, update, and remove members through `/restaurants/{restaurant_id}/members/` and `/restaurants/{restaurant_id}/members/{member_id}/`. Creation accepts an existing `user_id` and either `manager` or `staff`; ownership cannot be assigned through this API. Managers may list members, while staff have no membership-management access.

Restaurant tables are JWT-protected under `/restaurants/{restaurant_id}/tables/` and `/restaurants/{restaurant_id}/tables/{table_id}/`. Tables have a restaurant-scoped `table_number`, positive `capacity`, and one of `available`, `occupied`, `reserved`, or `inactive` statuses. Owners and managers have full table CRUD access; staff are read-only. Table deletion is currently a hard delete because reservations and orders are not yet implemented.
