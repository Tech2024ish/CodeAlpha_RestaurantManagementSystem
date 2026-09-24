from .models import Restaurant, RestaurantMembership
from .permissions import RestaurantRolePolicy


def restaurants_for_owner(*, owner):
    return Restaurant.objects.filter(owner=owner)


def active_restaurant_with_menu(*, restaurant_id):
    from django.db.models import Prefetch

    from domain.menu.models import MenuCategory, MenuItem

    categories = MenuCategory.objects.filter(is_active=True).prefetch_related(
        Prefetch(
            "items", queryset=MenuItem.objects.filter(is_available=True), to_attr="public_items"
        )
    )
    return (
        Restaurant.objects.filter(id=restaurant_id, is_active=True)
        .prefetch_related(
            Prefetch("menu_categories", queryset=categories, to_attr="public_categories")
        )
        .first()
    )


def restaurant_for_member_visibility(*, restaurant_id, user):
    restaurant = Restaurant.objects.filter(id=restaurant_id).first()
    if restaurant is not None and RestaurantRolePolicy.can_view_members(
        user=user, restaurant=restaurant
    ):
        return restaurant
    return None


def restaurant_for_owner(*, restaurant_id, owner):
    return Restaurant.objects.filter(id=restaurant_id, owner=owner).first()


def memberships_for_restaurant(*, restaurant):
    return RestaurantMembership.objects.filter(restaurant=restaurant).select_related("user")


def membership_for_restaurant(*, restaurant, membership_id):
    return memberships_for_restaurant(restaurant=restaurant).filter(id=membership_id).first()
