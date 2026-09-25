from common.exceptions import DomainError
from rest_framework.exceptions import APIException


class ReservationError(DomainError):
    pass


class ReservationConflict(APIException):
    status_code = 409
    default_detail = "The table is already reserved for part of this time range."
    default_code = "reservation_conflict"
