from datetime import date
from decimal import Decimal

from domain.orders.models import Order
from domain.payments.models import Payment

from .queries import (
    financial_summary_query,
    order_status_breakdown_query,
    payment_method_breakdown_query,
)
from .selectors import (
    orders_for_report,
    orders_with_balances_for_report,
    report_datetime_bounds,
)


def financial_summary(*, restaurant, start_date: date, end_date: date) -> dict:
    orders = orders_for_report(
        restaurant=restaurant, start_date=start_date, end_date=end_date
    ).exclude(status=Order.Status.CANCELLED)
    return financial_summary_query(orders)


def payment_method_breakdown(*, restaurant, start_date: date, end_date: date) -> list[dict]:
    start, end_exclusive = report_datetime_bounds(start_date=start_date, end_date=end_date)
    rows = payment_method_breakdown_query(
        restaurant_id=restaurant.pk, start=start, end_exclusive=end_exclusive
    )
    values_by_method = {row["payment_method"]: row for row in rows}
    return [
        {
            "payment_method": method,
            "total_amount_paid": values_by_method.get(method, {}).get(
                "total_amount_paid", Decimal("0.00")
            ),
            "transaction_count": values_by_method.get(method, {}).get("transaction_count", 0),
        }
        for method, _label in Payment.Method.choices
    ]


def order_status_breakdown(*, restaurant, start_date: date, end_date: date) -> list[dict]:
    orders = orders_for_report(restaurant=restaurant, start_date=start_date, end_date=end_date)
    values_by_status = {row["status"]: row for row in order_status_breakdown_query(orders)}
    return [
        {
            "status": order_status,
            "order_count": values_by_status.get(order_status, {}).get("order_count", 0),
            "total_order_value": values_by_status.get(order_status, {}).get(
                "total_order_value", Decimal("0.00")
            ),
        }
        for order_status, _label in Order.Status.choices
    ]


def outstanding_orders(*, restaurant, start_date: date, end_date: date):
    return (
        orders_with_balances_for_report(
            restaurant=restaurant, start_date=start_date, end_date=end_date
        )
        .exclude(status=Order.Status.CANCELLED)
        .filter(outstanding_total__gt=0)
        .order_by("-created_at", "-pk")
    )
