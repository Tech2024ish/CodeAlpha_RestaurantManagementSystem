from datetime import date, datetime, time, timedelta

from django.db.models import QuerySet
from django.utils import timezone

from domain.orders.models import Order, OrderItem
from domain.restaurants.models import Restaurant
from domain.restaurants.permissions import RestaurantRolePolicy

from .queries import orders_with_payment_balances


def restaurant_for_report_access(*, restaurant_id: int, user) -> Restaurant | None:
    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None or not RestaurantRolePolicy.can_view_reports(
        user=user, restaurant=restaurant
    ):
        return None
    return restaurant


def report_datetime_bounds(*, start_date: date, end_date: date) -> tuple[datetime, datetime]:
    """Inclusive calendar dates in the configured Django timezone, as [start, next day)."""
    current_timezone = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(start_date, time.min), current_timezone)
    end_exclusive = timezone.make_aware(
        datetime.combine(end_date + timedelta(days=1), time.min), current_timezone
    )
    return start, end_exclusive


def orders_for_report(
    *, restaurant: Restaurant, start_date: date, end_date: date
) -> QuerySet[Order]:
    start, end_exclusive = report_datetime_bounds(start_date=start_date, end_date=end_date)
    return Order.objects.filter(
        restaurant=restaurant, created_at__gte=start, created_at__lt=end_exclusive
    )


def orders_with_balances_for_report(
    *, restaurant: Restaurant, start_date: date, end_date: date
) -> QuerySet[Order]:
    return orders_with_payment_balances(
        orders_for_report(restaurant=restaurant, start_date=start_date, end_date=end_date)
    )


def order_items_for_report(
    *, restaurant: Restaurant, start_date: date, end_date: date
) -> QuerySet[OrderItem]:
    start, end_exclusive = report_datetime_bounds(start_date=start_date, end_date=end_date)
    return OrderItem.objects.filter(
        order__restaurant=restaurant,
        order__created_at__gte=start,
        order__created_at__lt=end_exclusive,
    ).exclude(order__status=Order.Status.CANCELLED)
