# ADR-0008: PostgreSQL-backed operational audit trail

## Status
Accepted

## Context
The system has important state changes across independent domain services and already uses
PostgreSQL transactions for order, payment, reservation, and inventory invariants. A business
history must remain consistent with those state changes without introducing an external event bus,
duplicating domain ledgers, or recording every HTTP request.

## Decision
Persist selected operational/security events in a dedicated audit domain. Business records carry
restaurant scope and are appended by the existing service operation inside its transaction. Global
identity events are stored without a restaurant association. Events identify resources using a
controlled type and scalar ID, retain actor/restaurant attribution with protected foreign keys,
and contain only explicitly constructed, secret-screened JSON metadata. The model and query
interfaces reject normal update/delete operations. Read access is restaurant-scoped and restricted
to OWNER and MANAGER.

## Consequences
An audit insert failure aborts the corresponding business transaction, preventing silent history
gaps for covered operations. The audit table does not replace the payment or inventory ledgers and
does not claim tamper resistance against direct database administrators. Restaurant and actor
deletion may be restricted once audit records reference them, preserving historical attribution.
No asynchronous infrastructure or schema coupling to every resource model is introduced.
