from rest_framework.permissions import BasePermission

from .models import MenuCategory


class IsMenuOwner(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        restaurant = obj.restaurant if isinstance(obj, MenuCategory) else obj.category.restaurant
        return restaurant.owner_id == request.user.id
