# mypy: ignore-errors

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from domain.menu.models import MenuItem
from domain.reservations.models import Reservation
from domain.restaurants.models import Restaurant, RestaurantTable


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        PREPARING = "preparing", "Preparing"
        READY = "ready", "Ready"
        SERVED = "served", "Served"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="orders")
    table = models.ForeignKey(
        RestaurantTable,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="restaurant_orders",
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    notes = models.TextField(blank=True)
    subtotal = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    total = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "pending",
                        "confirmed",
                        "preparing",
                        "ready",
                        "served",
                        "cancelled",
                        "completed",
                    ]
                ),
                name="order_status_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(subtotal__gte=0), name="order_subtotal_nonnegative"
            ),
            models.CheckConstraint(
                condition=models.Q(total__gte=0), name="order_total_nonnegative"
            ),
        ]
        indexes = [
            models.Index(fields=["restaurant", "status", "created_at"]),
            models.Index(fields=["restaurant", "table", "created_at"]),
            models.Index(fields=["customer", "created_at"]),
            models.Index(fields=["reservation"]),
        ]

    def __str__(self):
        return f"Order {self.pk} at {self.restaurant} ({self.status})"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="order_items")
    menu_item = models.ForeignKey(
        MenuItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )
    item_name = models.CharField(max_length=150)
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    quantity = models.PositiveIntegerField()
    line_total = models.DecimalField(max_digits=14, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="order_item_quantity_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(unit_price__gte=0), name="order_item_unit_price_nonnegative"
            ),
            models.CheckConstraint(
                condition=models.Q(line_total__gte=0), name="order_item_line_total_nonnegative"
            ),
        ]
        indexes = [
            models.Index(fields=["order", "created_at"]),
            models.Index(fields=["menu_item"]),
        ]

    def __str__(self):
        return f"{self.quantity} x {self.item_name} (order {self.order_id})"
