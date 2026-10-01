import json
from decimal import Decimal
from uuid import uuid4

from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.services import create_order
from domain.restaurants.models import Restaurant, RestaurantMembership


class PaymentAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user("manager@example.com", "Secure-password-123")
        self.staff = User.objects.create_user("staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user("outsider@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Other cafe")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role=RestaurantMembership.Role.MANAGER
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role=RestaurantMembership.Role.STAFF
        )
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        item = MenuItem.objects.create(category=category, name="Soup", price=Decimal("12.50"))
        self.order = create_order(
            restaurant=self.restaurant,
            actor=self.owner,
            customer=self.owner,
            items=[{"menu_item_id": item.pk, "quantity": 2}],
        )
        other_category = MenuCategory.objects.create(restaurant=self.other_restaurant, name="Other")
        other_item = MenuItem.objects.create(
            category=other_category, name="Other dish", price=Decimal("3.00")
        )
        self.other_order = create_order(
            restaurant=self.other_restaurant,
            actor=self.outsider,
            customer=self.outsider,
            items=[{"menu_item_id": other_item.pk, "quantity": 1}],
        )

    def url(self, order=None, restaurant=None):
        order = order or self.order
        restaurant = restaurant or self.restaurant
        return f"/api/v1/restaurants/{restaurant.pk}/orders/{order.pk}/payments/"

    def summary_url(self, order=None, restaurant=None):
        return self.url(order, restaurant).replace("payments/", "payment-summary/")

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def post_payment(self, *, amount="5.00", method="cash", key=None, **extra):
        payload = {
            "amount": amount,
            "payment_method": method,
            "idempotency_key": str(key or uuid4()),
            **extra,
        }
        return self.client.post(self.url(), json.dumps(payload), content_type="application/json")

    def test_owner_manager_and_staff_can_record_payments(self):
        for user in (self.owner, self.manager, self.staff):
            with self.subTest(user=user.email):
                self.authenticate(user)
                response = self.post_payment()
                self.assertEqual(response.status_code, 201, response.content)
                self.assertEqual(response.data["recorded_by_id"], user.pk)
                self.assertEqual(response.data["amount"], "5.00")

    def test_unauthenticated_and_cross_restaurant_access_are_rejected(self):
        self.assertEqual(self.client.get(self.url()).status_code, 401)
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.get(self.url(self.other_order, self.other_restaurant)).status_code, 404
        )
        self.assertEqual(
            self.client.get(self.url(self.other_order, self.restaurant)).status_code, 404
        )
        cross_restaurant_create = self.client.post(
            self.url(self.other_order, self.restaurant),
            {"amount": "1.00", "payment_method": "cash", "idempotency_key": str(uuid4())},
            content_type="application/json",
        )
        self.assertEqual(cross_restaurant_create.status_code, 404)

    def test_staff_can_record_but_cannot_list_or_view_payment_summary(self):
        self.authenticate(self.staff)
        self.assertEqual(self.post_payment().status_code, 201)
        self.assertEqual(self.client.get(self.url()).status_code, 404)
        self.assertEqual(self.client.get(self.summary_url()).status_code, 404)
        self.assertEqual(
            self.post_payment().status_code,
            201,
        )
        self.assertEqual(
            self.client.get(self.url(self.other_order, self.other_restaurant)).status_code,
            404,
        )

    def test_bad_amount_method_and_missing_idempotency_are_rejected(self):
        self.authenticate(self.owner)
        for body in (
            {"amount": "0.00", "payment_method": "cash", "idempotency_key": str(uuid4())},
            {"amount": "-1.00", "payment_method": "cash", "idempotency_key": str(uuid4())},
            {"amount": "1.00", "payment_method": "bitcoin", "idempotency_key": str(uuid4())},
            {"amount": "1.00", "payment_method": "cash"},
        ):
            response = self.client.post(
                self.url(), json.dumps(body), content_type="application/json"
            )
            self.assertEqual(response.status_code, 400, response.content)

    def test_overpayment_exact_settlement_and_idempotent_retry(self):
        self.authenticate(self.owner)
        key = uuid4()
        first = self.post_payment(amount="10.25", key=key, reference="receipt-1")
        self.assertEqual(first.status_code, 201, first.content)
        retry = self.post_payment(amount="10.25", key=key, reference="receipt-1")
        self.assertEqual(retry.status_code, 200, retry.content)
        self.assertEqual(retry.data["id"], first.data["id"])
        overpayment = self.post_payment(amount="15.00")
        self.assertEqual(overpayment.status_code, 400)
        exact = self.post_payment(amount="14.75")
        self.assertEqual(exact.status_code, 201, exact.content)
        paid = self.post_payment(amount="0.01")
        self.assertEqual(paid.status_code, 400)

    def test_summary_and_payment_list_are_paginated_and_read_only(self):
        self.authenticate(self.manager)
        unpaid = self.client.get(self.summary_url())
        self.assertEqual(unpaid.status_code, 200)
        self.assertEqual(unpaid.data["payment_status"], "unpaid")
        self.assertEqual(unpaid.data["outstanding_total"], "25.00")
        ids = []
        for _ in range(2):
            created = self.post_payment(amount="0.01")
            self.assertEqual(created.status_code, 201, created.content)
            ids.append(created.data["id"])
        summary = self.client.get(self.summary_url())
        self.assertEqual(summary.data["paid_total"], "0.02")
        self.assertEqual(summary.data["outstanding_total"], "24.98")
        self.assertEqual(summary.data["payment_status"], "partially_paid")
        listing = self.client.get(self.url() + "?page_size=1")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.data["count"], 2)
        self.assertEqual(listing.data["results"][0]["id"], ids[-1])
        self.assertEqual(listing.data["results"][0]["recorded_by_id"], self.manager.pk)
        self.assertEqual(self.client.patch(self.url(), {"amount": "99.00"}).status_code, 405)
        self.assertEqual(self.client.delete(self.url()).status_code, 405)

    def test_payment_cannot_be_recorded_for_cancelled_order(self):
        self.authenticate(self.owner)
        response = self.client.delete(
            f"/api/v1/restaurants/{self.restaurant.pk}/orders/{self.order.pk}/"
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.post_payment().status_code, 400)
