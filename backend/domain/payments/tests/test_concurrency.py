from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless
from uuid import uuid4

from django.db import close_old_connections, connection
from django.test import TransactionTestCase
from rest_framework.exceptions import ValidationError

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.services import create_order
from domain.restaurants.models import Restaurant

from ..models import Payment
from ..services import create_payment


class PaymentConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        item = MenuItem.objects.create(category=category, name="Soup", price=Decimal("10.00"))
        self.order = create_order(
            restaurant=self.restaurant,
            actor=self.owner,
            items=[{"menu_item_id": item.pk, "quantity": 1}],
        )

    @skipUnless(
        connection.vendor == "postgresql", "Payment row-lock concurrency requires PostgreSQL."
    )
    def test_concurrent_payments_cannot_overpay_order(self):
        barrier = Barrier(2)

        def pay():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                try:
                    return create_payment(
                        restaurant=self.restaurant,
                        order_id=self.order.pk,
                        recorded_by=self.owner,
                        amount=Decimal("10.00"),
                        payment_method=Payment.Method.CASH,
                        idempotency_key=uuid4(),
                    )
                except ValidationError:
                    return None
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: pay(), range(2)))

        self.assertEqual(sum(result is not None for result in results), 1)
        payments = Payment.objects.filter(order=self.order)
        paid = sum(payments.values_list("amount", flat=True), start=Decimal("0.00"))
        self.order.refresh_from_db()
        self.assertEqual(paid, Decimal("10.00"))
        self.assertLessEqual(paid, self.order.total)
        self.assertEqual(payments.count(), 1)

    @skipUnless(
        connection.vendor == "postgresql", "Payment row-lock concurrency requires PostgreSQL."
    )
    def test_concurrent_retries_with_same_key_create_one_payment(self):
        barrier = Barrier(2)
        key = uuid4()

        def pay():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return create_payment(
                    restaurant=self.restaurant,
                    order_id=self.order.pk,
                    recorded_by=self.owner,
                    amount=Decimal("4.00"),
                    payment_method=Payment.Method.CASH,
                    idempotency_key=key,
                )
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: pay(), range(2)))

        self.assertEqual(sum(created for _, created in results), 1)
        self.assertEqual(Payment.objects.filter(order=self.order).count(), 1)
