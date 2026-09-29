# Analytics and operational reporting

The analytics domain provides read-only restaurant reports over the existing `Order` and
immutable `Payment` records. It does not persist derived financial state or duplicate the
payment ledger. ORM subqueries aggregate completed payments per order before calculating
balances, avoiding row multiplication when an order has multiple payments. Amounts remain
`Decimal` values in the database and API.

Reports require authenticated OWNER or MANAGER membership for the restaurant. Restaurant
access is resolved before any report query, and every query is scoped to that restaurant.
Unknown and unauthorized restaurant IDs both return 404.

Date ranges are required and inclusive calendar dates in Django's configured timezone. Order
financial and outstanding reports select non-cancelled orders by `Order.created_at`, then
derive their current paid and outstanding balances from all completed payments. The payment
method breakdown instead filters payment events by `Payment.created_at`; the order-status
breakdown includes all statuses, including cancelled orders. These distinct date semantics
are deliberate so order cohorts and payment activity can be analyzed separately.

Queries use database-side aggregation and correlated subqueries. Outstanding orders are
ordered newest-first with primary-key tie-breaking and use the shared page-number paginator.
No schema migration is needed; orders and payments remain the sources of truth.
