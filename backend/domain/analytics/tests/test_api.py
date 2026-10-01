from datetime import datetime
from datetime import timezone as dt_timezone
from decimal import Decimal
from uuid import uuid4

from django.test import TestCase
from rest_framework_simplejwt.tokens import RefreshToken

from domain.identity.models import User
from domain.menu.models import MenuCategory, MenuItem
from domain.orders.models import Order
from domain.orders.services import create_order
from domain.payments.models import Payment
from domain.payments.services import create_payment
from domain.restaurants.models import Restaurant, RestaurantMembership


class RestaurantReportsAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("report-owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user("report-manager@example.com", "Secure-password-123")
        self.staff = User.objects.create_user("report-staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user(
            "report-outsider@example.com", "Secure-password-123"
        )
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Other")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant,
            user=self.manager,
            role=RestaurantMembership.Role.MANAGER,
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant,
            user=self.staff,
            role=RestaurantMembership.Role.STAFF,
        )
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.item = MenuItem.objects.create(
            category=category, name="Dinner", price=Decimal("10.00")
        )
        other_category = MenuCategory.objects.create(restaurant=self.other_restaurant, name="Other")
        other_item = MenuItem.objects.create(
            category=other_category, name="Other meal", price=Decimal("2.00")
        )
        self.unpaid = self.make_order()
        self.partial = self.make_order()
        self.paid = self.make_order()
        self.cancelled = self.make_order()
        self.cancelled.status = Order.Status.CANCELLED
        self.cancelled.save(update_fields=["status"])
        self.other_order = create_order(
            restaurant=self.other_restaurant,
            actor=self.outsider,
            items=[{"menu_item_id": other_item.pk, "quantity": 1}],
        )
        self.set_order_date(self.unpaid, "2026-04-01T00:00:00+00:00")
        self.set_order_date(self.partial, "2026-04-01T12:00:00+00:00")
        self.set_order_date(self.paid, "2026-04-02T23:59:59+00:00")
        self.set_order_date(self.cancelled, "2026-04-02T10:00:00+00:00")
        self.record_payment(self.partial, "3.25", Payment.Method.CASH)
        self.record_payment(self.partial, "1.25", Payment.Method.CASH)
        self.record_payment(self.paid, "10.00", Payment.Method.CARD)
        self.authenticate(self.owner)

    def make_order(self):
        return create_order(
            restaurant=self.restaurant,
            actor=self.owner,
            items=[{"menu_item_id": self.item.pk, "quantity": 1}],
        )

    def set_order_date(self, order, value):
        Order.objects.filter(pk=order.pk).update(
            created_at=datetime.fromisoformat(value).astimezone(dt_timezone.utc)
        )

    def record_payment(self, order, amount, method):
        payment, _ = create_payment(
            restaurant=order.restaurant,
            order_id=order.pk,
            recorded_by=self.owner,
            amount=Decimal(amount),
            payment_method=method,
            idempotency_key=uuid4(),
        )
        event_time = Order.objects.values_list("created_at", flat=True).get(pk=order.pk)
        Payment.objects.filter(pk=payment.pk).update(created_at=event_time)

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def url(self, report, restaurant=None):
        return (
            f"/api/v1/restaurants/{(restaurant or self.restaurant).pk}/reports/{report}/"
            "?start_date=2026-04-01&end_date=2026-04-02"
        )

    def test_financial_summary_uses_order_cohort_and_decimal_balances(self):
        response = self.client.get(self.url("financial-summary"))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["total_order_value"], "30.00")
        self.assertEqual(response.data["total_amount_paid"], "14.50")
        self.assertEqual(response.data["total_outstanding"], "15.50")
        self.assertEqual(response.data["order_count"], 3)
        self.assertEqual(response.data["unpaid_order_count"], 1)
        self.assertEqual(response.data["partially_paid_order_count"], 1)
        self.assertEqual(response.data["paid_order_count"], 1)

    def test_payment_method_breakdown_aggregates_multiple_payments_and_empty_methods(self):
        response = self.client.get(self.url("payment-methods"))
        self.assertEqual(response.status_code, 200, response.content)
        rows = {row["payment_method"]: row for row in response.data}
        self.assertEqual(rows["cash"]["total_amount_paid"], "4.50")
        self.assertEqual(rows["cash"]["transaction_count"], 2)
        self.assertEqual(rows["card"]["total_amount_paid"], "10.00")
        self.assertEqual(rows["card"]["transaction_count"], 1)
        self.assertEqual(rows["mobile_money"]["total_amount_paid"], "0.00")
        self.assertEqual(rows["bank_transfer"]["transaction_count"], 0)

    def test_order_status_breakdown_includes_all_statuses_and_counts(self):
        response = self.client.get(self.url("order-statuses"))
        self.assertEqual(response.status_code, 200, response.content)
        rows = {row["status"]: row for row in response.data}
        self.assertEqual(rows["pending"]["order_count"], 3)
        self.assertEqual(rows["pending"]["total_order_value"], "30.00")
        self.assertEqual(rows["cancelled"]["order_count"], 1)
        self.assertEqual(rows["completed"]["order_count"], 0)

    def test_outstanding_report_is_derived_scoped_ordered_and_paginated(self):
        response = self.client.get(self.url("outstanding-payments") + "&page_size=1")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["count"], 2)
        first = response.data["results"][0]
        self.assertEqual(first["id"], self.partial.pk)
        self.assertEqual(first["order_total"], "10.00")
        self.assertEqual(first["paid_total"], "4.50")
        self.assertEqual(first["outstanding_total"], "5.50")
        self.assertEqual(first["payment_status"], "partially_paid")
        all_rows = self.client.get(self.url("outstanding-payments"))
        returned_ids = {row["id"] for row in all_rows.data["results"]}
        self.assertEqual(returned_ids, {self.partial.pk, self.unpaid.pk})
        self.assertNotIn(self.other_order.pk, returned_ids)
        self.assertNotIn(self.cancelled.pk, returned_ids)

    def test_report_access_is_authenticated_leadership_only_and_tenant_scoped(self):
        self.client.defaults.pop("HTTP_AUTHORIZATION", None)
        self.assertEqual(self.client.get(self.url("financial-summary")).status_code, 401)
        for user in (self.owner, self.manager):
            self.authenticate(user)
            self.assertEqual(self.client.get(self.url("financial-summary")).status_code, 200)
        self.authenticate(self.staff)
        self.assertEqual(self.client.get(self.url("financial-summary")).status_code, 404)
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.get(self.url("financial-summary", self.other_restaurant)).status_code,
            404,
        )

    def test_date_range_is_required_validated_and_inclusive_at_boundaries(self):
        missing = self.client.get(
            f"/api/v1/restaurants/{self.restaurant.pk}/reports/financial-summary/"
        )
        self.assertEqual(missing.status_code, 400)
        reversed_range = self.client.get(
            f"/api/v1/restaurants/{self.restaurant.pk}/reports/financial-summary/?"
            "start_date=2026-04-03&end_date=2026-04-02"
        )
        self.assertEqual(reversed_range.status_code, 400)
        invalid_format = self.client.get(
            f"/api/v1/restaurants/{self.restaurant.pk}/reports/financial-summary/?"
            "start_date=04-01-2026&end_date=2026-04-02"
        )
        self.assertEqual(invalid_format.status_code, 400)
        next_day = self.make_order()
        self.set_order_date(next_day, "2026-04-03T00:00:00+00:00")
        response = self.client.get(self.url("financial-summary"))
        self.assertEqual(response.data["order_count"], 3)

    def test_zero_result_period_returns_zero_safe_aggregates(self):
        response = self.client.get(
            f"/api/v1/restaurants/{self.restaurant.pk}/reports/financial-summary/"
            "?start_date=2020-01-01&end_date=2020-01-02"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["total_order_value"], "0.00")
        self.assertEqual(response.data["total_amount_paid"], "0.00")
        self.assertEqual(response.data["total_outstanding"], "0.00")
        self.assertEqual(response.data["order_count"], 0)
