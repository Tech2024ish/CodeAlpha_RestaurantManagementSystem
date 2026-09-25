from django.db.models.deletion import ProtectedError
from rest_framework.exceptions import ValidationError

from .models import Restaurant, RestaurantMembership, RestaurantTable


def create_restaurant(*, owner, **data):
    return Restaurant.objects.create(owner=owner, **data)


def add_member(*, restaurant, user, role):
    return RestaurantMembership.objects.create(restaurant=restaurant, user=user, role=role)


def change_member_role(*, membership, role):
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    return membership


def remove_member(*, membership):
    membership.delete()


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
