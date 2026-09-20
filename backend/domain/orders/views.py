from common.responses import accepted
from rest_framework.views import APIView


class OrderEndpoint(APIView):
    def get(self, request):
        return accepted("Orders API is prepared but not implemented.")
