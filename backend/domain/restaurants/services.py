from .models import Restaurant, RestaurantMembership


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
