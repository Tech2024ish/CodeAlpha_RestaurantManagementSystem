from datetime import date, datetime

from domain.restaurants.models import Restaurant
from domain.restaurants.permissions import RestaurantRolePolicy

from .models import Order, OrderItem


def restaurant_for_order_access(*, restaurant_id, user, access="view"):
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None:
        return None
    policies = {
        "view": RestaurantRolePolicy.can_view_orders,
        "create": RestaurantRolePolicy.can_create_orders,
        "operate": RestaurantRolePolicy.can_operate_orders,
        "manage": RestaurantRolePolicy.can_manage_orders,
    }
    if not policies[access](user=user, restaurant=restaurant):
        return None
    return restaurant


def orders_for_restaurant(
    *,
    restaurant,
    status=None,
    table_id=None,
    reservation_id=None,
    customer_id=None,
    created_from: date | None = None,
    created_to: date | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
):
    queryset = (
        Order.objects.filter(restaurant=restaurant)
        .select_related("restaurant", "table", "reservation", "customer")
        .prefetch_related("order_items")
        .order_by("-created_at", "-id")
    )
    if status:
        queryset = queryset.filter(status=status)
    if table_id is not None:
        queryset = queryset.filter(table_id=table_id)
    if reservation_id is not None:
        queryset = queryset.filter(reservation_id=reservation_id)
    if customer_id is not None:
        queryset = queryset.filter(customer_id=customer_id)
    if created_from is not None:
        queryset = queryset.filter(created_at__date__gte=created_from)
    if created_to is not None:
        queryset = queryset.filter(created_at__date__lte=created_to)
    if created_after is not None:
        queryset = queryset.filter(created_at__gt=created_after)
    if created_before is not None:
        queryset = queryset.filter(created_at__lt=created_before)
    return queryset


def order_for_restaurant(*, restaurant, order_id):
    return orders_for_restaurant(restaurant=restaurant).filter(pk=order_id).first()


def order_item_for_order(*, order, item_id):
    return OrderItem.objects.filter(order=order, pk=item_id).first()
