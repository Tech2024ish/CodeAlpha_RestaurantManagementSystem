# ADR-0007: Internal immutable payment records

## Status

Accepted

## Decision

Represent recorded payments as immutable, positive decimal records scoped to an
order and restaurant. Require a per-order idempotency UUID and use a PostgreSQL
row lock on the order while checking and consuming its outstanding balance.
Operational order-item changes and cancellation are blocked after a payment is
recorded. Payment method values are informational only; this system does not
process money through external providers.

## Rationale

This keeps financial history auditable, makes retries safe without additional
infrastructure, and ensures concurrent payment attempts cannot overpay an order.
It also keeps payment state separate from the restaurant order lifecycle.

## Consequences

- Amount, paid total, and outstanding balance use decimal arithmetic.
- A correction requires a future explicit compensating/refund workflow; payment
  rows are not silently edited or deleted.
- PostgreSQL-backed concurrency tests are required for the row-lock guarantee.
