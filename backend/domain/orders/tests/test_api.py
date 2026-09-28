import json
from datetime import datetime, time, timedelta
from datetime import timezone as datetime_timezone
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.models import Order
from domain.reservations.models import Reservation
from domain.restaurants.models import Restaurant, RestaurantMembership, RestaurantTable


class OrderAPITests(TestCase):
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
        self.category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.other_category = MenuCategory.objects.create(
            restaurant=self.other_restaurant, name="Other"
        )
        self.pasta = MenuItem.objects.create(
            category=self.category, name="Pasta", price=Decimal("12.50")
        )
        self.salad = MenuItem.objects.create(
            category=self.category, name="Salad", price=Decimal("4.25")
        )
        self.other_item = MenuItem.objects.create(
            category=self.other_category, name="Other dish", price=Decimal("2.00")
        )
        self.unavailable_item = MenuItem.objects.create(
            category=self.category,
            name="Unavailable",
            price=Decimal("1.00"),
            is_available=False,
        )
        self.table = RestaurantTable.objects.create(
            restaurant=self.restaurant, table_number=1, capacity=4
        )
        self.other_table = RestaurantTable.objects.create(
            restaurant=self.other_restaurant, table_number=1, capacity=4
        )
        self.inactive_table = RestaurantTable.objects.create(
            restaurant=self.restaurant,
            table_number=2,
            capacity=4,
            status=RestaurantTable.Status.INACTIVE,
        )
        self.reservation = Reservation.objects.create(
            restaurant=self.restaurant,
            table=self.table,
            customer=self.owner,
            reservation_date=timezone.localdate() + timedelta(days=1),
            start_time=time(18),
            end_time=time(19),
            party_size=2,
        )
        self.other_reservation = Reservation.objects.create(
            restaurant=self.other_restaurant,
            table=self.other_table,
            customer=self.outsider,
            reservation_date=timezone.localdate() + timedelta(days=1),
            start_time=time(18),
            end_time=time(19),
            party_size=2,
        )

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def orders_url(self, restaurant=None):
        return f"/api/v1/restaurants/{(restaurant or self.restaurant).id}/orders/"

    def detail_url(self, order_id, restaurant=None):
        return f"{self.orders_url(restaurant)}{order_id}/"

    def item_url(self, order_id, item_id=None):
        base = f"{self.detail_url(order_id)}items/"
        return base if item_id is None else f"{base}{item_id}/"

    def action_url(self, order_id, action):
        return f"{self.detail_url(order_id)}{action}/"

    def payload(self, **overrides):
        value = {
            "table_id": self.table.id,
            "items": [
                {"menu_item_id": self.pasta.id, "quantity": 2},
                {"menu_item_id": self.salad.id, "quantity": 1},
            ],
        }
        value.update(overrides)
        return value

    def json_post(self, url, data):
        return self.client.post(url, json.dumps(data), content_type="application/json")

    def json_patch(self, url, data):
        return self.client.patch(url, json.dumps(data), content_type="application/json")

    def test_owner_and_manager_create_list_retrieve_update_and_cancel(self):
        for user in (self.owner, self.manager):
            with self.subTest(user=user.email):
                self.authenticate(user)
                response = self.json_post(self.orders_url(), self.payload(notes="No onions"))
                self.assertEqual(response.status_code, 201, response.content)
                order = response.data
                self.assertEqual(order["status"], Order.Status.PENDING)
                self.assertEqual(order["subtotal"], "29.25")
                self.assertEqual(order["total"], "29.25")
                self.assertIsNone(order["customer_id"])
                self.assertEqual(self.client.get(self.orders_url()).status_code, 200)
                self.assertEqual(self.client.get(self.detail_url(order["id"])).status_code, 200)
                updated = self.json_patch(
                    self.detail_url(order["id"]),
                    {"status": Order.Status.CONFIRMED, "notes": "Confirmed"},
                )
                self.assertEqual(updated.status_code, 200, updated.content)
                self.assertEqual(updated.data["status"], Order.Status.CONFIRMED)
                self.assertEqual(self.client.delete(self.detail_url(order["id"])).status_code, 204)
                self.assertEqual(Order.objects.get(pk=order["id"]).status, Order.Status.CANCELLED)

    def test_staff_can_create_and_transition_but_cannot_edit_notes_or_cancel_endpoint(self):
        self.authenticate(self.staff)
        created = self.json_post(self.orders_url(), self.payload())
        self.assertEqual(created.status_code, 201, created.content)
        order_id = created.data["id"]
        self.assertEqual(
            self.json_patch(
                self.detail_url(order_id), {"status": Order.Status.CONFIRMED}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.json_patch(self.detail_url(order_id), {"notes": "forbidden"}).status_code,
            403,
        )
        self.assertEqual(
            self.json_patch(
                self.detail_url(order_id), {"status": Order.Status.CANCELLED}
            ).status_code,
            403,
        )
        line = created.data["items"][0]
        self.assertEqual(
            self.json_patch(self.item_url(order_id, line["id"]), {"quantity": 3}).status_code,
            200,
        )
        self.assertEqual(self.client.delete(self.detail_url(order_id)).status_code, 404)

    def test_unauthenticated_and_cross_restaurant_order_access_are_rejected(self):
        self.assertEqual(self.client.get(self.orders_url()).status_code, 401)
        self.authenticate(self.owner)
        a_order = self.json_post(self.orders_url(), self.payload()).data
        self.authenticate(self.outsider)
        b_response = self.json_post(
            self.orders_url(self.other_restaurant),
            {
                "items": [{"menu_item_id": self.other_item.id, "quantity": 1}],
                "table_id": self.other_table.id,
            },
        )
        self.assertEqual(b_response.status_code, 201, b_response.content)
        b_order_id = b_response.data["id"]
        b_item_id = b_response.data["items"][0]["id"]
        self.authenticate(self.owner)
        self.assertEqual(self.client.get(self.detail_url(b_order_id)).status_code, 404)
        self.assertEqual(
            self.json_patch(self.detail_url(b_order_id), {"notes": "IDOR"}).status_code, 404
        )
        self.assertEqual(self.client.delete(self.detail_url(b_order_id)).status_code, 404)
        self.assertEqual(
            self.json_patch(self.item_url(a_order["id"], b_item_id), {"quantity": 99}).status_code,
            404,
        )
        self.assertNotEqual(a_order["id"], b_order_id)

    def test_cross_tenant_references_and_invalid_tables_are_rejected(self):
        self.authenticate(self.owner)
        bad_payloads = (
            self.payload(items=[{"menu_item_id": self.other_item.id, "quantity": 1}]),
            self.payload(table_id=self.other_table.id),
            self.payload(reservation_id=self.other_reservation.id),
            self.payload(table_id=self.other_table.id, reservation_id=self.reservation.id),
            self.payload(table_id=self.inactive_table.id),
            self.payload(items=[{"menu_item_id": self.unavailable_item.id, "quantity": 1}]),
        )
        for body in bad_payloads:
            with self.subTest(body=body):
                self.assertEqual(self.json_post(self.orders_url(), body).status_code, 400)
        self.assertEqual(Order.objects.filter(restaurant=self.restaurant).count(), 0)

    def test_later_invalid_item_rolls_back_order_and_all_order_items(self):
        self.authenticate(self.owner)
        before_orders = Order.objects.count()
        response = self.json_post(
            self.orders_url(),
            {
                "items": [
                    {"menu_item_id": self.pasta.id, "quantity": 1},
                    {"menu_item_id": self.salad.id, "quantity": 2},
                    {"menu_item_id": self.other_item.id, "quantity": 1},
                ]
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), before_orders)
        self.assertEqual(Order.objects.filter(restaurant=self.restaurant).count(), 0)

    def test_client_cannot_control_historical_prices_or_totals(self):
        self.authenticate(self.owner)
        body = self.payload(
            subtotal="0.00",
            total="0.00",
            item_name="Fake",
            unit_price="0.01",
            line_total="0.01",
        )
        response = self.json_post(self.orders_url(), body)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.data["subtotal"], "29.25")
        self.assertEqual(response.data["items"][0]["item_name"], "Pasta")
        self.assertEqual(response.data["items"][0]["unit_price"], "12.50")

    def test_order_may_derive_its_table_from_reservation_and_rejects_empty_or_bad_quantity(self):
        self.authenticate(self.owner)
        linked = self.json_post(
            self.orders_url(),
            {
                "reservation_id": self.reservation.id,
                "items": [{"menu_item_id": self.pasta.id, "quantity": 1}],
            },
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        self.assertEqual(linked.data["table_id"], self.table.id)
        self.assertEqual(linked.data["reservation_id"], self.reservation.id)
        self.assertEqual(
            self.json_post(self.orders_url(), {"items": []}).status_code,
            400,
        )
        self.assertEqual(
            self.json_post(
                self.orders_url(),
                {"items": [{"menu_item_id": self.pasta.id, "quantity": 0}]},
            ).status_code,
            400,
        )

    def test_order_item_mutations_recalculate_totals_and_prevent_empty_order(self):
        self.authenticate(self.owner)
        created = self.json_post(self.orders_url(), self.payload())
        order_id = created.data["id"]
        pasta_line, salad_line = created.data["items"]
        updated = self.json_patch(self.item_url(order_id, pasta_line["id"]), {"quantity": 3})
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(self.client.get(self.detail_url(order_id)).data["subtotal"], "41.75")
        added = self.json_post(
            self.item_url(order_id), {"menu_item_id": self.salad.id, "quantity": 2}
        )
        self.assertEqual(added.status_code, 201, added.content)
        self.assertEqual(self.client.get(self.detail_url(order_id)).data["total"], "50.25")
        self.assertEqual(
            self.client.delete(self.item_url(order_id, salad_line["id"])).status_code, 204
        )
        self.assertEqual(self.client.get(self.detail_url(order_id)).data["subtotal"], "46.00")
        remaining = self.client.get(self.detail_url(order_id)).data["items"]
        self.assertEqual(
            self.client.delete(self.item_url(order_id, remaining[0]["id"])).status_code, 204
        )
        sole = self.client.get(self.detail_url(order_id)).data["items"][0]
        self.assertEqual(self.client.delete(self.item_url(order_id, sole["id"])).status_code, 400)

    def test_transitions_and_item_editability(self):
        self.authenticate(self.owner)
        created = self.json_post(self.orders_url(), self.payload())
        order_id = created.data["id"]
        self.assertEqual(
            self.json_patch(
                self.detail_url(order_id), {"status": Order.Status.PREPARING}
            ).status_code,
            400,
        )
        for target in (
            Order.Status.CONFIRMED,
            Order.Status.PREPARING,
        ):
            self.assertEqual(
                self.json_patch(self.detail_url(order_id), {"status": target}).status_code, 200
            )
        self.assertEqual(
            self.json_post(
                self.item_url(order_id), {"menu_item_id": self.salad.id, "quantity": 1}
            ).status_code,
            400,
        )
        for target in (Order.Status.READY, Order.Status.SERVED, Order.Status.COMPLETED):
            self.assertEqual(
                self.json_patch(self.detail_url(order_id), {"status": target}).status_code, 200
            )
        self.assertEqual(
            self.json_patch(
                self.detail_url(order_id), {"status": Order.Status.PENDING}
            ).status_code,
            400,
        )

    def test_status_pagination_and_query_validation(self):
        self.authenticate(self.owner)
        created = self.json_post(self.orders_url(), self.payload())
        response = self.client.get(self.orders_url() + "?status=pending&page_size=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["id"], created.data["id"])
        self.assertEqual(self.client.get(self.orders_url() + "?status=bogus").status_code, 400)
        self.assertEqual(self.client.get(self.orders_url() + "?table=x").status_code, 400)
        self.assertEqual(self.client.get(self.orders_url() + "?date_from=bad").status_code, 400)
        self.assertEqual(
            self.client.get(
                self.orders_url() + "?date_from=2026-09-30&date_to=2026-09-01"
            ).status_code,
            400,
        )

    def test_explicit_workflow_actions_follow_lifecycle_and_preserve_legacy_patch(self):
        self.authenticate(self.owner)
        created = self.json_post(self.orders_url(), self.payload())
        order_id = created.data["id"]
        for action, expected in (
            ("confirm", Order.Status.CONFIRMED),
            ("prepare", Order.Status.PREPARING),
            ("ready", Order.Status.READY),
            ("serve", Order.Status.SERVED),
            ("complete", Order.Status.COMPLETED),
        ):
            response = self.client.post(self.action_url(order_id, action))
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.data["status"], expected)
            if action == "confirm":
                repeated = self.client.post(self.action_url(order_id, action))
                self.assertEqual(repeated.status_code, 400)
        invalid = self.client.post(self.action_url(order_id, "confirm"))
        self.assertEqual(invalid.status_code, 400)

    def test_staff_can_use_operational_actions_but_not_cancel(self):
        self.authenticate(self.staff)
        order = self.json_post(self.orders_url(), self.payload()).data
        response = self.client.post(self.action_url(order["id"], "confirm"))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.client.delete(self.detail_url(order["id"])).status_code, 404)

    def test_timestamp_filter_requires_timezone_and_filters_inside_bounds(self):
        self.authenticate(self.owner)
        first = self.json_post(self.orders_url(), self.payload()).data
        second = self.json_post(self.orders_url(), self.payload()).data
        start = datetime(2026, 9, 1, tzinfo=datetime_timezone.utc)
        end = datetime(2026, 9, 2, tzinfo=datetime_timezone.utc)
        Order.objects.filter(pk=first["id"]).update(created_at=start)
        Order.objects.filter(pk=second["id"]).update(created_at=end)
        response = self.client.get(
            self.orders_url() + "?created_after=2026-08-31T00:00:00Z"
            "&created_before=2026-09-02T00:00:00Z"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual([row["id"] for row in response.data["results"]], [first["id"]])
        naive = self.client.get(self.orders_url() + "?created_after=2026-09-01T00:00:00")
        self.assertEqual(naive.status_code, 400)
        invalid_range = self.client.get(
            self.orders_url() + "?created_after=2026-09-02T00:00:00Z"
            "&created_before=2026-09-01T00:00:00Z"
        )
        self.assertEqual(invalid_range.status_code, 400)
