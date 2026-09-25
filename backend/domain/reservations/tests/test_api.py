from datetime import date, time, timedelta

from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from domain.identity.models import User
from domain.reservations.models import Reservation
from domain.restaurants.models import Restaurant, RestaurantMembership, RestaurantTable


class ReservationAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user("manager@example.com", "Secure-password-123")
        self.staff = User.objects.create_user("staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user("outsider@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe A")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Cafe B")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role=RestaurantMembership.Role.MANAGER
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role=RestaurantMembership.Role.STAFF
        )
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )
        self.other_table = RestaurantTable.objects.create(
            restaurant=self.other_restaurant, table_number=1, capacity=4
        )

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def list_url(self, restaurant=None):
        return f"/api/v1/restaurants/{(restaurant or self.restaurant).id}/reservations/"

    def detail_url(self, reservation, restaurant=None):
        return f"{self.list_url(restaurant)}{reservation.id}/"

    def payload(self, **overrides):
        values = {
            "table_id": self.table.id,
            "reservation_date": (date.today() + timedelta(days=1)).isoformat(),
            "start_time": "18:00:00",
            "end_time": "19:00:00",
            "party_size": 2,
            "notes": "Window seat",
        }
        values.update(overrides)
        return values

    def create_booking(self, **overrides):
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

    def test_owner_and_manager_can_create_list_retrieve_update_and_cancel(self):
        for user in (self.owner, self.manager):
            with self.subTest(role=user.email):
                self.authenticate(user)
                slot = self.payload(
                    start_time="18:00:00" if user == self.owner else "20:00:00",
                    end_time="19:00:00" if user == self.owner else "21:00:00",
                )
                created = self.client.post(self.list_url(), slot)
                self.assertEqual(created.status_code, 201, created.data)
                reservation_id = created.data["id"]
                self.assertEqual(created.data["status"], Reservation.Status.PENDING)
                self.assertEqual(created.data["customer_id"], user.id)
                self.assertNotIn("email", created.data)
                self.assertEqual(self.client.get(self.list_url()).status_code, 200)
                detail = f"{self.list_url()}{reservation_id}/"
                self.assertEqual(self.client.get(detail).status_code, 200)
                updated = self.client.patch(
                    detail, {"notes": "Updated"}, content_type="application/json"
                )
                self.assertEqual(updated.status_code, 200, updated.data)
                self.assertEqual(updated.data["notes"], "Updated")
                self.assertEqual(self.client.delete(detail).status_code, 204)
                self.assertEqual(
                    Reservation.objects.get(pk=reservation_id).status,
                    Reservation.Status.CANCELLED,
                )

    def test_staff_can_view_and_create_but_cannot_update_or_cancel(self):
        self.authenticate(self.staff)
        existing = self.create_booking()
        self.assertEqual(self.client.get(self.list_url()).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url(existing)).status_code, 200)
        created = self.client.post(
            self.list_url(), self.payload(start_time="20:00:00", end_time="21:00:00")
        )
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(
            self.client.patch(
                self.detail_url(existing), {"notes": "No"}, content_type="application/json"
            ).status_code,
            404,
        )
        self.assertEqual(self.client.delete(self.detail_url(existing)).status_code, 404)

    def test_unauthenticated_and_nonmember_requests_are_rejected(self):
        self.assertEqual(self.client.get(self.list_url()).status_code, 401)
        self.assertEqual(self.client.post(self.list_url(), self.payload()).status_code, 401)
        self.authenticate(self.outsider)
        self.assertEqual(self.client.get(self.list_url()).status_code, 404)

    def test_existing_top_level_reservations_placeholder_route_is_unchanged(self):
        self.authenticate(self.owner)
        response = self.client.get("/api/v1/reservations/")
        self.assertEqual(response.status_code, 501)

    def test_cross_restaurant_reservation_ids_are_not_accessible(self):
        reservation = self.create_booking()
        other_reservation = self.create_booking(
            restaurant=self.other_restaurant, table=self.other_table, customer=self.outsider
        )
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.get(self.detail_url(reservation, self.other_restaurant)).status_code, 404
        )
        self.assertEqual(
            self.client.patch(
                self.detail_url(other_reservation),
                {"notes": "x"},
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(self.client.delete(self.detail_url(other_reservation)).status_code, 404)

    def test_invalid_inputs_are_rejected(self):
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.post(self.list_url(), self.payload(party_size=0)).status_code, 400
        )
        self.assertEqual(
            self.client.post(self.list_url(), self.payload(party_size=5)).status_code, 400
        )
        self.assertEqual(
            self.client.post(self.list_url(), self.payload(end_time="17:00:00")).status_code, 400
        )
        self.assertEqual(
            self.client.post(
                self.list_url(), self.payload(table_id=self.other_table.id)
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(self.list_url(), self.payload(status="confirmed")).status_code, 400
        )

    def test_inactive_table_cannot_be_booked(self):
        self.table.status = RestaurantTable.Status.INACTIVE
        self.table.save(update_fields=["status"])
        self.authenticate(self.owner)
        self.assertEqual(self.client.post(self.list_url(), self.payload()).status_code, 400)

    def test_referenced_table_cannot_be_deleted(self):
        self.create_booking()
        self.authenticate(self.owner)
        response = self.client.delete(
            f"/api/v1/restaurants/{self.restaurant.id}/tables/{self.table.id}/"
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(RestaurantTable.objects.filter(pk=self.table.id).exists())

    def test_status_date_table_filters_and_pagination(self):
        first = self.create_booking()
        self.create_booking(
            start_time=time(20), end_time=time(21), status=Reservation.Status.CANCELLED
        )
        self.authenticate(self.owner)
        url = (
            self.list_url() + f"?status=pending&date={first.reservation_date}&table={self.table.id}"
        )
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], first.id)
        self.assertEqual(self.client.get(self.list_url() + "?status=bad").status_code, 400)
        self.assertEqual(self.client.get(self.list_url() + "?date=not-a-date").status_code, 400)
