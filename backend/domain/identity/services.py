from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from infrastructure.authentication.tokens import revoke_user_refresh_tokens
from infrastructure.notifications.email import send_notification
from rest_framework_simplejwt.tokens import RefreshToken

from domain.audit.models import AuditEvent
from domain.audit.services import record_audit_event

from .exceptions import InvalidCredentialsError, InvalidResetTokenError
from .models import User


@transaction.atomic
def register_user(*, email, password, first_name="", last_name=""):
    return User.objects.create_user(
        email=email, password=password, first_name=first_name, last_name=last_name
    )


@transaction.atomic
def logout(*, refresh_token, actor):
    RefreshToken(refresh_token).blacklist()
    record_audit_event(
        actor=actor,
        action=AuditEvent.Action.LOGOUT,
        resource_type=AuditEvent.ResourceType.USER,
        resource_id=actor.pk,
    )


@transaction.atomic
def change_password(*, user, current_password, new_password):
    if not user.check_password(current_password):
        raise InvalidCredentialsError("Current password is incorrect.")
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_user_refresh_tokens(user)
    record_audit_event(
        actor=user,
        action=AuditEvent.Action.PASSWORD_CHANGED,
        resource_type=AuditEvent.ResourceType.USER,
        resource_id=user.pk,
    )


def request_password_reset(*, email):
    user = User.objects.filter(
        email=User.objects.normalize_email(email).lower(), is_active=True
    ).first()
    if user is None:
        return
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    send_notification(
        "Password reset request",
        f"Use uid={uid} and token={token} to reset your password.",
        [user.email],
    )


@transaction.atomic
def confirm_password_reset(*, user, token, new_password):
    if not default_token_generator.check_token(user, token):
        raise InvalidResetTokenError("Invalid or expired password reset link.")
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])
    revoke_user_refresh_tokens(user)
    record_audit_event(
        actor=user,
        action=AuditEvent.Action.PASSWORD_RESET,
        resource_type=AuditEvent.ResourceType.USER,
        resource_id=user.pk,
    )
