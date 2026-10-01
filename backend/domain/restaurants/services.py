from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework.exceptions import ValidationError

from domain.audit.models import AuditEvent
from domain.audit.services import record_audit_event

from .models import Restaurant, RestaurantMembership, RestaurantTable


def create_restaurant(*, owner, **data):
    return Restaurant.objects.create(owner=owner, **data)


@transaction.atomic
def add_member(*, restaurant, user, role, actor):
    membership = RestaurantMembership.objects.create(restaurant=restaurant, user=user, role=role)
    record_audit_event(
        actor=actor,
        restaurant=restaurant,
        action=AuditEvent.Action.MEMBERSHIP_CREATED,
        resource_type=AuditEvent.ResourceType.MEMBERSHIP,
        resource_id=membership.pk,
        metadata={"member_user_id": user.pk, "role": role},
    )
    return membership


@transaction.atomic
def change_member_role(*, membership, role, actor):
    previous_role = membership.role
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    if previous_role != role:
        record_audit_event(
            actor=actor,
            restaurant=membership.restaurant,
            action=AuditEvent.Action.MEMBERSHIP_ROLE_CHANGED,
            resource_type=AuditEvent.ResourceType.MEMBERSHIP,
            resource_id=membership.pk,
            metadata={
                "member_user_id": membership.user_id,
                "from_role": previous_role,
                "to_role": role,
            },
        )
    return membership


@transaction.atomic
def remove_member(*, membership, actor):
    restaurant = membership.restaurant
    membership_id = membership.pk
    member_user_id = membership.user_id
    role = membership.role
    membership.delete()
    record_audit_event(
        actor=actor,
        restaurant=restaurant,
        action=AuditEvent.Action.MEMBERSHIP_REMOVED,
        resource_type=AuditEvent.ResourceType.MEMBERSHIP,
        resource_id=membership_id,
        metadata={"member_user_id": member_user_id, "role": role},
    )


def create_table(*, restaurant, **data):
    return RestaurantTable.objects.create(restaurant=restaurant, **data)


def update_table(*, table, **data):
    for field, value in data.items():
        setattr(table, field, value)
    table.save(update_fields=[*data.keys(), "updated_at"])
    return table


def delete_table(*, table):
    try:
        table.delete()
    except ProtectedError as exc:
        raise ValidationError("A table with reservations cannot be deleted.") from exc
