from common.responses import accepted
from rest_framework.views import APIView


class RestaurantEndpoint(APIView):
    def get(self, request):
        return accepted("Restaurants API is prepared but not implemented.")
