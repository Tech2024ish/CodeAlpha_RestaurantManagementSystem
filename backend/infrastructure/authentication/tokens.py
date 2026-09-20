from typing import Any

from rest_framework_simplejwt.tokens import RefreshToken


def token_pair_for_user(user: Any) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}
