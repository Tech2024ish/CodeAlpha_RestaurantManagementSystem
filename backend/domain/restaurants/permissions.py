from rest_framework.permissions import BasePermission

from .models import RestaurantMembership


class HasRestaurantAccess(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return obj.owner_id == request.user.id


class RestaurantRolePolicy:
    """Central policy for membership and operational restaurant resources."""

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

    @staticmethod
    def role_for(*, user, restaurant):
        if RestaurantRolePolicy.is_owner(user=user, restaurant=restaurant):
            return RestaurantMembership.Role.OWNER
        return (
            RestaurantMembership.objects.filter(restaurant=restaurant, user=user)
            .values_list("role", flat=True)
            .first()
        )

    @staticmethod
    def can_view_tables(*, user, restaurant):
        return RestaurantRolePolicy.role_for(user=user, restaurant=restaurant) in {
            RestaurantMembership.Role.OWNER,
            RestaurantMembership.Role.MANAGER,
            RestaurantMembership.Role.STAFF,
        }

    @staticmethod
    def can_manage_tables(*, user, restaurant):
        return RestaurantRolePolicy.role_for(user=user, restaurant=restaurant) in {
            RestaurantMembership.Role.OWNER,
            RestaurantMembership.Role.MANAGER,
        }

    @staticmethod
    def can_view_reservations(*, user, restaurant):
        return RestaurantRolePolicy.role_for(user=user, restaurant=restaurant) in {
            RestaurantMembership.Role.OWNER,
            RestaurantMembership.Role.MANAGER,
            RestaurantMembership.Role.STAFF,
        }

    @staticmethod
    def can_create_reservations(*, user, restaurant):
        return RestaurantRolePolicy.can_view_reservations(user=user, restaurant=restaurant)

    @staticmethod
    def can_manage_reservations(*, user, restaurant):
        return RestaurantRolePolicy.can_manage_tables(user=user, restaurant=restaurant)

    @staticmethod
    def can_view_orders(*, user, restaurant):
        return RestaurantRolePolicy.can_view_tables(user=user, restaurant=restaurant)

    @staticmethod
    def can_create_orders(*, user, restaurant):
        return RestaurantRolePolicy.can_view_tables(user=user, restaurant=restaurant)

    @staticmethod
    def can_operate_orders(*, user, restaurant):
        return RestaurantRolePolicy.can_view_tables(user=user, restaurant=restaurant)

    @staticmethod
    def can_manage_orders(*, user, restaurant):
        return RestaurantRolePolicy.can_manage_tables(user=user, restaurant=restaurant)

    @staticmethod
    def can_view_reports(*, user, restaurant):
        """Financial/operational reports are restricted to restaurant leadership."""
        return RestaurantRolePolicy.can_manage_tables(user=user, restaurant=restaurant)

    @staticmethod
    def can_view_inventory(*, user, restaurant):
        return RestaurantRolePolicy.role_for(user=user, restaurant=restaurant) in {
            RestaurantMembership.Role.OWNER,
            RestaurantMembership.Role.MANAGER,
            RestaurantMembership.Role.STAFF,
        }

    @staticmethod
    def can_manage_inventory(*, user, restaurant):
        return RestaurantRolePolicy.can_manage_tables(user=user, restaurant=restaurant)
