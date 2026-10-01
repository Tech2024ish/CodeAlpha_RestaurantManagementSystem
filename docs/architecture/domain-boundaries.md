# Domain boundaries

Domains may depend on `common` and infrastructure contracts, but should not import another domain's internals. Cross-domain workflows are introduced explicitly at application-service boundaries.

The audit domain provides a narrow append-event service used by existing mutation services. It
does not own or duplicate restaurant, reservation, order, payment, or inventory state. Audit reads
are always scoped to one authorized restaurant; global identity events are excluded from that API.
