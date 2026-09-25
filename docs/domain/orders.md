# Orders

Orders belong to one restaurant and may optionally reference one of its dining
tables and reservations. Customer identity is nullable for guest/walk-in orders.
The order API derives restaurant scope from the URL; table, reservation, and menu
item references are validated against that restaurant on the server.

Each `OrderItem` keeps a snapshot of the menu item name and unit price at the time
it is added. The source `MenuItem` can later be renamed, repriced, or deleted
without changing the historical order line. Line totals use decimal arithmetic;
order subtotal and total are recalculated transactionally from stored line totals.
There are no taxes, discounts, fees, payments, or inventory effects in this phase.

Statuses are `pending`, `confirmed`, `preparing`, `ready`, `served`, `cancelled`,
and `completed`. The state machine allows the forward lifecycle
`pending → confirmed → preparing → ready → served → completed`; cancellation is
permitted from pending through ready. Cancelled and completed orders are terminal.

Owners and managers can create, read, update notes/status, and cancel. Staff can
create/read and transition valid statuses, but cannot edit order notes or use the
delete/cancel endpoint. Order lines can be added, repriced from the current menu,
quantity-updated, or removed while the order is pending/confirmed; orders must
retain at least one item. All order and item reads/mutations are restaurant-scoped.
