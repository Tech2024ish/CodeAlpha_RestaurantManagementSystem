from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from domain.identity.models import User
from domain.restaurants.models import Restaurant, RestaurantMembership, RestaurantTable


class RestaurantTableModelTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe A")

    def test_default_status_and_scoped_uniqueness(self):
        table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )
        self.assertEqual(table.status, RestaurantTable.Status.AVAILABLE)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                RestaurantTable.objects.create(
                    restaurant=self.restaurant, table_number=1, capacity=2
                )
        other = Restaurant.objects.create(owner=self.owner, name="Cafe B")
        self.assertEqual(
            RestaurantTable.objects.create(
                restaurant=other, table_number=1, capacity=2
            ).table_number,
            1,
        )

    def test_capacity_constraint_rejects_zero_and_negative(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                RestaurantTable.objects.create(
                    restaurant=self.restaurant, table_number=1, capacity=0
                )
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                RestaurantTable.objects.create(
                    restaurant=self.restaurant, table_number=2, capacity=-1
                )


class RestaurantTableAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user("manager@example.com", "Secure-password-123")
        self.staff = User.objects.create_user("staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user("outsider@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe A")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Cafe B")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role="manager"
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role="staff"
        )
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )
        self.other_table = RestaurantTable.objects.create(
            restaurant=self.other_restaurant, table_number=1, capacity=2
        )

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def tables_url(self, restaurant=None):
        return f"/api/v1/restaurants/{(restaurant or self.restaurant).id}/tables/"

    def detail_url(self, table=None, restaurant=None):
        return f"{self.tables_url(restaurant)}{(table or self.table).id}/"

    def test_owner_full_crud_and_status_filter(self):
        self.authenticate(self.owner)
        created = self.client.post(self.tables_url(), {"table_number": 2, "capacity": 6})
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["status"], "available")
        self.assertEqual(self.client.get(self.tables_url()).status_code, 200)
        updated = self.client.patch(
            self.detail_url(),
            {"capacity": 5, "status": "occupied"},
            content_type="application/json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(
            self.client.get(f"{self.tables_url()}?status=occupied").json()[0]["id"], self.table.id
        )
        self.assertEqual(self.client.delete(self.detail_url()).status_code, 204)

    def test_manager_full_crud_and_staff_is_read_only(self):
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.post(self.tables_url(), {"table_number": 2, "capacity": 4}).status_code, 201
        )
        self.assertEqual(
            self.client.patch(
                self.detail_url(), {"status": "reserved"}, content_type="application/json"
            ).status_code,
            200,
        )
        self.assertEqual(self.client.delete(self.detail_url()).status_code, 204)
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=3, capacity=4
        )
        self.authenticate(self.staff)
        self.assertEqual(self.client.get(self.tables_url()).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url()).status_code, 200)
        self.assertEqual(
            self.client.post(self.tables_url(), {"table_number": 4, "capacity": 4}).status_code, 404
        )
        self.assertEqual(
            self.client.patch(
                self.detail_url(), {"capacity": 5}, content_type="application/json"
            ).status_code,
            404,
        )
        self.assertEqual(self.client.delete(self.detail_url()).status_code, 404)

    def test_validation_and_tenant_isolation(self):
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.post(self.tables_url(), {"table_number": 1, "capacity": 4}).status_code, 400
        )
        self.assertEqual(
            self.client.post(self.tables_url(), {"table_number": 2, "capacity": 0}).status_code, 400
        )
        self.assertEqual(
            self.client.patch(
                self.detail_url(), {"status": "bad"}, content_type="application/json"
            ).status_code,
            400,
        )
        self.assertEqual(self.client.get(self.tables_url(self.other_restaurant)).status_code, 404)
        self.assertEqual(
            self.client.get(self.detail_url(self.other_table, self.other_restaurant)).status_code,
            404,
        )
        self.assertEqual(
            self.client.patch(
                self.detail_url(self.other_table, self.other_restaurant),
                {"capacity": 4},
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.delete(
                self.detail_url(self.other_table, self.other_restaurant)
            ).status_code,
            404,
        )
        self.client.defaults.pop("HTTP_AUTHORIZATION")
        self.assertEqual(self.client.get(self.tables_url()).status_code, 401)
