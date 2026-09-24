from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from domain.menu.serializers import PublicMenuSerializer

from .permissions import HasRestaurantAccess
from .selectors import (
    active_restaurant_with_menu,
    membership_for_restaurant,
    memberships_for_restaurant,
    restaurant_for_member_visibility,
    restaurant_for_owner,
    restaurants_for_owner,
)
from .serializers import (
    AddRestaurantMemberSerializer,
    RestaurantMembershipSerializer,
    RestaurantSerializer,
    UpdateRestaurantMemberSerializer,
)
from .services import add_member, change_member_role, create_restaurant, remove_member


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


class RestaurantMembersView(APIView):
    def get(self, request, restaurant_id):
        restaurant = restaurant_for_member_visibility(
            restaurant_id=restaurant_id, user=request.user
        )
        if restaurant is None:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return Response(
            RestaurantMembershipSerializer(
                memberships_for_restaurant(restaurant=restaurant), many=True
            ).data
        )

    def post(self, request, restaurant_id):
        restaurant = restaurant_for_owner(restaurant_id=restaurant_id, owner=request.user)
        if restaurant is None:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        serializer = AddRestaurantMemberSerializer(
            data=request.data, context={"restaurant": restaurant}
        )
        serializer.is_valid(raise_exception=True)
        membership = add_member(restaurant=restaurant, **serializer.validated_data)
        return Response(
            RestaurantMembershipSerializer(membership).data, status=status.HTTP_201_CREATED
        )


class RestaurantMemberDetailView(APIView):
    def get(self, request, restaurant_id, member_id):
        restaurant = restaurant_for_member_visibility(
            restaurant_id=restaurant_id, user=request.user
        )
        membership = (
            None
            if restaurant is None
            else membership_for_restaurant(restaurant=restaurant, membership_id=member_id)
        )
        if membership is None:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return Response(RestaurantMembershipSerializer(membership).data)

    def patch(self, request, restaurant_id, member_id):
        membership = self._owner_membership(request, restaurant_id, member_id)
        serializer = UpdateRestaurantMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(
            RestaurantMembershipSerializer(
                change_member_role(membership=membership, **serializer.validated_data)
            ).data
        )

    def delete(self, request, restaurant_id, member_id):
        remove_member(membership=self._owner_membership(request, restaurant_id, member_id))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @staticmethod
    def _owner_membership(request, restaurant_id, member_id):
        restaurant = restaurant_for_owner(restaurant_id=restaurant_id, owner=request.user)
        membership = (
            None
            if restaurant is None
            else membership_for_restaurant(restaurant=restaurant, membership_id=member_id)
        )
        if membership is None:
            from rest_framework.exceptions import NotFound

            raise NotFound()
        return membership
