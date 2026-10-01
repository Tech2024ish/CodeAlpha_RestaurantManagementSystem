from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless

from django.db import close_old_connections, connection
from django.test import TransactionTestCase

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.models import Order
from domain.orders.services import add_order_item, create_order
from domain.restaurants.models import Restaurant


class OrderConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.item = MenuItem.objects.create(category=category, name="Soup", price=Decimal("8.25"))
        self.order = create_order(
            restaurant=self.restaurant,
            actor=self.owner,
            items=[{"menu_item_id": self.item.pk, "quantity": 1}],
        )

    @skipUnless(
        connection.vendor == "postgresql", "Order row-lock concurrency requires PostgreSQL."
    )
    def test_simultaneous_item_additions_keep_totals_consistent(self):
        barrier = Barrier(2)

        def add_item():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return add_order_item(
                    restaurant=self.restaurant,
                    order_id=self.order.pk,
                    menu_item_id=self.item.pk,
                    quantity=1,
                )
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: add_item(), range(2)))

        self.order.refresh_from_db()
        self.assertEqual(len(results), 2)
        self.assertEqual(self.order.order_items.count(), 3)
        self.assertEqual(self.order.subtotal, Decimal("24.75"))
        self.assertEqual(self.order.total, Decimal("24.75"))
        self.assertEqual(Order.objects.get(pk=self.order.pk).total, Decimal("24.75"))
