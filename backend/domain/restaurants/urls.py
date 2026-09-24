from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    RestaurantMemberDetailView,
    RestaurantMembersView,
    RestaurantTableDetailView,
    RestaurantTablesView,
    RestaurantViewSet,
)

router = DefaultRouter()
router.register("", RestaurantViewSet, basename="restaurant")
urlpatterns = [
    path(
        "<int:restaurant_id>/members/", RestaurantMembersView.as_view(), name="restaurant-members"
    ),
    path(
        "<int:restaurant_id>/members/<int:member_id>/",
        RestaurantMemberDetailView.as_view(),
        name="restaurant-member-detail",
    ),
    path("<int:restaurant_id>/tables/", RestaurantTablesView.as_view(), name="restaurant-tables"),
    path(
        "<int:restaurant_id>/tables/<int:table_id>/",
        RestaurantTableDetailView.as_view(),
        name="restaurant-table-detail",
    ),
] + router.urls
