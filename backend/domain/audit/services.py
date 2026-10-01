from collections.abc import Mapping

from django.core.exceptions import ValidationError

from .constants import GLOBAL_ACTIONS, SENSITIVE_METADATA_KEYS
from .models import AuditEvent

_NORMALIZED_SENSITIVE_KEYS = {
    "".join(character for character in key.lower() if character.isalnum())
    for key in SENSITIVE_METADATA_KEYS
}
_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "token",
    "authorization",
    "secret",
    "credential",
    "apikey",
    "cvv",
    "cvc",
    "cardnumber",
    "bankaccount",
)


def _validate_metadata(value: object) -> dict:
    if not isinstance(value, Mapping):
        raise ValidationError("Audit metadata must be a JSON object.")

    def check(item: object) -> None:
        if isinstance(item, Mapping):
            for key, child in item.items():
                if not isinstance(key, str):
                    raise ValidationError("Audit metadata keys must be strings.")
                normalized = "".join(character for character in key.lower() if character.isalnum())
                if normalized in _NORMALIZED_SENSITIVE_KEYS or any(
                    fragment in normalized for fragment in _SENSITIVE_KEY_FRAGMENTS
                ):
                    raise ValidationError(f"Sensitive audit metadata key is forbidden: {key}.")
                check(child)
        elif isinstance(item, list):
            for child in item:
                check(child)

    check(value)
    return dict(value)


def record_audit_event(
    *,
    actor,
    action: str,
    resource_type: str,
    resource_id: int | str,
    restaurant=None,
    metadata=None,
) -> AuditEvent:
    """Append one explicitly-scoped event; caller's atomic transaction is preserved."""
    if action not in AuditEvent.Action.values:
        raise ValidationError({"action": "Unsupported audit action."})
    if resource_type not in AuditEvent.ResourceType.values:
        raise ValidationError({"resource_type": "Unsupported audit resource type."})
    if action in GLOBAL_ACTIONS and restaurant is not None:
        raise ValidationError({"restaurant": "Global security events cannot have a restaurant."})
    if action not in GLOBAL_ACTIONS and restaurant is None:
        raise ValidationError({"restaurant": "Business audit events require a restaurant."})
    if not actor or not getattr(actor, "is_authenticated", False):
        raise ValidationError({"actor": "An authenticated actor is required."})
    details = _validate_metadata({} if metadata is None else metadata)
    return AuditEvent.objects.create(
        restaurant=restaurant,
        actor=actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        metadata=details,
    )
