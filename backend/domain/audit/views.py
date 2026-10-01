from datetime import date

from common.pagination import StandardResultsSetPagination
from django.utils.dateparse import parse_date
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.views import APIView

from .models import AuditEvent
from .permissions import AuditReadPermission
from .selectors import audit_events_for_restaurant, restaurant_for_audit_access
from .serializers import AuditEventSerializer


class RestaurantAuditEventsView(APIView):
    permission_classes = [AuditReadPermission]

    def get(self, request, restaurant_id):
        restaurant = restaurant_for_audit_access(restaurant_id=restaurant_id, user=request.user)
        if restaurant is None:
            raise NotFound()
        action = request.query_params.get("action")
        resource_type = request.query_params.get("resource_type")
        if action and action not in AuditEvent.Action.values:
            raise ValidationError({"action": "Invalid audit action."})
        if resource_type and resource_type not in AuditEvent.ResourceType.values:
            raise ValidationError({"resource_type": "Invalid resource type."})
        date_from = _query_date(request.query_params.get("date_from"), "date_from")
        date_to = _query_date(request.query_params.get("date_to"), "date_to")
        if date_from is not None and date_to is not None and date_from > date_to:
            raise ValidationError({"date_to": "date_to must be on or after date_from."})
        queryset = audit_events_for_restaurant(
            restaurant=restaurant,
            action=action,
            resource_type=resource_type,
            resource_id=request.query_params.get("resource_id"),
            actor_id=_positive_int(request.query_params.get("actor"), "actor"),
            date_from=date_from,
            date_to=date_to,
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(AuditEventSerializer(page, many=True).data)


def _query_date(value: str | None, field: str) -> date | None:
    if value is None:
        return None
    parsed = parse_date(value)
    if parsed is None:
        raise ValidationError({field: "Use a valid ISO date (YYYY-MM-DD)."})
    return parsed


def _positive_int(value: str | None, field: str) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValidationError({field: "A positive integer is required."}) from exc
    if parsed <= 0:
        raise ValidationError({field: "A positive integer is required."})
    return parsed
