import json

from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from domain.identity.models import User
from domain.inventory.models import InventoryItem, InventoryMovement
from domain.restaurants.models import Restaurant, RestaurantMembership


class InventoryAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Strong-password-123")
        self.manager = User.objects.create_user("manager@example.com", "Strong-password-123")
        self.staff = User.objects.create_user("staff@example.com", "Strong-password-123")
        self.outsider = User.objects.create_user("outsider@example.com", "Strong-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Other")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role=RestaurantMembership.Role.MANAGER
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role=RestaurantMembership.Role.STAFF
        )
        self.item = InventoryItem.objects.create(
            restaurant=self.restaurant, name="Coffee beans", unit=InventoryItem.Unit.KILOGRAM
        )

    def items_url(self, restaurant=None):
        restaurant = restaurant or self.restaurant
        return f"/api/v1/restaurants/{restaurant.pk}/inventory/items/"

    def detail_url(self, item=None, restaurant=None):
        item = item or self.item
        return f"{self.items_url(restaurant)}{item.pk}/"

    def movements_url(self, item=None, restaurant=None):
        return f"{self.detail_url(item, restaurant)}movements/"

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def add_movement(self, *, movement_type="receipt", quantity_delta="5.000", **extra):
        return self.client.post(
            self.movements_url(),
            json.dumps(
                {
                    "movement_type": movement_type,
                    "quantity_delta": quantity_delta,
                    **extra,
                }
            ),
            content_type="application/json",
        )

    def test_owner_and_manager_can_manage_stock(self):
        for user in (self.owner, self.manager):
            with self.subTest(role=user.email):
                self.authenticate(user)
                created = self.client.post(
                    self.items_url(),
                    {"name": f"Flour {user.pk}", "unit": "kg"},
                    content_type="application/json",
                )
                self.assertEqual(created.status_code, 201, created.content)
                movement = self.add_movement()
                self.assertEqual(movement.status_code, 201, movement.content)
                self.assertEqual(movement.data["recorded_by_id"], user.pk)

    def test_staff_can_read_but_cannot_write(self):
        self.authenticate(self.staff)
        self.assertEqual(self.client.get(self.items_url()).status_code, 200)
        self.assertEqual(
            self.client.post(
                self.items_url(),
                {"name": "Sugar", "unit": "kg"},
                content_type="application/json",
            ).status_code,
            404,
        )
        self.assertEqual(self.add_movement().status_code, 404)

    def test_authentication_and_restaurant_isolation(self):
        self.assertEqual(self.client.get(self.items_url()).status_code, 401)
        self.authenticate(self.owner)
        self.assertEqual(self.client.get(self.items_url(self.other_restaurant)).status_code, 404)
        self.assertEqual(
            self.client.get(self.detail_url(restaurant=self.other_restaurant)).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.movements_url(restaurant=self.other_restaurant)).status_code, 404
        )

    def test_create_validation_and_duplicate_name(self):
        self.authenticate(self.owner)
        for payload in (
            {"name": "", "unit": "kg"},
            {"name": "Salt", "unit": "ounce"},
            {"name": "Coffee beans", "unit": "kg"},
        ):
            response = self.client.post(
                self.items_url(), json.dumps(payload), content_type="application/json"
            )
            self.assertEqual(response.status_code, 400, response.content)
        response = self.client.post(
            self.items_url(),
            json.dumps({"name": "Sugar", "unit": "kg", "restaurant": self.other_restaurant.pk}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["restaurant_id"], self.restaurant.pk)

    def test_movement_validation_balance_and_snapshot(self):
        self.authenticate(self.owner)
        self.assertEqual(self.add_movement().status_code, 201)
        issue = self.add_movement(movement_type="issue", quantity_delta="2.125")
        self.assertEqual(issue.status_code, 201, issue.content)
        self.assertEqual(issue.data["quantity_delta"], "-2.125")
        self.assertEqual(issue.data["unit"], "kg")
        listing = self.client.get(self.items_url())
        self.assertEqual(listing.data["results"][0]["balance"], "2.875")
        for payload in (
            {"movement_type": "receipt", "quantity_delta": "0"},
            {"movement_type": "other", "quantity_delta": "1"},
            {"movement_type": "issue", "quantity_delta": "4"},
        ):
            response = self.client.post(
                self.movements_url(), json.dumps(payload), content_type="application/json"
            )
            self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(InventoryMovement.objects.count(), 2)

    def test_archiving_and_filters_pagination_and_immutable_endpoints(self):
        self.authenticate(self.owner)
        self.add_movement()
        self.assertEqual(
            self.client.patch(self.movements_url(), {"notes": "edit"}).status_code, 405
        )
        self.assertEqual(self.client.delete(self.movements_url()).status_code, 405)
        response = self.client.patch(
            self.detail_url(), json.dumps({"is_active": False}), content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(response.data["is_active"])
        self.assertEqual(
            self.client.post(
                self.movements_url(),
                {"movement_type": "receipt", "quantity_delta": "1"},
                content_type="application/json",
            ).status_code,
            400,
        )
        self.assertEqual(self.client.get(self.items_url() + "?active=maybe").status_code, 400)
        self.assertEqual(self.client.get(self.items_url() + "?page_size=1").status_code, 200)

    def test_unit_cannot_change_after_ledger_exists(self):
        self.authenticate(self.owner)
        self.assertEqual(self.add_movement().status_code, 201)
        response = self.client.patch(
            self.detail_url(), json.dumps({"unit": "g"}), content_type="application/json"
        )
        self.assertEqual(response.status_code, 400)
