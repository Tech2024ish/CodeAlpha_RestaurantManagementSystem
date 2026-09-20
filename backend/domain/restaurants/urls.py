from django.urls import path

from .views import RestaurantEndpoint

urlpatterns = [path("", RestaurantEndpoint.as_view(), name="restaurants-root")]
