from rest_framework.permissions import BasePermission

from .models import RestaurantMembership


class HasRestaurantAccess(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return obj.owner_id == request.user.id


class RestaurantRolePolicy:
    """Central policy for membership administration; future domains can reuse it."""

    @staticmethod
    def is_owner(*, user, restaurant):
        return restaurant.owner_id == user.id

    @staticmethod
    def can_view_members(*, user, restaurant):
        return (
            RestaurantRolePolicy.is_owner(user=user, restaurant=restaurant)
            or RestaurantMembership.objects.filter(
                restaurant=restaurant, user=user, role=RestaurantMembership.Role.MANAGER
            ).exists()
        )
