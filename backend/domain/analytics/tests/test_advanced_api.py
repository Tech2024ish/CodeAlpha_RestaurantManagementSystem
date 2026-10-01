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


class AdvancedAnalyticsAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("advanced-owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user(
            "advanced-manager@example.com", "Secure-password-123"
        )
        self.staff = User.objects.create_user("advanced-staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user(
            "advanced-outsider@example.com", "Secure-password-123"
        )
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Analytics Cafe")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Other Cafe")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role=RestaurantMembership.Role.MANAGER
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role=RestaurantMembership.Role.STAFF
        )
        self.category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.steak = MenuItem.objects.create(
            category=self.category, name="Steak", price=Decimal("12.50")
        )
        self.salad = MenuItem.objects.create(
            category=self.category, name="Salad", price=Decimal("5.25")
        )
        self.order_one = self.make_order(
            "2026-04-01T08:00:00+00:00",
            [
                {"menu_item_id": self.steak.pk, "quantity": 2},
                {"menu_item_id": self.salad.pk, "quantity": 1},
            ],
            Order.Status.COMPLETED,
        )
        self.order_two = self.make_order(
            "2026-04-02T17:00:00+00:00",
            [{"menu_item_id": self.steak.pk, "quantity": 1}],
            Order.Status.PREPARING,
        )
        self.order_three = self.make_order(
            "2026-04-02T19:00:00+00:00",
            [{"menu_item_id": self.salad.pk, "quantity": 2}],
            Order.Status.PENDING,
        )
        self.record_payment(self.order_one, "10.00", Payment.Method.CASH)
        self.record_payment(self.order_one, "2.00", Payment.Method.CASH)
        self.record_payment(self.order_two, "5.00", Payment.Method.CARD)
        self.authenticate(self.owner)

    def make_order(self, created_at, items, status):
        order = create_order(restaurant=self.restaurant, actor=self.owner, items=items)
        Order.objects.filter(pk=order.pk).update(
            created_at=datetime.fromisoformat(created_at).astimezone(dt_timezone.utc),
            status=status,
        )
        return order

    def record_payment(self, order, amount, method):
        payment, _ = create_payment(
            restaurant=self.restaurant,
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

    def url(self, endpoint, *, restaurant=None, query=""):
        return (
            f"/api/v1/restaurants/{(restaurant or self.restaurant).pk}/analytics/{endpoint}/"
            f"?start_date=2026-04-01&end_date=2026-04-30{query}"
        )

    def test_sales_trend_day_week_month_and_empty_buckets(self):
        daily = self.client.get(self.url("sales-trends", query="&grouping=day"))
        self.assertEqual(daily.status_code, 200, daily.content)
        self.assertEqual(len(daily.data), 30)
        by_day = {row["period"]: row for row in daily.data}
        self.assertEqual(by_day["2026-04-01"]["gross_sales"], "30.25")
        self.assertEqual(by_day["2026-04-01"]["paid_amount"], "12.00")
        self.assertEqual(by_day["2026-04-01"]["outstanding_amount"], "18.25")
        self.assertEqual(by_day["2026-04-02"]["gross_sales"], "23.00")
        self.assertEqual(by_day["2026-04-03"]["order_count"], 0)
        weekly = self.client.get(
            self.url("sales-trends", query="&grouping=week").replace(
                "end_date=2026-04-30", "end_date=2026-04-12"
            )
        )
        self.assertEqual(weekly.status_code, 200, weekly.content)
        self.assertEqual(weekly.data[0]["period"], "2026-03-30")
        self.assertEqual(weekly.data[0]["gross_sales"], "53.25")
        self.assertEqual(weekly.data[1]["period"], "2026-04-06")
        self.assertEqual(weekly.data[1]["gross_sales"], "0.00")
        monthly = self.client.get(self.url("sales-trends", query="&grouping=month"))
        self.assertEqual(monthly.status_code, 200, monthly.content)
        self.assertEqual(len(monthly.data), 1)
        self.assertEqual(monthly.data[0]["gross_sales"], "53.25")

    def test_sales_trend_rejects_missing_or_invalid_grouping_and_dates(self):
        for query in (
            "?start_date=2026-04-01&end_date=2026-04-30",
            "?start_date=2026-04-01&end_date=2026-04-30&grouping=year",
            "?start_date=2026-04-31&end_date=2026-04-30&grouping=day",
            "?start_date=2026-05-01&end_date=2026-04-30&grouping=day",
        ):
            response = self.client.get(
                f"/api/v1/restaurants/{self.restaurant.pk}/analytics/sales-trends/{query}"
            )
            self.assertEqual(response.status_code, 400, response.content)
        too_long = self.client.get(
            f"/api/v1/restaurants/{self.restaurant.pk}/analytics/sales-trends/?"
            "start_date=2020-01-01&end_date=2026-04-30&grouping=day"
        )
        self.assertEqual(too_long.status_code, 400)

    def test_item_revenue_uses_historical_snapshots_and_paginates(self):
        self.steak.name = "New Steak Name"
        self.steak.price = Decimal("99.99")
        self.steak.save()
        response = self.client.get(self.url("revenue-by-menu-item", query="&page_size=1"))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["count"], 2)
        top_row = response.data["results"][0]
        self.assertEqual(top_row["item_name"], "Steak")
        self.assertEqual(top_row["menu_item_id"], self.steak.pk)
        self.assertEqual(top_row["quantity_sold"], 3)
        self.assertEqual(top_row["gross_sales"], "37.50")
        self.assertEqual(top_row["order_count"], 2)
        all_items = self.client.get(self.url("revenue-by-menu-item"))
        salad = next(row for row in all_items.data["results"] if row["item_name"] == "Salad")
        self.assertEqual(salad["quantity_sold"], 3)
        self.assertEqual(salad["gross_sales"], "15.75")
        self.assertEqual(salad["order_count"], 2)
        self.steak.delete()
        deleted_item_row = next(
            row
            for row in self.client.get(self.url("revenue-by-menu-item")).data["results"]
            if row["item_name"] == "Steak"
        )
        self.assertIsNone(deleted_item_row["menu_item_id"])
        self.assertEqual(deleted_item_row["gross_sales"], "37.50")

    def test_top_selling_is_bounded_and_deterministic(self):
        response = self.client.get(self.url("top-selling-items", query="&limit=1"))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["item_name"], "Steak")
        for limit in ("0", "51", "invalid"):
            self.assertEqual(
                self.client.get(self.url("top-selling-items", query=f"&limit={limit}")).status_code,
                400,
            )

    def test_payment_collection_adds_period_totals_average_and_method_breakdown(self):
        response = self.client.get(self.url("payment-collection"))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["total_amount_collected"], "17.00")
        self.assertEqual(response.data["payment_count"], 3)
        self.assertEqual(response.data["average_payment_amount"], "5.67")
        methods = {row["payment_method"]: row for row in response.data["by_method"]}
        self.assertEqual(methods["cash"]["total_amount_paid"], "12.00")
        self.assertEqual(methods["cash"]["transaction_count"], 2)
        self.assertEqual(methods["card"]["total_amount_paid"], "5.00")

    def test_performance_summary_distinguishes_sales_collections_and_balances(self):
        response = self.client.get(self.url("performance-summary"))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.data["total_orders"], 3)
        self.assertEqual(response.data["gross_sales"], "53.25")
        self.assertEqual(response.data["amount_collected"], "17.00")
        self.assertEqual(response.data["outstanding_amount"], "36.25")
        self.assertEqual(response.data["average_order_value"], "17.75")
        self.assertEqual(response.data["paid_order_count"], 0)
        self.assertEqual(response.data["partially_paid_order_count"], 2)
        self.assertEqual(response.data["unpaid_order_count"], 1)
        self.assertEqual(response.data["payment_transaction_count"], 3)
        empty = self.client.get(
            self.url("performance-summary").replace(
                "start_date=2026-04-01&end_date=2026-04-30",
                "start_date=2020-01-01&end_date=2020-01-31",
            )
        )
        self.assertEqual(empty.status_code, 200)
        self.assertEqual(empty.data["average_order_value"], "0.00")
        self.assertEqual(empty.data["gross_sales"], "0.00")
        self.assertEqual(empty.data["amount_collected"], "0.00")

    def test_analytics_is_owner_manager_only_and_restaurant_scoped(self):
        self.client.defaults.pop("HTTP_AUTHORIZATION", None)
        self.assertEqual(self.client.get(self.url("performance-summary")).status_code, 401)
        self.authenticate(self.manager)
        self.assertEqual(self.client.get(self.url("performance-summary")).status_code, 200)
        self.authenticate(self.staff)
        self.assertEqual(self.client.get(self.url("performance-summary")).status_code, 404)
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.get(
                self.url("revenue-by-menu-item", restaurant=self.other_restaurant)
            ).status_code,
            404,
        )
