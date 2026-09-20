from common.responses import accepted
from rest_framework.views import APIView


class InventoryEndpoint(APIView):
    def get(self, request):
        return accepted("Inventory API is prepared but not implemented.")
