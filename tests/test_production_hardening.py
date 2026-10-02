import io
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from common.exceptions import api_exception_handler
from common.middleware import RequestIDMiddleware
from config.settings.production_validation import validate_production_environment
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase
from infrastructure.logging.formatters import JSONFormatter
from infrastructure.logging.request_context import request_id
from rest_framework.test import APIClient


def production_environment() -> dict[str, str]:
    return {
        "DJANGO_DEBUG": "false",
        "DJANGO_SECRET_KEY": "Production-Secret-Value-that-is-long-Enough-123456789!",
        "DJANGO_ALLOWED_HOSTS": "api.example.com,admin.example.com",
        "DB_ENGINE": "django.db.backends.postgresql",
        "POSTGRES_DB": "restaurant_prod",
        "POSTGRES_USER": "restaurant_service",
        "POSTGRES_PASSWORD": "a-unique-production-database-password",
        "POSTGRES_HOST": "postgres.internal",
        "POSTGRES_PORT": "5432",
    }


class ProductionConfigurationTests(SimpleTestCase):
    def test_valid_production_configuration_is_accepted(self):
        validate_production_environment(production_environment())

    def test_production_settings_module_enables_secure_runtime_settings(self):
        environment = os.environ.copy()
        environment.update(production_environment())
        environment["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
        backend_path = str(Path(__file__).resolve().parents[1] / "backend")
        current_pythonpath = environment.get("PYTHONPATH", "")
        environment["PYTHONPATH"] = os.pathsep.join(
            part for part in (backend_path, current_pythonpath) if part
        )
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                "from django.conf import settings; "
                "assert not settings.DEBUG; "
                "assert settings.SECURE_SSL_REDIRECT; "
                "assert settings.SESSION_COOKIE_SECURE; "
                "assert settings.CSRF_COOKIE_SECURE; "
                "assert settings.SECURE_HSTS_SECONDS > 0; "
                "assert settings.SECURE_REDIRECT_EXEMPT == ['^health/']; "
                "assert settings.DATABASES['default']['ENGINE'].endswith('postgresql')",
            ],
            capture_output=True,
            check=False,
            env=environment,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_debug_mode_is_rejected(self):
        environment = production_environment()
        environment["DJANGO_DEBUG"] = "true"
        with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_DEBUG must be false"):
            validate_production_environment(environment)

        environment["DJANGO_DEBUG"] = "enabled"
        with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_DEBUG must be true or false"):
            validate_production_environment(environment)

    def test_missing_or_development_secret_is_rejected(self):
        for secret in ("", "unsafe-development-key-change-me", "short"):
            environment = production_environment()
            environment["DJANGO_SECRET_KEY"] = secret
            with self.subTest(secret=secret):
                with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
                    validate_production_environment(environment)

    def test_sqlite_and_missing_postgres_environment_are_rejected(self):
        environment = production_environment()
        environment["DB_ENGINE"] = "django.db.backends.sqlite3"
        with self.assertRaisesMessage(ImproperlyConfigured, "DB_ENGINE must be"):
            validate_production_environment(environment)

        environment = production_environment()
        environment.pop("POSTGRES_PASSWORD")
        with self.assertRaisesMessage(ImproperlyConfigured, "POSTGRES_PASSWORD"):
            validate_production_environment(environment)

    def test_default_database_credentials_and_local_database_host_are_rejected(self):
        for key, value in (
            ("POSTGRES_USER", "restaurant"),
            ("POSTGRES_PASSWORD", "change-me"),
            ("POSTGRES_HOST", "localhost"),
        ):
            environment = production_environment()
            environment[key] = value
            with self.subTest(key=key):
                with self.assertRaises(ImproperlyConfigured):
                    validate_production_environment(environment)

    def test_wildcard_and_local_allowed_hosts_are_rejected(self):
        for hosts in ("*", "localhost", "api.example.com,127.0.0.1"):
            environment = production_environment()
            environment["DJANGO_ALLOWED_HOSTS"] = hosts
            with self.subTest(hosts=hosts):
                with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_ALLOWED_HOSTS"):
                    validate_production_environment(environment)

    def test_csrf_trusted_origins_must_be_nonlocal_https_origins(self):
        for origin in ("http://admin.example.com", "https://localhost", "https://*.example.com"):
            environment = production_environment()
            environment["DJANGO_CSRF_TRUSTED_ORIGINS"] = origin
            with self.subTest(origin=origin):
                with self.assertRaisesMessage(ImproperlyConfigured, "DJANGO_CSRF_TRUSTED_ORIGINS"):
                    validate_production_environment(environment)

    def test_nonpositive_token_lifetime_or_connection_age_is_rejected(self):
        for key, value in (
            ("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", "0"),
            ("JWT_REFRESH_TOKEN_LIFETIME_DAYS", "not-an-integer"),
            ("DB_CONN_MAX_AGE", "-1"),
        ):
            environment = production_environment()
            environment[key] = value
            with self.subTest(key=key):
                with self.assertRaises(ImproperlyConfigured):
                    validate_production_environment(environment)

    def test_invalid_production_security_boolean_is_rejected(self):
        environment = production_environment()
        environment["DJANGO_SECURE_HSTS_PRELOAD"] = "sometimes"
        with self.assertRaisesMessage(
            ImproperlyConfigured, "DJANGO_SECURE_HSTS_PRELOAD must be true or false"
        ):
            validate_production_environment(environment)


