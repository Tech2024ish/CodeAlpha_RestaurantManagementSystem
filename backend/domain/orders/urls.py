from django.urls import path

from .views import OrderEndpoint

urlpatterns = [path("", OrderEndpoint.as_view(), name="orders-root")]
