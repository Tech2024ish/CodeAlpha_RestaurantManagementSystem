# Concurrency

Reservations and inventory use database transactions and row-level locking where required. Reservation writes lock the table before checking overlaps; inventory movement writes lock the stock item before checking the ledger-derived balance. Order/payment operations lock the order row. These locks protect only the resource whose invariant is being changed. The order state machine makes permitted state changes explicit.
