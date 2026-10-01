from django.urls import path

from .views import RestaurantAuditEventsView

urlpatterns = [
    path(
        "<int:restaurant_id>/audit-events/",
        RestaurantAuditEventsView.as_view(),
        name="restaurant-audit-events",
    ),
]
