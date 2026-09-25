# mypy: ignore-errors

from django.conf import settings
from django.db import models

from domain.restaurants.models import Restaurant, RestaurantTable


class Reservation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"
        COMPLETED = "completed", "Completed"

    restaurant = models.ForeignKey(
        Restaurant, on_delete=models.CASCADE, related_name="reservations"
    )
    table = models.ForeignKey(
        RestaurantTable, on_delete=models.PROTECT, related_name="reservations"
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations"
    )
    reservation_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    party_size = models.PositiveIntegerField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["reservation_date", "start_time", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(party_size__gt=0), name="reservation_party_positive"
            ),
            models.CheckConstraint(
                condition=models.Q(end_time__gt=models.F("start_time")),
                name="reservation_end_after_start",
            ),
            models.CheckConstraint(
                condition=models.Q(status__in=["pending", "confirmed", "cancelled", "completed"]),
                name="reservation_status_valid",
            ),
        ]
        indexes = [
            models.Index(fields=["restaurant", "reservation_date", "status"]),
            models.Index(fields=["table", "reservation_date", "start_time"]),
            models.Index(fields=["customer", "reservation_date"]),
        ]

    def __str__(self):
        return f"Reservation {self.pk} for {self.restaurant} on {self.reservation_date}"
