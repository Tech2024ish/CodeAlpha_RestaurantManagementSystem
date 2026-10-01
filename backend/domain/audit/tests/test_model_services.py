from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from domain.audit.models import AuditEvent
from domain.audit.services import record_audit_event
from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.models import Order
from domain.orders.services import create_order
from domain.restaurants.models import Restaurant


class AuditEventServiceTests(TestCase):
    def setUp(self):
        self.actor = User.objects.create_user("audit@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.actor, name="Cafe")

    def record(self, **overrides):
        values = {
            "actor": self.actor,
            "restaurant": self.restaurant,
            "action": AuditEvent.Action.ORDER_STATUS_CHANGED,
            "resource_type": AuditEvent.ResourceType.ORDER,
            "resource_id": 12,
            "metadata": {"from_status": "pending", "to_status": "confirmed"},
        }
        values.update(overrides)
        return record_audit_event(**values)

    def test_event_records_actor_scope_resource_timestamp_and_safe_metadata(self):
        event = self.record()
        self.assertEqual(event.actor, self.actor)
        self.assertEqual(event.restaurant, self.restaurant)
        self.assertEqual(event.resource_id, "12")
        self.assertIsNotNone(event.created_at)
        self.assertEqual(event.metadata["to_status"], "confirmed")

    def test_actions_and_scope_are_controlled_and_sensitive_metadata_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.record(action="client_supplied_action")
        with self.assertRaises(ValidationError):
            self.record(restaurant=None)
        with self.assertRaises(ValidationError):
            self.record(metadata={"nested": {"refresh_token": "not-stored"}})
        with self.assertRaises(TypeError):
            self.record(created_at="2000-01-01T00:00:00Z")
        global_event = self.record(
            action=AuditEvent.Action.LOGIN,
            resource_type=AuditEvent.ResourceType.USER,
            resource_id=self.actor.pk,
            restaurant=None,
        )
        self.assertIsNone(global_event.restaurant_id)

    def test_database_constrains_action_values_and_global_event_scope(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            AuditEvent.objects.create(
                actor=self.actor,
                restaurant=self.restaurant,
                action="not_a_supported_action",
                resource_type=AuditEvent.ResourceType.ORDER,
                resource_id="1",
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            AuditEvent.objects.create(
                actor=self.actor,
                restaurant=None,
                action=AuditEvent.Action.ORDER_CREATED,
                resource_type=AuditEvent.ResourceType.ORDER,
                resource_id="1",
            )
        self.assertIn(AuditEvent.Action.LOGIN, AuditEvent.Action.values)

    def test_events_cannot_be_updated_or_deleted_by_supported_model_interfaces(self):
        event = self.record()
        event.metadata = {"changed": True}
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()
        with self.assertRaises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).update(action=AuditEvent.Action.ORDER_CREATED)
        with self.assertRaises(ValidationError):
            AuditEvent.objects.bulk_update([event], ["metadata"])
        with self.assertRaises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).delete()

    def test_audit_write_failure_rolls_back_the_business_mutation(self):
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        item = MenuItem.objects.create(category=category, name="Soup", price="4.00")
        with patch(
            "domain.orders.services.record_audit_event",
            side_effect=RuntimeError("audit unavailable"),
        ):
            with self.assertRaises(RuntimeError):
                create_order(
                    restaurant=self.restaurant,
                    actor=self.actor,
                    items=[{"menu_item_id": item.pk, "quantity": 1}],
                )
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(AuditEvent.objects.count(), 0)

    def test_outer_transaction_rollback_discards_audit_event(self):
        with self.assertRaises(RuntimeError):
            with transaction.atomic():
                self.record()
                raise RuntimeError("rollback operation")
        self.assertEqual(AuditEvent.objects.count(), 0)


class AuditEventImmutabilityTests(TestCase):
    def test_protected_actor_and_restaurant_keep_audit_attribution(self):
        actor = User.objects.create_user("history@example.com", "Secure-password-123")
        restaurant = Restaurant.objects.create(owner=actor, name="History")
        record_audit_event(
            actor=actor,
            restaurant=restaurant,
            action=AuditEvent.Action.MEMBERSHIP_CREATED,
            resource_type=AuditEvent.ResourceType.MEMBERSHIP,
            resource_id="member-1",
        )
        with self.assertRaises(ProtectedError):
            restaurant.delete()
        with self.assertRaises(ProtectedError):
            actor.delete()
