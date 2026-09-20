from rest_framework_simplejwt.authentication import JWTAuthentication


class RestaurantJWTAuthentication(JWTAuthentication):
    """Extension point for tenant-aware JWT authentication."""
