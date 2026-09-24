from rest_framework import serializers

from domain.identity.models import User

from .models import Restaurant, RestaurantMembership, RestaurantTable


class RestaurantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Restaurant
        fields = (
            "id",
            "name",
            "description",
            "address",
            "phone",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class RestaurantMembershipSerializer(serializers.ModelSerializer):
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = RestaurantMembership
        fields = ("id", "user_id", "email", "role", "created_at", "updated_at")
        read_only_fields = fields


class AddRestaurantMemberSerializer(serializers.Serializer):
    user_id = serializers.PrimaryKeyRelatedField(source="user", queryset=User.objects.all())
    role = serializers.ChoiceField(
        choices=[RestaurantMembership.Role.MANAGER, RestaurantMembership.Role.STAFF]
    )

    def validate_user_id(self, user):
        restaurant = self.context["restaurant"]
        if user.id == restaurant.owner_id:
            raise serializers.ValidationError(
                "The restaurant owner is not managed through memberships."
            )
        if RestaurantMembership.objects.filter(restaurant=restaurant, user=user).exists():
            raise serializers.ValidationError("This user is already a restaurant member.")
        return user


class UpdateRestaurantMemberSerializer(serializers.Serializer):
    role = serializers.ChoiceField(
        choices=[RestaurantMembership.Role.MANAGER, RestaurantMembership.Role.STAFF]
    )


class RestaurantTableSerializer(serializers.ModelSerializer):
    restaurant_id = serializers.IntegerField(source="restaurant.id", read_only=True)

    class Meta:
        model = RestaurantTable
        fields = (
            "id",
            "restaurant_id",
            "table_number",
            "capacity",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "restaurant_id", "created_at", "updated_at")

    def validate_capacity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Capacity must be greater than zero.")
        return value

    def validate_table_number(self, value):
        restaurant = self.context["restaurant"]
        queryset = RestaurantTable.objects.filter(restaurant=restaurant, table_number=value)
        if self.instance is not None:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError(
                "This table number already exists for the restaurant."
            )
        return value
