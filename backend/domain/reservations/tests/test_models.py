from datetime import date, time, timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase

from domain.identity.models import User
from domain.reservations.models import Reservation
from domain.restaurants.models import Restaurant, RestaurantTable


class ReservationModelTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )

    def create_reservation(self, **overrides):
        values = {
            "restaurant": self.restaurant,
            "table": self.table,
            "customer": self.owner,
            "reservation_date": date.today() + timedelta(days=1),
            "start_time": time(18),
            "end_time": time(19),
            "party_size": 2,
        }
        values.update(overrides)
        return Reservation.objects.create(**values)

    def test_default_status_and_string_representation(self):
        reservation = self.create_reservation()
        self.assertEqual(reservation.status, Reservation.Status.PENDING)
        self.assertIn("Cafe", str(reservation))

    def test_database_constraints_reject_invalid_party_size_time_and_status(self):
        for overrides in (
            {"party_size": 0},
            {"start_time": time(19), "end_time": time(18)},
            {"status": "unknown"},
        ):
            with self.subTest(overrides=overrides), transaction.atomic():
                with self.assertRaises(IntegrityError):
                    self.create_reservation(**overrides)

    def test_party_size_equal_to_table_capacity_is_valid(self):
        reservation = self.create_reservation(party_size=4)
        self.assertEqual(reservation.party_size, self.table.capacity)
