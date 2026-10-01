from decimal import Decimal
from uuid import uuid4

from django.db import IntegrityError, transaction
from django.test import TestCase

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.services import create_order
from domain.restaurants.models import Restaurant

from ..models import Payment


class PaymentModelTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        item = MenuItem.objects.create(category=category, name="Soup", price=Decimal("9.00"))
        self.order = create_order(
            restaurant=self.restaurant,
            actor=self.owner,
            items=[{"menu_item_id": item.pk, "quantity": 1}],
        )

    def create_payment(self, **overrides):
        values = {
            "order": self.order,
            "restaurant": self.restaurant,
            "amount": Decimal("1.00"),
            "payment_method": Payment.Method.CARD,
            "idempotency_key": uuid4(),
            "recorded_by": self.owner,
        }
        values.update(overrides)
        return Payment.objects.create(**values)

    def test_payment_method_status_amount_and_string_representation(self):
        payment = self.create_payment()
        self.assertEqual(payment.status, Payment.Status.COMPLETED)
        self.assertEqual(payment.amount, Decimal("1.00"))
        self.assertIn("Payment", str(payment))
        self.assertEqual(
            {method for method, _ in Payment.Method.choices},
            {"cash", "mobile_money", "card", "bank_transfer"},
        )

    def test_database_rejects_nonpositive_amount(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_payment(amount=Decimal("0.00"))

    def test_idempotency_key_is_unique_per_order(self):
        key = uuid4()
        self.create_payment(idempotency_key=key)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_payment(idempotency_key=key)
