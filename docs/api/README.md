# API

All public endpoints are versioned below `/api/v1/`.

| Area | Route |
| --- | --- |
| JWT | `/auth/token/`, `/auth/token/refresh/` |
| Restaurants | `/restaurants/` |
| Menu | `/menu/` |
| Tables | `/tables/` |
| Reservations | `/reservations/` |
| Orders | `/orders/` |
| Inventory | `/inventory/` |
| Reports | `/reports/` |

Domain route placeholders require JWT authentication and return `501` until business APIs are implemented. `/health/live` is process-only; `/health/ready` validates database connectivity.

