from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.exceptions import ValidationError

from domain.identity.models import User
from domain.inventory.models import InventoryMovement
from domain.inventory.services import create_item, create_movement
from domain.restaurants.models import Restaurant


class InventoryMovementConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.user = User.objects.create_user("owner@example.com", "Strong-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.user, name="Cafe")
        self.item = create_item(
            restaurant=self.restaurant, actor=self.user, name="Flour", unit="kg"
        )
        create_movement(
            restaurant=self.restaurant,
            item_id=self.item.pk,
            recorded_by=self.user,
            movement_type=InventoryMovement.Type.RECEIPT,
            quantity_delta=Decimal("10.000"),
        )

    @skipUnless(
        connection.vendor == "postgresql", "Inventory row-lock concurrency requires PostgreSQL."
    )
    def test_simultaneous_issues_cannot_overdraw_stock(self):
        barrier = Barrier(2)

        def issue():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                try:
                    create_movement(
                        restaurant=self.restaurant,
                        item_id=self.item.pk,
                        recorded_by=self.user,
                        movement_type=InventoryMovement.Type.ISSUE,
                        quantity_delta=Decimal("7.000"),
                    )
                    return True
                except ValidationError:
                    return False
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: issue(), range(2)))

        self.assertEqual(sum(results), 1)
        balance = sum(
            InventoryMovement.objects.filter(item=self.item).values_list(
                "quantity_delta", flat=True
            ),
            start=Decimal("0.000"),
        )
        self.assertEqual(balance, Decimal("3.000"))
        self.assertGreaterEqual(balance, Decimal("0.000"))
