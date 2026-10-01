from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from domain.identity.models import User
from domain.inventory.models import InventoryItem, InventoryMovement
from domain.restaurants.models import Restaurant


class InventoryModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("owner@example.com", "Strong-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.user, name="Cafe")
        self.item = InventoryItem.objects.create(
            restaurant=self.restaurant, name="Rice", unit=InventoryItem.Unit.KILOGRAM
        )

    def test_items_are_tenant_unique_and_same_name_is_allowed_elsewhere(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            InventoryItem.objects.create(restaurant=self.restaurant, name="Rice", unit="kg")
        other = Restaurant.objects.create(owner=self.user, name="Second")
        self.assertTrue(InventoryItem.objects.create(restaurant=other, name="Rice", unit="kg"))

    def test_movement_constraints_and_immutability(self):
        movement = InventoryMovement.objects.create(
            item=self.item,
            movement_type=InventoryMovement.Type.RECEIPT,
            quantity_delta=Decimal("2.250"),
            recorded_by=self.user,
        )
        movement.notes = "tampered"
        with self.assertRaises(ValidationError):
            movement.save()
        with self.assertRaises(ValidationError):
            movement.delete()
        with self.assertRaises(ValidationError):
            InventoryMovement.objects.filter(pk=movement.pk).update(notes="tampered")
        with self.assertRaises(ValidationError):
            InventoryMovement.objects.filter(pk=movement.pk).delete()
        self.item.unit = InventoryItem.Unit.GRAM
        with self.assertRaises(ValidationError):
            self.item.save()
        with self.assertRaises(IntegrityError), transaction.atomic():
            InventoryMovement.objects.create(
                item=self.item,
                movement_type=InventoryMovement.Type.RECEIPT,
                quantity_delta=Decimal("0.000"),
                recorded_by=self.user,
            )
