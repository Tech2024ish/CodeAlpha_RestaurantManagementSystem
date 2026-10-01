from common.responses import accepted
from django.urls import path
from rest_framework.views import APIView


class InventoryEndpoint(APIView):
    def get(self, request):
        return accepted("Use restaurant-scoped inventory endpoints.")


urlpatterns = [path("", InventoryEndpoint.as_view(), name="inventory-root")]
