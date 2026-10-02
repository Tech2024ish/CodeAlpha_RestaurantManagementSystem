import logging
import re
import time
import uuid
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse
from infrastructure.logging.request_context import request_id as request_id_context

_SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
logger = logging.getLogger(__name__)


class RequestIDMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        supplied_id = request.headers.get("X-Request-ID", "")
        request_id = supplied_id if _SAFE_REQUEST_ID.fullmatch(supplied_id) else str(uuid.uuid4())
        setattr(request, "request_id", request_id)  # noqa: B010
        context_token = request_id_context.set(request_id)
        started_at = time.monotonic()
        try:
            response = self.get_response(request)
            response["X-Request-ID"] = request_id
            response["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
            if request.path.startswith(("/api/", "/health/")):
                logger.info(
                    "http_request_completed",
                    extra={
                        "http_method": request.method,
                        "http_path": request.path,
                        "http_status": response.status_code,
                        "duration_ms": round((time.monotonic() - started_at) * 1000, 2),
                    },
                )
            return response
        finally:
            request_id_context.reset(context_token)
