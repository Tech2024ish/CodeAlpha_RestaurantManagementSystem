import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class DomainError(Exception):
    """Base exception for errors that remain within a domain boundary."""


def api_exception_handler(exc: Exception, context: dict[str, object]) -> Response | None:
    response = exception_handler(exc, context)
    if response is not None:
        return response
    if isinstance(exc, DomainError):
        return Response({"detail": str(exc)}, status=400)
    logger.exception("Unhandled API exception")
    return Response({"detail": "An unexpected server error occurred."}, status=500)
