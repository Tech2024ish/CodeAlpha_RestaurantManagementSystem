from datetime import datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from domain.audit.models import AuditEvent
from domain.audit.services import record_audit_event
from domain.identity.models import User
from domain.restaurants.models import Restaurant, RestaurantMembership


class AuditEventsAPITests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner@example.com", "Secure-password-123")
        self.manager = User.objects.create_user("manager@example.com", "Secure-password-123")
        self.staff = User.objects.create_user("staff@example.com", "Secure-password-123")
        self.outsider = User.objects.create_user("outsider@example.com", "Secure-password-123")
        self.restaurant = Restaurant.objects.create(owner=self.owner, name="Cafe")
        self.other_restaurant = Restaurant.objects.create(owner=self.outsider, name="Other")
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.manager, role=RestaurantMembership.Role.MANAGER
        )
        RestaurantMembership.objects.create(
            restaurant=self.restaurant, user=self.staff, role=RestaurantMembership.Role.STAFF
        )
        self.first = self.record(
            action=AuditEvent.Action.ORDER_CREATED,
            resource_type=AuditEvent.ResourceType.ORDER,
            resource_id=10,
            metadata={"status": "pending"},
        )
        self.second = self.record(
            action=AuditEvent.Action.PAYMENT_RECORDED,
            resource_type=AuditEvent.ResourceType.PAYMENT,
            resource_id=20,
            metadata={"amount": "2.50"},
        )
        record_audit_event(
            actor=self.outsider,
            restaurant=self.other_restaurant,
            action=AuditEvent.Action.ORDER_CREATED,
            resource_type=AuditEvent.ResourceType.ORDER,
            resource_id=99,
        )

    def record(self, **kwargs):
        return record_audit_event(actor=self.owner, restaurant=self.restaurant, **kwargs)

    def authenticate(self, user):
        self.client.defaults["HTTP_AUTHORIZATION"] = (
            f"Bearer {RefreshToken.for_user(user).access_token}"
        )

    def url(self, restaurant=None):
        restaurant_id = getattr(restaurant or self.restaurant, "pk", restaurant)
        return f"/api/v1/restaurants/{restaurant_id}/audit-events/"

    def test_owner_and_manager_can_read_but_staff_and_unauthenticated_cannot(self):
        self.assertEqual(self.client.get(self.url()).status_code, 401)
        for user in (self.owner, self.manager):
            self.authenticate(user)
            response = self.client.get(self.url())
            self.assertEqual(response.status_code, 200, response.content)
            self.assertEqual(response.data["count"], 2)
        self.authenticate(self.staff)
        self.assertEqual(self.client.get(self.url()).status_code, 404)

    def test_query_is_tenant_scoped_and_unknown_or_foreign_restaurant_is_hidden(self):
        self.authenticate(self.owner)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        returned_ids = {entry["id"] for entry in response.data["results"]}
        self.assertEqual(returned_ids, {self.first.pk, self.second.pk})
        self.assertEqual(self.client.get(self.url(self.other_restaurant)).status_code, 404)
        self.assertEqual(self.client.get(self.url(987654)).status_code, 404)

    def test_filters_pagination_ordering_and_safe_actor_representation(self):
        self.authenticate(self.owner)
        filtered = self.client.get(self.url() + "?action=payment_recorded&resource_type=payment")
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.data["count"], 1)
        self.assertEqual(filtered.data["results"][0]["actor_email"], self.owner.email)
        self.assertNotIn("password", filtered.data["results"][0])
        self.assertEqual(
            self.client.get(self.url() + "?resource_id=10").data["results"][0]["id"],
            self.first.pk,
        )
        self.assertEqual(self.client.get(self.url() + f"?actor={self.owner.pk}").data["count"], 2)
        self.assertEqual(self.client.get(self.url() + "?action=bogus").status_code, 400)
        self.assertEqual(self.client.get(self.url() + "?actor=-1").status_code, 400)
        self.assertEqual(self.client.get(self.url() + "?date_from=not-a-date").status_code, 400)
        self.assertEqual(
            self.client.get(self.url() + "?date_from=2026-10-02&date_to=2026-10-01").status_code,
            400,
        )
        page = self.client.get(self.url() + "?page_size=1")
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.data["count"], 2)
        self.assertEqual(len(page.data["results"]), 1)
        self.assertEqual(page.data["results"][0]["id"], self.second.pk)

    def test_audit_api_is_read_only(self):
        self.authenticate(self.owner)
        self.assertEqual(self.client.post(self.url(), {}).status_code, 405)
        self.assertEqual(self.client.patch(self.url(), {}).status_code, 405)
        self.assertEqual(self.client.delete(self.url()).status_code, 405)

    def test_date_filter_uses_inclusive_configured_calendar_dates(self):
        event_time = timezone.make_aware(
            datetime(2000, 10, 1, 23, 59, 59), timezone.get_current_timezone()
        )
        with patch("django.utils.timezone.now", return_value=event_time):
            self.record(
                action=AuditEvent.Action.RESERVATION_CREATED,
                resource_type=AuditEvent.ResourceType.RESERVATION,
                resource_id=30,
            )
        self.authenticate(self.owner)
        response = self.client.get(self.url() + "?date_from=2000-10-01&date_to=2000-10-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
