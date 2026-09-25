from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.models import Order, OrderItem
from domain.restaurants.models import Restaurant


class OrderModelTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.menu_item = MenuItem.objects.create(
            category=self.category, name="Soup", price=Decimal("8.25")
        )

    def test_order_and_item_creation_uses_decimal_totals(self):
        order = Order.objects.create(restaurant=self.restaurant)
        item = OrderItem.objects.create(
            order=order,
            menu_item=self.menu_item,
            item_name="Soup",
            unit_price=Decimal("8.25"),
            quantity=2,
            line_total=Decimal("16.50"),
        )
        self.assertEqual(item.line_total, Decimal("16.50"))
        self.assertEqual(order.status, Order.Status.PENDING)
        self.assertEqual(order.subtotal, Decimal("0.00"))

    def test_database_constraints_reject_invalid_quantities_and_negative_amounts(self):
        order = Order.objects.create(restaurant=self.restaurant)
        for values in (
            {"quantity": 0, "unit_price": Decimal("1.00"), "line_total": Decimal("0.00")},
            {"quantity": -1, "unit_price": Decimal("1.00"), "line_total": Decimal("-1.00")},
            {"quantity": 1, "unit_price": Decimal("-1.00"), "line_total": Decimal("-1.00")},
        ):
            with self.subTest(values=values), transaction.atomic():
                with self.assertRaises(IntegrityError):
                    OrderItem.objects.create(
                        order=order,
                        menu_item=self.menu_item,
                        item_name="Soup",
                        **values,
                    )

    def test_historical_item_fields_remain_when_menu_item_changes(self):
        order = Order.objects.create(restaurant=self.restaurant)
        item = OrderItem.objects.create(
            order=order,
            menu_item=self.menu_item,
            item_name=self.menu_item.name,
            unit_price=self.menu_item.price,
            quantity=1,
            line_total=self.menu_item.price,
        )
        self.menu_item.name = "New soup"
        self.menu_item.price = Decimal("9.50")
        self.menu_item.save(update_fields=["name", "price"])
        item.refresh_from_db()
        self.assertEqual(item.item_name, "Soup")
        self.assertEqual(item.unit_price, Decimal("8.25"))
