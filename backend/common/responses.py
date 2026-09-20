from rest_framework.response import Response


def accepted(message: str = "Not implemented") -> Response:
    return Response({"detail": message}, status=501)
