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

## Advanced business analytics

The Phase 10 endpoints extend this read-only boundary with sales trends, menu-item sales,
payment collection, and a restaurant performance summary. Existing order-status reporting
already groups order counts and order value by the canonical `Order.Status` choices, so it is
reused rather than duplicated.

Sales trends group non-cancelled orders by local calendar day, ISO-style Monday week, or
calendar month. The database aggregates order totals and correlated payment balances per
bucket, preventing multiple payments from multiplying order value. Empty calendar buckets
are filled with Decimal zero values for a predictable series; daily, weekly, and monthly
bucket counts are capped at 366, 520, and 120 respectively.

Menu-item analytics filter by restaurant and order creation date, exclude cancelled orders,
and aggregate stored `OrderItem.quantity`, `line_total`, and `item_name`. Rows group by the
nullable menu-item reference and historical snapshot name. They therefore retain historical
names and prices when a current menu item is renamed, repriced, or deleted. Results are
database-aggregated, deterministically sorted, and either capped (top sellers, maximum 50)
or paginated (revenue listing).

Payment collection analytics use completed `Payment` events recorded in the requested date
range. The performance summary intentionally labels metrics from two perspectives: gross
sales, payment-state counts, and outstanding balance describe the non-cancelled order cohort
created in the range (balance as of query time), while collected amount and transaction count
describe payment events recorded in the range. These values may not reconcile if payments
were posted outside that cohort period. Average order value is defined as cohort gross sales
divided by non-cancelled cohort order count, rounded to cents using Decimal arithmetic; an
empty cohort yields `0.00`.

All new analytics reuse Phase 9's date parser, inclusive configured-timezone bounds, and
OWNER/MANAGER report access policy. Monetary aggregation remains in PostgreSQL/Django ORM
Decimal expressions; no reporting tables, floating-point money, or schema migrations are
introduced.

## CSV exports

CSV export endpoints are an HTTP representation of the established Phase 9/10 services,
not a parallel reporting implementation. Each request resolves the same authorized
restaurant and validates the same inclusive date range (sales trends use the existing
bucket limits and accept `group_by` at the export URL while the JSON URL retains `grouping`).
Financial summaries, method/status breakdowns, item rankings, collection summaries, and
performance summaries are serialized from their existing service results. Outstanding
orders and revenue-by-item use the same ordered/aggregated querysets and iterate them in
chunks while the CSV response streams.

CSV column ordering is explicit per report. Python's standard-library `csv.writer` handles
quoting and embedded commas, quotes, and newlines; output is UTF-8 with CRLF rows and a
download filename. Existing Decimal serializer formatting is retained, so amounts remain
fixed-point strings. Empty list reports still emit headers; sales trends retain their
zero-filled calendar buckets. Revenue-by-item downloads the full date-filtered aggregation
rather than one JSON page, with the same sort order. No model, migration, or external CSV
dependency is introduced.