class RequestAndErrorHardeningTests(SimpleTestCase):
    def test_request_id_is_validated_reflected_and_added_to_security_headers(self):
        request = RequestFactory().get("/health/live", HTTP_X_REQUEST_ID="trace-123")
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JSONFormatter())
        access_logger = logging.getLogger("common.middleware")
        access_logger.addHandler(handler)
        access_logger.setLevel(logging.INFO)
        try:
            middleware = RequestIDMiddleware(lambda _: HttpResponse())
            response = middleware(request)
        finally:
            access_logger.removeHandler(handler)
            handler.close()
        self.assertEqual(response["X-Request-ID"], "trace-123")
        self.assertEqual(response["Permissions-Policy"], "camera=(), microphone=(), geolocation=()")
        log_payload = json.loads(stream.getvalue())
        self.assertEqual(log_payload["request_id"], "trace-123")
        self.assertEqual(log_payload["http_method"], "GET")
        self.assertEqual(log_payload["http_path"], "/health/live")
        self.assertNotIn("query", log_payload["http_path"])

        bad_request = RequestFactory().get("/health/live", HTTP_X_REQUEST_ID="bad\r\nid")
        response = middleware(bad_request)
        self.assertRegex(response["X-Request-ID"], r"^[0-9a-f-]{36}$")

    def test_json_logging_redacts_credentials_and_includes_request_id(self):
        token = request_id.set("request-123")
        try:
            record = logging.LogRecord(
                "test",
                logging.ERROR,
                __file__,
                1,
                'password="super-secret" Authorization: Bearer abc.def.ghi '
                "postgresql://user:db-secret@database/app",
                (),
                None,
            )
            result = json.loads(JSONFormatter().format(record))
        finally:
            request_id.reset(token)

        self.assertEqual(result["request_id"], "request-123")
        self.assertNotIn("super-secret", result["message"])
        self.assertNotIn("abc.def.ghi", result["message"])
        self.assertNotIn("db-secret", result["message"])

    def test_unexpected_api_errors_return_generic_details(self):
        try:
            raise RuntimeError("database password=private-secret")
        except RuntimeError as error:
            response = api_exception_handler(error, {"request": RequestFactory().get("/")})

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.data, {"detail": "An unexpected server error occurred."})
        self.assertNotIn("private-secret", str(response.data))

    def test_health_endpoints_report_liveness_and_database_readiness(self):
        client = APIClient()
        live_response = client.get("/health/live")
        self.assertEqual(live_response.status_code, 200)
        self.assertTrue(live_response["X-Request-ID"])
        self.assertEqual(live_response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(live_response["X-Frame-Options"], "DENY")

        with patch("config.urls.database_is_available", return_value=True):
            self.assertEqual(client.get("/health/ready").status_code, 200)
        with patch("config.urls.database_is_available", return_value=False):
            unavailable = client.get("/health/ready")
        self.assertEqual(unavailable.status_code, 503)
        self.assertEqual(unavailable.json(), {"status": "unavailable"})
