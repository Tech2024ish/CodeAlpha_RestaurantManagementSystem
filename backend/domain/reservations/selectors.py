from datetime import date

from domain.restaurants.models import Restaurant
from domain.restaurants.permissions import RestaurantRolePolicy

from .models import Reservation


def restaurant_for_reservation_access(*, restaurant_id, user, access="view"):
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None:
        return None
    policy = {
        "view": RestaurantRolePolicy.can_view_reservations,
        "create": RestaurantRolePolicy.can_create_reservations,
        "manage": RestaurantRolePolicy.can_manage_reservations,
    }[access]
    allowed = policy(user=user, restaurant=restaurant)
    return restaurant if allowed else None


def reservations_for_restaurant(
    *, restaurant, status=None, reservation_date: date | None = None, table_id=None
):
    queryset = Reservation.objects.filter(restaurant=restaurant).select_related(
        "restaurant", "table", "customer"
    )
    if status:
        queryset = queryset.filter(status=status)
    if reservation_date:
        queryset = queryset.filter(reservation_date=reservation_date)
    if table_id is not None:
        queryset = queryset.filter(table_id=table_id)
    return queryset


def reservation_for_restaurant(*, restaurant, reservation_id):
    return reservations_for_restaurant(restaurant=restaurant).filter(pk=reservation_id).first()
