from django.test import SimpleTestCase


class HealthEndpointTests(SimpleTestCase):
    def test_liveness_probe_is_public(self):
        response = self.client.get("/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_versioned_route_is_registered(self):
        response = self.client.get("/api/v1/restaurants/")
        self.assertEqual(response.status_code, 401)
