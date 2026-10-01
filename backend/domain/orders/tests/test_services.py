from datetime import time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.models import Order, OrderItem
from domain.orders.services import (
    add_order_item,
    cancel_order,
    create_order,
    remove_order_item,
    update_order,
    update_order_item,
)
from domain.reservations.models import Reservation
from domain.restaurants.models import Restaurant, RestaurantTable


class OrderServiceTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe A")
        self.other_restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe B")
        self.category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.item_a = MenuItem.objects.create(
            category=self.category, name="Pasta", price=Decimal("12.50")
        )
        self.item_b = MenuItem.objects.create(
            category=self.category, name="Salad", price=Decimal("4.25")
        )
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )

    def create_order(self, **overrides):
        data = {
            "restaurant": self.restaurant,
            "actor": self.owner,
            "items": [{"menu_item_id": self.item_a.id, "quantity": 2}],
        }
        data.update(overrides)
        return create_order(**data)

    def test_create_snapshots_names_prices_and_calculates_decimal_totals(self):
        order = self.create_order(
            customer=self.owner,
            table_id=self.table.id,
            notes="No onions",
            items=[
                {"menu_item_id": self.item_a.id, "quantity": 2},
                {"menu_item_id": self.item_b.id, "quantity": 3},
            ],
        )
        self.assertEqual(order.subtotal, Decimal("37.75"))
        self.assertEqual(order.total, Decimal("37.75"))
        lines = list(order.order_items.order_by("id"))
        self.assertEqual(
            [(line.item_name, line.unit_price, line.line_total) for line in lines],
            [
                ("Pasta", Decimal("12.50"), Decimal("25.00")),
                ("Salad", Decimal("4.25"), Decimal("12.75")),
            ],
        )
        self.item_a.name = "Updated Pasta"
        self.item_a.price = Decimal("15.00")
        self.item_a.save(update_fields=["name", "price"])
        lines[0].refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(lines[0].item_name, "Pasta")
        self.assertEqual(lines[0].unit_price, Decimal("12.50"))
        self.assertEqual(order.total, Decimal("37.75"))

    def test_invalid_third_item_rolls_back_order_and_all_lines(self):
        before_orders = Order.objects.count()
        before_items = OrderItem.objects.count()
        with self.assertRaises(ValidationError):
            self.create_order(
                items=[
                    {"menu_item_id": self.item_a.id, "quantity": 1},
                    {"menu_item_id": self.item_b.id, "quantity": 2},
                    {"menu_item_id": 999999, "quantity": 1},
                ]
            )
        self.assertEqual(Order.objects.count(), before_orders)
        self.assertEqual(OrderItem.objects.count(), before_items)

    def test_unavailable_or_cross_restaurant_menu_item_is_rejected(self):
        self.item_b.is_available = False
        self.item_b.save(update_fields=["is_available"])
        for menu_item_id in (self.item_b.id,):
            with self.subTest(menu_item_id=menu_item_id), self.assertRaises(ValidationError):
                self.create_order(items=[{"menu_item_id": menu_item_id, "quantity": 1}])
        other_category = MenuCategory.objects.create(restaurant=self.other_restaurant, name="Other")
        other_item = MenuItem.objects.create(
            category=other_category, name="Other item", price=Decimal("1.00")
        )
        with self.assertRaises(ValidationError):
            self.create_order(items=[{"menu_item_id": other_item.id, "quantity": 1}])

    def test_table_and_reservation_must_match_restaurant_and_each_other(self):
        other_table = RestaurantTable.objects.create(
            restaurant=self.other_restaurant, table_number=1, capacity=2
        )
        alternate_table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=2, capacity=2
        )
        with self.assertRaises(ValidationError):
            self.create_order(table_id=other_table.id)
        reservation = Reservation.objects.create(
            restaurant=self.restaurant,
            table=self.table,
            customer=self.owner,
            reservation_date=timezone.localdate() + timedelta(days=1),
            start_time=time(18),
            end_time=time(19),
            party_size=2,
        )
        with self.assertRaises(ValidationError):
            self.create_order(table_id=other_table.id, reservation_id=reservation.id)
        with self.assertRaises(ValidationError):
            self.create_order(table_id=alternate_table.id, reservation_id=reservation.id)
        other_reservation = Reservation.objects.create(
            restaurant=self.other_restaurant,
            table=other_table,
            customer=self.owner,
            reservation_date=timezone.localdate() + timedelta(days=1),
            start_time=time(18),
            end_time=time(19),
            party_size=2,
        )
        with self.assertRaises(ValidationError):
            self.create_order(reservation_id=other_reservation.id)

    def test_item_mutations_recalculate_totals_and_preserve_nonempty_order(self):
        order = self.create_order(
            items=[
                {"menu_item_id": self.item_a.id, "quantity": 2},
                {"menu_item_id": self.item_b.id, "quantity": 1},
            ]
        )
        first, second = list(order.order_items.order_by("id"))
        update_order_item(
            restaurant=self.restaurant, order_id=order.id, item_id=first.id, quantity=3
        )
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("41.75"))
        added = add_order_item(
            restaurant=self.restaurant,
            order_id=order.id,
            menu_item_id=self.item_b.id,
            quantity=2,
        )
        order.refresh_from_db()
        self.assertEqual(added.line_total, Decimal("8.50"))
        self.assertEqual(order.subtotal, Decimal("50.25"))
        remove_order_item(restaurant=self.restaurant, order_id=order.id, item_id=second.id)
        order.refresh_from_db()
        self.assertEqual(order.total, Decimal("46.00"))
        remaining = list(order.order_items.all())
        self.assertEqual(len(remaining), 2)
        remove_order_item(restaurant=self.restaurant, order_id=order.id, item_id=remaining[0].id)
        sole_item = order.order_items.first()
        with self.assertRaises(ValidationError):
            remove_order_item(restaurant=self.restaurant, order_id=order.id, item_id=sole_item.id)

    def test_valid_and_invalid_status_transitions_and_terminal_protection(self):
        order = self.create_order()
        order = update_order(
            restaurant=self.restaurant,
            order_id=order.id,
            data={"status": Order.Status.CONFIRMED},
            actor=self.owner,
        )
        self.assertEqual(order.status, Order.Status.CONFIRMED)
        with self.assertRaises(ValidationError):
            update_order(
                restaurant=self.restaurant,
                order_id=order.id,
                data={"status": Order.Status.READY},
                actor=self.owner,
            )
        cancel_order(restaurant=self.restaurant, order_id=order.id, actor=self.owner)
        with self.assertRaises(ValidationError):
            update_order(
                restaurant=self.restaurant,
                order_id=order.id,
                data={"status": Order.Status.PENDING},
                actor=self.owner,
            )
