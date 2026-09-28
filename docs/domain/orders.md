# Orders

Orders belong to one restaurant and may optionally reference one of its dining
tables and reservations. Customer identity is nullable for guest/walk-in orders.
The order API derives restaurant scope from the URL; table, reservation, and menu
item references are validated against that restaurant on the server.

Each `OrderItem` keeps a snapshot of the menu item name and unit price at the time
it is added. The source `MenuItem` can later be renamed, repriced, or deleted
without changing the historical order line. Line totals use decimal arithmetic;
order subtotal and total are recalculated transactionally from stored line totals.
No taxes, discounts, fees, or inventory effects are applied. Internal payment
records are documented in the [payment domain](payments.md).

Statuses are `pending`, `confirmed`, `preparing`, `ready`, `served`, `cancelled`,
and `completed`. The state machine allows the forward lifecycle
`pending → confirmed → preparing → ready → served → completed`; cancellation is
permitted from pending through ready. Cancelled and completed orders are terminal.

Owners and managers can create, read, update notes/status, and cancel. Staff can
create/read and transition valid statuses, but cannot edit order notes or use the
delete/cancel endpoint or change status to `cancelled`. Order lines can be added, repriced from the current menu,
quantity-updated, or removed while the order is pending/confirmed; orders must
retain at least one item. After a payment is recorded, item changes and cancellation
are blocked to preserve the paid balance. All order and item reads/mutations are
restaurant-scoped.

The nested order workflow also exposes explicit `POST` transitions at
`/api/v1/restaurants/{restaurant_id}/orders/{order_id}/{action}/`, where action is
`confirm`, `prepare`, `ready`, `serve`, or `complete`. Each action uses the same
locked service-layer transition validation as the existing status update API.
Cancellation remains available to owners/managers through the existing `DELETE`
order endpoint. Staff retain the operational transitions allowed by the lifecycle,
but cannot cancel.

Order lists accept `status`, `table`, `reservation`, and `customer` filters, the
existing inclusive date filters `date_from`/`date_to`, and optional exclusive
ISO-8601 timestamp bounds `created_after`/`created_before` (both require a timezone
offset). Results use the shared page-number pagination and deterministic newest-first
ordering. Mutations lock the order row inside a transaction before changing status,
items, or derived totals, serializing concurrent operations on the same order.
