# mypy: ignore-errors

from django.conf import settings
from django.db import models


class Restaurant(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="restaurants"
    )
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]
        indexes = [models.Index(fields=["owner", "is_active"])]

    def __str__(self):
        return self.name


class RestaurantMembership(models.Model):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        MANAGER = "manager", "Manager"
        STAFF = "staff", "Staff"

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="restaurant_memberships"
    )
    role = models.CharField(max_length=16, choices=Role.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["restaurant_id", "user_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["restaurant", "user"], name="unique_restaurant_membership"
            )
        ]
        indexes = [
            models.Index(fields=["restaurant", "role"]),
            models.Index(fields=["user", "restaurant"], name="restaurants_user_id_6cb2c5_idx"),
        ]

    def __str__(self):
        return f"{self.user} at {self.restaurant} ({self.role})"


class RestaurantTable(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Available"
        OCCUPIED = "occupied", "Occupied"
        RESERVED = "reserved", "Reserved"
        INACTIVE = "inactive", "Inactive"

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="tables")
    table_number = models.PositiveIntegerField()
    capacity = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.AVAILABLE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["table_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["restaurant", "table_number"], name="unique_table_number_per_restaurant"
            ),
            models.CheckConstraint(
                condition=models.Q(table_number__gt=0), name="restaurant_table_number_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(capacity__gt=0), name="restaurant_table_capacity_positive"
            ),
        ]
        indexes = [models.Index(fields=["restaurant", "status"])]

    def __str__(self):
        return f"{self.restaurant} table {self.table_number}"
