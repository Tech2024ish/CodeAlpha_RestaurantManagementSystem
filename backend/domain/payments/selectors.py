from decimal import Decimal

from django.db.models import Sum

from domain.orders.models import Order

from .models import Payment


def payments_for_order(*, order: Order):
    return Payment.objects.filter(order=order).select_related("recorded_by", "order")


def paid_total_for_order(*, order: Order) -> Decimal:
    total = payments_for_order(order=order).aggregate(total=Sum("amount"))["total"]
    return total if total is not None else Decimal("0.00")
