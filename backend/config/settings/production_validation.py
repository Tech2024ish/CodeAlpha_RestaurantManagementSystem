from collections.abc import Mapping
from ipaddress import ip_address
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

_LOCAL_HOSTS = {"localhost", "testserver"}
_INSECURE_SECRET_VALUES = {
    "unsafe-development-key-change-me",
    "change-me",
    "replace-with-a-long-random-secret",
}
_INSECURE_DATABASE_VALUES = {"", "change-me", "password", "postgres", "restaurant"}


def read_environment_integer(
    environment: Mapping[str, str], name: str, default: int, *, minimum: int
) -> int:
    value = environment.get(name, str(default))
    try:
        parsed = int(value)
    except ValueError as error:
        raise ImproperlyConfigured(f"{name} must be an integer.") from error
    if parsed < minimum:
        raise ImproperlyConfigured(f"{name} must be at least {minimum}.")
    return parsed


def read_environment_boolean(environment: Mapping[str, str], name: str, default: bool) -> bool:
    value = environment.get(name, str(default).lower()).strip().lower()
    if value not in {"true", "false"}:
        raise ImproperlyConfigured(f"{name} must be true or false.")
    return value == "true"


def _is_local_host(value: str) -> bool:
    host = value.strip().lower().strip("[]").rstrip(".")
    if host in _LOCAL_HOSTS:
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def _valid_allowed_host(host: str) -> bool:
    if any(character in host for character in "*/@\\:"):
        return False
    return not _is_local_host(host)


def _valid_trusted_origin(origin: str) -> bool:
    parsed = urlsplit(origin)
    return bool(
        parsed.scheme == "https"
        and parsed.hostname
        and not parsed.username
        and not parsed.password
        and not parsed.query
        and not parsed.fragment
        and parsed.path in {"", "/"}
        and "*" not in parsed.netloc
        and not _is_local_host(parsed.hostname)
    )


def validate_production_environment(environment: Mapping[str, str]) -> None:
    """Fail startup when production configuration is missing or unsafe."""
    errors: list[str] = []
    try:
        debug_enabled = read_environment_boolean(environment, "DJANGO_DEBUG", False)
    except ImproperlyConfigured as error:
        errors.append(str(error))
        debug_enabled = True
    if debug_enabled:
        errors.append("DJANGO_DEBUG must be false in production.")

    secret = environment.get("DJANGO_SECRET_KEY", "").strip()
    if len(secret) < 50 or secret.lower() in _INSECURE_SECRET_VALUES or len(set(secret)) < 12:
        errors.append(
            "DJANGO_SECRET_KEY must be a unique, high-entropy secret of at least 50 characters."
        )

    raw_hosts = environment.get("DJANGO_ALLOWED_HOSTS", "")
    hosts = [host.strip() for host in raw_hosts.split(",") if host.strip()]
    if not hosts:
        errors.append("DJANGO_ALLOWED_HOSTS must contain at least one production hostname.")
    elif any(not _valid_allowed_host(host) for host in hosts):
        errors.append("DJANGO_ALLOWED_HOSTS cannot contain wildcards or local/test hosts.")

    required = (
        "DB_ENGINE",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
    )
    missing = [name for name in required if not environment.get(name, "").strip()]
    if missing:
        errors.append(f"Production database configuration is missing: {', '.join(missing)}.")
    if environment.get("DB_ENGINE") != "django.db.backends.postgresql":
        errors.append("DB_ENGINE must be django.db.backends.postgresql in production.")

    for name in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"):
        value = environment.get(name, "").strip().lower()
        if name == "POSTGRES_PASSWORD":
            if len(value) < 16 or value in _INSECURE_DATABASE_VALUES:
                errors.append(
                    "POSTGRES_PASSWORD must be a non-default secret of at least 16 characters."
                )
        elif value in _INSECURE_DATABASE_VALUES:
            errors.append(f"{name} cannot use a development/default value in production.")

    database_host = environment.get("POSTGRES_HOST", "").strip()
    if database_host and (
        _is_local_host(database_host) or any(character in database_host for character in "/:@\\")
    ):
        errors.append(
            "POSTGRES_HOST must be a hostname/IP and cannot point to localhost in production."
        )
    try:
        port = int(environment.get("POSTGRES_PORT", ""))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        errors.append("POSTGRES_PORT must be an integer between 1 and 65535.")

    origins = [
        origin.strip()
        for origin in environment.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
        if origin.strip()
    ]
    if any(not _valid_trusted_origin(origin) for origin in origins):
        errors.append("DJANGO_CSRF_TRUSTED_ORIGINS must contain only non-local HTTPS origins.")

    for name, default in (
        ("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", 15),
        ("JWT_REFRESH_TOKEN_LIFETIME_DAYS", 1),
        ("DJANGO_SECURE_HSTS_SECONDS", 31536000),
    ):
        try:
            read_environment_integer(environment, name, default, minimum=1)
        except ImproperlyConfigured as error:
            errors.append(str(error))
    try:
        read_environment_integer(environment, "DB_CONN_MAX_AGE", 60, minimum=0)
    except ImproperlyConfigured as error:
        errors.append(str(error))
    for name in ("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "DJANGO_SECURE_HSTS_PRELOAD"):
        try:
            read_environment_boolean(environment, name, False)
        except ImproperlyConfigured as error:
            errors.append(str(error))

    if errors:
        raise ImproperlyConfigured("Invalid production configuration: " + " ".join(errors))
