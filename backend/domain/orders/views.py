from datetime import date

from common.pagination import StandardResultsSetPagination
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from domain.restaurants.permissions import RestaurantRolePolicy

from .models import Order
from .permissions import OrderPermission
from .selectors import (
    order_for_restaurant,
    order_item_for_order,
    orders_for_restaurant,
    restaurant_for_order_access,
)
from .serializers import (
    OrderCreateSerializer,
    OrderItemAddSerializer,
    OrderItemQuantitySerializer,
    OrderItemSerializer,
    OrderMutationSerializer,
    OrderSerializer,
)
from .services import (
    add_order_item,
    cancel_order,
    create_order,
    remove_order_item,
    update_order,
    update_order_item,
)


class RestaurantOrdersView(APIView):
    permission_classes = [OrderPermission]

    def get(self, request, restaurant_id):
        restaurant = self._restaurant(request, restaurant_id)
        status_value = request.query_params.get("status")
        if status_value and status_value not in Order.Status.values:
            raise ValidationError({"status": "Invalid order status."})
        created_from = _query_date(request.query_params.get("date_from"), "date_from")
        created_to = _query_date(request.query_params.get("date_to"), "date_to")
        if created_from is not None and created_to is not None and created_from > created_to:
            raise ValidationError({"date_to": "date_to must be on or after date_from."})
        queryset = orders_for_restaurant(
            restaurant=restaurant,
            status=status_value,
            table_id=_positive_query_int(request.query_params.get("table"), "table"),
            reservation_id=_positive_query_int(
                request.query_params.get("reservation"), "reservation"
            ),
            customer_id=_positive_query_int(request.query_params.get("customer"), "customer"),
            created_from=created_from,
            created_to=created_to,
        )
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(OrderSerializer(page, many=True).data)

    def post(self, request, restaurant_id):
        restaurant = self._restaurant(request, restaurant_id, access="create")
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_order(restaurant=restaurant, **serializer.validated_data)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @staticmethod
    def _restaurant(request, restaurant_id, access="view"):
        restaurant = restaurant_for_order_access(
            restaurant_id=restaurant_id, user=request.user, access=access
        )
        if restaurant is None:
            raise NotFound()
        return restaurant


class RestaurantOrderDetailView(RestaurantOrdersView):
    def get(self, request, restaurant_id, order_id):
        restaurant = self._restaurant(request, restaurant_id)
        order = order_for_restaurant(restaurant=restaurant, order_id=order_id)
        if order is None:
            raise NotFound()
        return Response(OrderSerializer(order).data)

    def patch(self, request, restaurant_id, order_id):
        restaurant = self._restaurant(request, restaurant_id, access="operate")
        serializer = OrderMutationSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if "notes" in serializer.validated_data and not RestaurantRolePolicy.can_manage_orders(
            user=request.user, restaurant=restaurant
        ):
            raise PermissionDenied("Staff may update order status, but not order notes.")
        order = update_order(
            restaurant=restaurant, order_id=order_id, data=serializer.validated_data
        )
        return Response(OrderSerializer(order).data)

    def delete(self, request, restaurant_id, order_id):
        restaurant = self._restaurant(request, restaurant_id, access="manage")
        cancel_order(restaurant=restaurant, order_id=order_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RestaurantOrderItemsView(RestaurantOrdersView):
    def post(self, request, restaurant_id, order_id):
        restaurant = self._restaurant(request, restaurant_id, access="operate")
        _get_scoped_order(restaurant=restaurant, order_id=order_id)
        serializer = OrderItemAddSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = add_order_item(restaurant=restaurant, order_id=order_id, **serializer.validated_data)
        return Response(OrderItemSerializer(item).data, status=status.HTTP_201_CREATED)


class RestaurantOrderItemDetailView(RestaurantOrderItemsView):
    def patch(self, request, restaurant_id, order_id, item_id):
        restaurant = self._restaurant(request, restaurant_id, access="operate")
        order = _get_scoped_order(restaurant=restaurant, order_id=order_id)
        if order_item_for_order(order=order, item_id=item_id) is None:
            raise NotFound()
        serializer = OrderItemQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = update_order_item(
            restaurant=restaurant,
            order_id=order_id,
            item_id=item_id,
            **serializer.validated_data,
        )
        return Response(OrderItemSerializer(item).data)

    def delete(self, request, restaurant_id, order_id, item_id):
        restaurant = self._restaurant(request, restaurant_id, access="operate")
        order = _get_scoped_order(restaurant=restaurant, order_id=order_id)
        if order_item_for_order(order=order, item_id=item_id) is None:
            raise NotFound()
        remove_order_item(restaurant=restaurant, order_id=order_id, item_id=item_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


def _get_scoped_order(*, restaurant, order_id):
    order = order_for_restaurant(restaurant=restaurant, order_id=order_id)
    if order is None:
        raise NotFound()
    return order


def _positive_query_int(value, field):
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ValidationError({field: "A positive integer is required."}) from exc
    if parsed <= 0:
        raise ValidationError({field: "A positive integer is required."})
    return parsed


def _query_date(value, field) -> date | None:
    if value is None:
        return None
    parsed = parse_date(value)
    if parsed is None:
        raise ValidationError({field: "Use a valid ISO date (YYYY-MM-DD)."})
    return parsed
