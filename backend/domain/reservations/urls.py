from django.urls import path

from .views import ReservationEndpoint

urlpatterns = [path("", ReservationEndpoint.as_view(), name="reservations-root")]
