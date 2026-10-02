from django.test import TestCase
from domain.identity.models import User
from domain.restaurants.models import Restaurant
from rest_framework_simplejwt.tokens import RefreshToken


class ReleaseSmokeTests(TestCase):
    def test_liveness_probe_is_public(self):
        response = self.client.get("/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_readiness_probe_uses_database(self):
        response = self.client.get("/health/ready")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_invalid_credentials_are_rejected_by_jwt_endpoint(self):
        response = self.client.post(
            "/api/v1/auth/token/",
            {"email": "unknown@example.com", "password": "not-a-valid-password"},
        )
        self.assertEqual(response.status_code, 401)

    def test_critical_api_surfaces_are_registered_and_require_authentication(self):
        protected_paths = (
            "/api/v1/restaurants/",
            "/api/v1/restaurants/1/orders/",
            "/api/v1/restaurants/1/orders/1/payments/",
            "/api/v1/restaurants/1/orders/1/payment-summary/",
            "/api/v1/restaurants/1/reports/financial-summary/?start_date=2026-01-01&end_date=2026-01-31",
            "/api/v1/restaurants/1/analytics/sales-trends/?start_date=2026-01-01&end_date=2026-01-31&grouping=day",
            "/api/v1/restaurants/1/analytics/sales-trends/export/?start_date=2026-01-01&end_date=2026-01-31&group_by=day",
            "/api/v1/restaurants/1/inventory/items/",
            "/api/v1/restaurants/1/audit-events/",
        )

        for path in protected_paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_nonmember_cannot_access_restaurant_scoped_release_surfaces(self):
        owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        outsider = User.objects.create_user("outsider@example.com", "Secure-password-123")
        restaurant = Restaurant.objects.create(owner=owner, name="Private Cafe")
        token = RefreshToken.for_user(outsider).access_token
        self.client.defaults["HTTP_AUTHORIZATION"] = f"Bearer {token}"

        scoped_paths = (
            f"/api/v1/restaurants/{restaurant.pk}/orders/",
            f"/api/v1/restaurants/{restaurant.pk}/orders/1/payments/",
            f"/api/v1/restaurants/{restaurant.pk}/reports/financial-summary/?start_date=2026-01-01&end_date=2026-01-31",
            f"/api/v1/restaurants/{restaurant.pk}/analytics/performance-summary/?start_date=2026-01-01&end_date=2026-01-31",
            f"/api/v1/restaurants/{restaurant.pk}/inventory/items/",
            f"/api/v1/restaurants/{restaurant.pk}/audit-events/",
        )

        for path in scoped_paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
