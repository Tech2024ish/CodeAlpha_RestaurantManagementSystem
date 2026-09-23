from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from domain.menu.serializers import PublicMenuSerializer

from .permissions import HasRestaurantAccess
from .selectors import active_restaurant_with_menu, restaurants_for_owner
from .serializers import RestaurantSerializer
from .services import create_restaurant


class RestaurantViewSet(viewsets.ModelViewSet):
    serializer_class = RestaurantSerializer
    permission_classes = [HasRestaurantAccess]

    def get_queryset(self):
        return restaurants_for_owner(owner=self.request.user)

    def perform_create(self, serializer):
        create_restaurant(owner=self.request.user, **serializer.validated_data)

    @action(detail=True, methods=["get"], permission_classes=[AllowAny], url_path="menu")
    def public_menu(self, request, pk=None):
        restaurant = active_restaurant_with_menu(restaurant_id=pk)
        if restaurant is None:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return Response(PublicMenuSerializer(restaurant).data)
