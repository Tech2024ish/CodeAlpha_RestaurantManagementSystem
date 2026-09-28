# Payments

Payments are internal records associated with one order and its restaurant. They
record that value was received; payment methods (`cash`, `mobile_money`, `card`,
`bank_transfer`) are labels only. The system does not contact a provider or store
card/bank credentials. Each record is completed when recorded; refunds and failed
gateway attempts are not implemented.

The authenticated nested API provides:

- `POST /api/v1/restaurants/{restaurant_id}/orders/{order_id}/payments/`
- `GET /api/v1/restaurants/{restaurant_id}/orders/{order_id}/payments/`
- `GET /api/v1/restaurants/{restaurant_id}/orders/{order_id}/payment-summary/`

Creation accepts a positive decimal `amount`, a supported `payment_method`, a
client-generated UUID `idempotency_key`, and an optional reference string. The
server derives the restaurant, order, and `recorded_by` user. Repeating the same
key and payload for an order returns the original payment; reusing that key with
different payment details is rejected. The database enforces uniqueness per order.

Money uses `DecimalField` values and decimal arithmetic. The summary is derived
from the order's total and recorded completed payments: `outstanding_total` is
`order_total - paid_total`, with payment state derived as `unpaid`,
`partially_paid`, or `paid`. A payment cannot exceed the current outstanding
amount. Cancelled orders cannot be paid.

Payment creation locks the order row in a transaction before checking the
idempotency key, order status, and current paid total. This serializes payment
attempts for one order in PostgreSQL. Existing order-item changes and cancellation
are also rejected once a payment has been recorded, preserving the amount on
which payments were based. Payment rows cannot be updated or deleted through the
model's normal save/delete methods; order, restaurant, and recorder references
are protected from deletion for audit retention.

All operations use the existing restaurant role policy. Owners, managers, and
staff may record payments under their operational order access. Owners and
managers may list payment records and view summaries; staff do not receive
payment-history or summary access. All access remains restaurant-scoped.
