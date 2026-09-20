from common.responses import accepted
from rest_framework.views import APIView


class TableEndpoint(APIView):
    def get(self, request):
        return accepted("Tables API is prepared but not implemented.")
