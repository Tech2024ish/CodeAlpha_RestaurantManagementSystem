from typing import Any

from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken, TokenError


def token_pair_for_user(user: Any) -> dict[str, str]:
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


def revoke_user_refresh_tokens(user: Any) -> None:
    for outstanding_token in OutstandingToken.objects.filter(user=user):
        try:
            RefreshToken(outstanding_token.token).blacklist()
        except TokenError:
            continue
