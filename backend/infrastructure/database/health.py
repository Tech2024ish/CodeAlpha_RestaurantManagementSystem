from django.db import connections
from django.db.utils import DatabaseError


def database_is_available() -> bool:
    try:
        with connections["default"].cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return False
    return True
