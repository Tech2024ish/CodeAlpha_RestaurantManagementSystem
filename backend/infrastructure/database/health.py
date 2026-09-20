from django.db import connections
from django.db.utils import DatabaseError


def database_is_available() -> bool:
    try:
        connections["default"].cursor().execute("SELECT 1")
    except DatabaseError:
        return False
    return True
