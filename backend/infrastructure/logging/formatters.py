import json
import logging
import re

from .request_context import request_id

_SENSITIVE_ASSIGNMENT = re.compile(
    r"(?i)([\"']?(?:password|passwd|token|access_token|refresh_token|secret|"
    r"authorization|api[_-]?key|client[_-]?secret|database_url|dsn)[\"']?\s*[:=]\s*)"
    r"(?:\"[^\"]*\"|'[^']*'|[^\s,;&}]+)"
)
_BEARER_VALUE = re.compile(r"(?i)\b(Bearer\s+)[A-Za-z0-9._~-]+")
_JWT_VALUE = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
_DATABASE_URL_PASSWORD = re.compile(r"(?i)(://[^:/@\s]+:)[^@/\s]+(@)")


def _redact(message: str) -> str:
    message = _BEARER_VALUE.sub(r"\1[REDACTED]", message)
    message = _SENSITIVE_ASSIGNMENT.sub(r"\1[REDACTED]", message)
    message = _JWT_VALUE.sub("[REDACTED_JWT]", message)
    return _DATABASE_URL_PASSWORD.sub(r"\1[REDACTED]\2", message)


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": _redact(record.getMessage()),
            "request_id": request_id.get(),
        }
        for field in ("http_method", "http_path", "http_status", "duration_ms"):
            if hasattr(record, field):
                payload[field] = getattr(record, field)
        if record.exc_info:
            payload["exception"] = _redact(self.formatException(record.exc_info))
        return json.dumps(payload)
