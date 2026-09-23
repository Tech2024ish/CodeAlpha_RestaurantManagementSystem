from .models import Restaurant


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
