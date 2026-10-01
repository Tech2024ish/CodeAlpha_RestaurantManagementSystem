from datetime import date, datetime, time, timedelta

from django.db.models import QuerySet
from django.utils import timezone

from domain.restaurants.models import Restaurant

from .models import AuditEvent


def audit_events_for_restaurant(
    *,
    restaurant: Restaurant,
    action: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    actor_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> QuerySet[AuditEvent]:
    events = AuditEvent.objects.filter(restaurant=restaurant).select_related("actor")
    if action:
        events = events.filter(action=action)
    if resource_type:
        events = events.filter(resource_type=resource_type)
    if resource_id:
        events = events.filter(resource_id=resource_id)
    if actor_id is not None:
        events = events.filter(actor_id=actor_id)
    current_timezone = timezone.get_current_timezone()
    if date_from is not None:
        start = timezone.make_aware(datetime.combine(date_from, time.min), current_timezone)
        events = events.filter(created_at__gte=start)
    if date_to is not None:
        end_exclusive = timezone.make_aware(
            datetime.combine(date_to + timedelta(days=1), time.min), current_timezone
        )
        events = events.filter(created_at__lt=end_exclusive)
    return events.order_by("-created_at", "-id")


def restaurant_for_audit_access(*, restaurant_id: int, user):
    from domain.restaurants.models import Restaurant
    from domain.restaurants.permissions import RestaurantRolePolicy

    restaurant = Restaurant.objects.filter(pk=restaurant_id).first()
    if restaurant is None or not RestaurantRolePolicy.can_view_reports(
        user=user, restaurant=restaurant
    ):
        return None
    return restaurant
