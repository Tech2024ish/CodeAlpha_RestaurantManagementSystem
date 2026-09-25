from common.responses import accepted
from django.urls import path
from rest_framework.views import APIView


class OrderEndpoint(APIView):
    def get(self, request):
        return accepted("Orders API is prepared but not implemented.")


urlpatterns = [path("", OrderEndpoint.as_view(), name="orders-root")]
