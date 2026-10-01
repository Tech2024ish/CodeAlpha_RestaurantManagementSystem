# mypy: ignore-errors

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from domain.restaurants.models import Restaurant


class AuditEventQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError("Audit events are immutable.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValidationError("Audit events are immutable.")

    def bulk_create(
        self,
        objs,
        batch_size=None,
        ignore_conflicts=False,
        update_conflicts=False,
        update_fields=None,
        unique_fields=None,
    ):
        if update_conflicts:
            raise ValidationError("Audit events are immutable.")
        return super().bulk_create(
            objs,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_conflicts=update_conflicts,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )

    def delete(self):
        raise ValidationError("Audit events cannot be deleted.")


class AuditEvent(models.Model):
    class Action(models.TextChoices):
        LOGIN = "login", "Login"
        LOGOUT = "logout", "Logout"
        PASSWORD_RESET = "password_reset", "Password reset"
        PASSWORD_CHANGED = "password_changed", "Password changed"
        MEMBERSHIP_CREATED = "membership_created", "Membership created"
        MEMBERSHIP_ROLE_CHANGED = "membership_role_changed", "Membership role changed"
        MEMBERSHIP_REMOVED = "membership_removed", "Membership removed"
        RESERVATION_CREATED = "reservation_created", "Reservation created"
        RESERVATION_UPDATED = "reservation_updated", "Reservation updated"
        RESERVATION_CANCELLED = "reservation_cancelled", "Reservation cancelled"
        ORDER_CREATED = "order_created", "Order created"
        ORDER_STATUS_CHANGED = "order_status_changed", "Order status changed"
        ORDER_CANCELLED = "order_cancelled", "Order cancelled"
        PAYMENT_RECORDED = "payment_recorded", "Payment recorded"
        INVENTORY_ITEM_CREATED = "inventory_item_created", "Inventory item created"
        INVENTORY_ITEM_UPDATED = "inventory_item_updated", "Inventory item updated"
        INVENTORY_ITEM_ARCHIVED = "inventory_item_archived", "Inventory item archived"
        INVENTORY_MOVEMENT_RECORDED = "inventory_movement_recorded", "Inventory movement recorded"

    class ResourceType(models.TextChoices):
        USER = "user", "User"
        MEMBERSHIP = "restaurant_membership", "Restaurant membership"
        RESERVATION = "reservation", "Reservation"
        ORDER = "order", "Order"
        PAYMENT = "payment", "Payment"
        INVENTORY_ITEM = "inventory_item", "Inventory item"
        INVENTORY_MOVEMENT = "inventory_movement", "Inventory movement"

    restaurant = models.ForeignKey(
        Restaurant,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="audit_events",
    )
    action = models.CharField(max_length=40, choices=Action.choices)
    resource_type = models.CharField(max_length=32, choices=ResourceType.choices)
    resource_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    metadata = models.JSONField(default=dict, blank=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    action__in=[
                        "login",
                        "logout",
                        "password_reset",
                        "password_changed",
                        "membership_created",
                        "membership_role_changed",
                        "membership_removed",
                        "reservation_created",
                        "reservation_updated",
                        "reservation_cancelled",
                        "order_created",
                        "order_status_changed",
                        "order_cancelled",
                        "payment_recorded",
                        "inventory_item_created",
                        "inventory_item_updated",
                        "inventory_item_archived",
                        "inventory_movement_recorded",
                    ]
                ),
                name="audit_action_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    resource_type__in=[
                        "user",
                        "restaurant_membership",
                        "reservation",
                        "order",
                        "payment",
                        "inventory_item",
                        "inventory_movement",
                    ]
                ),
                name="audit_resource_type_valid",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(action__in=["login", "logout", "password_reset", "password_changed"])
                    & models.Q(restaurant__isnull=True)
                )
                | (
                    ~models.Q(
                        action__in=[
                            "login",
                            "logout",
                            "password_reset",
                            "password_changed",
                        ]
                    )
                    & models.Q(restaurant__isnull=False)
                ),
                name="audit_global_restaurant_scope_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["restaurant", "-created_at", "-id"], name="audit_rest_time_idx"),
            models.Index(
                fields=["restaurant", "action", "-created_at"], name="audit_rest_action_idx"
            ),
            models.Index(
                fields=["restaurant", "resource_type", "resource_id"],
                name="audit_rest_resource_idx",
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError("Audit events are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Audit events cannot be deleted.")

    def __str__(self):
        return f"{self.action} {self.resource_type} {self.resource_id} by {self.actor_id}"
