from django.db import IntegrityError
from django.test import TestCase

from domain.identity.models import User


class UserModelTests(TestCase):
    def test_manager_normalizes_email_and_hashes_password(self):
        user = User.objects.create_user("Person@EXAMPLE.com", "Complex-password-123")
        self.assertEqual(user.email, "person@example.com")
        self.assertTrue(user.check_password("Complex-password-123"))
        self.assertNotEqual(user.password, "Complex-password-123")

    def test_email_is_unique(self):
        User.objects.create_user("person@example.com", "Complex-password-123")
        with self.assertRaises(IntegrityError):
            User.objects.create_user("PERSON@example.com", "Complex-password-123")

    def test_superuser_flags(self):
        user = User.objects.create_superuser("admin@example.com", "Complex-password-123")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
