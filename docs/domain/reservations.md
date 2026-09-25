# Reservations

Reservations belong to a restaurant, one of its tables, and the authenticated user
who created the booking. Restaurant access is evaluated using the existing
restaurant owner/membership policy; every read and mutation is scoped to the
restaurant in the URL.

Statuses are `pending`, `confirmed`, `cancelled`, and `completed`. New bookings
start as `pending`. Deleting through the API is a cancellation (status update),
not a physical delete. Pending and confirmed bookings block their table.

Reservation intervals use a date plus local times in Django's configured current
timezone (`UTC` in the current project). End must follow start, the start must be
in the future on creation or rescheduling, and party size must fit the table.
Inactive tables cannot be booked. A table-row lock and conflict recheck inside a
database transaction serialize simultaneous booking writes on PostgreSQL.

The API currently allows owners and managers to manage bookings. Staff may list,
retrieve, and create bookings but cannot update or cancel them. There is no public
booking flow, guest assignment, notification, reservation-driven table status
change, or order integration in this phase.
