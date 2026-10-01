from django.urls import path

from .views import (
    InventoryItemMovementsView,
    RestaurantInventoryItemDetailView,
    RestaurantInventoryItemsView,
)

urlpatterns = [
    path(
        "<int:restaurant_id>/inventory/items/",
        RestaurantInventoryItemsView.as_view(),
        name="restaurant-inventory-items",
    ),
    path(
        "<int:restaurant_id>/inventory/items/<int:item_id>/",
        RestaurantInventoryItemDetailView.as_view(),
        name="restaurant-inventory-item-detail",
    ),
    path(
        "<int:restaurant_id>/inventory/items/<int:item_id>/movements/",
        InventoryItemMovementsView.as_view(),
        name="restaurant-inventory-item-movements",
    ),
]
