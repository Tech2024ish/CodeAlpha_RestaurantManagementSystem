import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .production_validation import (
    read_environment_boolean,
    read_environment_integer,
    validate_production_environment,
)

DEBUG = False
validate_production_environment(os.environ)

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = read_environment_integer(
    os.environ, "DJANGO_SECURE_HSTS_SECONDS", 31536000, minimum=1
)
SECURE_HSTS_INCLUDE_SUBDOMAINS = read_environment_boolean(
    os.environ, "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", False
)
SECURE_HSTS_PRELOAD = read_environment_boolean(os.environ, "DJANGO_SECURE_HSTS_PRELOAD", False)

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
SECURE_REDIRECT_EXEMPT = [r"^health/"]

if read_environment_boolean(os.environ, "DJANGO_TRUST_PROXY_SSL_HEADER", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

DATABASES["default"]["CONN_MAX_AGE"] = int(os.environ.get("DB_CONN_MAX_AGE", "60"))  # noqa: F405
DATABASES["default"]["OPTIONS"] = {  # noqa: F405
    "sslmode": os.environ.get("POSTGRES_SSLMODE", "require")
}

if SECURE_HSTS_PRELOAD and not SECURE_HSTS_INCLUDE_SUBDOMAINS:
    raise ImproperlyConfigured("HSTS preload requires DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=true.")
