from django.db.models import DecimalField, Sum, Value
from django.db.models.functions import Coalesce

from domain.restaurants.models import Restaurant
from domain.restaurants.permissions import RestaurantRolePolicy

from .models import InventoryItem, InventoryMovement

BALANCE_FIELD: DecimalField = DecimalField(max_digits=14, decimal_places=3)
ZERO_QUANTITY: Value = Value(0, output_field=BALANCE_FIELD)


def restaurant_for_inventory_access(*, restaurant_id, user, write=False):
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None:
        return None
    allowed = (
        RestaurantRolePolicy.can_manage_inventory(user=user, restaurant=restaurant)
        if write
        else RestaurantRolePolicy.can_view_inventory(user=user, restaurant=restaurant)
    )
    return restaurant if allowed else None


def items_for_restaurant(*, restaurant, active=None, search=None):
    items = InventoryItem.objects.filter(restaurant=restaurant).annotate(
        balance=Coalesce(
            Sum("movements__quantity_delta"), ZERO_QUANTITY, output_field=BALANCE_FIELD
        )
    )
    if active is not None:
        items = items.filter(is_active=active)
    if search:
        items = items.filter(name__icontains=search)
    return items.order_by("name", "pk")


def item_for_restaurant(*, restaurant, item_id):
    return items_for_restaurant(restaurant=restaurant).filter(pk=item_id).first()


def movements_for_item(*, item, movement_type=None):
    movements = InventoryMovement.objects.filter(item=item).select_related("recorded_by", "item")
    if movement_type:
        movements = movements.filter(movement_type=movement_type)
    return movements.order_by("-created_at", "-pk")
