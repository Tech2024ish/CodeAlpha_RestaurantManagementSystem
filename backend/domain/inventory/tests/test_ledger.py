from decimal import Decimal
from unittest import TestCase

from domain.inventory.ledger import signed_quantity
from domain.inventory.models import InventoryMovement


class LedgerTests(TestCase):
    def test_movement_directions_are_normalized(self):
        self.assertEqual(
            signed_quantity(
                movement_type=InventoryMovement.Type.RECEIPT, quantity_delta=Decimal("2")
            ),
            Decimal("2"),
        )
        self.assertEqual(
            signed_quantity(
                movement_type=InventoryMovement.Type.ISSUE, quantity_delta=Decimal("2")
            ),
            Decimal("-2"),
        )
        self.assertEqual(
            signed_quantity(
                movement_type=InventoryMovement.Type.ADJUSTMENT, quantity_delta=Decimal("-1")
            ),
            Decimal("-1"),
        )
