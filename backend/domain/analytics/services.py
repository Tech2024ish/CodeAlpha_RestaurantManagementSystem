from calendar import monthrange
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.utils import timezone

from domain.orders.models import Order
from domain.payments.models import Payment

from .queries import (
    financial_summary_query,
    menu_item_sales_query,
    order_status_breakdown_query,
    payment_collection_query,
    payment_method_breakdown_query,
    sales_trend_query,
)
from .selectors import (
    order_items_for_report,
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


def _period_starts(*, start_date: date, end_date: date, grouping: str) -> list[date]:
    if grouping == "day":
        current = start_date
    elif grouping == "week":
        current = start_date - timedelta(days=start_date.weekday())
    else:
        current = start_date.replace(day=1)
    periods = []
    while current <= end_date:
        periods.append(current)
        if grouping == "day":
            current += timedelta(days=1)
        elif grouping == "week":
            current += timedelta(days=7)
        else:
            current = (
                current.replace(day=monthrange(current.year, current.month)[1]) + timedelta(days=1)
            ).replace(day=1)
    return periods


def sales_trend(*, restaurant, start_date: date, end_date: date, grouping: str) -> list[dict]:
    rows = sales_trend_query(
        orders=orders_for_report(restaurant=restaurant, start_date=start_date, end_date=end_date),
        grouping=grouping,
        current_timezone=timezone.get_current_timezone(),
    )
    by_period = {row["period"].date(): row for row in rows}
    return [
        {
            "period": period,
            "order_count": by_period.get(period, {}).get("order_count", 0),
            "gross_sales": by_period.get(period, {}).get("gross_sales", Decimal("0.00")),
            "paid_amount": by_period.get(period, {}).get("paid_amount", Decimal("0.00")),
            "outstanding_amount": by_period.get(period, {}).get(
                "outstanding_amount", Decimal("0.00")
            ),
        }
        for period in _period_starts(start_date=start_date, end_date=end_date, grouping=grouping)
    ]


def menu_item_sales(*, restaurant, start_date: date, end_date: date):
    return menu_item_sales_query(
        order_items_for_report(restaurant=restaurant, start_date=start_date, end_date=end_date)
    )


def top_selling_items(*, restaurant, start_date: date, end_date: date, limit: int):
    return menu_item_sales(
        restaurant=restaurant, start_date=start_date, end_date=end_date
    ).order_by("-quantity_sold", "-gross_sales", "item_name", "menu_item_id")[:limit]


def revenue_by_menu_item(*, restaurant, start_date: date, end_date: date):
    return menu_item_sales(
        restaurant=restaurant, start_date=start_date, end_date=end_date
    ).order_by("-gross_sales", "-quantity_sold", "item_name", "menu_item_id")


def payment_collection(*, restaurant, start_date: date, end_date: date) -> dict:
    start, end_exclusive = report_datetime_bounds(start_date=start_date, end_date=end_date)
    summary = payment_collection_query(
        restaurant_id=restaurant.pk, start=start, end_exclusive=end_exclusive
    )
    count = summary["payment_count"]
    summary["average_payment_amount"] = (
        (summary["total_amount_collected"] / count).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if count
        else Decimal("0.00")
    )
    summary["by_method"] = payment_method_breakdown(
        restaurant=restaurant, start_date=start_date, end_date=end_date
    )
    return summary


def performance_summary(*, restaurant, start_date: date, end_date: date) -> dict:
    order_metrics = financial_summary(
        restaurant=restaurant, start_date=start_date, end_date=end_date
    )
    count = order_metrics["order_count"]
    average = (
        (order_metrics["total_order_value"] / count).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if count
        else Decimal("0.00")
    )
    collection = payment_collection(restaurant=restaurant, start_date=start_date, end_date=end_date)
    return {
        "total_orders": count,
        "gross_sales": order_metrics["total_order_value"],
        "amount_collected": collection["total_amount_collected"],
        "outstanding_amount": order_metrics["total_outstanding"],
        "average_order_value": average,
        "paid_order_count": order_metrics["paid_order_count"],
        "partially_paid_order_count": order_metrics["partially_paid_order_count"],
        "unpaid_order_count": order_metrics["unpaid_order_count"],
        "payment_transaction_count": collection["payment_count"],
    }
