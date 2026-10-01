from datetime import date, time, timedelta

from django.test import TestCase
from rest_framework.exceptions import ValidationError

from domain.identity.models import User
from domain.reservations.models import Reservation
from domain.reservations.services import create_reservation
from domain.restaurants.models import Restaurant, RestaurantTable


class ReservationServiceTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )

    def data(self, **overrides):
        values = {
            "table_id": self.table.id,
            "reservation_date": date.today() + timedelta(days=1),
            "start_time": time(18),
            "end_time": time(19),
            "party_size": 2,
        }
        values.update(overrides)
        return values

    def test_create_sets_restaurant_table_customer_and_pending_status(self):
        reservation = create_reservation(
            restaurant=self.restaurant, customer=self.owner, actor=self.owner, **self.data()
        )
        self.assertEqual(reservation.restaurant, self.restaurant)
        self.assertEqual(reservation.table, self.table)
        self.assertEqual(reservation.customer, self.owner)
        self.assertEqual(reservation.status, Reservation.Status.PENDING)

    def test_service_rechecks_capacity_and_table_state(self):
        with self.assertRaises(ValidationError):
            create_reservation(
                restaurant=self.restaurant,
                customer=self.owner,
                actor=self.owner,
                **self.data(party_size=5),
            )
        self.table.status = RestaurantTable.Status.INACTIVE
        self.table.save(update_fields=["status"])
        with self.assertRaises(ValidationError):
            create_reservation(
                restaurant=self.restaurant, customer=self.owner, actor=self.owner, **self.data()
            )
