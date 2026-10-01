from decimal import Decimal
from uuid import UUID

from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from domain.audit.models import AuditEvent
from domain.audit.services import record_audit_event
from domain.orders.models import Order
from domain.restaurants.models import Restaurant

from .models import Payment
from .selectors import paid_total_for_order, payments_for_order


@transaction.atomic
def create_payment(
    *,
    restaurant: Restaurant,
    order_id: int,
    recorded_by,
    amount: Decimal,
    payment_method: str,
    idempotency_key: UUID,
    reference: str = "",
) -> tuple[Payment, bool]:
    order = (
        Order.objects.select_for_update()
        .select_related("restaurant")
        .filter(pk=order_id, restaurant=restaurant)
        .first()
    )
    if order is None:
        raise NotFound()

    existing = payments_for_order(order=order).filter(idempotency_key=idempotency_key).first()
    if existing is not None:
        same_request = (
            existing.amount == amount
            and existing.payment_method == payment_method
            and existing.reference == reference
        )
        if same_request:
            return existing, False
        raise ValidationError({"idempotency_key": "This key was already used for another payment."})

    if order.status == Order.Status.CANCELLED:
        raise ValidationError({"order": "Payments cannot be recorded for cancelled orders."})
    if amount <= 0:
        raise ValidationError({"amount": "Payment amount must be greater than zero."})

    outstanding = order.total - paid_total_for_order(order=order)
    if amount > outstanding:
        raise ValidationError(
            {"amount": f"Payment exceeds the outstanding balance of {outstanding:.2f}."}
        )

    payment = Payment.objects.create(
        order=order,
        restaurant=restaurant,
        amount=amount,
        payment_method=payment_method,
        idempotency_key=idempotency_key,
        reference=reference,
        recorded_by=recorded_by,
    )
    record_audit_event(
        actor=recorded_by,
        restaurant=restaurant,
        action=AuditEvent.Action.PAYMENT_RECORDED,
        resource_type=AuditEvent.ResourceType.PAYMENT,
        resource_id=payment.pk,
        metadata={
            "order_id": order.pk,
            "amount": str(payment.amount),
            "payment_method": payment.payment_method,
            "status": payment.status,
        },
    )
    return payment, True


def payment_summary(*, order: Order) -> dict[str, Decimal | str]:
    paid = paid_total_for_order(order=order)
    outstanding = order.total - paid
    if paid == 0:
        payment_status = "unpaid"
    elif outstanding == 0:
        payment_status = "paid"
    else:
        payment_status = "partially_paid"
    return {
        "order_total": order.total,
        "paid_total": paid,
        "outstanding_total": outstanding,
        "payment_status": payment_status,
    }
