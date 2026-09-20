from django.urls import path

from .views import InventoryEndpoint

urlpatterns = [path("", InventoryEndpoint.as_view(), name="inventory-root")]
