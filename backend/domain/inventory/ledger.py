"""Inventory ledger value helpers shared by inventory services and selectors."""

from decimal import Decimal

from .models import InventoryMovement


def signed_quantity(*, movement_type: str, quantity_delta: Decimal) -> Decimal:
    """Normalize stock movement direction while retaining explicit adjustments."""
    if movement_type in (InventoryMovement.Type.ISSUE, InventoryMovement.Type.WASTE):
        return -abs(quantity_delta)
    if movement_type == InventoryMovement.Type.RECEIPT:
        return abs(quantity_delta)
    return quantity_delta
