from common.exceptions import DomainError


class IdentityError(DomainError):
    pass


class InvalidCredentialsError(IdentityError):
    pass


class InvalidResetTokenError(IdentityError):
    pass
