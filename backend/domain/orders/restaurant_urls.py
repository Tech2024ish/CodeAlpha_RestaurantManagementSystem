from django.urls import path

from .views import (
    RestaurantOrderDetailView,
    RestaurantOrderItemDetailView,
    RestaurantOrderItemsView,
    RestaurantOrdersView,
    RestaurantOrderTransitionView,
)

urlpatterns = [
    path(
        "<int:restaurant_id>/orders/",
        RestaurantOrdersView.as_view(),
        name="restaurant-orders",
    ),
    path(
        "<int:restaurant_id>/orders/<int:order_id>/",
        RestaurantOrderDetailView.as_view(),
        name="restaurant-order-detail",
    ),
    path(
        "<int:restaurant_id>/orders/<int:order_id>/items/",
        RestaurantOrderItemsView.as_view(),
        name="restaurant-order-items",
    ),
    path(
        "<int:restaurant_id>/orders/<int:order_id>/items/<int:item_id>/",
        RestaurantOrderItemDetailView.as_view(),
        name="restaurant-order-item-detail",
    ),
    path(
        "<int:restaurant_id>/orders/<int:order_id>/<str:action>/",
        RestaurantOrderTransitionView.as_view(),
        name="restaurant-order-transition",
    ),
]
