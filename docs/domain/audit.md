# Audit trail

The audit domain stores operational history for selected high-value mutations. It is distinct
from application logs: it records who performed a business/security action, the affected
restaurant and resource, when it occurred, and a small allow-listed summary of relevant changes.

Business events are restaurant-scoped. Global identity security events (successful login, logout,
password change, and completed password reset) have no restaurant association and are not exposed
through the restaurant audit API. Actors are always explicit authenticated users; event actor and
restaurant references are protected from deletion so that attribution is retained.

Events are append-only through the application model/service interfaces. The audit service accepts
only controlled action/resource values, requires restaurant scope for business events, and rejects
metadata keys that could contain credentials or tokens. Call sites construct metadata from known
business fields rather than serializing request bodies or model instances. Events are inserted in
the same database transaction as the mutation. A required audit write failure therefore rolls the
business mutation back; rolled-back mutations cannot leave committed audit rows.

Current restaurant events cover membership creation, role changes and removal; reservation
creation, tracked updates and cancellation; order creation, status changes and cancellation;
payment recording; inventory item creation/update/archive; and stock movement recording. The
immutable payment and inventory ledgers remain their own sources of detailed financial/stock
history. Audit entries reference those resources and summarize the corresponding operation rather
than duplicating their full records.

The supported action identifiers are `login`, `logout`, `password_changed`, `password_reset`,
`membership_created`, `membership_role_changed`, `membership_removed`, `reservation_created`,
`reservation_updated`, `reservation_cancelled`, `order_created`, `order_status_changed`,
`order_cancelled`, `payment_recorded`, `inventory_item_created`, `inventory_item_updated`,
`inventory_item_archived`, and `inventory_movement_recorded`. These are selected domain events,
not a promise to log every field edit, request, or database operation. Metadata is constructed from
allow-listed values such as before/after reservation schedules, order status changes, payment
amount/method, and stock movement quantity/type. Notes, payment references, tokens, and passwords
are excluded.

`GET /api/v1/restaurants/{restaurant_id}/audit-events/` is restricted to OWNER and MANAGER and is
always scoped by the authorized restaurant. It supports action, resource type, resource ID, actor,
and inclusive local-calendar date filters, with shared pagination and newest-first deterministic
ordering. The audit model uses a resource-type/ID pair rather than foreign keys to every domain.

The table is not a replacement for database backups, security monitoring, or infrastructure logs.
It does not record every request/query, and it does not provide tamper-proof guarantees against a
database administrator with direct database access.
