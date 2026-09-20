from common.responses import accepted
from rest_framework.views import APIView


class ReservationEndpoint(APIView):
    def get(self, request):
        return accepted("Reservations API is prepared but not implemented.")
