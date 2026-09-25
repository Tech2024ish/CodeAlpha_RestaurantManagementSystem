from common.responses import accepted
from django.urls import path
from rest_framework.views import APIView


class ReservationEndpoint(APIView):
    def get(self, request):
        return accepted("Reservations API is prepared but not implemented.")


urlpatterns = [path("", ReservationEndpoint.as_view(), name="reservations-root")]
