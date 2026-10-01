from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from threading import Barrier
from unittest import skipUnless

from django.db import close_old_connections, connection
from django.test import TransactionTestCase

from domain.identity.models import User
from domain.reservations.exceptions import ReservationConflict
from domain.reservations.models import Reservation
from domain.reservations.services import create_reservation
from domain.restaurants.models import Restaurant, RestaurantTable


class ReservationConflictTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )
        self.reservation_date = date.today() + timedelta(days=1)

    def create(
        self, *, start=time(18), end=time(19), status=Reservation.Status.PENDING, table=None
    ):
        return Reservation.objects.create(
            restaurant=self.restaurant,
            table=table or self.table,
            customer=self.owner,
            reservation_date=self.reservation_date,
            start_time=start,
            end_time=end,
            party_size=2,
            status=status,
        )

    def data(self, start="18:00", end="19:00", **values):
        from datetime import datetime

        return {
            "table_id": self.table.id,
            "reservation_date": self.reservation_date,
            "start_time": datetime.strptime(start, "%H:%M").time(),
            "end_time": datetime.strptime(end, "%H:%M").time(),
            "party_size": 2,
            **values,
        }

    def test_overlap_rejected_but_adjacent_time_is_allowed(self):
        self.create()
        with self.assertRaises(ReservationConflict):
            create_reservation(
                restaurant=self.restaurant,
                customer=self.owner,
                actor=self.owner,
                **self.data("18:30", "19:30"),
            )
        adjacent = create_reservation(
            restaurant=self.restaurant,
            customer=self.owner,
            actor=self.owner,
            **self.data("19:00", "20:00"),
        )
        self.assertEqual(adjacent.start_time, time(19))

    def test_cancelled_booking_does_not_block_and_different_tables_do_not_conflict(self):
        self.create(status=Reservation.Status.CANCELLED)
        created = create_reservation(
            restaurant=self.restaurant, customer=self.owner, actor=self.owner, **self.data()
        )
        other_table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=2, capacity=4
        )
        separate = create_reservation(
            restaurant=self.restaurant,
            customer=self.owner,
            actor=self.owner,
            **self.data(table_id=other_table.id),
        )
        self.assertNotEqual(created.table_id, separate.table_id)

    def test_same_table_can_be_reserved_on_a_different_date(self):
        self.create()
        another_day = self.reservation_date + timedelta(days=1)
        booking = create_reservation(
            restaurant=self.restaurant,
            customer=self.owner,
            actor=self.owner,
            **self.data(reservation_date=another_day),
        )
        self.assertEqual(booking.reservation_date, another_day)

    @skipUnless(
        connection.vendor == "postgresql", "Row-level locking concurrency requires PostgreSQL."
    )
    def test_simultaneous_conflicting_creates_only_allow_one(self):
        barrier = Barrier(2)

        def attempt():
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return create_reservation(
                    restaurant=self.restaurant,
                    customer=self.owner,
                    actor=self.owner,
                    **self.data(),
                )
            except ReservationConflict:
                return None
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: attempt(), range(2)))
        self.assertEqual(sum(result is not None for result in results), 1)
        self.assertEqual(Reservation.objects.filter(table=self.table).count(), 1)
