import csv
from datetime import datetime
from datetime import timezone as dt_timezone
from decimal import Decimal
from io import StringIO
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


class ReportingCsvExportTests(TestCase):
    start_date = "2026-09-01"
    end_date = "2026-09-04"

    def setUp(self):
        self.owner = User.objects.create_user("csv-owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user("csv-manager@example.com", "Secure-password-123")
        self.staff = User.objects.create_user("csv-staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user("csv-outsider@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Export Cafe")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Other Cafe")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role=RestaurantMembership.Role.MANAGER
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role=RestaurantMembership.Role.STAFF
        )
        category = MenuCategory.objects.create(restaurant=self.restaurant, name="Mains")
        self.special = MenuItem.objects.create(
            category=category,
            name='Pâsta, "Chef\'s Special"',
            price=Decimal("12.50"),
        )
        self.side = MenuItem.objects.create(
            category=category, name="Side salad", price=Decimal("4.25")
        )
        self.order_one = self.create_order(
            "2026-09-01T10:00:00+00:00",
            [{"menu_item_id": self.special.pk, "quantity": 2}],
        )
        self.order_two = self.create_order(
            "2026-09-02T12:00:00+00:00",
            [
                {"menu_item_id": self.special.pk, "quantity": 1},
                {"menu_item_id": self.side.pk, "quantity": 1},
            ],
        )
        self.record_payment(self.order_one, "10.00", Payment.Method.CASH)
        self.record_payment(self.order_one, "15.00", Payment.Method.CARD)
        self.record_payment(self.order_two, "5.00", Payment.Method.BANK_TRANSFER)
        self.authenticate(self.owner)

    def create_order(self, created_at, items):
        order = create_order(restaurant=self.restaurant, actor=self.owner, items=items)
        Order.objects.filter(pk=order.pk).update(
            created_at=datetime.fromisoformat(created_at).astimezone(dt_timezone.utc)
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
        created_at = Order.objects.values_list("created_at", flat=True).get(pk=order.pk)
        Payment.objects.filter(pk=payment.pk).update(created_at=created_at)

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def route(self, report, *, export=False, analytics=False):
        area = "analytics" if analytics else "reports"
        suffix = "/export" if export else ""
        query = f"?start_date={self.start_date}&end_date={self.end_date}"
        if analytics and report == "sales-trends":
            query += "&group_by=day" if export else "&grouping=day"
        return f"/api/v1/restaurants/{self.restaurant.pk}/{area}/{report}{suffix}/{query}"

    @staticmethod
    def parsed_csv(response):
        body = b"".join(response.streaming_content).decode("utf-8")
        return list(csv.reader(StringIO(body, newline="")))

    def get_csv(self, report, *, analytics=False):
        response = self.client.get(self.route(report, export=True, analytics=analytics))
        self.assertEqual(response.status_code, 200, f"unexpected status {response.status_code}")
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment; filename=", response["Content-Disposition"])
        return response, self.parsed_csv(response)

    def assert_export_matches_json(self, report, *, analytics=False):
        json_response = self.client.get(self.route(report, analytics=analytics))
        self.assertEqual(json_response.status_code, 200, json_response.content)
        _csv_response, rows = self.get_csv(report, analytics=analytics)
        return json_response.data, rows

    def test_financial_payment_method_and_order_status_exports_match_json(self):
        financial, financial_csv = self.assert_export_matches_json("financial-summary")
        self.assertEqual(financial_csv[0], ["metric", "value"])
        financial_rows = dict(financial_csv[1:])
        self.assertEqual(financial_rows["total_order_value"], financial["total_order_value"])
        self.assertEqual(financial_rows["total_amount_paid"], "30.00")
        self.assertEqual(financial_rows["total_outstanding"], "11.75")
        self.assertEqual(financial_rows["total_order_value"], "41.75")
        filename_response, _ = self.get_csv("financial-summary")
        expected_filename = (
            f'attachment; filename="restaurant-{self.restaurant.pk}-financial-summary-'
            f'{self.start_date}-{self.end_date}.csv"'
        )
        self.assertEqual(filename_response["Content-Disposition"], expected_filename)

        methods, methods_csv = self.assert_export_matches_json("payment-methods")
        self.assertEqual(
            methods_csv[0], ["payment_method", "total_amount_paid", "transaction_count"]
        )
        self.assertEqual(
            methods_csv[1:],
            [[str(row[field]) for field in methods_csv[0]] for row in methods],
        )

        statuses, statuses_csv = self.assert_export_matches_json("order-statuses")
        self.assertEqual(statuses_csv[0], ["status", "order_count", "total_order_value"])
        self.assertEqual(
            statuses_csv[1:],
            [[str(row[field]) for field in statuses_csv[0]] for row in statuses],
        )

    def test_outstanding_export_matches_json_ordering_and_balances(self):
        json_response = self.client.get(self.route("outstanding-payments"))
        self.assertEqual(json_response.status_code, 200)
        _response, rows = self.get_csv("outstanding-payments")
        self.assertEqual(
            rows[0],
            [
                "order_id",
                "status",
                "created_at",
                "customer_id",
                "table_id",
                "order_total",
                "paid_total",
                "outstanding_total",
                "payment_status",
            ],
        )
        expected = [
            [
                str(row["id"]),
                row["status"],
                row["created_at"],
                str(row["customer_id"]) if row["customer_id"] is not None else "",
                str(row["table_id"]) if row["table_id"] is not None else "",
                row["order_total"],
                row["paid_total"],
                row["outstanding_total"],
                row["payment_status"],
            ]
            for row in json_response.data["results"]
        ]
        self.assertEqual(rows[1:], expected)

    def test_sales_trends_export_matches_json_and_retains_zero_periods(self):
        json_data, rows = self.assert_export_matches_json("sales-trends", analytics=True)
        self.assertEqual(
            rows[0],
            ["period", "order_count", "gross_sales", "paid_amount", "outstanding_amount"],
        )
        self.assertEqual(
            rows[1:],
            [[str(row[field]) for field in rows[0]] for row in json_data],
        )
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[-1][1:], ["0", "0.00", "0.00", "0.00"])

    def test_item_exports_match_json_and_quote_historical_names(self):
        self.special.name = "Current Menu Name"
        self.special.price = Decimal("99.99")
        self.special.save()
        for report in ("top-selling-items", "revenue-by-menu-item"):
            json_data, rows = self.assert_export_matches_json(report, analytics=True)
            if report == "revenue-by-menu-item":
                json_data = json_data["results"]
            expected_columns = [
                "menu_item_id",
                "item_name",
                "quantity_sold",
                "gross_sales",
                "order_count",
            ]
            self.assertEqual(rows[0], expected_columns)
            self.assertEqual(
                rows[1:],
                [
                    [
                        str(row[field]) if row[field] is not None else ""
                        for field in expected_columns
                    ]
                    for row in json_data
                ],
            )
        csv_response = self.client.get(
            self.route("revenue-by-menu-item", export=True, analytics=True)
        )
        raw_csv = b"".join(csv_response.streaming_content).decode("utf-8")
        self.assertIn('"Pâsta, ""Chef\'s Special"""', raw_csv)
        parsed_rows = list(csv.reader(StringIO(raw_csv, newline="")))
        self.assertEqual(parsed_rows[1][1], 'Pâsta, "Chef\'s Special"')
        self.assertEqual(parsed_rows[1][3], "37.50")

    def test_payment_collection_and_performance_exports_match_json(self):
        collection, collection_csv = self.assert_export_matches_json(
            "payment-collection", analytics=True
        )
        self.assertEqual(
            collection_csv[0],
            [
                "record_type",
                "payment_method",
                "transaction_count",
                "total_amount_collected",
                "average_payment_amount",
            ],
        )
        self.assertEqual(collection_csv[1][0], "summary")
        self.assertEqual(collection_csv[1][2:], ["3", "30.00", "10.00"])
        self.assertEqual(
            collection_csv[1][2:],
            [
                str(collection["payment_count"]),
                collection["total_amount_collected"],
                collection["average_payment_amount"],
            ],
        )
        for csv_row, method in zip(collection_csv[2:], collection["by_method"], strict=True):
            self.assertEqual(csv_row[0], "payment_method")
            self.assertEqual(csv_row[1], method["payment_method"])
            self.assertEqual(csv_row[2], str(method["transaction_count"]))
            self.assertEqual(csv_row[3], method["total_amount_paid"])

        performance, performance_csv = self.assert_export_matches_json(
            "performance-summary", analytics=True
        )
        self.assertEqual(performance_csv[0], ["metric", "value"])
        self.assertEqual(dict(performance_csv[1:])["gross_sales"], performance["gross_sales"])
        self.assertEqual(dict(performance_csv[1:])["amount_collected"], "30.00")

    def test_authorization_tenant_isolation_and_date_errors_cover_exports(self):
        paths = [
            ("financial-summary", False),
            ("payment-methods", False),
            ("order-statuses", False),
            ("outstanding-payments", False),
            ("sales-trends", True),
            ("top-selling-items", True),
            ("revenue-by-menu-item", True),
            ("payment-collection", True),
            ("performance-summary", True),
        ]
        for user in (self.owner, self.manager):
            self.authenticate(user)
            for report, analytics in paths:
                with self.subTest(user=user.email, report=report):
                    response = self.client.get(self.route(report, export=True, analytics=analytics))
                    self.assertEqual(response.status_code, 200)

        self.client.defaults.pop("HTTP_AUTHORIZATION", None)
        for report, analytics in paths:
            with self.subTest(auth="missing", report=report):
                self.assertEqual(
                    self.client.get(
                        self.route(report, export=True, analytics=analytics)
                    ).status_code,
                    401,
                )
        self.authenticate(self.staff)
        self.assertEqual(
            self.client.get(self.route("financial-summary", export=True)).status_code, 404
        )
        self.authenticate(self.owner)
        foreign_url = self.route("revenue-by-menu-item", export=True, analytics=True).replace(
            f"/{self.restaurant.pk}/", f"/{self.other_restaurant.pk}/"
        )
        self.assertEqual(self.client.get(foreign_url).status_code, 404)
        invalid_date_url = self.route("financial-summary", export=True).replace(
            "start_date=2026-09-01", "start_date=2026-09-31"
        )
        self.assertEqual(self.client.get(invalid_date_url).status_code, 400)
        reversed_url = self.route("financial-summary", export=True).replace(
            "start_date=2026-09-01&end_date=2026-09-04",
            "start_date=2026-09-05&end_date=2026-09-04",
        )
        self.assertEqual(self.client.get(reversed_url).status_code, 400)
        invalid_group_url = self.route("sales-trends", export=True, analytics=True).replace(
            "group_by=day", "group_by=year"
        )
        self.assertEqual(self.client.get(invalid_group_url).status_code, 400)
        missing_group_url = self.route("sales-trends", export=True, analytics=True).replace(
            "&group_by=day", ""
        )
        self.assertEqual(self.client.get(missing_group_url).status_code, 400)
        invalid_limit_url = self.route("top-selling-items", export=True, analytics=True).replace(
            "end_date=2026-09-04", "end_date=2026-09-04&limit=51"
        )
        self.assertEqual(self.client.get(invalid_limit_url).status_code, 400)

    def test_empty_outstanding_and_item_exports_still_have_headers(self):
        empty_range = "?start_date=2020-01-01&end_date=2020-01-02"
        for endpoint, analytics, header in (
            ("outstanding-payments", False, "order_id"),
            ("revenue-by-menu-item", True, "menu_item_id"),
            ("top-selling-items", True, "menu_item_id"),
        ):
            url = f"/api/v1/restaurants/{self.restaurant.pk}/"
            url += "analytics/" if analytics else "reports/"
            url += f"{endpoint}/export/{empty_range}"
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"unexpected status {response.status_code}")
            rows = self.parsed_csv(response)
            self.assertEqual(rows[0][0], header)
            self.assertEqual(len(rows), 1)
