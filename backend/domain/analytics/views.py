from common.responses import accepted
from rest_framework.views import APIView


class ReportsEndpoint(APIView):
    def get(self, request):
        return accepted("Reports API is prepared but not implemented.")
