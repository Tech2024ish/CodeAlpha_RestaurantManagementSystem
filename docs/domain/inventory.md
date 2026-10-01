# Inventory

Inventory is restaurant-scoped and supports manual stock tracking. `InventoryItem`
defines a stock name and one explicit unit (`each`, `g`, `kg`, `ml`, or `l`). Units
are never implicitly converted. Once movements exist, an item's unit cannot be
changed. Items with history are archived with `is_active=false`, not deleted.

`InventoryMovement` is an append-only ledger. Receipts add stock; issues and waste
subtract stock; adjustments carry a signed correction. Each movement records the
authenticated actor, timestamp, optional reference, and notes. Movement records
cannot be updated or deleted through normal model/API operations. Corrections are
new compensating movements.

The current balance is the database sum of `quantity_delta`; no duplicate mutable
balance is stored. Movement creation locks the item row in a database transaction,
reads the current ledger sum, rejects a resulting negative balance, then appends
the movement. PostgreSQL concurrency tests cover simultaneous issues against one
balance.

Owners and managers can create/update items and append movements. Staff can list
items and movement history only. All item and movement reads are scoped to both
the authorized restaurant and requested item. Lists use shared pagination and
deterministic ordering.

Stock movements are manual in this phase. Orders do not consume inventory, and
there is no recipe/ingredient mapping, supplier/purchasing workflow, forecasting,
or automatic stock adjustment.
