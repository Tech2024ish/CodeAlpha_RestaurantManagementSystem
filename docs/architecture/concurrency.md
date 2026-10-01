# Concurrency

Reservations and inventory use database transactions and row-level locking where required. Reservation writes lock the table before checking overlaps; inventory movement writes lock the stock item before checking the ledger-derived balance. Order/payment operations lock the order row. These locks protect only the resource whose invariant is being changed. The order state machine makes permitted state changes explicit.

Required audit events are written in the same transaction as covered membership, reservation,
order, payment, and inventory mutations. If either the mutation or its audit insert fails, the
transaction rolls back both; audit writes do not use an out-of-process queue.
