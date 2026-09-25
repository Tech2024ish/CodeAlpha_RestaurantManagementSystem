from django.urls import path

from .views import RestaurantReservationDetailView, RestaurantReservationsView

urlpatterns = [
    path(
        "<int:restaurant_id>/reservations/",
        RestaurantReservationsView.as_view(),
        name="restaurant-reservations",
    ),
    path(
        "<int:restaurant_id>/reservations/<int:reservation_id>/",
        RestaurantReservationDetailView.as_view(),
        name="restaurant-reservation-detail",
    ),
]
