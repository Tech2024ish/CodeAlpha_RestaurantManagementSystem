# ADR-0005: Inventory ledger

## Decision
Model inventory changes as immutable ledger entries rather than directly mutating stock history.

Stock balances are derived by summing signed movement quantities for an item; no
mutable balance snapshot is stored. Movement writes lock the inventory item in a
transaction before checking the resulting balance and appending a receipt, issue,
waste, or adjustment. Quantities use one explicit unit per item without implicit
conversion. This is a manual stock ledger and is not connected to order creation.
