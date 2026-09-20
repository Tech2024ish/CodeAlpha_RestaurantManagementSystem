from common.responses import accepted
from rest_framework.views import APIView


class MenuEndpoint(APIView):
    def get(self, request):
        return accepted("Menu API is prepared but not implemented.")
