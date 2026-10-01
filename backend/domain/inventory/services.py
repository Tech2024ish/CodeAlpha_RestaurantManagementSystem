from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from rest_framework.exceptions import NotFound, ValidationError

from domain.restaurants.models import Restaurant

from .ledger import signed_quantity
from .models import InventoryItem, InventoryMovement


@transaction.atomic
def create_item(*, restaurant: Restaurant, **data) -> InventoryItem:
    return InventoryItem.objects.create(restaurant=restaurant, **data)


@transaction.atomic
def update_item(*, item: InventoryItem, **data) -> InventoryItem:
    item = InventoryItem.objects.select_for_update().get(pk=item.pk)
    for field, value in data.items():
        setattr(item, field, value)
    item.save(update_fields=[*data.keys(), "updated_at"])
    return item


@transaction.atomic
def create_movement(
    *,
    restaurant: Restaurant,
    item_id: int,
    recorded_by,
    movement_type: str,
    quantity_delta: Decimal,
    reference: str = "",
    notes: str = "",
) -> InventoryMovement:
    item = (
        InventoryItem.objects.select_for_update().filter(pk=item_id, restaurant=restaurant).first()
    )
    if item is None:
        raise NotFound()
    if not item.is_active:
        raise ValidationError({"item": "Archived inventory items cannot receive movements."})
    if quantity_delta == 0:
        raise ValidationError({"quantity_delta": "Movement quantity must be non-zero."})
    delta = signed_quantity(movement_type=movement_type, quantity_delta=quantity_delta)
    current_balance = InventoryMovement.objects.filter(item=item).aggregate(
        total=Sum("quantity_delta")
    )["total"] or Decimal("0.000")
    if current_balance + delta < 0:
        raise ValidationError({"quantity_delta": "Movement cannot make stock balance negative."})
    return InventoryMovement.objects.create(
        item=item,
        movement_type=movement_type,
        quantity_delta=delta,
        recorded_by=recorded_by,
        reference=reference,
        notes=notes,
    )
